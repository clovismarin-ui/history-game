import cards
from cards import (
    CARD_W,
    CARD_H,
    draw_card,
    draw_timeline_arrow,
)


def draw(screen, game, fonts):
    width = cards.WIDTH
    height = cards.HEIGHT
    cx = width // 2
    cy = height // 2 + 30
    spacing = 40
    x0 = cx - (CARD_W + spacing) // 2
    x1 = cx + (CARD_W + spacing) // 2
    reveal = game.state == "REVEALING"

    draw_card(
        screen,
        game.cards[0],
        x0,
        cy,
        fonts["card_focus"],
        fonts["date_focus"],
        card_w=CARD_W,
        card_h=CARD_H,
        focused=False,
        held=False,
        reveal=reveal,
    )
    draw_card(
        screen,
        game.cards[1],
        x1,
        cy,
        fonts["card_focus"],
        fonts["date_focus"],
        card_w=CARD_W,
        card_h=CARD_H,
        focused=False,
        held=False,
        reveal=reveal,
    )

    draw_timeline_arrow(screen, width, height - 78, fonts["hud_small"])

    if reveal:
        if game.round_passed:
            msg = "Correct! +1 point — press Enter"
            color = (120, 225, 140)
        elif game.unlimited:
            msg = "Incorrect — press Enter for next pair"
            color = (245, 110, 110)
        elif game.hearts <= 0:
            msg = "Incorrect — no hearts left — press Enter"
            color = (245, 110, 110)
        else:
            msg = "Incorrect — lost a heart — press Enter"
            color = (245, 110, 110)
        font = fonts["banner"]
    else:
        msg = "Put the earlier event on the left"
        color = (150, 155, 170)
        font = fonts["hud"]

    surf = font.render(msg, True, color)
    screen.blit(surf, surf.get_rect(center=(width // 2, 165)))

    if game.state == "GUESSING":
        text = "←/→ or Space: swap the two cards   Enter: submit   Esc: quit"
    else:
        text = "REVEAL  —  W: open Wikipedia   Enter/Space: continue"
    surf2 = fonts["hud_small"].render(text, True, (150, 155, 170))
    screen.blit(surf2, surf2.get_rect(center=(width // 2, height - 30)))