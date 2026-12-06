"""Offscreen puzzle browser and board navigation checks."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from pixel_nonograms.core import CellState, GameSession
from pixel_nonograms.persistence import Database, SaveManager
from pixel_nonograms.services import PuzzleLibrary, PuzzleStatus, built_in_puzzles
from pixel_nonograms.ui.collection_screen import CARD_BATCH, CollectionScreen
from pixel_nonograms.ui.main_window import MainWindow
from pixel_nonograms.ui.theme import BOARD, PuzzlePreview, theme_color


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def build_library(tmp_path):
    database = Database(tmp_path / "progress.sqlite3")
    manager = SaveManager(database)
    library = PuzzleLibrary(built_in_puzzles(), manager, database)
    return database, manager, library


def cell_point(board, x, y):
    origin = board.camera.cell_origin(x, y, board.grid_viewport())
    half = board.camera.cell_size / 2
    return QPoint(round(origin.x() + half), round(origin.y() + half))


def test_library_has_only_four_filters_and_reads_entries_once(app, tmp_path, monkeypatch):
    database, manager, library = build_library(tmp_path)
    calls = 0
    original = library.entries
    def entries():
        nonlocal calls
        calls += 1
        return original()
    monkeypatch.setattr(library, "entries", entries)
    screen = CollectionScreen(library)
    assert calls == 1
    assert not screen.browsing
    screen.open_album(None)
    assert tuple(screen.category_buttons) == (
        "Tümü", "Devam eden", "Favoriler", "Tamamlanan", "Kolay", "Orta", "Zor", "Uzman", "Renkli"
    )
    for obsolete in ("show_names_checkbox", "size_combo", "color_combo", "status_combo",
                     "difficulty_combo", "collection_combo", "sort_combo", "album_button"):
        assert not hasattr(screen, obsolete)
    screen.category_buttons["Kolay"].click()
    assert all(e.puzzle.difficulty.value == "easy" for e in screen.visible_entries)
    screen.category_buttons["Uzman"].click()
    assert all(e.puzzle.difficulty.value == "expert" for e in screen.visible_entries)
    screen.category_buttons["Tümü"].click()
    assert len(screen.visible_entries) == len(library.puzzles)
    assert len(screen.cards) == CARD_BATCH
    assert all(c.title_label.text() == c.entry.puzzle.title for c in screen.cards)
    last = screen.visible_entries[-1].puzzle.id
    assert screen.card_for(last).entry.puzzle.id == last
    assert len(screen.cards) == len(library.puzzles)
    first_card = screen.cards[0]
    calls_before = calls
    first_card.favorite_button.click()
    assert database.favorite_ids() == {first_card.entry.puzzle.id}
    assert calls == calls_before  # a favorite toggle no longer reloads the library
    assert screen.cards[0] is first_card
    screen.category_buttons["Favoriler"].click()
    assert [c.entry.puzzle.id for c in screen.cards] == [first_card.entry.puzzle.id]
    assert screen.cards[0] is first_card
    screen.close()
    database.close()


def test_main_window_open_continue_return_and_close(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    window = MainWindow(
        library,
        manager,
        settings=settings,
    )
    window.show()
    app.processEvents()
    assert window.stack.currentWidget() is window.collection
    window.collection.open_album(None)
    card = next(card for card in window.collection.cards if card.entry.puzzle.id == "ilk-adim-01")
    card.open_button.click()
    assert window.game_screen is not None
    assert window.game_screen.back_button.isVisible()
    board = window.game_screen.board
    QTest.mouseClick(board, Qt.MouseButton.LeftButton, pos=cell_point(board, 2, 0))
    assert window.game_screen.session.cell_at(2, 0).state is CellState.FILLED
    window.game_screen.back_button.click()
    assert window.game_screen is None
    assert window.stack.currentWidget() is window.collection
    card = next(card for card in window.collection.cards if card.entry.puzzle.id == "ilk-adim-01")
    assert card.open_button.text() == "▶"
    card.open_button.click()
    assert window.game_screen.session.cell_at(2, 0).state is CellState.FILLED
    assert window.close()
    assert manager.load(library.get("ilk-adim-01")).cell_at(2, 0).state is CellState.FILLED
    database.close()


def test_corrupt_progress_card_is_visible_but_cannot_open(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    first = library.get("ilk-adim-01")
    manager.save(GameSession(first))
    database.connection.execute(
        "UPDATE progress SET grid_state = x'99' WHERE puzzle_id = ?", (first.id,)
    )
    database.connection.commit()
    screen = CollectionScreen(library)
    screen.open_album(None)
    screen.show()
    app.processEvents()
    card = next(card for card in screen.cards if card.entry.puzzle.id == first.id)
    assert card.entry.status is PuzzleStatus.ERROR
    assert not card.open_button.isEnabled()
    assert card.preview.hidden
    assert "Kayıt hatası" in card.progress_label.toolTip()
    screen.close()
    database.close()


def test_discovery_preview_uses_saved_moves_and_reveals_only_on_completion(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    settings = QSettings(str(tmp_path / "discovery.ini"), QSettings.Format.IniFormat)
    puzzle = library.get("ilk-adim-01")
    screen = CollectionScreen(library, settings=settings)
    screen.open_album(None)

    def card():
        return next(item for item in screen.cards if item.entry.puzzle.id == puzzle.id)

    assert card().preview.hidden
    assert card().title_label.text() == puzzle.title
    assert all(
        card().preview.image.pixelColor(x, y) == theme_color(card().preview, "board")
        for y in range(puzzle.height)
        for x in range(puzzle.width)
    )

    session = GameSession(puzzle)
    empty = next(
        (x, y) for y, row in enumerate(puzzle.solution) for x, color in enumerate(row) if not color
    )
    filled = next(
        (x, y) for y, row in enumerate(puzzle.solution) for x, color in enumerate(row) if color
    )
    # A wrong player mark must be displayed without consulting the answer.
    session.fill_cell(*empty)
    manager.save(session)
    screen.refresh()
    assert not card().preview.hidden
    assert card().preview.image.pixelColor(*empty) == theme_color(card().preview, "ink")
    assert card().preview.image.pixelColor(*filled) == theme_color(card().preview, "board")
    assert card().title_label.text() == puzzle.title

    session.clear_cell(*empty)
    for y, row in enumerate(puzzle.solution):
        for x, color in enumerate(row):
            if color:
                session.fill_cell(x, y)
    assert session.completed
    manager.save(session)
    screen.refresh()
    assert card().title_label.text() == puzzle.title
    assert card().preview.image.pixelColor(*filled) == theme_color(card().preview, "ink")
    assert card().preview.image.pixelColor(*empty) == theme_color(card().preview, "board")
    screen.close()
    database.close()


def test_names_are_always_visible_despite_legacy_preference(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    settings = QSettings(str(tmp_path / "names.ini"), QSettings.Format.IniFormat)
    settings.setValue("discovery/show_names", False)
    window = MainWindow(library, manager, settings=settings)
    window.collection.open_album(None)
    puzzle = library.get("ilk-adim-01")
    assert all(c.title_label.text() == c.entry.puzzle.title for c in window.collection.cards)
    window.open_puzzle(puzzle.id)
    assert window.game_screen.title_label.text() == puzzle.title
    window.close()
    database.close()


def test_colored_preview_preserves_player_palette(app):
    from PySide6.QtGui import QColor

    puzzle = next(puzzle for puzzle in built_in_puzzles() if puzzle.is_colored)
    session = GameSession(puzzle)
    session.fill_cell(0, 0, color_id=2)
    preview = PuzzlePreview(puzzle, cells=session.cells)
    assert preview.image.pixelColor(0, 0) == QColor(puzzle.palette[1])
    assert preview.image.pixelColor(1, 0) == BOARD
    preview.close()


def test_resume_collections_album_and_next_puzzle(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    settings = QSettings(str(tmp_path / "phase23.ini"), QSettings.Format.IniFormat)
    settings.setValue("appearance/reduce_motion", True)
    window = MainWindow(library, manager, settings=settings)
    window.show()
    first = library.get("ilk-adim-01")
    session = GameSession(first)
    session.fill_cell(2, 0)
    manager.save(session)
    window.collection.refresh()
    window.open_puzzle(first.id)
    assert window.game_screen.session.cell_at(2, 0).state is CellState.FILLED
    game = window.game_screen
    for y, row in enumerate(first.solution):
        for x, color in enumerate(row):
            if color:
                game.session.fill_cell(x, y, color)
    game.board.refresh_session()
    assert game.completion_dialog is not None
    assert game.reveal_animation is None
    next_id = window._next_puzzle_id(first.id)
    game.next_button.click()
    assert window.game_screen.session.puzzle.id == next_id
    assert manager.load(first).completed
    window.game_screen.return_to_library()
    screen = window.collection
    screen.open_album(None)
    card = screen.card_for(first.id)
    assert card.entry.status is PuzzleStatus.COMPLETED
    assert card.title_label.text() == first.title
    window.close()
    database.close()


def test_no_next_when_catalog_completed_and_reveal_animation(app, tmp_path):
    from pixel_nonograms.ui.game_screen import GameScreen
    from pixel_nonograms.ui.reveal import REVEAL_DURATION_MS

    database, manager, library = build_library(tmp_path)
    settings = QSettings(str(tmp_path / "animation.ini"), QSettings.Format.IniFormat)
    first = library.get("ilk-adim-01")
    tiny_library = PuzzleLibrary((first,), manager, database)
    window = MainWindow(tiny_library, manager, settings=settings)
    assert window._next_puzzle_id(first.id) is None
    screen = GameScreen(GameSession(first), settings=settings)
    screen._show_completion(False, False)
    assert screen.reveal_animation is not None
    assert screen.reveal_animation.duration() == REVEAL_DURATION_MS
    assert not screen.next_button.isVisible()
    screen.completion_dialog.accept()
    screen.close()
    window.close()
    database.close()


def test_in_progress_category_lists_only_started_puzzles(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    puzzle = library.get("ilk-adim-01")
    session = GameSession(puzzle)
    session.fill_cell(2, 0)
    manager.save(session)
    screen = CollectionScreen(library)
    screen.open_album(None)
    screen.select_category("Devam eden")
    assert [c.entry.puzzle.id for c in screen.cards] == [puzzle.id]
    screen.close()
    database.close()


def test_refresh_reuses_unchanged_cards(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    screen = CollectionScreen(library)
    screen.open_album(None)
    before = list(screen.cards)
    session = GameSession(before[0].entry.puzzle)
    session.fill_cell(0, 0)
    manager.save(session)
    screen.refresh()
    assert screen.cards[0] is not before[0]
    assert screen.cards[1:] == before[1:]
    screen.close()
    database.close()


def test_gallery_home_shows_albums_and_continue_row(app, tmp_path):
    from pixel_nonograms.services.albums import ALBUMS, album_for

    database, manager, library = build_library(tmp_path)
    puzzle = library.get("kalp-10-01")
    session = GameSession(puzzle)
    session.fill_cell(1, 0)
    manager.save(session)
    screen = CollectionScreen(library)
    assert not screen.browsing
    assert [tile.entry.puzzle.id for tile in screen.continue_tiles] == [puzzle.id]
    titles = [card.title_label.text() for card in screen.album_cards]
    assert titles[0] == "Tüm bulmacalar"
    assert "Sergim" not in titles  # nothing completed yet
    album_totals = {card.album_id: card.total for card in screen.album_cards[1:]}
    assert sum(album_totals.values()) == len(library.puzzles)
    assert set(album_totals) <= {album.id for album in ALBUMS}
    screen.open_album("classics")
    assert screen.browsing
    assert screen.visible_entries
    assert all(album_for(e.puzzle) == "classics" for e in screen.visible_entries)
    assert screen.album_title_label.text() == "Klasikler"
    screen.category_buttons["Renkli"].click()
    assert all(
        album_for(e.puzzle) == "classics" and e.puzzle.is_colored for e in screen.visible_entries
    )
    screen.gallery_button.click()
    assert not screen.browsing
    screen.close()
    database.close()


def test_my_gallery_lists_completed_pictures(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    puzzle = library.get("ilk-adim-01")
    session = GameSession(puzzle)
    for y, row in enumerate(puzzle.solution):
        for x, color in enumerate(row):
            if color:
                session.fill_cell(x, y)
    manager.save(session)
    screen = CollectionScreen(library)
    gallery = next(c for c in screen.album_cards if c.title_label.text() == "Sergim")
    assert gallery.completed_count == gallery.total == 1
    assert len(gallery.cover.pictures) == 1
    gallery.open_requested.emit(None)
    assert screen.category == "Tamamlanan"
    assert [e.puzzle.id for e in screen.visible_entries] == [puzzle.id]
    screen.close()
    database.close()


def test_next_puzzle_stays_in_same_album(app, tmp_path):
    from pixel_nonograms.services.albums import album_for

    database, manager, library = build_library(tmp_path)
    window = MainWindow(library, manager)
    first = next(p for p in library.puzzles if p.id.startswith("extended-"))
    assert album_for(library.get(window._next_puzzle_id(first.id))) == album_for(first)
    window.close()
    database.close()


def test_album_rows_do_not_overlap_after_rebuild(app, tmp_path):
    database, manager, library = build_library(tmp_path)
    settings = QSettings(str(tmp_path / "rows.ini"), QSettings.Format.IniFormat)
    window = MainWindow(library, manager, settings=settings)
    window.resize(1400, 950)
    window.show()
    app.processEvents()
    screen = window.collection
    window.set_language("en")
    window.set_language("tr")
    screen.refresh()
    app.processEvents()
    tops = sorted({card.geometry().y() for card in screen.album_cards})
    assert len(tops) > 1
    height = screen.album_cards[0].height()
    assert all(b - a >= height for a, b in zip(tops, tops[1:]))
    window.close()
    database.close()


def test_gallery_shows_daily_puzzle(app, tmp_path):
    from datetime import date

    from pixel_nonograms.services.daily import daily_puzzle_id

    database, manager, library = build_library(tmp_path)
    screen = CollectionScreen(library)
    expected = daily_puzzle_id(library.puzzles, date.today())
    assert screen.daily_tile is not None
    assert screen.daily_tile.entry.puzzle.id == expected
    assert screen.streak_label.text() == ""
    screen.close()
    database.close()
