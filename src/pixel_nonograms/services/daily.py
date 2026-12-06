"""Offline daily puzzle and play streak, derived only from the date and local saves."""

import hashlib
from datetime import date, datetime, timedelta

from pixel_nonograms.core import Puzzle

# Daily picks stay small enough to finish in one sitting.
DAILY_MAX_CELLS = 20 * 20


def daily_puzzle_id(puzzles: tuple[Puzzle, ...], day: date) -> str | None:
    """Pick the same packaged puzzle for everyone on a given day."""
    candidates = sorted(
        puzzle.id
        for puzzle in puzzles
        if "packaged-grid" in puzzle.tags and puzzle.width * puzzle.height <= DAILY_MAX_CELLS
    )
    if not candidates:
        return None
    digest = hashlib.sha256(f"pixel-nonograms-daily:{day.isoformat()}".encode()).hexdigest()
    return candidates[int(digest, 16) % len(candidates)]


def completion_streak(completed_at: tuple[str, ...], today: date) -> int:
    """Count consecutive local days, ending today or yesterday, with a first completion."""
    days = set()
    for stamp in completed_at:
        try:
            moment = datetime.fromisoformat(stamp)
        except ValueError:
            continue
        days.add(moment.astimezone().date() if moment.tzinfo else moment.date())
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak
