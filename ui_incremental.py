import pygame
from cards import (
    Card,
    WIDTH,
    HEIGHT,
    CARD_W,
    CARD_H,
    draw_card,
    draw_rounded_rect,
    draw_timeline_arrow,
)

SPACING = 28
GAP_EXTRA = 40
LINE_Y = HEIGHT // 2 + 115      # 475
FLOAT_Y = LINE_Y - CARD_H - 55  # 270


def draw(screen, game, fonts):
    m = len(game.timeline)
    insert = game.insert_index
    reveal = game.state == "REVEALING"

    slot_widths = [
        (CARD_W + GAP_EXTRA) if slot == insert else CARD_W
        for slot in range(m + 1)
    ]
    total_width = sum(slot_widths) + m * SPACING
    x = (WIDTH - total_width) // 2
    gap_center_x = WIDTH // 2

    for slot in range(m + 1):
        w = slot_widths[slot]
        if slot == insert:
            rect = pygame.Rect(x, LINE_Y - CARD_H // 2, w, CARD_H)
            draw_rounded_rect(screen, (62, 66, 78), rect, 16, width=2)
            gap_center_x = x + w // 2
        else:
            ev = game.timeline[slot] if slot < insert else game.timeline[slot - 1]
            card = Card(ev)
            draw_card(
                screen,
                card,
                x + CARD_W // 2,
                LINE_Y,
                fonts["card"],
                fonts["date"],
                card_w=CARD_W,
                card_h=CARD_H,
                focused=False,
                held=False,
                reveal=reveal,
            )
        x += w + SPACING

    # Floating card above the gap
    new_card = game.cards[insert]
    draw_card(
        screen,
        new_card,
        gap_center_x,
        FLOAT_Y,
        fonts["card_focus"],
        fonts["date_focus"],
        card_w=CARD_W,
        card_h=CARD_H,
        focused=True,
        held=(game.state == "GUESSING"),
        reveal=reveal,
    )

    draw_timeline_arrow(screen, WIDTH, HEIGHT - 78, fonts["hud_small"])

    if reveal:
        if game.round_passed:
            msg = "Correct! +1 point — press Enter"
            color = (120, 225, 140)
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
    screen.blit(surf, surf.get_rect(center=(WIDTH // 2, 165)))

    if game.state == "GUESSING":
        text = "←/→: move the new event   Enter: place   Esc: quit"
    else:
        text = "REVEAL  —  W: open Wikipedia   Enter/Space: continue"
    surf2 = fonts["hud_small"].render(text, True, (150, 155, 170))
    screen.blit(surf2, surf2.get_rect(center=(WIDTH // 2, HEIGHT - 30)))