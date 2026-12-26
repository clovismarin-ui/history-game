Here is the updated, concise, user-oriented `README.md`:

```markdown
# History Game

A single-player, keyboard-driven chronological sorting game for PC. Arrange historical events in the correct order from earliest to latest, across three game modes.

---

## Quick Start

**Requirements:** Python 3.10+, `pygame`, `truststore` (for image fetching).

```bash
pip install pygame truststore
```

1. **Fetch card images (optional, one-time):**
   ```bash
   python fetch_images.py
   ```
2. **Play the game:**
   ```bash
   python main.py
   ```

*(Run `python fetch_images.py --force` to refresh images and credits.)*

---

## How to Play

### 1. Main Lobby
Choose a game mode with `↑`/`↓` + `Enter` (or press `A`, `B`, `C` directly):

- **A — Classic:** Sort a growing set of cards (2, 3, 4...). Each successful round adds 1 card.
- **B — Incremental:** Place one new event at a time into your growing timeline.
- **C — Compare:** Two cards at a time — put the earlier event on the left.

### 2. Setup Screen
Before starting, configure your run:

- **Types of events:** Toggle any combination of **Births / Deaths**, **Inventions**, and **General Knowledge** (at least one required).
- **Lives mode:**
  - **Lives (3 hearts):** A mistake costs 1 heart. Lose all 3 hearts and the run ends.
  - **Unlimited:** No hearts lost; play until all events in your selected categories are used.

### 3. End Conditions
- **Game Over:** Hearts reach 0.
- **You Win!:** All selected events are sorted. Both screens show your final score, mode progress, and fixed playtime.

---

## Controls

| Screen / State | Key | Action |
|---|---|---|
| **Menus** | `↑`/`↓`, `Enter` | Navigate and confirm |
| | `A` / `B` / `C` | Quick-select mode in lobby |
| | `Space` | Toggle option on setup screen |
| | `Esc` | Back to previous menu / quit |
| **Classic** | `←` / `→` | Browse cards |
| | `Space` | Pick up / drop focused card |
| | `←` / `→` *(holding)* | Move held card left/right |
| | `Enter` | Submit order |
| **Incremental** | `←` / `→` | Move gap along the timeline |
| | `Enter` | Place card in gap |
| **Compare** | `←` / `→` or `Space` | Swap the two cards |
| | `Enter` | Submit |
| **Reveal** | `←` / `→` | Scroll cards (Classic) |
| | `W` | Open event's Wikipedia page |
| | `Enter` / `Space` | Continue / retry |
| **Game Over** | `R` | Restart same mode & settings |
| | `Enter` / `M` | Return to Lobby |

---

## Scoring

- **Classic:** Counts cards with no chronological inversions against the true order. Even on a failed round, correctly placed cards add to your score.
- **Incremental & Compare:** `+1` point per correct placement/comparison.

---

## Project Structure

```text
History-game/
├── main.py          # Core game loop, modes logic, scoring, HUD
├── menu.py          # Main lobby and setup screen
├── ui_classic.py    # Classic mode rendering (sliding card row)
├── ui_incremental.py# Incremental mode rendering (timeline + floating card)
├── ui_compare.py    # Compare mode rendering (two centered cards)
├── cards.py         # Card model, image cache, drawing helpers
├── data/
│   ├── people.json      # Births, deaths, historical figures
│   ├── inventions.json  # Science & invention milestones
│   └── general.json     # Politics, battles, culture, space, etc.
├── fetch_images.py  # Wikimedia API image fetcher + credits generator
└── images/          # Downloaded card backgrounds + credits.json (gitignored)
```

### Event Data (`data/*.json`)
Events are stored as JSON objects:
```json
{
  "id": "montgolfier_balloon_demo",
  "label": "First public demonstration of the Montgolfier hot-air balloon",
  "sort_year": 1783,
  "date_display": "4 June 1783",
  "category": "science_invention",
  "wikipedia_url": "https://en.wikipedia.org/wiki/Montgolfier_brothers"
}
```
- `sort_year`: integer used for sorting (BCE years are negative).
- Images are looked up locally from `images/<id>.*`; if missing, the card falls back to a plain style.
```