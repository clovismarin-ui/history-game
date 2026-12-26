import pygame
from cards import WIDTH, HEIGHT


class Menu:
    def __init__(self):
        self.selected = 0
        self.options = [
            ("classic", "A", "Classic", "Sort a new set of cards each round", (255, 205, 60)),
            ("incremental", "B", "Incremental", "Place one new event into your growing timeline", (80, 180, 255)),
            ("compare", "C", "Compare", "Two cards: which one came first?", (120, 225, 140)),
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
        for i, (mode, key_letter, title, desc, color) in enumerate(self.options):
            y = start_y + i * spacing_y
            if i == self.selected:
                highlight = pygame.Surface((520, 88), pygame.SRCALPHA)
                pygame.draw.rect(
                    highlight, (255, 255, 255, 22), highlight.get_rect(), border_radius=14
                )
                screen.blit(highlight, highlight.get_rect(center=(cx, y + 8)))
                rect = highlight.get_rect(center=(cx, y + 8))
                pygame.draw.rect(screen, color, rect, width=2, border_radius=14)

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


class SetupMenu:
    MODE_TITLES = {
        "classic": "Classic",
        "incremental": "Incremental",
        "compare": "Compare",
    }

    def __init__(self, mode: str):
        self.mode = mode
        self.row = 0  # 0 = categories, 1 = lives/unlimited
        self.cat_index = 0
        self.life_index = 0  # 0 = lives, 1 = unlimited
        self.categories = [
            ["people", "Births / Deaths", True],
            ["inventions", "Inventions", True],
            ["general", "General Knowledge", True],
        ]

    def selected_groups(self) -> list[str]:
        return [key for key, _label, sel in self.categories if sel]

    def unlimited(self) -> bool:
        return self.life_index == 1

    def handle_key(self, key):
        if key == pygame.K_ESCAPE:
            return "BACK"

        if key == pygame.K_UP:
            self.row = max(0, self.row - 1)
        elif key == pygame.K_DOWN:
            self.row = min(1, self.row + 1)
        elif key == pygame.K_LEFT:
            if self.row == 0:
                self.cat_index = max(0, self.cat_index - 1)
            else:
                self.life_index = 0
        elif key == pygame.K_RIGHT:
            if self.row == 0:
                self.cat_index = min(len(self.categories) - 1, self.cat_index + 1)
            else:
                self.life_index = 1
        elif key == pygame.K_SPACE:
            if self.row == 0:
                self.categories[self.cat_index][2] = not self.categories[self.cat_index][2]
            else:
                self.life_index = 1 - self.life_index
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if not self.selected_groups():
                return None
            return "START"

        return None

    def draw(self, screen, fonts):
        cx = WIDTH // 2

        mode_title = self.MODE_TITLES.get(self.mode, self.mode)
        title_surf = fonts["title"].render(f"{mode_title} — Setup", True, (235, 235, 240))
        screen.blit(title_surf, title_surf.get_rect(center=(cx, 130)))

        # Row 1: Event types
        row1_label = fonts["hud"].render("Types of events", True, (190, 195, 210))
        screen.blit(row1_label, row1_label.get_rect(center=(cx, 230)))

        pill_w = 260
        pill_h = 64
        gap = 26
        total_w = 3 * pill_w + 2 * gap
        start_x = cx - total_w // 2
        y1 = 305

        for i, (_key, label, selected) in enumerate(self.categories):
            x = start_x + i * (pill_w + gap)
            rect = pygame.Rect(x, y1 - pill_h // 2, pill_w, pill_h)
            focused = self.row == 0 and self.cat_index == i

            if selected:
                bg = (58, 90, 120) if not focused else (74, 114, 152)
                border = (120, 200, 255) if focused else (90, 155, 200)
                text_color = (245, 248, 255)
            else:
                bg = (36, 39, 48)
                border = (170, 175, 190) if focused else (75, 80, 95)
                text_color = (145, 150, 165)

            pygame.draw.rect(screen, bg, rect, border_radius=32)
            pygame.draw.rect(screen, border, rect, width=3 if focused else 2, border_radius=32)

            txt = fonts["hud"].render(label, True, text_color)
            screen.blit(txt, txt.get_rect(center=rect.center))

        if not self.selected_groups():
            warn = fonts["hud_small"].render(
                "Select at least one event type", True, (245, 110, 110)
            )
            screen.blit(warn, warn.get_rect(center=(cx, y1 + 62)))

        # Row 2: Lives vs Unlimited
        row2_label = fonts["hud"].render("Lives mode", True, (190, 195, 210))
        screen.blit(row2_label, row2_label.get_rect(center=(cx, 430)))

        opt_w = 260
        opt_h = 64
        y2 = 505
        left_rect = pygame.Rect(cx - opt_w - 15, y2 - opt_h // 2, opt_w, opt_h)
        right_rect = pygame.Rect(cx + 15, y2 - opt_h // 2, opt_w, opt_h)

        for idx, (rect, label, color_on) in enumerate(
            [
                (left_rect, "Lives (3 hearts)", (245, 110, 110)),
                (right_rect, "Unlimited", (80, 180, 255)),
            ]
        ):
            selected = self.life_index == idx
            focused = self.row == 1 and self.life_index == idx

            if selected:
                bg = (48, 54, 68)
                border = color_on
                text_color = (245, 248, 255)
            else:
                bg = (36, 39, 48)
                border = (170, 175, 190) if focused else (75, 80, 95)
                text_color = (145, 150, 165)

            pygame.draw.rect(screen, bg, rect, border_radius=32)
            pygame.draw.rect(screen, border, rect, width=3 if focused else 2, border_radius=32)

            txt = fonts["hud"].render(label, True, text_color)
            screen.blit(txt, txt.get_rect(center=rect.center))

        hint = fonts["hud_small"].render(
            "Up/Down: row   Left/Right: navigate   Space: toggle   Enter: start   Esc: back",
            True,
            (140, 145, 160),
        )
        screen.blit(hint, hint.get_rect(center=(cx, HEIGHT - 55)))