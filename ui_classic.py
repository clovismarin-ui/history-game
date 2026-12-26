from cards import (
    WIDTH,
    HEIGHT,
    CARD_W,
    CARD_H,
    draw_card,
    draw_pile,
    draw_timeline_arrow,
)

FOCUS_CARD_W = 264
FOCUS_CARD_H = 165
NEIGHBOR_DX = 275


def draw(screen, game, fonts):
    cx = WIDTH // 2
    cy = HEIGHT // 2 + 10
    n = len(game.cards)
    fi = game.focus_index

    left_count = max(0, fi - 1)
    right_count = max(0, n - 2 - fi)
    draw_pile(screen, 95, cy, left_count, fonts["pile_count"])
    draw_pile(screen, WIDTH - 95, cy, right_count, fonts["pile_count"])

    reveal = game.state == "REVEALING"

    if fi > 0:
        draw_card(
            screen,
            game.cards[fi - 1],
            cx - NEIGHBOR_DX,
            cy,
            fonts["card"],
            fonts["date"],
            card_w=CARD_W,
            card_h=CARD_H,
            focused=False,
            held=False,
            reveal=reveal,
        )
    if fi < n - 1:
        draw_card(
            screen,
            game.cards[fi + 1],
            cx + NEIGHBOR_DX,
            cy,
            fonts["card"],
            fonts["date"],
            card_w=CARD_W,
            card_h=CARD_H,
            focused=False,
            held=False,
            reveal=reveal,
        )

    draw_card(
        screen,
        game.cards[fi],
        cx,
        cy,
        fonts["card_focus"],
        fonts["date_focus"],
        card_w=FOCUS_CARD_W,
        card_h=FOCUS_CARD_H,
        focused=True,
        held=game.held and not reveal,
        reveal=reveal,
    )

    draw_timeline_arrow(screen, WIDTH, HEIGHT - 78, fonts["hud_small"])

    if reveal:
        if game.round_passed:
            msg = f"Correct! +{game.round_points} points — press Enter"
            color = (120, 225, 140)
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
    screen.blit(surf, surf.get_rect(center=(WIDTH // 2, 165)))

    if game.state == "GUESSING":
        if game.held:
            text = "HOLDING CARD  —  ←/→: move card   Space: drop   Enter: submit   Esc: quit"
        else:
            text = "←/→: browse   Space: pick up   Enter: submit   Esc: quit"
    else:
        text = "REVEAL  —  ←/→: scroll cards   W: open Wikipedia   Enter/Space: continue"
    surf2 = fonts["hud_small"].render(text, True, (150, 155, 170))
    screen.blit(surf2, surf2.get_rect(center=(WIDTH // 2, HEIGHT - 30)))