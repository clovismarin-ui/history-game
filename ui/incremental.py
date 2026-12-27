import pygame
import cards
from cards import (
    Card,
    CARD_W,
    CARD_H,
    draw_card,
    draw_rounded_rect,
    draw_timeline_arrow,
)

SPACING = 28
GAP_EXTRA = 40


def draw(screen, game, fonts):
    width = cards.WIDTH
    height = cards.HEIGHT
    line_y = height // 2 + 115
    float_y = line_y - CARD_H - 28

    m = len(game.timeline)
    insert = game.insert_index
    reveal = game.state == "REVEALING"

    slot_widths = [
        (CARD_W + GAP_EXTRA) if slot == insert else CARD_W
        for slot in range(m + 1)
    ]

    local_x = 0
    gap_center_local = 0
    for slot, w in enumerate(slot_widths):
        center = local_x + w // 2
        if slot == insert:
            gap_center_local = center
            break
        local_x += w + SPACING

    center_x = width // 2
    x = center_x - gap_center_local

    for slot in range(m + 1):
        w = slot_widths[slot]
        if slot == insert:
            rect = pygame.Rect(x, line_y - CARD_H // 2, w, CARD_H)
            draw_rounded_rect(screen, (62, 66, 78), rect, 16, width=2)
        else:
            ev = game.timeline[slot] if slot < insert else game.timeline[slot - 1]
            card = Card(ev)
            draw_card(
                screen,
                card,
                x + CARD_W // 2,
                line_y,
                fonts["card"],
                fonts["date"],
                card_w=CARD_W,
                card_h=CARD_H,
                focused=False,
                held=False,
                reveal=reveal,
            )
        x += w + SPACING

    new_card = game.cards[insert]
    draw_card(
        screen,
        new_card,
        center_x,
        float_y,
        fonts["card_focus"],
        fonts["date_focus"],
        card_w=CARD_W,
        card_h=CARD_H,
        focused=True,
        held=(game.state == "GUESSING"),
        reveal=reveal,
    )

    draw_timeline_arrow(screen, width, height - 78, fonts["hud_small"])

    if reveal:
        if game.round_passed:
            msg = "Correct! +1 point — press Enter"
            color = (120, 225, 140)
        elif game.unlimited:
            msg = "Incorrect — press Enter to continue"
            color = (245, 110, 110)
        elif game.hearts <= 0:
            msg = "Incorrect — no hearts left — press Enter"
            color = (245, 110, 110)
        else:
            msg = "Incorrect — lost a heart — press Enter"
            color = (245, 110, 110)
        font = fonts["banner"]
    else:
        msg = "Place the event in its correct chronological slot"
        color = (150, 155, 170)
        font = fonts["hud"]

    surf = font.render(msg, True, color)
    screen.blit(surf, surf.get_rect(center=(width // 2, 165)))

    if game.state == "GUESSING":
        text = "←/→: move the new event   Enter: place   Esc: quit"
    else:
        text = "REVEAL  —  W: open Wikipedia   Enter/Space: continue"
    surf2 = fonts["hud_small"].render(text, True, (150, 155, 170))
    screen.blit(surf2, surf2.get_rect(center=(width // 2, height - 30)))