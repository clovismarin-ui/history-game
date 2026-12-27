import json
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SCORES_PATH = os.path.join(BASE_DIR, "scores.json")


def make_key(mode: str, difficulty: str, unlimited: bool) -> str:
    life = "unlimited" if unlimited else "lives"
    return f"{mode}_{difficulty}_{life}"


def load_scores() -> dict[str, int]:
    if not os.path.exists(SCORES_PATH):
        return {}
    try:
        with open(SCORES_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        return {str(k): int(v) for k, v in data.items() if isinstance(v, (int, float))}
    except Exception:
        return {}


def save_scores(scores: dict[str, int]) -> None:
    try:
        with open(SCORES_PATH, "w", encoding="utf-8") as f:
            json.dump(scores, f, indent=2, sort_keys=True)
    except Exception:
        pass


def get_best(scores: dict[str, int], mode: str, difficulty: str, unlimited: bool) -> int:
    return scores.get(make_key(mode, difficulty, unlimited), 0)


def update_best(
    scores: dict[str, int], mode: str, difficulty: str, unlimited: bool, score: int
) -> bool:
    """Mutate `scores` in place. Return True if the score is a new best."""
    key = make_key(mode, difficulty, unlimited)
    prev = scores.get(key, 0)
    if score > prev:
        scores[key] = score
        return True
    return False