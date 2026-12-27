import pygame
import cards
from cards import (
    CARD_W,
    CARD_H,
    draw_card,
    draw_rounded_rect,
    draw_timeline_arrow,
)

SPACING = 28


def draw(screen, game, fonts):
    width = cards.WIDTH
    height = cards.HEIGHT
    line_y = height // 2 + 115
    float_y = line_y - CARD_H - 28

    n = len(game.cards)
    fi = game.focus_index
    reveal = game.state == "REVEALING"
    lifted = game.held and not reveal

    center_x = width // 2
    focus_center_local = fi * (CARD_W + SPACING) + CARD_W // 2
    x_start = center_x - focus_center_local

    for slot in range(n):
        cx = x_start + slot * (CARD_W + SPACING) + CARD_W // 2

        if slot == fi and lifted:
            rect = pygame.Rect(0, 0, CARD_W, CARD_H)
            rect.center = (cx, line_y)
            draw_rounded_rect(screen, (62, 66, 78), rect, 16, width=2)
        elif slot == fi:
            draw_card(
                screen,
                game.cards[slot],
                cx,
                line_y,
                fonts["card"],
                fonts["date"],
                card_w=CARD_W,
                card_h=CARD_H,
                focused=True,
                held=False,
                reveal=reveal,
            )
        else:
            draw_card(
                screen,
                game.cards[slot],
                cx,
                line_y,
                fonts["card"],
                fonts["date"],
                card_w=CARD_W,
                card_h=CARD_H,
                focused=False,
                held=False,
                reveal=reveal,
            )

    if lifted:
        draw_card(
            screen,
            game.cards[fi],
            center_x,
            float_y,
            fonts["card_focus"],
            fonts["date_focus"],
            card_w=CARD_W,
            card_h=CARD_H,
            focused=True,
            held=True,
            reveal=False,
        )

    draw_timeline_arrow(screen, width, height - 78, fonts["hud_small"])

    if reveal:
        if game.round_passed:
            msg = f"Correct! +{game.round_points} points — press Enter"
            color = (120, 225, 140)
        elif game.unlimited:
            msg = f"Incorrect — +{game.round_points} points — press Enter to retry"
            color = (245, 110, 110)
        elif game.hearts <= 0:
            msg = f"Incorrect — +{game.round_points} points — no hearts left — press Enter"
            color = (245, 110, 110)
        else:
            msg = f"Incorrect — +{game.round_points} points — lost a heart — press Enter"
            color = (245, 110, 110)
        font = fonts["banner"]
    else:
        msg = "Order these events in chronological order"
        color = (150, 155, 170)
        font = fonts["hud"]

    surf = font.render(msg, True, color)
    screen.blit(surf, surf.get_rect(center=(width // 2, 165)))

    if game.state == "GUESSING":
        if game.held:
            text = "HOLDING CARD  —  ←/→: move card   Space: drop   Enter: submit   Esc: quit"
        else:
            text = "←/→: browse   Space: pick up   Enter: submit   Esc: quit"
    else:
        text = "REVEAL  —  ←/→: scroll cards   W: open Wikipedia   Enter/Space: continue"
    surf2 = fonts["hud_small"].render(text, True, (150, 155, 170))
    screen.blit(surf2, surf2.get_rect(center=(width // 2, height - 30)))