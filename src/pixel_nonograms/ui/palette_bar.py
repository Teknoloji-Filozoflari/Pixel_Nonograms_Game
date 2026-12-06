"""Numbered colour swatches under the board, in the style of picture-colouring apps.

Each swatch shows how many cells of that colour are still to be painted. The totals come
from the clues (every clue block of a colour adds its length), so they reveal nothing the
puzzle does not already state; player fills are counted whether or not they are correct.
"""

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QWidget

from pixel_nonograms.core import CellMark, CellState, Puzzle
from pixel_nonograms.i18n import tr

from .theme import contrasting_ink, set_theme_style, theme_color


def required_counts(puzzle: Puzzle) -> dict[int, int]:
    counts = {index: 0 for index in range(1, len(puzzle.palette) + 1)}
    for row in puzzle.solution:
        for color in row:
            if color:
                counts[color] += 1
    return counts


def painted_counts(puzzle: Puzzle, cells: tuple[tuple[CellMark, ...], ...]) -> dict[int, int]:
    counts = {index: 0 for index in range(1, len(puzzle.palette) + 1)}
    for row in cells:
        for mark in row:
            if mark.state is CellState.FILLED and mark.color_id in counts:
                counts[mark.color_id] += 1
    return counts


class SwatchButton(QPushButton):
    """A large colour chip: number in the middle, remaining count or a tick below."""

    def __init__(self, index: int, color: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.index = index
        self.color = QColor(color)
        self.remaining = 0
        self.done = False
        self.setCheckable(True)
        self.setFixedSize(QSize(58, 66))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(tr(f"Doldurma rengi {index}"))

    def set_remaining(self, remaining: int) -> None:
        self.remaining = remaining
        self.done = remaining == 0
        self.setToolTip(tr("Bu renk tamam" if self.done else f"Kalan hücre: {max(0, remaining)}"))
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        chip = QRectF(4, 3, self.width() - 8, self.width() - 8)
        if self.isChecked():
            painter.setPen(QPen(theme_color(self, "teal"), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(chip.adjusted(-2.5, -2.5, 2.5, 2.5), 12, 12)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self.color.lighter(115) if self.done else self.color)
        painter.drawRoundedRect(chip, 10, 10)
        ink = contrasting_ink(self.color)
        painter.setPen(ink)
        font = QFont(self.font())
        font.setPixelSize(20)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(chip, Qt.AlignmentFlag.AlignCenter, "✓" if self.done else str(self.index))
        font.setPixelSize(11)
        font.setBold(False)
        painter.setFont(font)
        painter.setPen(theme_color(self, "danger" if self.remaining < 0 else "muted"))
        label = QRectF(0, chip.bottom() + 1, self.width(), self.height() - chip.bottom() - 1)
        text = f"+{-self.remaining}" if self.remaining < 0 else str(self.remaining)
        painter.drawText(label, Qt.AlignmentFlag.AlignCenter, text)
        painter.end()


class PaletteBar(QFrame):
    """Swatches, a painted-cells progress bar and the play timer."""

    color_selected = Signal(int)

    def __init__(self, puzzle: Puzzle, elapsed=None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.puzzle = puzzle
        self.required = required_counts(puzzle)
        self._elapsed = elapsed
        self.setObjectName("palette_bar")
        set_theme_style(self, """
            QFrame#palette_bar { background: $panel; border: 1px solid $border;
                border-radius: 12px; }
            QFrame#palette_bar QLabel { background: transparent; color: $muted;
                font-weight: 700; }
            QFrame#palette_bar QPushButton { background: transparent; border: none; }
        """)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 6)
        self.setFixedHeight(66 + 14)
        layout.setSpacing(6)
        self.buttons: dict[int, SwatchButton] = {}
        for index, color in enumerate(puzzle.palette, 1):
            button = SwatchButton(index, color, self)
            button.clicked.connect(lambda _checked=False, value=index: self.color_selected.emit(value))
            layout.addWidget(button)
            self.buttons[index] = button
        layout.addStretch(1)
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedSize(180, 8)
        self.progress.setRange(0, max(1, sum(self.required.values())))
        set_theme_style(self.progress, """
            QProgressBar { background: $well; border: none; border-radius: 4px; }
            QProgressBar::chunk { background: $teal; border-radius: 4px; }
        """)
        layout.addWidget(self.progress)
        self.percent_label = QLabel()
        self.percent_label.setFixedWidth(44)
        layout.addWidget(self.percent_label)
        self.time_label = QLabel()
        self.time_label.setToolTip(tr("Oyun süresi"))
        layout.addWidget(self.time_label)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._refresh_time)
        if elapsed is not None:
            self._timer.start()
        self.set_current(1)
        self._refresh_time()

    def set_current(self, color_id: int) -> None:
        for index, button in self.buttons.items():
            button.setChecked(index == color_id)

    def update_counts(self, cells) -> None:
        painted = painted_counts(self.puzzle, cells)
        progress = 0
        for index, button in self.buttons.items():
            button.set_remaining(self.required[index] - painted[index])
            progress += min(painted[index], self.required[index])
        self.progress.setValue(progress)
        total = max(1, sum(self.required.values()))
        self.percent_label.setText(f"{round(100 * progress / total)}%")

    def _refresh_time(self) -> None:
        if self._elapsed is None:
            self.time_label.hide()
            return
        self.time_label.setText(format_duration(self._elapsed()))

    def stop_timer(self) -> None:
        self._timer.stop()
        self._refresh_time()


def format_duration(seconds: float) -> str:
    seconds = int(max(0, seconds))
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"
