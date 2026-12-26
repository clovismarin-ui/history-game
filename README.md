Here is the updated `README.md` reflecting all the features, modes, UI changes, and the image pipeline:

```markdown
# History Game (ChronoSort)

A single-player, keyboard-driven chronological sorting game for PC.  
You are given historical event cards and must arrange them from earliest to latest. Each mistake costs a heart—lose all three hearts and the run ends. Exhaust the deck and you win.

---

## Requirements & How to Run

- Python 3.10+
- `pygame`

```bash
pip install pygame
python main.py
```

Optional (one-time, to download card background images):

```bash
python fetch_images.py
```

> **Note on Windows SSL:** `fetch_images.py` uses `truststore` to leverage the Windows certificate store. If not installed, run `pip install truststore`. The script also handles rate limiting (HTTP 429) with automatic retries.

---

## Project Structure

```text
History-game/
├── main.py          # Game loop, menu, modes, input, scoring, HUD, win/lose screens
├── cards.py         # Card model, image loading, lens rendering, piles, hearts, arrow
├── events.json      # Curated historical events database
├── fetch_images.py  # Automatic image fetcher (Wikimedia API) + credits generator
├── images/          # Downloaded card backgrounds + credits.json (generated)
└── README.md        # Specification and controls
```

---

## Game Modes

From the main menu (lobby), press `A`, `B`, or `C` to choose a mode:

### A — Classic
- Starts with **2 cards**; each successful round adds **1 card** (2 → 3 → 4 ...).
- Rearrange all cards in the round from earliest to latest.
- **On success:** advance to the next round (+1 card).
- **On failure:** lose 1 heart, gain partial points for correctly ordered cards, and retry the **same card count** with new events.
- **Spacing rule:** For a round of `N` cards, base gap = `600 / N` years:
  - Both events ≥ 1800 → gap `÷ 2.5` (allows closer modern events)
  - Either event < 1000 → gap `× 2.5` (spreads ancient events wider)
  - Otherwise → base gap

### B — Incremental
- Starts with **1 event** already on your timeline.
- Each turn, a new card is inserted at a random position relative to the existing timeline.
- Move the new card (`←` / `→`) to its correct chronological slot and press `Enter`.
- **On success:** +1 point; card joins the timeline.
- **On failure:** lose 1 heart; the card is still added to the timeline in its **true** position before the next turn so you see where it belonged.
- **Fixed spacing gaps:**
  - Events < 1000: **250 years**
  - Events 1000–1800: **80 years**
  - Events ≥ 1800: **30 years**

### C — Compare
- Two random cards, at least **25 years apart**.
- Put the earlier event on the left (`←` / `→` swaps them) and press `Enter`.
- **On success:** +1 point.
- **On failure:** lose 1 heart.

### End Conditions (All Modes)
- **Hearts reach 0** → `GAME OVER`.
- **All usable events are exhausted** → `YOU WIN!`.
- Both screens show final score, mode-specific progress, and **total time played**.

---

## "Lens" UI Layout

Instead of cramming all cards on screen, the view is a sliding window around the focused card:

```text
[ Left Pile ]   [ Left Neighbor ]   [ FOCUSED CARD ]   [ Right Neighbor ]   [ Right Pile ]
   outline +          card              larger card         card            outline +
    count                                                                      count
```

- **Focused center card:** slightly larger (`264×165` vs `240×150`).
- **Pile counts exclude the visible neighbor:**  
  `left_pile = max(0, focus_index - 1)`  
  `right_pile = max(0, n - 2 - focus_index)`
- **Hearts:** 3 large hearts centered above the cards; empty hearts turn dark when lost.
- **Timeline arrow:** thick horizontal blue-to-red gradient arrow at the bottom labeled `earlier` → `later`.
- **Card visuals:** rounded rectangles with cropped background images (if available), dark overlay for legibility, and text shadows. Missing images fall back to plain rounded cards.
- **Prompt / banner:** centered above the cards—shows mode instructions during guessing, and correct/incorrect + heart-loss feedback during reveal.

---

## Controls

### Main Menu (Lobby)
| Key | Action |
|---|---|
| `A` | Start Classic mode |
| `B` | Start Incremental mode |
| `C` | Start Compare mode |
| `Esc` | Quit game |

### Classic — Guessing Phase
| Key | Action |
|---|---|
| `←` / `→` | Move focus cursor between cards |
| `Space` | Pick up / drop the focused card |
| `←` / `→` *(holding)* | Move held card left/right through the list |
| `Enter` | Submit current order |
| `Esc` | Quit game |

### Incremental / Compare — Guessing Phase
| Key | Action |
|---|---|
| `←` / `→` | Swap the focused/new card left/right along the timeline (or swap pair in Compare) |
| `Enter` | Submit placement |
| `Esc` | Quit game |

### Revealing Phase (All Modes)
- Dates are revealed; incorrectly placed cards turn **red**.
- `←` / `→` scrolls the lens through all cards in the round.
- `W` opens the focused card's Wikipedia page in your browser.
- `Enter` or `Space` continues:
  - Classic: next round if passed, or retry same size if a heart was lost.
  - Incremental: adds card to timeline and starts next turn.
  - Compare: starts next pair.
  - If hearts hit 0 → `GAME OVER`.

### Game Over / Victory Screen
| Key | Action |
|---|---|
| `R` | Restart the current mode |
| `Enter` or `M` | Return to Main Menu |
| `Esc` | Quit game |

---

## Scoring

- **Classic:** A card counts as correct if its relative order with every other card in the round matches true chronology (no inversions). Correct cards add to score even on a failed round.
  - Example: true order `[A, B, C, D, E]`; submitted `[A, B, D, C, E]` → `C` and `D` are inverted (red), `A, B, E` correct → **+3 points**.
- **Incremental:** **+1 point** per card placed in the correct slot.
- **Compare:** **+1 point** per correct pair comparison.

---

## Event Data Schema (`events.json`)

JSON array of objects:

```json
[
  {
    "id": "montgolfier_first_public_demo",
    "label": "First public demonstration of the Montgolfier hot-air balloon",
    "sort_year": 1783,
    "date_display": "4 June 1783",
    "category": "science_invention",
    "wikipedia_url": "https://en.wikipedia.org/wiki/Montgolfier_brothers"
  }
]
```

### Fields
- `id`: Unique snake_case identifier.
- `label`: Text displayed on the card.
- `sort_year`: Integer used for sorting. **BCE years are negative** (`-509`, `-44`); CE years are positive. No year `0`.
- `date_display`: Human-readable date shown during reveal.
- `category`: Category identifier.
- `wikipedia_url`: Reference link; also used by `fetch_images.py` and the `W` key.

### Curation Rules
1. **Clear point dates only:** specific dated events (battles, births, deaths, treaties, premieres, first flights, openings) over fuzzy ranges.
2. **Clarity over audit:** rely on Wikipedia for traceable dates; avoid disputed/circa dates where possible.
3. **BCE support:** small number of ancient events with negative `sort_year`.
4. **No ambiguous ties:** the game automatically avoids same-year pairs in a round and enforces mode-specific spacing gaps.

---

## Automatic Image Pipeline

Run once (or after adding events):

```bash
python fetch_images.py
```

1. Reads `events.json`.
2. Queries the MediaWiki API (`prop=pageimages`) for each article's lead image (~640 px thumbnail).
3. Downloads images to `images/<event_id>.<ext>` (`.jpg`, `.png`, `.webp`, or `.gif`).
4. Writes `images/credits.json` with source URL, Commons page, artist, and license.
5. Includes a `MANUAL_IMAGE_TITLES` override map for articles without a lead image (e.g., film/album covers or conceptual articles) to point at a related Wikipedia article with a usable image.

At runtime, `cards.py` loads the cached image automatically (cropping to cover, applying a rounded mask and overlay). Missing images fall back cleanly to plain cards.

**Licensing:** Most images are Public Domain or CC-BY/CC-BY-SA. Keep `images/credits.json` with the project for attribution.

---

## Category Allocation

The curated deck contains ~500+ events across 11 categories:

| Category (`category` value) | Approx. Count | Notes |
|---|---:|---|
| `science_invention` | 145+ | Expanded with ancient & everyday inventions |
| `people` | 110+ | Births, deaths, scientists, musicians, painters, athletes, founders, businessmen |
| `politics_statehood` | 50 | 509 BC to 1945 |
| `culture_arts` | 40 | Literature, film, music, visual arts |
| `exploration_discovery` | 35 | 1271 to 1985 |
| `battles_military` | 30 | Major canonical battles |
| `religion_ideas` | 25 | Councils, schisms, treatises, reformations |
| `monuments_construction` | 25 | Inaugurations & completions |
| `disasters_accidents` | 20 | Famous disasters (79 CE – 2011) |
| `treaties_laws` | 20 | 1215 to 2015 |
| `space_exploration` | 10 | 1957 to 2021 |
| **Total** | **~450–500** | |
```