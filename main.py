import ctypes
import json
import os
import random
import sys
import time
import webbrowser

import pygame

import cards
from cards import (
    BG_COLOR,
    Card,
    Event,
    FPS,
)
from ui import menu
from ui import classic as ui_classic
from ui import incremental as ui_incremental
from ui import compare as ui_compare
from ui import common as ui_common
import scores


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
EVENT_GROUPS = {
    "people": os.path.join(DATA_DIR, "people.json"),
    "inventions": os.path.join(DATA_DIR, "inventions.json"),
    "general": os.path.join(DATA_DIR, "general.json"),
}

GAP_OLD = 250
GAP_MID = 80
GAP_RECENT = 30
GAP_OLD_THRESHOLD = 1000
GAP_RECENT_THRESHOLD = 1800

GAP_SCORE_DECAY = 0.005
GAP_MIN_SCALE = 0.2


def _set_dpi_awareness():
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def load_events_by_group() -> dict[str, list[Event]]:
    groups = {}
    seen_ids = set()

    for group, path in EVENT_GROUPS.items():
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)

        events = []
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
                continue
            seen_ids.add(ev.id)
            events.append(ev)
        groups[group] = events

    return groups


class Game:
    def __init__(self, screen, events_by_group: dict[str, list[Event]], fonts):
        self.screen = screen
        self.events_by_group = events_by_group
        self.fonts = fonts

        self.menu = menu.Menu()
        self.setup_menu: menu.SetupMenu | None = None
        self.pending_mode: str | None = None

        self.state = "MENU"
        self.mode = None

        self.selected_groups = ["people", "inventions", "general"]
        self.unlimited = False
        self.difficulty = "normal"
        self.difficulty_multiplier = 1.0
        self.active_events: list[Event] = []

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

        self.timeline: list[Event] = []
        self.new_event: Event | None = None
        self.insert_index = 0

        self.run_start_time = time.time()
        self.run_end_time = None

        self.best_scores = scores.load_scores()
        self.is_new_best = False

    def remaining_events(self):
        return [e for e in self.active_events if e.id not in self.used_ids]

    def _game_over(self, victory: bool):
        self.state = "GAME_OVER"
        self.victory = victory
        self.run_end_time = time.time()
        updated = scores.update_best(
            self.best_scores,
            self.mode,
            self.difficulty,
            self.unlimited,
            self.score,
        )
        if updated:
            scores.save_scores(self.best_scores)
            self.is_new_best = True
        else:
            self.is_new_best = False

    def start_new_run(
        self,
        mode: str,
        selected_groups=None,
        unlimited=None,
        difficulty=None,
        difficulty_multiplier=None,
    ):
        self.mode = mode
        if selected_groups is not None:
            self.selected_groups = list(selected_groups)
        if unlimited is not None:
            self.unlimited = bool(unlimited)
        if difficulty is not None:
            self.difficulty = difficulty
        if difficulty_multiplier is not None:
            self.difficulty_multiplier = float(difficulty_multiplier)

        self.active_events = []
        for g in self.selected_groups:
            self.active_events.extend(self.events_by_group.get(g, []))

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
        self.run_end_time = None
        self.is_new_best = False

        if mode == "classic":
            self.start_classic_round()
        elif mode == "compare":
            self.start_compare_round()
        else:
            self.start_incremental_run()

    # ---------- Unified spacing ----------

    def required_gap(self, year_a: int, year_b: int, score: int) -> float:
        earlier = min(year_a, year_b)
        if earlier < GAP_OLD_THRESHOLD:
            base = GAP_OLD
        elif earlier < GAP_RECENT_THRESHOLD:
            base = GAP_MID
        else:
            base = GAP_RECENT

        scale = max(GAP_MIN_SCALE, 1.0 - score * GAP_SCORE_DECAY)
        return base * scale * self.difficulty_multiplier

    def _events_spaced(self, events, score: int) -> bool:
        years = sorted(e.sort_year for e in events)
        for i in range(len(years)):
            for j in range(i + 1, len(years)):
                if years[j] - years[i] < self.required_gap(years[i], years[j], score):
                    return False
        return True

    def _pick_spaced_events(self, pool, n, score):
        for _ in range(500):
            candidate = random.sample(pool, n)
            if self._events_spaced(candidate, score):
                return candidate

        shuffled = pool[:]
        random.shuffle(shuffled)
        picked, picked_years = [], []
        for e in shuffled:
            y = e.sort_year
            if all(
                abs(y - py) >= self.required_gap(y, py, score)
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

    # ---------- Classic mode ----------

    def start_classic_round(self):
        pool = self.remaining_events()

        if len(pool) < self.round_size:
            self._game_over(True)
            return

        chosen = self._pick_spaced_events(pool, self.round_size, self.score)
        if chosen is None:
            chosen = self._pick_distinct_year_events(pool, self.round_size)
            if chosen is None:
                self._game_over(True)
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

    # ---------- Incremental mode ----------

    def _valid_for_timeline(self, event: Event) -> bool:
        y = event.sort_year
        return all(
            abs(y - t.sort_year) >= self.required_gap(y, t.sort_year, self.score)
            for t in self.timeline
        )

    def start_incremental_run(self):
        pool = self.remaining_events()
        if not pool:
            self._game_over(True)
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
            self._game_over(True)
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
        cards_list = [Card(e) for e in self.timeline]
        new_card = Card(self.new_event)
        cards_list.insert(self.insert_index, new_card)
        self.cards = cards_list
        self.focus_index = self.insert_index

    # ---------- Compare mode ----------

    def _pick_compare_pair(self, pool):
        for _ in range(500):
            a, b = random.sample(pool, 2)
            if abs(a.sort_year - b.sort_year) >= self.required_gap(
                a.sort_year, b.sort_year, self.score
            ):
                return [a, b]

        shuffled = pool[:]
        random.shuffle(shuffled)
        for i in range(len(shuffled)):
            for j in range(i + 1, len(shuffled)):
                a, b = shuffled[i], shuffled[j]
                if abs(a.sort_year - b.sort_year) >= self.required_gap(
                    a.sort_year, b.sort_year, self.score
                ):
                    return [a, b]
        return None

    def start_compare_round(self):
        pool = self.remaining_events()
        if len(pool) < 2:
            self._game_over(True)
            return

        pair = self._pick_compare_pair(pool)
        if pair is None:
            self._game_over(True)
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
            if not self.unlimited:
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
            if self.state == "SETUP":
                self.state = "MENU"
                self.menu = menu.Menu()
                self.setup_menu = None
                self.pending_mode = None
                return
            pygame.quit()
            sys.exit()

        if self.state == "MENU":
            self.handle_menu_key(event.key)
        elif self.state == "SETUP":
            self.handle_setup_key(event.key)
        elif self.state == "GUESSING":
            self.handle_guessing_key(event.key)
        elif self.state == "REVEALING":
            self.handle_revealing_key(event.key)
        elif self.state == "GAME_OVER":
            self.handle_gameover_key(event.key)

    def handle_menu_key(self, key):
        chosen = self.menu.handle_key(key)
        if chosen:
            self.pending_mode = chosen
            self.setup_menu = menu.SetupMenu(chosen)
            self.state = "SETUP"

    def handle_setup_key(self, key):
        action = self.setup_menu.handle_key(key)
        if action == "BACK":
            self.state = "MENU"
            self.menu = menu.Menu()
            self.setup_menu = None
            self.pending_mode = None
        elif action == "START":
            groups = self.setup_menu.selected_groups()
            unlimited = self.setup_menu.unlimited()
            diff_key = self.setup_menu.difficulty_key()
            diff_mult = self.setup_menu.difficulty_multiplier()
            mode = self.pending_mode
            self.setup_menu = None
            self.pending_mode = None
            self.start_new_run(
                mode,
                selected_groups=groups,
                unlimited=unlimited,
                difficulty=diff_key,
                difficulty_multiplier=diff_mult,
            )

    def handle_guessing_key(self, key):
        if self.mode == "classic":
            self._handle_classic_guessing_key(key)
        elif self.mode == "incremental":
            self._handle_incremental_guessing_key(key)
        elif self.mode == "compare":
            self._handle_compare_guessing_key(key)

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
            if self.insert_index > 0:
                self.insert_index -= 1
                self._rebuild_incremental_cards()
        elif key == pygame.K_RIGHT:
            if self.insert_index < len(self.timeline):
                self.insert_index += 1
                self._rebuild_incremental_cards()
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.submit_order()

    def _handle_compare_guessing_key(self, key):
        if key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_SPACE):
            self.cards[0], self.cards[1] = self.cards[1], self.cards[0]
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.submit_order()

    def handle_revealing_key(self, key):
        if key == pygame.K_w:
            if self.mode == "incremental":
                url = self.new_event.wikipedia_url if self.new_event else ""
            else:
                url = self.cards[self.focus_index].event.wikipedia_url
            if url:
                webbrowser.open(url)
            return

        if key == pygame.K_LEFT:
            if self.mode == "classic" and self.focus_index > 0:
                self.focus_index -= 1
        elif key == pygame.K_RIGHT:
            if self.mode == "classic" and self.focus_index < len(self.cards) - 1:
                self.focus_index += 1
        elif key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            if not self.round_passed and not self.unlimited and self.hearts <= 0:
                self._game_over(False)
                return

            if self.mode == "classic":
                if self.round_passed:
                    self.round_num += 1
                    self.round_size += 1
                self.start_classic_round()
            elif self.mode == "compare":
                self.round_num += 1
                self.start_compare_round()
            else:
                self.timeline.append(self.new_event)
                self.timeline.sort(key=lambda e: e.sort_year)
                self.start_incremental_turn()

    def handle_gameover_key(self, key):
        if key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_m):
            self.state = "MENU"
            self.mode = None
            self.menu = menu.Menu()
        elif key == pygame.K_r:
            self.start_new_run(self.mode)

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

        if not self.round_passed and not self.unlimited:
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
            if not self.unlimited:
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
            self.menu.draw(self.screen, self.fonts, self.best_scores)
        elif self.state == "SETUP":
            self.setup_menu.draw(self.screen, self.fonts)
        else:
            ui_common.draw_hud(self.screen, self, self.fonts)

            if self.state in ("GUESSING", "REVEALING"):
                if self.mode == "classic":
                    ui_classic.draw(self.screen, self, self.fonts)
                elif self.mode == "incremental":
                    ui_incremental.draw(self.screen, self, self.fonts)
                elif self.mode == "compare":
                    ui_compare.draw(self.screen, self, self.fonts)
            elif self.state == "GAME_OVER":
                ui_common.draw_gameover(self.screen, self, self.fonts)

        pygame.display.flip()


def main():
    events_by_group = load_events_by_group()

    _set_dpi_awareness()
    pygame.init()

    info = pygame.display.Info()
    desktop_w, desktop_h = info.current_w, info.current_h

    try:
        screen = pygame.display.set_mode((desktop_w, desktop_h), pygame.FULLSCREEN)
    except pygame.error:
        try:
            screen = pygame.display.set_mode((desktop_w, desktop_h), pygame.NOFRAME)
        except pygame.error:
            screen = pygame.display.set_mode((1280, 720))

    cards.WIDTH, cards.HEIGHT = screen.get_size()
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

    game = Game(screen, events_by_group, fonts)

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