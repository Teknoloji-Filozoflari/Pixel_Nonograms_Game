"""Themes, board colours and fonts for the Pixel game family."""

from dataclasses import dataclass
from string import Template

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPalette, QPen
from PySide6.QtWidgets import QWidget

from pixel_nonograms.core import CellMark, CellState, Puzzle
from pixel_nonograms.i18n import tr


@dataclass(frozen=True)
class Theme:
    name: str
    label: str
    colors: dict[str, str]


BOARD_PRESETS = {
    "white": ("Beyaz", {
        "board": "#FFFFFF", "clue": "#EDF1F2", "ink": "#29343B",
        "grid": "#D5DDE0", "grid_major": "#8999A1", "cross": "#73838B", "note": "#FFFFFF",
    }),
    "cream": ("Krem", {
        "board": "#FBF6EA", "clue": "#F1E9D6", "ink": "#3A3128",
        "grid": "#E2D8C2", "grid_major": "#A8987A", "cross": "#8C7C62", "note": "#FBF6EA",
    }),
    "mist": ("Açık gri", {
        "board": "#EEF1F4", "clue": "#E1E6EB", "ink": "#232B33",
        "grid": "#CBD3DB", "grid_major": "#7F8C99", "cross": "#6B7884", "note": "#EEF1F4",
    }),
    "mint": ("Nane", {
        "board": "#F2FAF6", "clue": "#E1F1E9", "ink": "#21352D",
        "grid": "#C9E2D6", "grid_major": "#7FA595", "cross": "#6A8C7E", "note": "#F2FAF6",
    }),
}
BOARD_COLORS = dict(BOARD_PRESETS["white"][1])

_NIGHT = {
    "paper": "#23272E", "panel": "#2D333B", "text": "#E6E6E6",
    "muted": "#AEB9C4", "accent": "#F3946F", "primary": "#F06C3B",
    "primary_hover": "#FF8658", "on_primary": "#171D25",
    "border": "#48505B", "button": "#343B45", "hover": "#414B58",
    "selected": "#315B51", "selected_text": "#DCFFF0", "teal": "#8BC9B5",
    "well": "#1C2229", "disabled": "#2B3038", "disabled_text": "#87929F",
    "on_accent": "#171D25", "danger": "#FF98A5", "hint": "#E7BD78",
}

THEMES = {
    "night": Theme("night", "Gece", {**BOARD_COLORS, **_NIGHT}),
    "ocean": Theme("ocean", "Okyanus", {**BOARD_COLORS, **_NIGHT,
        "paper": "#1B2433", "panel": "#243049", "text": "#E4ECF7", "muted": "#A7B6CC",
        "accent": "#6FB7F3", "primary": "#3D8FE0", "primary_hover": "#5AA6F0",
        "border": "#3A4A66", "button": "#2B3955", "hover": "#364769",
        "selected": "#2E5A73", "selected_text": "#DDF3FF", "teal": "#7FD1C7",
        "well": "#141C29", "disabled": "#222C3D", "disabled_text": "#8494AC"}),
    "forest": Theme("forest", "Orman", {**BOARD_COLORS, **_NIGHT,
        "paper": "#1D2620", "panel": "#26322A", "text": "#E5EEE6", "muted": "#A9BCAE",
        "accent": "#E8C468", "primary": "#D9A93A", "primary_hover": "#EBBD52",
        "border": "#3D4E42", "button": "#2D3B31", "hover": "#38493C",
        "selected": "#3D6248", "selected_text": "#E3FFE9", "teal": "#93D1A2",
        "well": "#161E19", "disabled": "#243028", "disabled_text": "#8A9C8F"}),
    "plum": Theme("plum", "Mürdüm", {**BOARD_COLORS, **_NIGHT,
        "paper": "#251E2C", "panel": "#30273A", "text": "#EEE6F2", "muted": "#BCAEC6",
        "accent": "#F08DB8", "primary": "#D9558F", "primary_hover": "#E870A5",
        "border": "#4C3F59", "button": "#382D44", "hover": "#453753",
        "selected": "#5A3A63", "selected_text": "#FFE3F6", "teal": "#B9A3E8",
        "well": "#1C1622", "disabled": "#2C2433", "disabled_text": "#968AA2"}),
}

FONT_SCALES = {"normal": ("Normal", 1.0), "large": ("Büyük", 1.15), "xlarge": ("Çok büyük", 1.3)}
DEFAULT_FONT = "Segoe UI"
# Offered font families; only the ones installed on this computer are listed.
FONT_CHOICES = ("Segoe UI", "Verdana", "Tahoma", "Trebuchet MS", "Georgia", "Arial",
                "DejaVu Sans", "Noto Sans", "Ubuntu", "Cantarell", "Comic Sans MS")

_appearance = {"theme": "night", "board": "white", "font_family": DEFAULT_FONT,
               "font_scale": "normal"}


def current_theme_name() -> str:
    return _appearance["theme"]


def appearance() -> dict[str, str]:
    return dict(_appearance)


def configure_appearance(theme: str | None = None, board: str | None = None,
                         font_family: str | None = None, font_scale: str | None = None) -> None:
    """Set the appearance used by every themed widget; unknown values fall back."""
    if theme is not None:
        _appearance["theme"] = theme if theme in THEMES else "night"
    if board is not None:
        _appearance["board"] = board if board in BOARD_PRESETS else "white"
        for item in THEMES.values():
            item.colors.update(BOARD_PRESETS[_appearance["board"]][1])
    if font_family is not None:
        _appearance["font_family"] = font_family.strip() or DEFAULT_FONT
    if font_scale is not None:
        _appearance["font_scale"] = font_scale if font_scale in FONT_SCALES else "normal"


def font_family() -> str:
    return _appearance["font_family"]


def font_scale() -> float:
    return FONT_SCALES[_appearance["font_scale"]][1]


def ui_font(pixel_size: int | None = None, bold: bool = False):
    from PySide6.QtGui import QFont

    font = QFont(font_family())
    if pixel_size is not None:
        font.setPixelSize(max(1, round(pixel_size * font_scale())))
    font.setBold(bold)
    return font


def _apply_fonts(style: str) -> str:
    import re

    family = font_family().replace("'", "")
    style = style.replace(f"'{DEFAULT_FONT}'", f"'{family}'")
    scale = font_scale()
    if scale == 1.0:
        return style
    return re.sub(r"font-size:\s*(\d+)px",
                  lambda m: f"font-size: {round(int(m.group(1)) * scale)}px", style)


CONTROL_STYLE = """
QWidget { font-family: 'Segoe UI'; font-size: 13px; }
QMainWindow, QStackedWidget, QDialog { background: $paper; color: $text; }
QLabel { background: transparent; color: $text; }
QCheckBox, QRadioButton { color: $text; }
QPushButton, QToolButton { background: $button; color: $text;
    border: 1px solid $border; border-radius: 7px; padding: 8px 12px; }
QPushButton:hover, QToolButton:hover { background: $hover; }
QPushButton:focus, QToolButton:focus, QComboBox:focus, QLineEdit:focus {
    border: 1px solid $accent; }
QPushButton:disabled, QToolButton:disabled { background: $disabled; color: $disabled_text; }
QLineEdit, QComboBox, QSpinBox { background: $well; color: $text;
    border: 1px solid $border; border-radius: 6px; padding: 6px; }
QComboBox QAbstractItemView { background: $panel; color: $text;
    selection-background-color: $selected; selection-color: $selected_text; }
QToolTip { background: $panel; color: $text; border: 1px solid $border; padding: 6px; }
"""


def theme_for(widget: QWidget) -> Theme:
    current = widget
    while current is not None:
        name = current.property("theme_name")
        if name in THEMES:
            return THEMES[name]
        current = current.parentWidget()
    return THEMES[current_theme_name()]


def theme_color(widget: QWidget, role: str) -> QColor:
    return QColor(theme_for(widget).colors[role])


def contrasting_ink(background: QColor) -> QColor:
    """Choose black or white text by relative luminance, including midtone colors."""
    channels = (background.redF(), background.greenF(), background.blueF())
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    luminance = sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    return QColor("#000000" if luminance > 0.179 else "#FFFFFF")


def set_theme_style(widget: QWidget, template: str) -> None:
    widget._theme_style = template
    widget.setStyleSheet(_apply_fonts(Template(template).substitute(theme_for(widget).colors)))


def apply_theme(root: QWidget, name: str | None = None) -> None:
    if name is None:
        name = current_theme_name()
    if name not in THEMES:
        name = "night"
    root.setProperty("theme_name", name)
    palette = root.palette()
    for role, key in (
        (QPalette.ColorRole.Window, "paper"),
        (QPalette.ColorRole.WindowText, "text"),
        (QPalette.ColorRole.Base, "button"),
        (QPalette.ColorRole.Text, "text"),
        (QPalette.ColorRole.Button, "button"),
        (QPalette.ColorRole.ButtonText, "text"),
        (QPalette.ColorRole.Highlight, "accent"),
        (QPalette.ColorRole.HighlightedText, "on_accent"),
    ):
        palette.setColor(role, QColor(THEMES[name].colors[key]))
    root.setPalette(palette)
    widgets = [root, *root.findChildren(QWidget)]
    for widget in widgets:
        if widget.property("theme_name") is not None:
            widget.setProperty("theme_name", name)
    for widget in widgets:
        widget.setPalette(palette)
        template = getattr(widget, "_theme_style", None)
        if template is not None:
            set_theme_style(widget, template)
        icon_name = widget.property("theme_icon")
        if icon_name:
            from .tool_icons import tool_icon

            widget.setIcon(tool_icon(icon_name, theme_for(widget)))
        refresh = getattr(widget, "refresh_theme", None)
        if refresh is not None:
            refresh()
        QWidget.update(widget)


# Backwards-compatible night palette for callers that use a standalone preview.
PAPER = QColor(THEMES["night"].colors["paper"])
INK = QColor(THEMES["night"].colors["ink"])
CLUE = QColor(THEMES["night"].colors["clue"])
GOLD = QColor(THEMES["night"].colors["accent"])
BOARD = QColor(THEMES["night"].colors["board"])
TEXT = QColor(THEMES["night"].colors["text"])


def paint_wallpaper(painter: QPainter, widget: QWidget) -> None:
    painter.fillRect(widget.rect(), theme_color(widget, "paper"))


class PuzzlePreview(QWidget):
    """Show player marks by default; expose the answer only after completion."""

    def __init__(
        self,
        puzzle: Puzzle,
        parent: QWidget | None = None,
        *,
        revealed: bool = False,
        cells: tuple[tuple[CellMark, ...], ...] | None = None,
    ) -> None:
        super().__init__(parent)
        self.puzzle = puzzle
        self.hidden = not revealed and cells is None
        self.setAccessibleName(
            tr("Tamamlanan resim"
            if revealed
            else "Gizli resim"
            if self.hidden
            else "Kaydedilmiş hamleler")
        )
        self.setMinimumSize(88, 88)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        pixels = ()
        if revealed:
            pixels = puzzle.solution
        elif cells is not None:
            pixels = tuple(
                tuple(mark.color_id if mark.state is CellState.FILLED else 0 for mark in row)
                for row in cells
            )
        self._pixels = pixels
        self.refresh_theme()

    def refresh_theme(self) -> None:
        puzzle = self.puzzle
        self.image = QImage(puzzle.width, puzzle.height, QImage.Format.Format_RGB32)
        self.image.fill(theme_color(self, "board"))
        for y, row in enumerate(self._pixels):
            for x, color_id in enumerate(row):
                if color_id:
                    color = (
                        QColor(puzzle.palette[color_id - 1])
                        if puzzle.is_colored
                        else theme_color(self, "ink")
                    )
                    self.image.setPixelColor(x, y, color)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(theme_color(self, "well" if self.hidden else "board"))
        painter.setPen(QPen(theme_color(self, "border"), 1.5))
        outer = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.drawRoundedRect(outer, 7, 7)
        side = min(outer.width(), outer.height()) - 12
        target = QRectF(
            outer.center().x() - side / 2,
            outer.center().y() - side / 2,
            side,
            side,
        )
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        if self.hidden:
            painter.setPen(QPen(theme_color(self, "border"), 0.6))
            for index in range(1, 5):
                step = side * index / 5
                painter.drawLine(
                    target.left() + step, target.top(), target.left() + step, target.bottom()
                )
                painter.drawLine(
                    target.left(), target.top() + step, target.right(), target.top() + step
                )
            font = painter.font()
            font.setPixelSize(int(side * 0.5))
            painter.setFont(font)
            painter.setPen(theme_color(self, "accent"))
            painter.drawText(target, Qt.AlignmentFlag.AlignCenter, tr("?"))
        else:
            painter.drawImage(target, self.image)
        painter.end()
