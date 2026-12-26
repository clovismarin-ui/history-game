import pygame
from cards import WIDTH, HEIGHT


class Menu:
    def __init__(self):
        self.selected = 0
        self.options = [
            ("classic", "Classic", "Sort a new set of cards each round", (255, 205, 60)),
            ("incremental", "Incremental", "Place one new event into your growing timeline", (80, 180, 255)),
            ("compare", "Compare", "Two cards: which one came first?", (120, 225, 140)),
        ]

    def handle_key(self, key):
        if key == pygame.K_UP:
            self.selected = (self.selected - 1) % len(self.options)
        elif key == pygame.K_DOWN:
            self.selected = (self.selected + 1) % len(self.options)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            return self.options[self.selected][0]
        elif key == pygame.K_a:
            return "classic"
        elif key == pygame.K_b:
            return "incremental"
        elif key == pygame.K_c:
            return "compare"
        return None

    def draw(self, screen, fonts):
        cx = WIDTH // 2
        title_surf = fonts["title"].render("History-Game", True, (235, 235, 240))
        title_rect = title_surf.get_rect(center=(cx, 160))
        screen.blit(title_surf, title_rect)

        start_y = 280
        spacing_y = 115
        for i, (mode, title, desc, color) in enumerate(self.options):
            y = start_y + i * spacing_y
            if i == self.selected:
                highlight = pygame.Surface((520, 88), pygame.SRCALPHA)
                pygame.draw.rect(
                    highlight, (255, 255, 255, 22), highlight.get_rect(), border_radius=14
                )
                screen.blit(highlight, highlight.get_rect(center=(cx, y + 8)))
                rect = highlight.get_rect(center=(cx, y + 8))
                pygame.draw.rect(screen, color, rect, width=2, border_radius=14)

            key_letter = title[0]
            opt_surf = fonts["banner"].render(f"[{key_letter}]  {title}", True, color)
            screen.blit(opt_surf, opt_surf.get_rect(center=(cx, y - 14)))
            desc_surf = fonts["hud_small"].render(desc, True, (175, 180, 195))
            screen.blit(desc_surf, desc_surf.get_rect(center=(cx, y + 24)))

        hint = fonts["hud_small"].render(
            "Up/Down: select   Enter: start   or press A / B / C   Esc: quit",
            True,
            (140, 145, 160),
        )
        screen.blit(hint, hint.get_rect(center=(cx, HEIGHT - 55)))