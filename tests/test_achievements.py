"""Skill achievements: difficulty counts, best play streak and timed solves."""

from datetime import datetime, timedelta, timezone

from pixel_nonograms.core import GameSession
from pixel_nonograms.core.progression import MISSION_REWARDS, MISSIONS, PlayStats, best_streak
from pixel_nonograms.persistence import Database, SaveManager
from pixel_nonograms.services import PuzzleLibrary, built_in_puzzles


def solved(puzzle, seconds):
    session = GameSession(puzzle)
    for y, row in enumerate(puzzle.solution):
        for x, color in enumerate(row):
            if color:
                session.fill_cell(x, y, color)
    session._elapsed_seconds = seconds
    return session


def test_every_mission_has_a_reward_pack():
    assert {m.id for m in MISSIONS} <= set(MISSION_REWARDS)
    assert {"expert1", "streak7", "fast10", "fast30"} <= {m.id for m in MISSIONS}


def test_best_streak_counts_longest_run_of_local_days():
    base = datetime(2026, 3, 1, 12, tzinfo=timezone.utc)
    stamps = [(base + timedelta(days=d)).isoformat() for d in (0, 1, 2, 5, 6, 6)]
    assert best_streak(stamps) == 3
    assert best_streak(["not a date"]) == 0
    assert best_streak([]) == 0


def test_difficulty_and_speed_missions_unlock(tmp_path):
    database = Database(tmp_path / "p.sqlite3")
    manager = SaveManager(database)
    library = PuzzleLibrary(built_in_puzzles(), manager, database)
    expert = next(p for p in library.puzzles if p.difficulty.value == "expert")
    small = next(p for p in library.puzzles if p.width == 10)
    manager.save(solved(small, 0.2))  # instant timings never count as a fast solve
    assert "fast10" not in database.milestone_ids()
    manager.save(solved(expert, 3600))
    assert "expert1" in database.milestone_ids()
    assert "fast30" not in database.milestone_ids()
    other = next(p for p in library.puzzles if p.width == 10 and p.id != small.id)
    manager.save(solved(other, 45))
    assert "fast10" in database.milestone_ids()
    assert database.play_stats().best_times_ms[other.id] == 45000
    assert database.play_stats().best_streak == 1
    assert isinstance(database.play_stats(), PlayStats)
    database.close()
