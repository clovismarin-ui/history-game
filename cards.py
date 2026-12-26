import json
import os
from dataclasses import dataclass

import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGES_DIR = os.path.join(BASE_DIR, "images")
CREDITS_PATH = os.path.join(IMAGES_DIR, "credits.json")

# CARDS
WIDTH, HEIGHT = 1280, 720
FPS = 60
CARD_W, CARD_H = 240, 150

# HEART
HEART_FULL = (220, 50, 50)
HEART_EMPTY = (70, 75, 85)

# Colors
BG_COLOR = (24, 26, 32)
CARD_BG = (242, 242, 247)
CARD_BORDER = (170, 172, 182)
CARD_TEXT = (20, 22, 28)
DATE_TEXT = (75, 78, 90)

FOCUS_BORDER = (255, 205, 60)
HELD_BORDER = (80, 180, 255)

REVEAL_CORRECT_BG = (205, 238, 210)
REVEAL_CORRECT_BORDER = (80, 175, 100)
REVEAL_WRONG_BG = (215, 68, 68)
REVEAL_WRONG_BORDER = (255, 130, 130)

# Image-card overlays (RGBA)
IMAGE_DARK_OVERLAY = (12, 14, 20, 150)
IMAGE_CORRECT_OVERLAY = (38, 140, 78, 170)
IMAGE_WRONG_OVERLAY = (185, 42, 42, 180)

PILE_OUTLINE = (95, 100, 115)
PILE_TEXT = (190, 195, 210)

_IMAGE_CACHE = {}
_CREDITS_MAP = None


@dataclass
class Event:
    id: str
    label: str
    sort_year: int
    date_display: str
    category: str
    wikipedia_url: str


class Card:
    def __init__(self, event: Event):
        self.event = event
        self.is_incorrect = False

    def reset_reveal(self):
        self.is_incorrect = False


def _get_credits_map():
    global _CREDITS_MAP
    if _CREDITS_MAP is None:
        _CREDITS_MAP = {}
        if os.path.exists(CREDITS_PATH):
            try:
                with open(CREDITS_PATH, "r", encoding="utf-8") as f:
                    _CREDITS_MAP = json.load(f)
            except Exception:
                _CREDITS_MAP = {}
    return _CREDITS_MAP


def _load_event_image(event_id: str):
    """Return cached pygame Surface for event, or None if unavailable."""
    if event_id in _IMAGE_CACHE:
        return _IMAGE_CACHE[event_id]

    path = None

    credits = _get_credits_map()
    entry = credits.get(event_id)
    if isinstance(entry, dict) and entry.get("file"):
        candidate = os.path.join(IMAGES_DIR, entry["file"])
        if os.path.exists(candidate):
            path = candidate

    if path is None:
        for ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
            candidate = os.path.join(IMAGES_DIR, event_id + ext)
            if os.path.exists(candidate):
                path = candidate
                break

    if path is None:
        _IMAGE_CACHE[event_id] = None
        return None

    try:
        surf = pygame.image.load(path)
        if pygame.display.get_surface() is not None:
            surf = surf.convert_alpha()
        _IMAGE_CACHE[event_id] = surf
        return surf
    except Exception:
        _IMAGE_CACHE[event_id] = None
        return None


def _scale_cover(image: pygame.Surface, target_w: int, target_h: int) -> pygame.Surface:
    """Scale image to cover (target_w, target_h), cropping overflow."""
    iw, ih = image.get_size()
    if iw == 0 or ih == 0:
        return pygame.Surface((target_w, target_h), pygame.SRCALPHA)

    scale = max(target_w / iw, target_h / ih)
    sw = max(1, int(round(iw * scale)))
    sh = max(1, int(round(ih * scale)))
    scaled = pygame.transform.smoothscale(image, (sw, sh))

    crop_x = (sw - target_w) // 2
    crop_y = (sh - target_h) // 2
    return scaled.subsurface(pygame.Rect(crop_x, crop_y, target_w, target_h)).copy()


def _make_image_card_surface(
    image: pygame.Surface,
    card_w: int,
    card_h: int,
    radius: int,
    overlay_rgba: tuple,
) -> pygame.Surface:
    """Create rounded card background: image + cover crop + RGBA overlay."""
    canvas = pygame.Surface((card_w, card_h), pygame.SRCALPHA)

    cover = _scale_cover(image, card_w, card_h)
    canvas.blit(cover, (0, 0))

    # Overlay for text legibility / reveal tint
    overlay = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
    pygame.draw.rect(overlay, overlay_rgba, overlay.get_rect(), border_radius=radius)
    canvas.blit(overlay, (0, 0))

    # Rounded-corner mask (multiply alpha)
    mask = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=radius)
    canvas.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    return canvas


def wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    words = text.split()
    if not words:
        return [""]

    lines = []
    current = words[0]

    for word in words[1:]:
        test = current + " " + word
        if font.size(test)[0] <= max_width:
            current = test
        else:
            lines.append(current)
            current = word

    lines.append(current)
    return lines


def draw_rounded_rect(surface, color, rect, radius, width=0):
    pygame.draw.rect(surface, color, rect, width=width, border_radius=radius)


def draw_card(
    surface,
    card: Card,
    center_x: int,
    center_y: int,
    font_main,
    font_date,
    card_w=240,
    card_h=150,
    focused=False,
    held=False,
    reveal=False,
):
    """Draw a single card centered at (center_x, center_y)."""
    rect = pygame.Rect(0, 0, card_w, card_h)
    rect.center = (center_x, center_y)

    if held:
        rect.y -= 14
        shadow_rect = rect.copy()
        shadow_rect.y += 8
        draw_rounded_rect(surface, (10, 10, 14), shadow_rect, 16)

    image = _load_event_image(card.event.id)

    if image is not None:
        # Determine overlay + border + text colors
        if reveal:
            if card.is_incorrect:
                overlay_rgba = IMAGE_WRONG_OVERLAY
                border = REVEAL_WRONG_BORDER
            else:
                overlay_rgba = IMAGE_CORRECT_OVERLAY
                border = REVEAL_CORRECT_BORDER
            text_color = (255, 255, 255)
            date_color = (245, 248, 250)
        else:
            overlay_rgba = IMAGE_DARK_OVERLAY
            border = CARD_BORDER
            text_color = (255, 255, 255)
            date_color = (230, 232, 240)

        if held:
            border = HELD_BORDER
        elif focused and not reveal:
            border = FOCUS_BORDER

        border_width = 4 if (focused or held) else 2

        card_surf = _make_image_card_surface(
            image, card_w, card_h, 16, overlay_rgba
        )
        surface.blit(card_surf, rect.topleft)
        draw_rounded_rect(surface, border, rect, 16, width=border_width)

        # Text has a subtle dark shadow for readability over images
        shadow_color = (0, 0, 0)
        use_shadow = True
        bg = None  # unused for image branch
    else:
        # Plain fallback (exact previous behavior)
        if reveal:
            if card.is_incorrect:
                bg = REVEAL_WRONG_BG
                border = REVEAL_WRONG_BORDER
                text_color = (255, 255, 255)
                date_color = (255, 225, 225)
            else:
                bg = REVEAL_CORRECT_BG
                border = REVEAL_CORRECT_BORDER
                text_color = CARD_TEXT
                date_color = (40, 95, 55)
        else:
            bg = CARD_BG
            border = CARD_BORDER
            text_color = CARD_TEXT
            date_color = DATE_TEXT

        if held:
            border = HELD_BORDER
        elif focused and not reveal:
            border = FOCUS_BORDER

        border_width = 4 if (focused or held) else 2

        draw_rounded_rect(surface, bg, rect, 16)
        draw_rounded_rect(surface, border, rect, 16, width=border_width)
        use_shadow = False

    # Event label (word-wrapped)
    max_text_w = card_w - 28
    if reveal:
        max_text_h = card_h - 54
    else:
        max_text_h = card_h - 24

    lines = wrap_text(card.event.label, font_main, max_text_w)
    line_height = font_main.get_linesize()

    if len(lines) * line_height > max_text_h:
        small_size = max(14, font_main.get_height() - 4)
        small_font = pygame.font.Font(None, small_size)
        lines = wrap_text(card.event.label, small_font, max_text_w)
        line_height = small_font.get_linesize()
        text_font = small_font
    else:
        text_font = font_main

    total_text_h = len(lines) * line_height
    if reveal:
        start_y = rect.top + 16
    else:
        start_y = rect.centery - total_text_h // 2

    for i, line in enumerate(lines):
        if use_shadow:
            shadow_surf = text_font.render(line, True, shadow_color)
            shadow_rect = shadow_surf.get_rect(
                centerx=rect.centerx + 1, top=start_y + i * line_height + 2
            )
            surface.blit(shadow_surf, shadow_rect)

        surf = text_font.render(line, True, text_color)
        surf_rect = surf.get_rect(centerx=rect.centerx, top=start_y + i * line_height)
        surface.blit(surf, surf_rect)

    # Date during reveal
    if reveal:
        if use_shadow:
            ds_surf = font_date.render(card.event.date_display, True, shadow_color)
            ds_rect = ds_surf.get_rect(
                centerx=rect.centerx + 1, bottom=rect.bottom - 14 + 2
            )
            surface.blit(ds_surf, ds_rect)

        date_surf = font_date.render(card.event.date_display, True, date_color)
        date_rect = date_surf.get_rect(centerx=rect.centerx, bottom=rect.bottom - 14)
        surface.blit(date_surf, date_rect)


def draw_pile(
    surface,
    center_x: int,
    center_y: int,
    count: int,
    font_count,
    pile_w=120,
    pile_h=95,
):
    offsets = [(-8, -8), (-4, -4), (0, 0)]
    for dx, dy in offsets:
        rect = pygame.Rect(0, 0, pile_w, pile_h)
        rect.center = (center_x + dx, center_y + dy)
        draw_rounded_rect(surface, PILE_OUTLINE, rect, 14, width=2)

    front_rect = pygame.Rect(0, 0, pile_w, pile_h)
    front_rect.center = (center_x, center_y)
    draw_rounded_rect(surface, (34, 37, 46), front_rect, 14)
    draw_rounded_rect(surface, PILE_OUTLINE, front_rect, 14, width=2)

    count_surf = font_count.render(str(count), True, PILE_TEXT)
    count_rect = count_surf.get_rect(center=(center_x, center_y))
    surface.blit(count_surf, count_rect)


def draw_timeline_arrow(surface, width: int, y: int, font_label):
    """Draw a thick horizontal timeline arrow with a blue-to-red gradient."""
    start_x = 100
    end_x = width - 100
    thickness = 12

    blue = (115, 165, 245)
    red = (240, 125, 125)

    span = max(1, end_x - start_x)
    half = thickness // 2

    for x in range(start_x, end_x + 1):
        t = (x - start_x) / span
        color = (
            int(blue[0] + (red[0] - blue[0]) * t),
            int(blue[1] + (red[1] - blue[1]) * t),
            int(blue[2] + (red[2] - blue[2]) * t),
        )
        pygame.draw.line(surface, color, (x, y - half), (x, y + half))

    head_len = 30
    head_half_h = 20
    pygame.draw.polygon(
        surface,
        red,
        [
            (end_x + head_len, y),
            (end_x, y - head_half_h),
            (end_x, y + head_half_h),
        ],
    )

    earlier_surf = font_label.render("earlier", True, blue)
    later_surf = font_label.render("later", True, red)

    earlier_rect = earlier_surf.get_rect(midright=(start_x - 14, y))
    later_rect = later_surf.get_rect(midleft=(end_x + head_len + 10, y))

    surface.blit(earlier_surf, earlier_rect)
    surface.blit(later_surf, later_rect)
    
def draw_heart(surface, cx, cy, size, color):
    """Draw a smooth, classic heart centered at (cx, cy). size = overall width."""
    import math

    # Supersample at 4x for crisp anti-aliased edges after downscale
    scale = 4
    w = int(size * scale)
    h = int(size * scale)

    # Parametric heart curve (x(t), y(t)), t in [0, 2π)
    # x = 16 sin³(t)
    # y = -(13 cos(t) - 5 cos(2t) - 2 cos(3t) - cos(4t))
    # Raw range roughly x ∈ [-16, 16], y ∈ [-17, 13]
    pts = []
    steps = 200
    for i in range(steps):
        t = 2 * math.pi * i / steps
        x = 16 * (math.sin(t) ** 3)
        y = -(13 * math.cos(t)
              - 5 * math.cos(2 * t)
              - 2 * math.cos(3 * t)
              - math.cos(4 * t))
        pts.append((x, y))

    # Normalize to fit inside the supersampled canvas
    min_x = min(p[0] for p in pts)
    max_x = max(p[0] for p in pts)
    min_y = min(p[1] for p in pts)
    max_y = max(p[1] for p in pts)

    raw_w = max_x - min_x
    raw_h = max_y - min_y
    scale_f = min(w / raw_w, h / raw_h) * 0.96  # small margin

    offset_x = w / 2 - (min_x + max_x) / 2 * scale_f
    offset_y = h / 2 - (min_y + max_y) / 2 * scale_f

    scaled_pts = [
        (x * scale_f + offset_x, y * scale_f + offset_y)
        for (x, y) in pts
    ]

    # Draw on a transparent supersampled surface
    big = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(big, color, scaled_pts)

    # Downscale smoothly
    final = pygame.transform.smoothscale(big, (int(size), int(size)))

    rect = final.get_rect(center=(int(cx), int(cy)))
    surface.blit(final, rect)


def draw_hearts(surface, hearts, max_hearts, x, y, size=20, spacing=28):
    """Draw max_hearts hearts at (x, y) as top-left of row. Full ones first."""
    for i in range(max_hearts):
        cx = x + i * spacing + size // 2
        cy = y + size // 2
        color = HEART_FULL if i < hearts else HEART_EMPTY
        draw_heart(surface, cx, cy, size, color)