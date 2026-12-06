"""Palette bar counts, colour shortcuts, completion reveal and picture export."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from pixel_nonograms.core import GameSession
from pixel_nonograms.services import built_in_puzzles
from pixel_nonograms.ui.game_screen import GameScreen
from pixel_nonograms.ui.palette_bar import format_duration, required_counts
from pixel_nonograms.ui.reveal import RevealPicture, export_picture


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(scope="module")
def colored():
    return next(p for p in built_in_puzzles() if p.is_colored and len(p.palette) >= 3)


def test_required_counts_match_solution(colored):
    counts = required_counts(colored)
    assert sum(counts.values()) == sum(bool(c) for row in colored.solution for c in row)
    assert set(counts) == set(range(1, len(colored.palette) + 1))


def test_palette_bar_tracks_remaining_cells_and_overpaint(app, tmp_path, colored):
    settings = QSettings(str(tmp_path / "p.ini"), QSettings.Format.IniFormat)
    screen = GameScreen(GameSession(colored), settings=settings)
    bar = screen.palette_bar
    required = required_counts(colored)
    assert bar.buttons[1].remaining == required[1]
    x, y = next(
        (x, y) for y, row in enumerate(colored.solution) for x, c in enumerate(row) if c == 1
    )
    screen.session.fill_cell(x, y, 1)
    screen.board.refresh_session()
    screen.board.session_changed.emit()
    assert bar.buttons[1].remaining == required[1] - 1
    # Painting wrong cells is counted too, so the bar never confirms correctness.
    blank = [
        (x, y) for y, row in enumerate(colored.solution) for x, c in enumerate(row) if not c
    ]
    for bx, by in blank[: required[2] + 1]:
        screen.session.fill_cell(bx, by, 2)
    screen.board.session_changed.emit()
    assert bar.buttons[2].remaining == -1
    assert not bar.buttons[2].done
    screen.close()


def test_number_keys_and_swatches_select_colour(app, tmp_path, colored):
    settings = QSettings(str(tmp_path / "k.ini"), QSettings.Format.IniFormat)
    screen = GameScreen(GameSession(colored), settings=settings)
    screen.show()
    screen.activateWindow()
    assert QTest.qWaitForWindowActive(screen)
    screen.board.setFocus()
    QTest.keyClick(screen.board, Qt.Key.Key_3)
    assert screen.board.color_id == 3
    assert screen.palette_bar.buttons[3].isChecked()
    screen.palette_bar.buttons[2].click()
    assert screen.board.color_id == 2
    assert not screen.palette_bar.buttons[3].isChecked()
    screen.close()


def test_reveal_sweeps_from_corner(app, colored):
    reveal = RevealPicture(colored)
    reveal.progress = 0.0
    assert reveal.cell_scale(0, 0) == 0
    reveal.progress = 0.1
    assert reveal.cell_scale(0, 0) > 0
    assert reveal.cell_scale(colored.width - 1, colored.height - 1) == 0
    reveal.progress = 1.0
    assert reveal.cell_scale(colored.width - 1, colored.height - 1) == pytest.approx(1)
    reveal.close()


def test_export_picture_writes_scaled_png(app, tmp_path, colored):
    path = tmp_path / "picture.png"
    assert export_picture(colored, path, cell_size=4)
    image = QImage(str(path))
    assert (image.width(), image.height()) == (colored.width * 4, colored.height * 4)
    x, y = next(
        (x, y) for y, row in enumerate(colored.solution) for x, c in enumerate(row) if c
    )
    color = colored.solution[y][x]
    assert image.pixelColor(x * 4 + 1, y * 4 + 1).name().upper() == colored.palette[color - 1].upper()


def test_format_duration():
    assert format_duration(65) == "01:05"
    assert format_duration(3725) == "1:02:05"
