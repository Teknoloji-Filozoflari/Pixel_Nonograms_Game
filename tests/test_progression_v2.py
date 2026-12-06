"""Tiered and album missions, best times, daily puzzle and play streak."""

from collections import Counter
from datetime import date, datetime, timedelta, timezone

from pixel_nonograms.core import GameSession
from pixel_nonograms.core.progression import ALBUM_MEMBERS, MISSIONS, mission_count
from pixel_nonograms.persistence import Database, SaveManager
from pixel_nonograms.services import PuzzleLibrary, built_in_puzzles
from pixel_nonograms.services.albums import album_for
from pixel_nonograms.services.daily import completion_streak, daily_puzzle_id


def solved(puzzle):
    session = GameSession(puzzle)
    for y, row in enumerate(puzzle.solution):
        for x, color in enumerate(row):
            if color:
                session.fill_cell(x, y, color)
    assert session.completed
    return session


def test_album_mission_targets_match_packaged_albums():
    sizes = Counter(album_for(p) for p in built_in_puzzles())
    album_missions = [m for m in MISSIONS if m.kind.startswith("album:")]
    assert album_missions
    for mission in album_missions:
        assert mission.target == sizes[mission.kind[6:]]
    assert len({m.id for m in MISSIONS}) == len(MISSIONS)
    assert len({m.badge for m in MISSIONS}) == len(MISSIONS)


def test_completing_starter_album_unlocks_album_mission(tmp_path):
    database = Database(tmp_path / "p.sqlite3")
    manager = SaveManager(database)
    library = PuzzleLibrary(built_in_puzzles(), manager, database)
    starter = sorted(ALBUM_MEMBERS["starter"])
    mission = next(m for m in MISSIONS if m.id == "album_starter")
    for puzzle_id in starter:
        assert "album_starter" not in database.milestone_ids()
        manager.save(solved(library.get(puzzle_id)))
    assert mission_count(mission, database.completion_history()) == mission.target
    assert "album_starter" in database.milestone_ids()
    database.close()


def test_best_time_keeps_fastest_completion(tmp_path):
    database = Database(tmp_path / "p.sqlite3")
    manager = SaveManager(database)
    library = PuzzleLibrary(built_in_puzzles(), manager, database)
    puzzle = library.get("ilk-adim-01")
    assert database.best_time_ms(puzzle.id) is None
    manager.save(solved(puzzle))
    first = database.best_time_ms(puzzle.id)
    assert first is not None
    slower = solved(puzzle)
    slower._elapsed_seconds = 120.0
    manager.save(slower)
    assert database.best_time_ms(puzzle.id) == first
    database.connection.execute(
        "UPDATE best_times SET elapsed_ms = 999999 WHERE puzzle_id = ?", (puzzle.id,)
    )
    database.connection.commit()
    manager.save(solved(puzzle))
    assert database.best_time_ms(puzzle.id) < 999999
    database.close()


def test_daily_puzzle_is_stable_small_and_varies():
    puzzles = built_in_puzzles()
    day = date(2026, 12, 6)
    first = daily_puzzle_id(puzzles, day)
    assert first == daily_puzzle_id(tuple(reversed(puzzles)), day)
    picked = next(p for p in puzzles if p.id == first)
    assert picked.width * picked.height <= 400
    week = {daily_puzzle_id(puzzles, day + timedelta(days=n)) for n in range(7)}
    assert len(week) > 1


def test_completion_streak_counts_consecutive_days():
    today = date(2026, 12, 6)

    def stamp(days_ago):
        moment = datetime(2026, 12, 6, 12, tzinfo=timezone.utc) - timedelta(days=days_ago)
        return moment.isoformat()

    assert completion_streak((), today) == 0
    assert completion_streak((stamp(0), stamp(1), stamp(2), stamp(4)), today) == 3
    # A streak that ended yesterday is still alive today.
    assert completion_streak((stamp(1), stamp(2)), today) == 2
    assert completion_streak((stamp(3),), today) == 0
    assert completion_streak(("bozuk",), today) == 0
