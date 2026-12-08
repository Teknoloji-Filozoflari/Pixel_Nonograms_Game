"""Offline puzzle browser with filters, sorting, and favorite cards."""

from dataclasses import replace
from datetime import date

from PySide6.QtCore import QRectF, QSettings, QSize, Qt, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from pixel_nonograms.core import Puzzle
from pixel_nonograms.i18n import tr
from pixel_nonograms.services.albums import ALBUM_IDS, ALBUMS, album_for, album_title
from pixel_nonograms.services.daily import completion_streak, daily_puzzle_id
from pixel_nonograms.services.inventory import ITEM_NAMES
from pixel_nonograms.services.puzzle_library import (
    DIFFICULTY_LABELS,
    PuzzleEntry,
    PuzzleLibrary,
    PuzzleQuery,
    PuzzleStatus,
)

from .branding import logo_pixmap
from .language_picker import LanguagePicker
from .progression import ProgressionDialog, progression_summary
from .theme import (
    PuzzlePreview,
    apply_theme,
    current_theme_name,
    paint_wallpaper,
    set_theme_style,
    theme_color,
    theme_for,
)
from .tool_icons import tool_icon

LIBRARY_CATEGORIES = (
    "Tümü", "Devam eden", "Favoriler", "Tamamlanan", "Kolay", "Orta", "Zor", "Uzman", "Renkli"
)
CONTINUE_LIMIT = 6
# Cards are built in pages while the player scrolls; building all 1,000 at once froze the UI.
CARD_BATCH = 48


class PuzzleCard(QFrame):
    open_requested = Signal(str)
    favorite_changed = Signal(str, bool)

    def __init__(
        self, entry: PuzzleEntry, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.entry = entry
        puzzle = entry.puzzle
        self.setObjectName("puzzle_card")
        self.setFixedHeight(256)
        set_theme_style(
            self,
            """
            QFrame#puzzle_card { background: $panel; border: 1px solid $border;
                border-radius: 12px; }
            QFrame#puzzle_card:hover { border-color: $teal; }
            QFrame#puzzle_card QLabel { border: none; background: transparent;
                color: $text; }
            QFrame#puzzle_card QPushButton { background: $accent; color: $on_accent;
                border: 1px solid $accent; border-radius: 7px; padding: 9px 14px;
                font-weight: 700; }
            QFrame#puzzle_card QPushButton:hover { background: $accent; }
        """,
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(7)

        revealed = entry.status is PuzzleStatus.COMPLETED
        self.preview = PuzzlePreview(
            puzzle,
            self,
            revealed=revealed,
            cells=entry.preview_cells if entry.status is PuzzleStatus.IN_PROGRESS else None,
        )
        self.preview.setFixedSize(96, 96)
        layout.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)

        heading = QHBoxLayout()
        self.title_label = QLabel(tr(puzzle.title))
        self.title_label.setToolTip(tr(puzzle.title))
        self.title_label.setWordWrap(True)
        set_theme_style(self.title_label, "font-size: 13px; font-weight: 600;")
        heading.addWidget(self.title_label, 1)
        self.favorite_button = QToolButton()
        self.favorite_button.setCheckable(True)
        self.favorite_button.setChecked(entry.favorite)
        self.favorite_button.setText(tr("★" if entry.favorite else "☆"))
        set_theme_style(
            self.favorite_button,
            "color: $accent; background: transparent; font-size: 22px; border: none;",
        )
        self.favorite_button.setToolTip(
            tr("Favorilerden çıkar" if entry.favorite else "Favorilere ekle")
        )
        self.favorite_button.clicked.connect(self._favorite_clicked)
        heading.addWidget(self.favorite_button)
        layout.addLayout(heading)

        details = QLabel(
            tr(f"{puzzle.width} × {puzzle.height}   ·   "
            f"{DIFFICULTY_LABELS[puzzle.difficulty]}"
            + ("   ·   Renkli" if puzzle.is_colored else ""))
        )
        set_theme_style(details, "color: $muted; font-weight: 600;")
        layout.addWidget(details)
        if puzzle.reward_item_id is not None:
            reward_text = (
                f"Ödül alındı: {ITEM_NAMES[puzzle.reward_item_id]}"
                if entry.reward_claimed
                else f"İlk tamamlama ödülü: {ITEM_NAMES[puzzle.reward_item_id]}"
            )
            self.reward_label = QLabel(tr("✓ ◇" if entry.reward_claimed else "◇ +1"))
            self.reward_label.setToolTip(tr(reward_text))
            set_theme_style(self.reward_label, "color: $teal;")
            layout.addWidget(self.reward_label)
        self.progress_label = QLabel(tr("!" if entry.status is PuzzleStatus.ERROR else "✓" if revealed else f"{round(entry.progress)}%" if entry.progress else ""))
        self.progress_label.setToolTip(tr(self._progress_text(entry)))
        self.progress_label.hide()
        self.setToolTip(tr(self._progress_text(entry)))
        progress_bar = QProgressBar()
        progress_bar.setRange(0, 100)
        progress_bar.setValue(round(entry.progress))
        progress_bar.setTextVisible(False)
        progress_bar.setFixedHeight(3)
        set_theme_style(
            progress_bar,
            """
            QProgressBar { background: $well; border: none; border-radius: 4px; }
            QProgressBar::chunk { background: $accent; border-radius: 4px; }
        """,
        )
        layout.addWidget(progress_bar)

        self.open_button = QPushButton(tr("↻" if revealed else "▶"))
        self.open_button.setToolTip(tr("Yeniden aç" if revealed else "Bulmacayı aç"))
        self.open_button.setAccessibleName(tr("Bulmacayı aç"))
        self.open_button.setFixedHeight(36)
        set_theme_style(self.open_button, """
            QPushButton { background: $primary; color: $on_primary; padding: 0;
                min-height: 34px; font-size: 20px; border: none; border-radius: 7px; }
            QPushButton:hover { background: $primary_hover; }
            QPushButton:disabled { background: $disabled; color: $disabled_text; }
        """)
        self.open_button.setEnabled(entry.status is not PuzzleStatus.ERROR)
        self.open_button.clicked.connect(lambda: self.open_requested.emit(puzzle.id))
        layout.addWidget(self.open_button)
        apply_theme(self, theme_for(self).name)

    @staticmethod
    def _progress_text(entry: PuzzleEntry) -> str:
        if entry.status is PuzzleStatus.ERROR:
            return f"Kayıt hatası: {entry.error}"
        if entry.status is PuzzleStatus.COMPLETED:
            return "Tamamlandı"
        if entry.status is PuzzleStatus.UNSTARTED:
            return "Başlanmamış"
        return "Devam ediyor"

    def _favorite_clicked(self, checked: bool) -> None:
        self.favorite_button.setText(tr("★" if checked else "☆"))
        self.favorite_button.setToolTip(tr("Favorilerden çıkar" if checked else "Favorilere ekle"))
        self.favorite_changed.emit(self.entry.puzzle.id, checked)


class AlbumCover(QWidget):
    """Sticker-album cover: completed pictures fill slots, empty slots stay outlined."""

    SLOTS = 4

    def __init__(self, completed: tuple[Puzzle, ...], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFixedHeight(132)
        self.pictures = tuple(
            PuzzlePreview(puzzle, revealed=True).image for puzzle in completed[: self.SLOTS]
        )

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        outer = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QPen(theme_color(self, "border"), 1.2))
        painter.setBrush(theme_color(self, "well"))
        painter.drawRoundedRect(outer, 9, 9)
        gap = 8.0
        side = min((outer.width() - gap * 5) / 4, outer.height() - gap * 2)
        left = outer.center().x() - (side * 4 + gap * 3) / 2
        top = outer.center().y() - side / 2
        for index in range(self.SLOTS):
            slot = QRectF(left + index * (side + gap), top, side, side)
            if index < len(self.pictures):
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(theme_color(self, "board"))
                painter.drawRoundedRect(slot, 5, 5)
                image = self.pictures[index]
                scale = (side - 8) / max(image.width(), image.height())
                width, height = image.width() * scale, image.height() * scale
                target = QRectF(
                    slot.center().x() - width / 2, slot.center().y() - height / 2, width, height
                )
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
                painter.drawImage(target, image)
            else:
                pen = QPen(theme_color(self, "border"), 1.4, Qt.PenStyle.DashLine)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRoundedRect(slot.adjusted(1, 1, -1, -1), 5, 5)
        painter.end()


class AlbumCard(QFrame):
    """Clickable album tile with cover, title, palette dots and completion count."""

    open_requested = Signal(object)

    def __init__(
        self,
        album_id: str | None,
        title: str,
        entries: tuple[PuzzleEntry, ...],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.album_id = album_id
        self.setObjectName("album_card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(236)
        set_theme_style(self, """
            QFrame#album_card { background: $panel; border: 1px solid $border;
                border-radius: 12px; }
            QFrame#album_card:hover { border-color: $teal; }
            QFrame#album_card QLabel { border: none; background: transparent; color: $text; }
        """)
        completed = tuple(e for e in entries if e.status is PuzzleStatus.COMPLETED)
        self.completed_count = len(completed)
        self.total = len(entries)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(6)
        self.cover = AlbumCover(tuple(e.puzzle for e in completed), self)
        layout.addWidget(self.cover)
        self.title_label = QLabel(tr(title))
        set_theme_style(self.title_label, "font-size: 15px; font-weight: 700;")
        layout.addWidget(self.title_label)
        row = QHBoxLayout()
        self.count_label = QLabel(f"{self.completed_count} / {self.total}")
        set_theme_style(self.count_label, "color: $muted; font-weight: 600;")
        row.addWidget(self.count_label)
        row.addStretch(1)
        colors: list[str] = []
        for entry in entries:
            if entry.puzzle.is_colored:
                for color in entry.puzzle.palette:
                    if color not in colors:
                        colors.append(color)
            if len(colors) >= 5:
                break
        for color in colors[:5]:
            dot = QLabel()
            dot.setFixedSize(12, 12)
            dot.setStyleSheet(f"background: {color}; border-radius: 6px;")
            row.addWidget(dot)
        layout.addLayout(row)
        bar = QProgressBar()
        bar.setRange(0, max(1, self.total))
        bar.setValue(self.completed_count)
        bar.setTextVisible(False)
        bar.setFixedHeight(5)
        set_theme_style(bar, """
            QProgressBar { background: $well; border: none; border-radius: 3px; }
            QProgressBar::chunk { background: $teal; border-radius: 3px; }
        """)
        layout.addWidget(bar)
        self.setToolTip(tr(title))
        self.setAccessibleName(tr(title))

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.open_requested.emit(self.album_id)
        super().mouseReleaseEvent(event)


class ContinueTile(QFrame):
    """Large picture tile for a puzzle the player has started."""

    open_requested = Signal(str)

    def __init__(self, entry: PuzzleEntry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.entry = entry
        self.setObjectName("continue_tile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(150, 190)
        set_theme_style(self, """
            QFrame#continue_tile { background: $panel; border: 1px solid $border;
                border-radius: 12px; }
            QFrame#continue_tile:hover { border-color: $teal; }
            QFrame#continue_tile QLabel { border: none; background: transparent; color: $text; }
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(5)
        self.preview = PuzzlePreview(entry.puzzle, self, cells=entry.preview_cells)
        self.preview.setFixedSize(128, 128)
        layout.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)
        title = QLabel(tr(entry.puzzle.title))
        title.setToolTip(tr(entry.puzzle.title))
        set_theme_style(title, "font-weight: 600;")
        title.setMaximumWidth(128)
        layout.addWidget(title)
        percent = QLabel(
            "✓" if entry.status is PuzzleStatus.COMPLETED else f"{round(entry.progress)}%"
        )
        set_theme_style(percent, "color: $teal; font-weight: 700;")
        layout.addWidget(percent)
        self.setToolTip(tr(entry.puzzle.title))

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.open_requested.emit(self.entry.puzzle.id)
        super().mouseReleaseEvent(event)


class CollectionScreen(QWidget):
    puzzle_requested = Signal(str)
    editor_requested = Signal()
    language_changed = Signal(str)
    settings_requested = Signal()

    def __init__(
        self,
        library: PuzzleLibrary,
        parent: QWidget | None = None,
        *,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__(parent)
        self.library = library
        self.settings = (
            settings
            if settings is not None
            else QSettings(
                QSettings.Format.IniFormat,
                QSettings.Scope.UserScope,
                "Pixel Nonograms",
                "Pixel Nonograms",
            )
        )
        self.setProperty("theme_name", current_theme_name())
        self.visible_entries: tuple[PuzzleEntry, ...] = ()
        self.cards: list[PuzzleCard] = []
        self._card_cache: dict[str, PuzzleCard] = {}
        self._columns = 0
        self._empty_label: QLabel | None = None
        self._last_view: tuple[str | None, str] | None = None
        self.setObjectName("collection_screen")
        set_theme_style(
            self,
            """
            QWidget#card_container, QScrollArea { background: transparent; }
            QLabel, QCheckBox { background: transparent; color: $text; }
            QPushButton, QComboBox, QToolButton { background: $button; color: $text;
                border: 1px solid $border; border-radius: 8px; padding: 8px 12px; }
            QPushButton:hover, QToolButton:hover { background: $hover; }
            QPushButton:checked { background: $selected; color: $selected_text;
                border-color: $teal; }
            QScrollBar:vertical { background: $paper; width: 9px; margin: 0; }
            QScrollBar::handle:vertical { background: $border; border-radius: 5px;
                min-height: 28px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
            QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
                background: transparent; }
        """,
        )
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)
        hero = QFrame()
        hero.setObjectName("collection_hero")
        set_theme_style(hero, """
            QFrame#collection_hero { background: $panel; border: 1px solid $border;
                border-radius: 12px; }
        """)
        heading = QHBoxLayout(hero)
        heading.setContentsMargins(20, 18, 20, 18)
        heading.setSpacing(14)
        root.addWidget(hero)
        emblem = QLabel()
        emblem.setPixmap(logo_pixmap(56))
        heading.addWidget(emblem)
        brand = QVBoxLayout()
        brand.setSpacing(3)
        title = QLabel(tr("PİKSEL NONOGRAM"))
        set_theme_style(title, "font-size: 24px; font-weight: 800; color: $accent;")
        brand.addWidget(title)
        tagline = QLabel(tr("Sayıları takip et. Pikselleri tamamla."))
        set_theme_style(tagline, "color: $muted; font-size: 13px;")
        brand.addWidget(tagline)
        heading.addLayout(brand, 1)
        self.language_picker = LanguagePicker(self, self.set_language)
        heading.addWidget(self.language_picker)

        self.settings_button = QPushButton()
        self.settings_button.setIcon(tool_icon("settings"))
        self.settings_button.setToolTip(tr("Ayarlar"))
        self.settings_button.setAccessibleName(tr("Ayarlar"))
        self.settings_button.clicked.connect(self.settings_requested.emit)
        self.exit_button = QPushButton()
        self.exit_button.setIcon(tool_icon("exit"))
        self.exit_button.setToolTip(tr("Çıkış"))
        self.exit_button.setAccessibleName(tr("Çıkış"))
        self.exit_button.clicked.connect(lambda: self.window().close())
        for button in (self.settings_button, self.exit_button):
            button.setFixedSize(40, 40)
            button.setIconSize(QSize(22, 22))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            heading.addWidget(button)
        progression_row = QHBoxLayout()
        self.progression_label = QLabel()
        self.progression_label.setWordWrap(True)
        set_theme_style(self.progression_label, "color: $teal; font-weight: 600;")
        progression_row.addWidget(self.progression_label, 1)
        self.missions_button = QPushButton(tr("◇"))
        self.missions_button.setToolTip(tr("Görevler ve ödüller"))
        self.missions_button.setAccessibleName(tr("Görevler ve ödüller"))
        self.missions_button.setFixedWidth(38)
        self.missions_button.clicked.connect(self.open_progression)
        progression_row.addWidget(self.missions_button)
        root.addLayout(progression_row)
        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)
        self.album_id: str | None = None
        self.album_cards: list[AlbumCard] = []
        self._album_grid_columns = 0
        self.continue_tiles: list[ContinueTile] = []
        self.home_page = self._build_home_page()
        self.pages.addWidget(self.home_page)
        self.browse_page = QWidget()
        browse = QVBoxLayout(self.browse_page)
        browse.setContentsMargins(0, 0, 0, 0)
        browse.setSpacing(12)
        browse_header = QHBoxLayout()
        self.gallery_button = QPushButton()
        self.gallery_button.setIcon(tool_icon("back"))
        self.gallery_button.setIconSize(QSize(20, 20))
        self.gallery_button.setFixedSize(40, 40)
        self.gallery_button.setToolTip(tr("Galeriye dön"))
        self.gallery_button.setAccessibleName(tr("Galeriye dön"))
        self.gallery_button.clicked.connect(self.show_gallery)
        browse_header.addWidget(self.gallery_button)
        self.album_title_label = QLabel()
        set_theme_style(self.album_title_label, "font-size: 20px; font-weight: 800; color: $accent;")
        browse_header.addWidget(self.album_title_label, 1)
        browse.addLayout(browse_header)
        category_bar = QFrame()
        category_bar.setObjectName("category_bar")
        set_theme_style(category_bar, """
            QFrame#category_bar { background: $well; border: 1px solid $border;
                border-radius: 12px; }
            QPushButton { background: transparent; color: $muted;
                border: 1px solid transparent; padding: 10px; font-weight: 600; }
            QPushButton:hover { background: $hover; color: $text; }
            QPushButton:checked { background: $selected; color: $selected_text;
                border: 1px solid $teal; }
        """)
        category_row = QHBoxLayout(category_bar)
        category_row.setContentsMargins(6, 6, 6, 6)
        category_row.setSpacing(5)
        browse.addWidget(category_bar)
        group = QButtonGroup(self)
        group.setExclusive(True)
        self.category_buttons: dict[str, QPushButton] = {}
        self.category = "Tümü"
        for category in LIBRARY_CATEGORIES:
            button = QPushButton(tr(category))
            button.setCheckable(True)
            button.setChecked(category == self.category)
            button.clicked.connect(
                lambda checked=False, value=category: self.select_category(value)
            )
            group.addButton(button)
            category_row.addWidget(button)
            self.category_buttons[category] = button

        self.count_label = QLabel()
        set_theme_style(self.count_label, "color: $muted; font-weight: 600;")
        browse.addWidget(self.count_label)
        scroll = QScrollArea()
        self.scroll_area = scroll
        scroll.setWidgetResizable(True)
        scroll.verticalScrollBar().valueChanged.connect(self._maybe_load_more)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.card_container = QWidget()
        self.card_container.setObjectName("card_container")
        self.card_layout = QGridLayout(self.card_container)
        self.card_layout.setSpacing(12)
        self.card_layout.setContentsMargins(0, 0, 0, 0)
        self.card_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self.card_container)
        browse.addWidget(scroll, 1)
        self.pages.addWidget(self.browse_page)
        self.refresh()
        apply_theme(self)

    def _build_home_page(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        content.setObjectName("card_container")
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        self._home_content = content
        # Daily puzzle and the continue row share one line, like a picture app's front page.
        top_row = QHBoxLayout()
        top_row.setSpacing(28)
        daily_section = QVBoxLayout()
        daily_header = QHBoxLayout()
        daily_heading = QLabel(tr("Günün bulmacası"))
        set_theme_style(daily_heading, "font-size: 17px; font-weight: 800;")
        daily_header.addWidget(daily_heading)
        self.streak_label = QLabel()
        set_theme_style(self.streak_label, "color: $accent; font-weight: 700;")
        daily_header.addWidget(self.streak_label)
        daily_header.addStretch(1)
        daily_section.addLayout(daily_header)
        self.daily_row = QHBoxLayout()
        self.daily_row.setAlignment(Qt.AlignmentFlag.AlignLeft)
        daily_section.addLayout(self.daily_row)
        self.daily_tile: ContinueTile | None = None
        top_row.addLayout(daily_section)
        continue_section = QVBoxLayout()
        self.continue_heading = QLabel(tr("Devam et"))
        set_theme_style(self.continue_heading, "font-size: 17px; font-weight: 800;")
        continue_section.addWidget(self.continue_heading)
        self.continue_row = QHBoxLayout()
        self.continue_row.setSpacing(12)
        self.continue_row.setAlignment(Qt.AlignmentFlag.AlignLeft)
        continue_section.addLayout(self.continue_row)
        top_row.addLayout(continue_section)
        top_row.addStretch(1)
        layout.addLayout(top_row)
        albums_heading = QLabel(tr("Albümler"))
        set_theme_style(albums_heading, "font-size: 17px; font-weight: 800;")
        layout.addWidget(albums_heading)
        self.album_grid = QGridLayout()
        self.album_grid.setSpacing(12)
        layout.addLayout(self.album_grid)
        layout.addStretch(1)
        scroll.setWidget(content)
        return scroll

    def _album_columns(self) -> int:
        return max(2, min(5, (self.width() - 48) // 260))

    def show_gallery(self) -> None:
        self.album_id = None
        self.pages.setCurrentWidget(self.home_page)
        self.refresh()

    def open_album(self, album_id: str | None, category: str = "Tümü") -> None:
        """Open one album, or every puzzle with None, in the browsable card grid."""
        if album_id is not None and album_id not in ALBUM_IDS:
            raise ValueError("Bilinmeyen albüm")
        self.album_id = album_id
        self.category = category
        self.category_buttons[category].setChecked(True)
        self.pages.setCurrentWidget(self.browse_page)
        self.refresh()

    @property
    def browsing(self) -> bool:
        return self.pages.currentWidget() is self.browse_page

    def _album_title_text(self) -> str:
        if self.album_id is None:
            return "Sergim" if self.category == "Tamamlanan" else "Tüm bulmacalar"
        return album_title(self.album_id)

    def _refresh_home(self, entries: tuple[PuzzleEntry, ...]) -> None:
        for widget in (*self.continue_tiles, *self.album_cards):
            widget.setParent(None)
            widget.deleteLater()
        if self.daily_tile is not None:
            self.daily_tile.setParent(None)
            self.daily_tile.deleteLater()
            self.daily_tile = None
        today = date.today()
        daily_id = daily_puzzle_id(tuple(e.puzzle for e in entries), today)
        daily = next((e for e in entries if e.puzzle.id == daily_id), None)
        if daily is not None:
            self.daily_tile = ContinueTile(daily)
            self.daily_tile.open_requested.connect(self.puzzle_requested)
            self.daily_row.addWidget(self.daily_tile)
            apply_theme(self.daily_tile, theme_for(self).name)
        try:
            streak = completion_streak(self.library.database.completion_dates(), today)
        except Exception:
            streak = 0
        self.streak_label.setText(tr(f"🔥 {streak} günlük seri") if streak else "")
        started = sorted(
            (e for e in entries if e.status is PuzzleStatus.IN_PROGRESS),
            key=lambda e: -(e.last_played.timestamp() if e.last_played else 0),
        )[:CONTINUE_LIMIT]
        self.continue_tiles = []
        for entry in started:
            tile = ContinueTile(entry)
            tile.open_requested.connect(self.puzzle_requested)
            self.continue_row.addWidget(tile)
            self.continue_tiles.append(tile)
        self.continue_heading.setVisible(bool(started))
        grouped: dict[str, list[PuzzleEntry]] = {album.id: [] for album in ALBUMS}
        for entry in entries:
            grouped[album_for(entry.puzzle)].append(entry)
        size_key = lambda e: (e.puzzle.width * e.puzzle.height, e.puzzle.title.casefold())  # noqa: E731
        cards = [
            AlbumCard(None, "Tüm bulmacalar", tuple(sorted(entries, key=size_key)))
        ]
        completed = tuple(e for e in entries if e.status is PuzzleStatus.COMPLETED)
        if completed:
            gallery = AlbumCard(None, "Sergim", completed)
            gallery.setProperty("my_gallery", True)
            cards.append(gallery)
        for album in ALBUMS:
            members = tuple(sorted(grouped[album.id], key=size_key))
            if members:
                cards.append(AlbumCard(album.id, album.title, members))
        self.album_cards = cards
        columns = self._album_grid_columns = self._album_columns()
        for index, card in enumerate(cards):
            if card.property("my_gallery"):
                card.open_requested.connect(lambda _id: self.open_album(None, "Tamamlanan"))
            else:
                card.open_requested.connect(self.open_album)
            self.album_grid.addWidget(card, index // columns, index % columns)
            apply_theme(card, theme_for(self).name)
        for tile in self.continue_tiles:
            apply_theme(tile, theme_for(self).name)
        # New cards are shown only later by Qt, so the scroll area could keep an old
        # height and squeeze album rows together; show them now and pin the height.
        for widget in (*self.album_cards, *self.continue_tiles, self.daily_tile):
            if widget is not None:
                widget.show()
        home_layout = self._home_content.layout()
        home_layout.activate()
        self._home_content.setMinimumHeight(home_layout.minimumSize().height())

    def open_progression(self) -> None:
        dialog = ProgressionDialog(self.library.database, self)
        dialog.exec()
        self.refresh()

    def open_tutorial(self) -> None:
        from .tutorial import open_tutorial

        open_tutorial(self, self.settings)

    def set_language(self, code: str) -> None:
        from pixel_nonograms.i18n import set_language, translate_widgets

        self.settings.setValue("language", code)
        set_language(code)
        translate_widgets(self)
        self.language_changed.emit(code)

    def select_category(self, category: str) -> None:
        if category not in self.category_buttons:
            raise ValueError("Bilinmeyen kategori")
        self.category = category
        self.category_buttons[category].setChecked(True)
        self.pages.setCurrentWidget(self.browse_page)
        self.refresh()

    def refresh(self, *_args) -> None:
        load_error = False
        try:
            entries = self.library.entries()
            summary = progression_summary(self.library.database)
            self.progression_label.setText(tr(summary.split("\n")[0]))
            self.progression_label.setToolTip(tr(summary))
            self.visible_entries = self.library.filter_entries(
                entries, PuzzleQuery(category=self.category, album=self.album_id)
            )
        except Exception as exc:
            load_error = True
            entries = ()
            self.visible_entries = ()
            self.count_label.setText(tr(f"Kütüphane yüklenemedi: {exc}"))
        else:
            self.count_label.setText(tr(f"{len(self.visible_entries)} bulmaca"))
        self.album_title_label.setText(tr(self._album_title_text()))
        if not self.browsing:
            self._refresh_home(entries)
            return
        # Cards whose entry is unchanged are reused; changed or removed puzzles are rebuilt.
        current = {entry.puzzle.id: entry for entry in entries}
        for puzzle_id, card in list(self._card_cache.items()):
            if current.get(puzzle_id) != card.entry:
                self._discard_card(puzzle_id)
        self._clear_layout()
        self.cards = []
        self._columns = self._card_columns()
        if self._empty_label is not None:
            self._empty_label.deleteLater()
            self._empty_label = None
        if not self.visible_entries:
            self._empty_label = QLabel(
                tr("Kütüphane yüklenemedi." if load_error else "Bu filtrelere uygun bulmaca yok.")
            )
            self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.card_layout.addWidget(self._empty_label, 0, 0, 1, 3)
            return
        view = (self.album_id, self.category)
        position = self.scroll_area.verticalScrollBar().value()
        self._load_more_cards()
        if view != self._last_view:
            self._last_view = view
            self.scroll_area.verticalScrollBar().setValue(0)
        else:
            # Returning from a puzzle keeps the player's place in the album.
            while (
                len(self.cards) < len(self.visible_entries)
                and self.card_container.sizeHint().height() < position + self.height()
            ):
                self._load_more_cards()
            self.scroll_area.verticalScrollBar().setValue(position)

    def card_for(self, puzzle_id: str) -> PuzzleCard | None:
        """Return the visible card for a puzzle, building pages up to it when needed."""
        index = next(
            (i for i, entry in enumerate(self.visible_entries) if entry.puzzle.id == puzzle_id),
            None,
        )
        if index is None:
            return None
        while len(self.cards) <= index:
            self._load_more_cards()
        return self.cards[index]

    def _load_more_cards(self) -> None:
        start = len(self.cards)
        for index, entry in enumerate(
            self.visible_entries[start : start + CARD_BATCH], start
        ):
            card = self._card_cache.get(entry.puzzle.id)
            if card is None:
                card = PuzzleCard(entry, self.card_container)
                card.open_requested.connect(self.puzzle_requested)
                card.favorite_changed.connect(self._set_favorite)
                self._card_cache[entry.puzzle.id] = card
            self.card_layout.addWidget(card, index // self._columns, index % self._columns)
            card.show()
            self.cards.append(card)

    def _maybe_load_more(self, value: int) -> None:
        bar = self.scroll_area.verticalScrollBar()
        if len(self.cards) < len(self.visible_entries) and value >= bar.maximum() - 600:
            self._load_more_cards()

    def _clear_layout(self) -> None:
        while self.card_layout.count():
            widget = self.card_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()

    def _discard_card(self, puzzle_id: str) -> None:
        card = self._card_cache.pop(puzzle_id)
        self.card_layout.removeWidget(card)
        card.setParent(None)
        card.deleteLater()

    def _card_columns(self):
        return max(2, min(8, (self.width() - 64) // 205))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        album_columns = self._album_columns()
        if self.album_cards and album_columns != self._album_grid_columns:
            self._album_grid_columns = album_columns
            for index, card in enumerate(self.album_cards):
                self.album_grid.addWidget(card, index // album_columns, index % album_columns)
        columns = self._card_columns()
        if not self.cards or columns == self._columns:
            return
        self._columns = columns
        for index, card in enumerate(self.cards):
            self.card_layout.addWidget(card, index // columns, index % columns)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        paint_wallpaper(painter, self)
        painter.end()

    def _set_favorite(self, puzzle_id: str, favorite: bool) -> None:
        try:
            self.library.set_favorite(puzzle_id, favorite)
        except Exception as exc:
            self.refresh()
            self.count_label.setText(tr(f"Favori kaydedilemedi: {exc}"))
            return
        card = self._card_cache.get(puzzle_id)
        if card is not None:
            card.entry = replace(card.entry, favorite=favorite)
        if self.category == "Favoriler":
            self.refresh()
