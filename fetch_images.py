"""
Automatic image fetcher for History Game.

Reads data/people.json, data/inventions.json, and data/general.json, queries
the MediaWiki API for each event's Wikipedia lead image, downloads a ~640px
thumbnail into images/<event_id>.<ext>, and writes images/credits.json with
attribution metadata.

Usage:
    python fetch_images.py           # fetch missing images / missing credits
    python fetch_images.py --force   # re-fetch all images
"""

import truststore
truststore.inject_into_ssl()

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from email.utils import parsedate_to_datetime


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
EVENT_FILES = [
    os.path.join(DATA_DIR, "people.json"),
    os.path.join(DATA_DIR, "inventions.json"),
    os.path.join(DATA_DIR, "general.json"),
]
IMAGES_DIR = os.path.join(BASE_DIR, "images")
CREDITS_PATH = os.path.join(IMAGES_DIR, "credits.json")

MANUAL_IMAGE_TITLES = {
    # Films / albums → use the director/composer/artist page or related visual
    "seven_samurai_release": "Akira Kurosawa",
    "love_me_do_release": "The Beatles",
    "star_wars_release": "George Lucas",
    "thriller_release": "Michael Jackson",
    "titanic_release": "James Cameron",

    # Conceptual / legal / list-like articles → related article with a free image
    "lds_church_founded": "Joseph Smith",
    "iss_zarya_launched": "International Space Station",
    "dead_sea_scrolls_discovered": "Qumran Caves",
    "provisions_of_oxford": "Henry III of England",
    "act_of_supremacy_1534": "Henry VIII",
    "union_of_the_crowns": "James VI and I",
    "battle_of_zama": "Scipio Africanus",
    "boole_logic": "George Boole",
    "first_ivf_baby": "In vitro fertilisation",
    "tcp_ip_cutover": "Vint Cerf",
}


USER_AGENT = (
    "HistoryGameImageFetcher/1.0 "
    "(educational single-player game; https://github.com/example/history-game)"
)
API_URL = "https://en.wikipedia.org/w/api.php"
THUMB_SIZE = 640

MAX_RETRIES = 6
BASE_BACKOFF = 2.0        # seconds
EVENT_DELAY = 1.0         # seconds between events
REQUEST_DELAY = 0.4       # seconds between requests within one event

ALL_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".gif")


def _sleep_from_retry_after(exc: urllib.error.HTTPError, fallback: float):
    header = exc.headers.get("Retry-After") if exc.headers else None
    if header:
        try:
            return max(0.5, float(header))
        except ValueError:
            try:
                dt = parsedate_to_datetime(header)
                return max(0.5, dt.timestamp() - time.time())
            except Exception:
                pass
    return fallback


def _request_bytes(url: str, timeout: int = 30) -> tuple[bytes, str]:
    """GET url with retry/backoff. Returns (body_bytes, content_type)."""
    last_exc = None

    for attempt in range(MAX_RETRIES):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                content_type = resp.headers.get("Content-Type", "").lower()
                body = resp.read()
                return body, content_type

        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code == 429 or 500 <= exc.code < 600:
                wait = _sleep_from_retry_after(
                    exc, BASE_BACKOFF * (2 ** attempt)
                )
                print(
                    f"    HTTP {exc.code} — retrying in {wait:.1f}s "
                    f"(attempt {attempt + 1}/{MAX_RETRIES})"
                )
                time.sleep(wait)
                continue
            raise

        except Exception as exc:
            last_exc = exc
            wait = BASE_BACKOFF * (2 ** attempt)
            print(
                f"    network error ({exc}) — retrying in {wait:.1f}s "
                f"(attempt {attempt + 1}/{MAX_RETRIES})"
            )
            time.sleep(wait)

    raise last_exc if last_exc else RuntimeError("Request failed")


def api_get(params: dict) -> dict:
    params = dict(params)
    params["format"] = "json"
    url = API_URL + "?" + urllib.parse.urlencode(params)
    body, _ = _request_bytes(url)
    return json.loads(body.decode("utf-8"))


def extract_wiki_title(url: str) -> str | None:
    if not url or "/wiki/" not in url:
        return None
    part = url.split("/wiki/", 1)[1]
    part = part.split("#", 1)[0]
    part = urllib.parse.unquote(part)
    return part.replace("_", " ")


def strip_html(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", text).strip()


def fetch_lead_image(title: str):
    """Return (image_url, pageimage_filename, credit_dict)."""
    data = api_get(
        {
            "action": "query",
            "prop": "pageimages",
            "piprop": "thumbnail|name|original",
            "pithumbsize": THUMB_SIZE,
            "titles": title,
            "redirects": 1,
        }
    )

    pages = data.get("query", {}).get("pages", {})
    if not pages:
        return None, None, None

    page = next(iter(pages.values()))
    if "missing" in page:
        return None, None, None

    pageimage = page.get("pageimage")
    thumb = page.get("thumbnail") or {}
    image_url = thumb.get("source")

    if not image_url:
        original = page.get("original") or {}
        image_url = original.get("source")

    if not image_url:
        return None, None, None

    credit = {
        "source_url": image_url,
        "commons_page": "",
        "artist": "",
        "license": "",
    }

    if pageimage:
        time.sleep(REQUEST_DELAY)
        try:
            meta = api_get(
                {
                    "action": "query",
                    "prop": "imageinfo",
                    "iiprop": "url|extmetadata",
                    "titles": f"File:{pageimage}",
                }
            )
            m_pages = meta.get("query", {}).get("pages", {})
            if m_pages:
                m_page = next(iter(m_pages.values()))
                infos = m_page.get("imageinfo") or []
                if infos:
                    info = infos[0]
                    credit["commons_page"] = info.get("descriptionurl", "")
                    ext = info.get("extmetadata") or {}
                    credit["artist"] = strip_html(
                        (ext.get("Artist") or {}).get("value", "")
                    )
                    credit["license"] = strip_html(
                        (ext.get("LicenseShortName") or {}).get("value", "")
                    )
        except Exception as exc:
            print(f"    (metadata warning: {exc})")

    return image_url, pageimage, credit


def download_image(image_url: str, dest_base: str) -> str | None:
    body, content_type = _request_bytes(image_url)

    if "png" in content_type:
        ext = ".png"
    elif "webp" in content_type:
        ext = ".webp"
    elif "gif" in content_type:
        ext = ".gif"
    else:
        ext = ".jpg"

    dest_path = dest_base + ext
    with open(dest_path, "wb") as f:
        f.write(body)
    return dest_path


def find_existing_image(event_id: str) -> str | None:
    for ext in ALL_EXTS:
        candidate = os.path.join(IMAGES_DIR, event_id + ext)
        if os.path.exists(candidate):
            return candidate
    return None


def load_all_events() -> list[dict]:
    """Load and merge events from data/people.json, inventions.json, general.json."""
    all_events = []
    seen_ids = set()

    for path in EVENT_FILES:
        if not os.path.exists(path):
            print(f"WARNING: {path} not found, skipping")
            continue

        with open(path, "r", encoding="utf-8") as f:
            events = json.load(f)

        for e in events:
            eid = e.get("id")
            if eid in seen_ids:
                print(f"WARNING: duplicate id '{eid}' in {os.path.basename(path)}, skipping")
                continue
            seen_ids.add(eid)
            all_events.append(e)

    return all_events


def main():
    force = "--force" in sys.argv

    for path in EVENT_FILES:
        if not os.path.exists(path):
            print(f"Missing data file: {path}")
            sys.exit(1)

    events = load_all_events()

    os.makedirs(IMAGES_DIR, exist_ok=True)

    credits = {}
    if os.path.exists(CREDITS_PATH):
        try:
            with open(CREDITS_PATH, "r", encoding="utf-8") as f:
                credits = json.load(f)
        except Exception:
            credits = {}

    print(f"Processing {len(events)} events...")
    success = 0
    failed = 0

    for i, event in enumerate(events, 1):
        event_id = event["id"]
        url = event.get("wikipedia_url", "")
        title = MANUAL_IMAGE_TITLES.get(event_id) or extract_wiki_title(url)

        existing = None if force else find_existing_image(event_id)

        if existing:
            existing_credit = credits.get(event_id) or {}
            if existing_credit.get("license") and existing_credit.get("file"):
                print(f"[{i}/{len(events)}] {event_id}: already exists, skipping")
                success += 1
                continue

            if not title:
                print(f"[{i}/{len(events)}] {event_id}: image exists, no title for metadata")
                success += 1
                continue

            print(f"[{i}/{len(events)}] {event_id}: image exists, filling missing credit")
            try:
                _image_url, _pageimage, credit = fetch_lead_image(title)
                credit = credit or {}
                credit["file"] = os.path.basename(existing)
                credit["wiki_title"] = title
                credits[event_id] = credit
                print(
                    f"    updated credits ({credit.get('license') or 'unknown license'})"
                )
                success += 1
            except Exception as exc:
                print(f"    metadata ERROR: {exc}")
                failed += 1
            time.sleep(EVENT_DELAY)
            continue

        if not title:
            print(f"[{i}/{len(events)}] {event_id}: no /wiki/ URL, skipping")
            failed += 1
            continue

        print(f"[{i}/{len(events)}] {event_id}  <-  {title}")

        try:
            image_url, pageimage, credit = fetch_lead_image(title)
            if not image_url:
                print("    no lead image found")
                failed += 1
                time.sleep(EVENT_DELAY)
                continue

            time.sleep(REQUEST_DELAY)
            dest_base = os.path.join(IMAGES_DIR, event_id)
            saved_path = download_image(image_url, dest_base)
            filename = os.path.basename(saved_path)

            credit = credit or {}
            credit["file"] = filename
            credit["wiki_title"] = title
            credits[event_id] = credit

            print(f"    saved {filename} ({credit.get('license') or 'unknown license'})")
            success += 1

        except Exception as exc:
            print(f"    ERROR: {exc}")
            failed += 1

        time.sleep(EVENT_DELAY)

    with open(CREDITS_PATH, "w", encoding="utf-8") as f:
        json.dump(credits, f, indent=2, ensure_ascii=False)

    print(f"\nDone. {success} ok, {failed} failed.")
    print(f"Credits written to {CREDITS_PATH}")


if __name__ == "__main__":
    main()