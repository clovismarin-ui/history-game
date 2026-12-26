import json
import os
import random
import sys
import time
import webbrowser

import pygame

from cards import (
    BG_COLOR,
    Card,
    Event,
    draw_card,
    draw_hearts,
    draw_pile,
    draw_timeline_arrow,
)


WIDTH, HEIGHT = 1280, 720
FPS = 60

CARD_W, CARD_H = 240, 150
FOCUS_CARD_W, FOCUS_CARD_H = 264, 165
NEIGHBOR_DX = 275

# Classic mode spacing
MIN_YEAR_SPREAD = 600         # base gap between two events in a round = MIN_YEAR_SPREAD / round_size
OLD_DATE_THRESHOLD = 1000     # dates strictly before this year require a larger gap
RECENT_DATE_THRESHOLD = 1800  # if both dates are at/after this year, allow a tighter gap
OLD_DATE_GAP_FACTOR = 2.5     # multiplier / divisor for the adjusted gap

# Incremental mode spacing
INC_GAP_OLD = 250             # gap for events older than 1000
INC_GAP_MID = 80              # gap for events between 1000 and 1800
INC_GAP_RECENT = 30           # gap for events at/after 1800

# Compare mode
COMPARE_MIN_GAP = 25          # minimum gap in years between the two cards


def load_events(path: str) -> list[Event]:
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    events = []
    seen_ids = set()
    for item in raw:
        ev = Event(
            id=item["id"],
            label=item["label"],
            sort_year=int(item["sort_year"]),
            date_display=item["date_display"],
            category=item["category"],
            wikipedia_url=item["wikipedia_url"],
        )
        if ev.id in seen_ids:
            raise ValueError(f"Duplicate event id: {ev.id}")
        seen_ids.add(ev.id)
        events.append(ev)
    return events


class Game:
    def __init__(self, screen, all_events, fonts):
        self.screen = screen
        self.all_events = all_events
        self.fonts = fonts

        self.state = "MENU"
        self.mode = None  # "classic", "incremental", "compare"

        self.used_ids = set()
        self.round_num = 1
        self.round_size = 2
        self.cards: list[Card] = []
        self.focus_index = 0
        self.held = False
        self.score = 0
        self.round_points = 0
        self.round_passed = False
        self.victory = False

        self.max_hearts = 3
        self.hearts = self.max_hearts

        # Incremental state
        self.timeline: list[Event] = []
        self.new_event: Event | None = None
        self.insert_index = 0

        self.run_start_time = time.time()

    # ---------- Game setup / modes ----------

    def remaining_events(self):
        return [e for e in self.all_events if e.id not in self.used_ids]

    def start_new_run(self, mode: str):
        self.mode = mode
        self.used_ids = set()
        self.round_num = 1
        self.round_size = 2
        self.score = 0
        self.victory = False
        self.hearts = self.max_hearts
        self.held = False
        self.timeline = []
        self.new_event = None
        self.insert_index = 0
        self.run_start_time = time.time()

        if mode == "classic":
            self.start_classic_round()
        elif mode == "compare":
            self.start_compare_round()
        else:
            self.start_incremental_run()

    # ---------- Classic mode ----------

    def start_classic_round(self):
        pool = self.remaining_events()

        if len(pool) < self.round_size:
            self.state = "GAME_OVER"
            self.victory = True
            return

        base_gap = MIN_YEAR_SPREAD / self.round_size
        chosen = self._pick_spaced_events(pool, self.round_size, base_gap)

        if chosen is None:
            chosen = self._pick_distinct_year_events(pool, self.round_size)
            if chosen is None:
                self.state = "GAME_OVER"
                self.victory = True
                return

        for e in chosen:
            self.used_ids.add(e.id)

        random.shuffle(chosen)

        self.cards = [Card(e) for e in chosen]
        self.focus_index = 0
        self.held = False
        self.round_points = 0
        self.round_passed = False
        self.state = "GUESSING"

    @staticmethod
    def _required_gap(year_a, year_b, base_gap):
        earlier = min(year_a, year_b)
        if earlier < OLD_DATE_THRESHOLD:
            return base_gap * OLD_DATE_GAP_FACTOR
        if earlier >= RECENT_DATE_THRESHOLD:
            return base_gap / OLD_DATE_GAP_FACTOR
        return base_gap

    def _years_spaced(self, years, base_gap):
        s = sorted(years)
        for i in range(len(s)):
            for j in range(i + 1, len(s)):
                if s[j] - s[i] < self._required_gap(s[i], s[j], base_gap):
                    return False
        return True

    def _pick_spaced_events(self, pool, n, base_gap):
        for _ in range(500):
            candidate = random.sample(pool, n)
            years = [e.sort_year for e in candidate]
            if self._years_spaced(years, base_gap):
                return candidate

        shuffled = pool[:]
        random.shuffle(shuffled)
        picked, picked_years = [], []
        for e in shuffled:
            y = e.sort_year
            if all(
                abs(y - py) >= self._required_gap(y, py, base_gap)
                for py in picked_years
            ):
                picked.append(e)
                picked_years.append(y)
                if len(picked) == n:
                    return picked
        return None

    def _pick_distinct_year_events(self, pool, n):
        shuffled = pool[:]
        random.shuffle(shuffled)
        chosen, used_years = [], set()
        for e in shuffled:
            if e.sort_year not in used_years:
                chosen.append(e)
                used_years.add(e.sort_year)
                if len(chosen) == n:
                    return chosen
        return None

    # ---------- Incremental mode ----------

    @staticmethod
    def _incremental_gap(year_a, year_b):
        earlier = min(year_a, year_b)
        if earlier < OLD_DATE_THRESHOLD:
            return INC_GAP_OLD
        if earlier < RECENT_DATE_THRESHOLD:
            return INC_GAP_MID
        return INC_GAP_RECENT

    def _valid_for_timeline(self, event: Event) -> bool:
        y = event.sort_year
        return all(
            abs(y - t.sort_year) >= self._incremental_gap(y, t.sort_year)
            for t in self.timeline
        )

    def start_incremental_run(self):
        pool = self.remaining_events()
        if not pool:
            self.state = "GAME_OVER"
            self.victory = True
            return

        first = random.choice(pool)
        self.timeline = [first]
        self.used_ids.add(first.id)

        self.start_incremental_turn()

    def start_incremental_turn(self):
        pool = self.remaining_events()
        random.shuffle(pool)

        candidate = None
        for e in pool:
            if self._valid_for_timeline(e):
                candidate = e
                break

        if candidate is None:
            self.state = "GAME_OVER"
            self.victory = True
            return

        self.new_event = candidate
        self.used_ids.add(candidate.id)

        self.insert_index = random.randint(0, len(self.timeline))
        self._rebuild_incremental_cards()

        self.focus_index = self.insert_index
        self.held = False
        self.round_points = 0
        self.round_passed = False
        self.state = "GUESSING"

    def _rebuild_incremental_cards(self):
        cards = [Card(e) for e in self.timeline]
        new_card = Card(self.new_event)
        cards.insert(self.insert_index, new_card)
        self.cards = cards
        self.focus_index = self.insert_index

    # ---------- Compare mode ----------

    def _pick_compare_pair(self, pool):
        for _ in range(500):
            a, b = random.sample(pool, 2)
            if abs(a.sort_year - b.sort_year) >= COMPARE_MIN_GAP:
                return [a, b]

        shuffled = pool[:]
        random.shuffle(shuffled)
        for i in range(len(shuffled)):
            for j in range(i + 1, len(shuffled)):
                if abs(shuffled[i].sort_year - shuffled[j].sort_year) >= COMPARE_MIN_GAP:
                    return [shuffled[i], shuffled[j]]
        return None

    def start_compare_round(self):
        pool = self.remaining_events()
        if len(pool) < 2:
            self.state = "GAME_OVER"
            self.victory = True
            return

        pair = self._pick_compare_pair(pool)
        if pair is None:
            self.state = "GAME_OVER"
            self.victory = True
            return

        for e in pair:
            self.used_ids.add(e.id)

        random.shuffle(pair)

        self.cards = [Card(e) for e in pair]
        self.focus_index = 0
        self.held = False
        self.round_points = 0
        self.round_passed = False
        self.state = "GUESSING"

    def _submit_compare(self):
        a = self.cards[0].event.sort_year
        b = self.cards[1].event.sort_year
        swapped = a > b

        for card in self.cards:
            card.is_incorrect = swapped

        if not swapped:
            self.score += 1
            self.round_points = 1
            self.round_passed = True
        else:
            self.round_points = 0
            self.round_passed = False
            self.hearts -= 1

        self.focus_index = 0
        self.state = "REVEALING"

    # ---------- Input handling ----------

    def handle_event(self, event: pygame.event.Event):
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

        if event.type != pygame.KEYDOWN:
            return

        if event.key == pygame.K_ESCAPE:
            pygame.quit()
            sys.exit()

        if self.state == "MENU":
            self.handle_menu_key(event.key)
        elif self.state == "GUESSING":
            self.handle_guessing_key(event.key)
        elif self.state == "REVEALING":
            self.handle_revealing_key(event.key)
        elif self.state == "GAME_OVER":
            self.handle_gameover_key(event.key)

    def handle_menu_key(self, key):
        if key == pygame.K_a:
            self.start_new_run("classic")
        elif key == pygame.K_b:
            self.start_new_run("incremental")
        elif key == pygame.K_c:
            self.start_new_run("compare")

    def handle_guessing_key(self, key):
        if self.mode == "classic":
            self._handle_classic_guessing_key(key)
        else:
            self._handle_incremental_guessing_key(key)

    def _handle_classic_guessing_key(self, key):
        if key == pygame.K_LEFT:
            if self.held:
                if self.focus_index > 0:
                    i = self.focus_index
                    self.cards[i], self.cards[i - 1] = self.cards[i - 1], self.cards[i]
                    self.focus_index -= 1
            else:
                if self.focus_index > 0:
                    self.focus_index -= 1

        elif key == pygame.K_RIGHT:
            if self.held:
                if self.focus_index < len(self.cards) - 1:
                    i = self.focus_index
                    self.cards[i], self.cards[i + 1] = self.cards[i + 1], self.cards[i]
                    self.focus_index += 1
            else:
                if self.focus_index < len(self.cards) - 1:
                    self.focus_index += 1

        elif key == pygame.K_SPACE:
            self.held = not self.held

        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.submit_order()

    def _handle_incremental_guessing_key(self, key):
        if key == pygame.K_LEFT:
            if self.focus_index > 0:
                i = self.focus_index
                self.cards[i], self.cards[i - 1] = self.cards[i - 1], self.cards[i]
                self.focus_index -= 1
                self.insert_index -= 1

        elif key == pygame.K_RIGHT:
            if self.focus_index < len(self.cards) - 1:
                i = self.focus_index
                self.cards[i], self.cards[i + 1] = self.cards[i + 1], self.cards[i]
                self.focus_index += 1
                self.insert_index += 1

        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.submit_order()

    def handle_revealing_key(self, key):
        if key == pygame.K_LEFT:
            if self.focus_index > 0:
                self.focus_index -= 1
        elif key == pygame.K_RIGHT:
            if self.focus_index < len(self.cards) - 1:
                self.focus_index += 1
        elif key == pygame.K_w:
            url = self.cards[self.focus_index].event.wikipedia_url
            if url:
                webbrowser.open(url)
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if not self.round_passed and self.hearts <= 0:
                self.state = "GAME_OVER"
                self.victory = False
                return

            if self.mode == "classic":
                if self.round_passed:
                    self.round_num += 1
                    self.round_size += 1
                self.start_classic_round()

            elif self.mode == "compare":
                self.round_num += 1
                self.start_compare_round()

            else:  # incremental
                # Add the card to the timeline whether it was right or wrong
                self.timeline.append(self.new_event)
                self.timeline.sort(key=lambda e: e.sort_year)
                self.start_incremental_turn()

    def handle_gameover_key(self, key):
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.state = "MENU"
            self.mode = None
        elif key == pygame.K_r:
            self.start_new_run(self.mode)
        elif key == pygame.K_m:
            self.state = "MENU"
            self.mode = None

    # ---------- Scoring ----------

    def submit_order(self):
        if self.mode == "classic":
            self._submit_classic()
        elif self.mode == "compare":
            self._submit_compare()
        else:
            self._submit_incremental()

    def _submit_classic(self):
        if self.held:
            self.held = False

        n = len(self.cards)
        incorrect_indices = set()

        for i in range(n):
            for j in range(i + 1, n):
                if self.cards[i].event.sort_year > self.cards[j].event.sort_year:
                    incorrect_indices.add(i)
                    incorrect_indices.add(j)

        for idx, card in enumerate(self.cards):
            card.is_incorrect = idx in incorrect_indices

        self.round_points = n - len(incorrect_indices)
        self.score += self.round_points
        self.round_passed = len(incorrect_indices) == 0

        if not self.round_passed:
            self.hearts -= 1

        self.focus_index = 0
        self.state = "REVEALING"

    def _submit_incremental(self):
        correct_idx = sum(
            1 for e in self.timeline if e.sort_year < self.new_event.sort_year
        )
        passed = self.insert_index == correct_idx

        for card in self.cards:
            card.is_incorrect = False

        if passed:
            self.score += 1
            self.round_points = 1
            self.round_passed = True
        else:
            self.hearts -= 1
            self.round_points = 0
            self.round_passed = False
            self.cards[self.insert_index].is_incorrect = True

        self.focus_index = self.insert_index
        self.state = "REVEALING"

    # ---------- Drawing ----------

    def draw(self):
        self.screen.fill(BG_COLOR)

        if self.state == "MENU":
            self.draw_menu()
        else:
            self.draw_hud()

            if self.state in ("GUESSING", "REVEALING"):
                self.draw_lens()
                draw_timeline_arrow(
                    self.screen, WIDTH, HEIGHT - 78, self.fonts["hud_small"]
                )
                self.draw_instructions()
            elif self.state == "GAME_OVER":
                self.draw_gameover()

        pygame.display.flip()

    def draw_menu(self):
        cx = WIDTH // 2

        title_surf = self.fonts["title"].render("History-Game", True, (235, 235, 240))
        title_rect = title_surf.get_rect(center=(cx, 170))
        self.screen.blit(title_surf, title_rect)

        opt_a = self.fonts["banner"].render("[A]  Classic", True, (255, 205, 60))
        self.screen.blit(opt_a, opt_a.get_rect(center=(cx, 290)))
        desc_a = self.fonts["hud_small"].render(
            "Sort a new set of cards each round", True, (170, 175, 190)
        )
        self.screen.blit(desc_a, desc_a.get_rect(center=(cx, 330)))

        opt_b = self.fonts["banner"].render("[B]  Incremental", True, (80, 180, 255))
        self.screen.blit(opt_b, opt_b.get_rect(center=(cx, 410)))
        desc_b = self.fonts["hud_small"].render(
            "Place one new event into your growing timeline", True, (170, 175, 190)
        )
        self.screen.blit(desc_b, desc_b.get_rect(center=(cx, 450)))

        opt_c = self.fonts["banner"].render("[C]  Compare", True, (120, 225, 140))
        self.screen.blit(opt_c, opt_c.get_rect(center=(cx, 530)))
        desc_c = self.fonts["hud_small"].render(
            "Two cards: which one came first?", True, (170, 175, 190)
        )
        self.screen.blit(desc_c, desc_c.get_rect(center=(cx, 570)))

        hint = self.fonts["hud_small"].render(
            "Press A, B or C to start     Esc: quit", True, (140, 145, 160)
        )
        self.screen.blit(hint, hint.get_rect(center=(cx, HEIGHT - 60)))

    def draw_hud(self):
        font = self.fonts["hud"]

        if self.state != "GAME_OVER":
            if self.mode == "classic":
                left_text = f"Round {self.round_num}  ({len(self.cards)} cards)"
            elif self.mode == "compare":
                left_text = f"Compare  (pair #{self.round_num})"
            else:
                left_text = f"Incremental  ({len(self.timeline)} placed)"
            surf = font.render(left_text, True, (235, 235, 240))
            self.screen.blit(surf, (28, 22))

            heart_size = 96
            heart_spacing = 128
            total_width = (self.max_hearts - 1) * heart_spacing + heart_size
            hearts_x = (WIDTH - total_width) // 2
            draw_hearts(
                self.screen,
                self.hearts,
                self.max_hearts,
                hearts_x,
                48,
                size=heart_size,
                spacing=heart_spacing,
            )

        score_text = f"Score: {self.score}"
        surf = font.render(score_text, True, (235, 235, 240))
        rect = surf.get_rect(topright=(WIDTH - 28, 22))
        self.screen.blit(surf, rect)

    def draw_lens(self):
        cx = WIDTH // 2
        cy = HEIGHT // 2 + 10

        n = len(self.cards)
        fi = self.focus_index

        left_count = max(0, fi - 1)
        right_count = max(0, n - 2 - fi)

        draw_pile(self.screen, 95, cy, left_count, self.fonts["pile_count"])
        draw_pile(self.screen, WIDTH - 95, cy, right_count, self.fonts["pile_count"])

        reveal = self.state == "REVEALING"

        if fi > 0:
            draw_card(
                self.screen,
                self.cards[fi - 1],
                cx - NEIGHBOR_DX,
                cy,
                self.fonts["card"],
                self.fonts["date"],
                card_w=CARD_W,
                card_h=CARD_H,
                focused=False,
                held=False,
                reveal=reveal,
            )

        if fi < n - 1:
            draw_card(
                self.screen,
                self.cards[fi + 1],
                cx + NEIGHBOR_DX,
                cy,
                self.fonts["card"],
                self.fonts["date"],
                card_w=CARD_W,
                card_h=CARD_H,
                focused=False,
                held=False,
                reveal=reveal,
            )

        draw_card(
            self.screen,
            self.cards[fi],
            cx,
            cy,
            self.fonts["card_focus"],
            self.fonts["date_focus"],
            card_w=FOCUS_CARD_W,
            card_h=FOCUS_CARD_H,
            focused=True,
            held=self.held and not reveal,
            reveal=reveal,
        )

        if reveal:
            if self.round_passed:
                if self.mode in ("incremental", "compare"):
                    msg = "Correct! +1 point — press Enter"
                else:
                    msg = f"Correct! +{self.round_points} points — press Enter"
                color = (120, 225, 140)
            elif self.hearts <= 0:
                msg = "Incorrect — no hearts left — press Enter"
                color = (245, 110, 110)
            else:
                msg = "Incorrect — lost a heart — press Enter"
                color = (245, 110, 110)
            font = self.fonts["banner"]
        else:
            if self.mode == "incremental":
                msg = "Place the event in its correct chronological slot"
            elif self.mode == "compare":
                msg = "Put the earlier event on the left"
            else:
                msg = "Order these events in chronological order"
            color = (150, 155, 170)
            font = self.fonts["hud"]

        surf = font.render(msg, True, color)
        rect = surf.get_rect(center=(WIDTH // 2, 165))
        self.screen.blit(surf, rect)

    def draw_instructions(self):
        font = self.fonts["hud_small"]
        if self.state == "GUESSING":
            if self.mode == "incremental":
                text = "←/→: move the new event   Enter: place   Esc: quit"
            elif self.mode == "compare":
                text = "←/→: swap the two cards   Enter: submit   Esc: quit"
            elif self.held:
                text = "HOLDING CARD  —  ←/→: move card   Space: drop   Enter: submit   Esc: quit"
            else:
                text = "←/→: browse   Space: pick up   Enter: submit   Esc: quit"
        else:
            text = "REVEAL  —  ←/→: scroll cards   W: open Wikipedia   Enter/Space: continue"

        surf = font.render(text, True, (150, 155, 170))
        rect = surf.get_rect(center=(WIDTH // 2, HEIGHT - 30))
        self.screen.blit(surf, rect)

    def draw_gameover(self):
        cx, cy = WIDTH // 2, HEIGHT // 2

        title = "YOU WIN!" if self.victory else "GAME OVER"
        title_color = (120, 225, 140) if self.victory else (245, 110, 110)

        t_surf = self.fonts["title"].render(title, True, title_color)
        t_rect = t_surf.get_rect(center=(cx, cy - 110))
        self.screen.blit(t_surf, t_rect)

        if self.victory:
            sub_surf = self.fonts["hud"].render(
                "All events have been sorted", True, (180, 185, 200)
            )
            self.screen.blit(sub_surf, sub_surf.get_rect(center=(cx, cy - 55)))

        score_surf = self.fonts["banner"].render(
            f"Final Score: {self.score}", True, (235, 235, 240)
        )
        s_rect = score_surf.get_rect(center=(cx, cy - 5))
        self.screen.blit(score_surf, s_rect)

        if self.mode == "classic":
            detail = f"Reached round {self.round_num}"
        elif self.mode == "compare":
            detail = f"{self.score} correct comparisons"
        else:
            detail = f"{len(self.timeline)} events placed on the timeline"
        detail_surf = self.fonts["hud"].render(detail, True, (180, 185, 200))
        d_rect = detail_surf.get_rect(center=(cx, cy + 45))
        self.screen.blit(detail_surf, d_rect)

        # Playtime
        elapsed = max(0, int(time.time() - self.run_start_time))
        hours, rem = divmod(elapsed, 3600)
        minutes, seconds = divmod(rem, 60)
        if hours > 0:
            time_str = f"{hours}h {minutes:02d}m {seconds:02d}s"
        elif minutes > 0:
            time_str = f"{minutes}m {seconds:02d}s"
        else:
            time_str = f"{seconds}s"

        time_surf = self.fonts["hud_small"].render(
            f"Time played: {time_str}", True, (180, 185, 200)
        )
        self.screen.blit(time_surf, time_surf.get_rect(center=(cx, cy + 85)))

        hint_surf = self.fonts["hud_small"].render(
            "R: Restart     Enter / M: Main Menu     Esc: Quit", True, (150, 155, 170)
        )
        h_rect = hint_surf.get_rect(center=(cx, cy + 135))
        self.screen.blit(hint_surf, h_rect)


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    events_path = os.path.join(base_dir, "events.json")
    all_events = load_events(events_path)

    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("History Game")
    clock = pygame.time.Clock()

    fonts = {
        "card": pygame.font.Font(None, 28),
        "date": pygame.font.Font(None, 24),
        "card_focus": pygame.font.Font(None, 31),
        "date_focus": pygame.font.Font(None, 26),
        "hud": pygame.font.Font(None, 32),
        "hud_small": pygame.font.Font(None, 24),
        "pile_count": pygame.font.Font(None, 44),
        "banner": pygame.font.Font(None, 38),
        "title": pygame.font.Font(None, 72),
    }

    game = Game(screen, all_events, fonts)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                game.handle_event(event)

        game.draw()
        clock.tick(FPS)

    pygame.quit()


if __name__ == "__main__":
    main()