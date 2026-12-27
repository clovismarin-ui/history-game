import time
import pygame

import cards
from cards import draw_hearts
import scores


def draw_hud(screen, game, fonts):
    width = cards.WIDTH
    font = fonts["hud"]

    if game.state != "GAME_OVER":
        if game.mode == "classic":
            left_text = f"Round {game.round_num}  ({len(game.cards)} cards)"
        elif game.mode == "compare":
            left_text = f"Compare  (pair #{game.round_num})"
        else:
            left_text = f"Incremental  ({len(game.timeline)} placed)"
        surf = font.render(left_text, True, (235, 235, 240))
        screen.blit(surf, (28, 22))

        if game.unlimited:
            unlim_surf = font.render("UNLIMITED", True, (80, 180, 255))
            screen.blit(unlim_surf, unlim_surf.get_rect(center=(width // 2, 85)))
        else:
            heart_size = 96
            heart_spacing = 128
            total_width = (game.max_hearts - 1) * heart_spacing + heart_size
            hearts_x = (width - total_width) // 2
            draw_hearts(
                screen,
                game.hearts,
                game.max_hearts,
                hearts_x,
                48,
                size=heart_size,
                spacing=heart_spacing,
            )

    score_text = f"Score: {game.score}"
    surf = font.render(score_text, True, (235, 235, 240))
    rect = surf.get_rect(topright=(width - 28, 22))
    screen.blit(surf, rect)


def draw_gameover(screen, game, fonts):
    width = cards.WIDTH
    height = cards.HEIGHT
    cx, cy = width // 2, height // 2

    title = "YOU WIN!" if game.victory else "GAME OVER"
    title_color = (120, 225, 140) if game.victory else (245, 110, 110)

    t_surf = fonts["title"].render(title, True, title_color)
    screen.blit(t_surf, t_surf.get_rect(center=(cx, cy - 110)))

    if game.victory:
        sub_surf = fonts["hud"].render(
            "All events have been sorted", True, (180, 185, 200)
        )
        screen.blit(sub_surf, sub_surf.get_rect(center=(cx, cy - 55)))

    score_surf = fonts["banner"].render(
        f"Final Score: {game.score}", True, (235, 235, 240)
    )
    screen.blit(score_surf, score_surf.get_rect(center=(cx, cy - 5)))

    best = scores.get_best(game.best_scores, game.mode, game.difficulty, game.unlimited)
    if game.is_new_best:
        best_text = f"NEW BEST!  Best: {best}"
        best_color = (120, 225, 140)
    else:
        best_text = f"Best: {best}"
        best_color = (180, 185, 200)
    best_surf = fonts["hud"].render(best_text, True, best_color)
    screen.blit(best_surf, best_surf.get_rect(center=(cx, cy + 35)))

    if game.mode == "classic":
        detail = f"Reached round {game.round_num}"
    elif game.mode == "compare":
        detail = f"{game.score} correct comparisons"
    else:
        detail = f"{len(game.timeline)} events placed on the timeline"
    detail_surf = fonts["hud"].render(detail, True, (180, 185, 200))
    screen.blit(detail_surf, detail_surf.get_rect(center=(cx, cy + 75)))

    end_ts = game.run_end_time if game.run_end_time is not None else time.time()
    elapsed = max(0, int(end_ts - game.run_start_time))
    hours, rem = divmod(elapsed, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours > 0:
        time_str = f"{hours}h {minutes:02d}m {seconds:02d}s"
    elif minutes > 0:
        time_str = f"{minutes}m {seconds:02d}s"
    else:
        time_str = f"{seconds}s"

    time_surf = fonts["hud_small"].render(
        f"Time played: {time_str}", True, (180, 185, 200)
    )
    screen.blit(time_surf, time_surf.get_rect(center=(cx, cy + 115)))

    diff_names = {"easy": "Easy", "normal": "Normal", "hard": "Hard"}
    diff_label = diff_names.get(getattr(game, "difficulty", "normal"), "Normal")
    diff_surf = fonts["hud_small"].render(
        f"Difficulty: {diff_label}", True, (180, 185, 200)
    )
    screen.blit(diff_surf, diff_surf.get_rect(center=(cx, cy + 155)))

    hint_surf = fonts["hud_small"].render(
        "R: Restart     Enter / M: Lobby Menu     Esc: Quit", True, (150, 155, 170)
    )
    screen.blit(hint_surf, hint_surf.get_rect(center=(cx, cy + 205)))