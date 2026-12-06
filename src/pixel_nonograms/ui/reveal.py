"""Completion reveal: the finished picture appears as a diagonal wave of popping cells."""

from pathlib import Path

from PySide6.QtCore import Property, QEasingCurve, QPropertyAnimation, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from pixel_nonograms.core import Puzzle

from .theme import theme_color

REVEAL_DURATION_MS = 1400
# Fraction of the sweep over which one cell grows from a dot to its full size.
_POP_WIDTH = 0.18


def picture_image(
    puzzle: Puzzle,
    cell_size: int = 1,
    background: QColor | None = None,
    ink: QColor | None = None,
) -> QImage:
    """Render the solution; transparent background unless a colour is given."""
    image = QImage(
        puzzle.width * cell_size, puzzle.height * cell_size, QImage.Format.Format_ARGB32
    )
    image.fill(background if background is not None else QColor(0, 0, 0, 0))
    painter = QPainter(image)
    ink = ink if ink is not None else QColor("#29343B")
    for y, row in enumerate(puzzle.solution):
        for x, color in enumerate(row):
            if color:
                fill = QColor(puzzle.palette[color - 1]) if puzzle.is_colored else ink
                painter.fillRect(x * cell_size, y * cell_size, cell_size, cell_size, fill)
    painter.end()
    return image


def export_picture(puzzle: Puzzle, path: str | Path, cell_size: int = 24) -> bool:
    """Save the finished picture as a crisp PNG with a white background."""
    return picture_image(puzzle, cell_size, QColor("#FFFFFF")).save(str(path), "PNG")


class RevealPicture(QWidget):
    """Paints the solution up to `progress`; cells near the wave front pop into place."""

    def __init__(self, puzzle: Puzzle, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.puzzle = puzzle
        self._progress = 1.0
        self.animation: QPropertyAnimation | None = None
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hidden = False
        self.setAccessibleName("Tamamlanan resim")
        self.image = picture_image(
            puzzle, background=theme_color(self, "board"), ink=theme_color(self, "ink")
        )

    def _get_progress(self) -> float:
        return self._progress

    def _set_progress(self, value: float) -> None:
        self._progress = max(0.0, min(1.0, float(value)))
        self.update()

    progress = Property(float, _get_progress, _set_progress)

    def play(self, duration_ms: int = REVEAL_DURATION_MS) -> QPropertyAnimation:
        self._set_progress(0.0)
        self.animation = QPropertyAnimation(self, b"progress", self)
        self.animation.setDuration(duration_ms)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.start()
        return self.animation

    def cell_scale(self, x: int, y: int) -> float:
        """0 = hidden, 1 = fully shown; the sweep runs from the top-left corner."""
        span = max(1, self.puzzle.width + self.puzzle.height - 2)
        start = (x + y) / span * (1.0 - _POP_WIDTH)
        return max(0.0, min(1.0, (self._progress - start) / _POP_WIDTH))

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        outer = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QPen(theme_color(self, "border"), 1.5))
        painter.setBrush(theme_color(self, "board"))
        painter.drawRoundedRect(outer, 10, 10)
        puzzle = self.puzzle
        cell = min((outer.width() - 20) / puzzle.width, (outer.height() - 20) / puzzle.height)
        left = outer.center().x() - cell * puzzle.width / 2
        top = outer.center().y() - cell * puzzle.height / 2
        ink = theme_color(self, "ink")
        painter.setPen(Qt.PenStyle.NoPen)
        for y, row in enumerate(puzzle.solution):
            for x, color in enumerate(row):
                if not color:
                    continue
                scale = self.cell_scale(x, y)
                if scale <= 0:
                    continue
                # A short overshoot makes each cell "pop" before settling.
                size = cell * (scale + 0.5 * scale * (1 - scale))
                cx, cy = left + (x + 0.5) * cell, top + (y + 0.5) * cell
                fill = QColor(puzzle.palette[color - 1]) if puzzle.is_colored else ink
                painter.setBrush(fill)
                painter.drawRect(QRectF(cx - size / 2, cy - size / 2, size, size))
        painter.end()
