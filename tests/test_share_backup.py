"""Sharing .nono files, progress backup/restore and the view-answer dialog."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QMessageBox

from pixel_nonograms.core import GameSession
from pixel_nonograms.importer import read_puzzle
from pixel_nonograms.persistence import Database, SaveManager
from pixel_nonograms.services import PuzzleLibrary, built_in_puzzles, import_puzzle_file
from pixel_nonograms.ui.main_window import MainWindow


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def no_message_boxes(monkeypatch):
    monkeypatch.setattr(QMessageBox, "warning", lambda *args, **kwargs: None)


def make_window(tmp_path, name="a"):
    database = Database(tmp_path / f"{name}.sqlite3")
    manager = SaveManager(database)
    library = PuzzleLibrary(built_in_puzzles(), manager, database)
    settings = QSettings(str(tmp_path / f"{name}.ini"), QSettings.Format.IniFormat)
    window = MainWindow(library, manager, settings=settings, user_puzzles_dir=tmp_path / f"{name}-u")
    return database, manager, library, window


def test_exported_puzzle_can_be_imported_by_another_player(app, tmp_path):
    database, manager, library, window = make_window(tmp_path)
    window.open_puzzle("kalp-10-01")
    target = tmp_path / "kalp"
    assert window.game_screen.export_puzzle_to(target)
    shared = tmp_path / "kalp.nono"
    exported = read_puzzle(shared)
    assert exported.solution == manager.original("kalp-10-01").solution
    window.game_screen.return_to_library()
    window.close()
    database.close()

    # The same id is refused; a renamed copy imports into "My Puzzles".
    other_db, _manager, other_library, other = make_window(tmp_path, "b")
    assert not other.import_puzzle_path(shared)
    from dataclasses import replace

    from pixel_nonograms.importer import write_puzzle

    renamed = tmp_path / "friend.nono"
    write_puzzle(replace(exported, id="friend-heart", tags=()), renamed)
    assert other.import_puzzle_path(renamed)
    assert other_library.get("friend-heart")
    assert (tmp_path / "b-u" / "friend-heart.nono").exists()
    assert other.collection.album_id == "mine"
    assert other.collection.card_for("friend-heart") is not None
    other.close()
    other_db.close()


def test_import_rejects_existing_ids(tmp_path):
    database, manager, library, window = make_window(tmp_path)
    window.close()
    from pixel_nonograms.importer import write_puzzle

    path = tmp_path / "dup.nono"
    write_puzzle(manager.original("kalp-10-01"), path)
    with pytest.raises(ValueError):
        import_puzzle_file(path, tmp_path / "u", existing_ids=frozenset({"kalp-10-01"}))
    database.close()


def test_backup_and_restore_progress(app, tmp_path):
    database, manager, library, window = make_window(tmp_path)
    puzzle = library.get("ilk-adim-01")
    session = GameSession(puzzle)
    session.fill_cell(2, 0)
    manager.save(session)
    backup = tmp_path / "yedek.sqlite3"
    assert window.backup_progress_to(backup)
    assert not window.backup_progress_to(database.path)
    database.connection.execute("DELETE FROM progress")
    database.connection.commit()
    assert manager.load(puzzle) is None
    assert window.restore_progress_from(backup)
    assert manager.load(puzzle).cell_at(2, 0).state.name == "FILLED"
    not_backup = tmp_path / "bozuk.sqlite3"
    not_backup.write_bytes(b"not a database")
    assert not window.restore_progress_from(not_backup)
    window.close()
    database.close()


def test_view_answer_leaves_board_unchanged(app, tmp_path):
    database, manager, library, window = make_window(tmp_path)
    window.open_puzzle("ilk-adim-01")
    game = window.game_screen
    before = game.session.cells
    dialog = game.show_answer()
    assert dialog.isVisible()
    dialog.accept()
    assert game.session.cells == before
    assert not game.session.completed
    window.close()
    database.close()
