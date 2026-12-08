"""Navigation between the puzzle library and an active board."""

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QSettings
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QMainWindow, QMessageBox, QStackedWidget

from pixel_nonograms.core import GameSession
from pixel_nonograms.i18n import tr
from pixel_nonograms.persistence import SaveManager
from pixel_nonograms.services import InventoryService, PuzzleLibrary, PuzzleStatus
from pixel_nonograms.services.albums import album_for, album_title

from .collection_screen import CollectionScreen
from .theme import (
    CONTROL_STYLE,
    DEFAULT_FONT,
    apply_theme,
    configure_appearance,
    current_theme_name,
    set_theme_style,
    theme_for,
)

if TYPE_CHECKING:
    from .editor_screen import EditorScreen
    from .game_screen import GameScreen


class MainWindow(QMainWindow):
    def __init__(
        self,
        library: PuzzleLibrary,
        save_manager: SaveManager,
        *,
        settings: QSettings | None = None,
        user_puzzles_dir: str | Path | None = None,
    ) -> None:
        super().__init__()
        self.library = library
        self.save_manager = save_manager
        self.inventory = InventoryService(library.database, save_manager)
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
        from pixel_nonograms.i18n import set_language

        set_language(self.settings.value("language", "tr"))
        configure_appearance(
            theme=str(self.settings.value("appearance/theme", "night")),
            board=str(self.settings.value("appearance/board", "white")),
            font_family=str(self.settings.value("appearance/font_family", DEFAULT_FONT)),
            font_scale=str(self.settings.value("appearance/font_scale", "normal")),
        )
        self.settings.setValue("appearance/theme", current_theme_name())
        self.setProperty("theme_name", current_theme_name())
        self.user_puzzles_dir = (
            Path(user_puzzles_dir)
            if user_puzzles_dir is not None
            else library.database.path.parent / "puzzles"
        )
        self.setWindowTitle(tr("Piksel Nonogram"))
        self.resize(1180, 820)
        self.setMinimumSize(820, 640)
        self.fullscreen_shortcut = QShortcut(QKeySequence("F11"), self)
        self.fullscreen_shortcut.activated.connect(self.toggle_fullscreen)
        set_theme_style(self, CONTROL_STYLE)
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.collection = CollectionScreen(library, settings=self.settings)
        self.collection.language_changed.connect(self.set_language)
        self.collection.settings_requested.connect(self.open_settings)
        self.collection.puzzle_requested.connect(self.open_puzzle)
        self.collection.editor_requested.connect(self.open_editor)
        self.stack.addWidget(self.collection)
        self.game_screen: GameScreen | None = None
        self.editor_screen: EditorScreen | None = None
        apply_theme(self)

    def toggle_fullscreen(self) -> None:
        if self.game_screen is not None:
            self.game_screen.toggle_board_fullscreen()

    def set_language(self, code: str) -> None:
        from pixel_nonograms.i18n import set_language, translate_widgets

        self.settings.setValue("language", code)
        self.settings.sync()
        set_language(code)
        translate_widgets(self)

    def open_settings(self) -> None:
        from .settings_dialog import SettingsDialog

        dialog = SettingsDialog(self.settings, self)
        dialog.editor_requested.connect(self.open_editor)
        dialog.tutorial_requested.connect(self.collection.open_tutorial)
        dialog.import_requested.connect(self.choose_puzzle_file)
        dialog.backup_requested.connect(self.choose_backup_file)
        dialog.restore_requested.connect(self.choose_restore_file)
        dialog.appearance_changed.connect(self.apply_appearance)
        dialog.exec()

    def apply_appearance(self) -> None:
        """Re-read the saved appearance and repaint every open screen with it."""
        configure_appearance(
            theme=str(self.settings.value("appearance/theme", "night")),
            board=str(self.settings.value("appearance/board", "white")),
            font_family=str(self.settings.value("appearance/font_family", DEFAULT_FONT)),
            font_scale=str(self.settings.value("appearance/font_scale", "normal")),
        )
        apply_theme(self)

    def choose_puzzle_file(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self, tr("Bulmaca dosyası aç (.nono)"), str(Path.home()), "Nonogram (*.nono)"
        )
        if path:
            self.import_puzzle_path(path)

    def import_puzzle_path(self, path: str | Path) -> bool:
        from pixel_nonograms.services import import_puzzle_file

        try:
            puzzle = import_puzzle_file(
                path,
                self.user_puzzles_dir,
                existing_ids=frozenset(p.id for p in self.library.puzzles),
            )
            self.library.add_puzzle(puzzle)
        except Exception as exc:
            QMessageBox.warning(self, tr("Bulmaca eklenemedi"), tr(str(exc)))
            return False
        self.collection.open_album("mine")
        return True

    def choose_backup_file(self) -> None:
        from datetime import date

        from PySide6.QtWidgets import QFileDialog

        default = Path.home() / f"piksel-nonogram-yedek-{date.today().isoformat()}.sqlite3"
        path, _ = QFileDialog.getSaveFileName(
            self, tr("İlerlemeyi yedekle"), str(default), "SQLite (*.sqlite3)"
        )
        if path:
            self.backup_progress_to(path)

    def backup_progress_to(self, path: str | Path) -> bool:
        try:
            self.library.database.backup_to(path)
        except Exception as exc:
            QMessageBox.warning(self, tr("Yedek alınamadı"), tr(str(exc)))
            return False
        return True

    def choose_restore_file(self) -> None:
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self, tr("Yedeği geri yükle"), str(Path.home()), "SQLite (*.sqlite3 *.db)"
        )
        if not path:
            return
        answer = QMessageBox.question(
            self,
            tr("Yedeği geri yükle"),
            tr("Şu anki ilerlemenin yerine yedekteki ilerleme gelecek. Devam edilsin mi?"),
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.restore_progress_from(path)

    def restore_progress_from(self, path: str | Path) -> bool:
        if self.game_screen is not None or self.editor_screen is not None:
            return False
        try:
            self.library.database.restore_from(path)
            self.library.refresh_after_restore()
        except Exception as exc:
            QMessageBox.warning(self, tr("Yedek geri yüklenemedi"), tr(str(exc)))
            return False
        self.collection.show_gallery()
        return True

    def open_puzzle(self, puzzle_id: str) -> None:
        if self.game_screen is not None or self.editor_screen is not None:
            return
        try:
            puzzle = self.library.get(puzzle_id)
            session = self.save_manager.load(puzzle) or GameSession(puzzle)
        except Exception as exc:
            QMessageBox.warning(self, tr("Bulmaca açılamadı"), tr(str(exc)))
            return
        from .game_screen import GameScreen

        game = GameScreen(
            session,
            parent=self,
            settings=self.settings,
            save_manager=self.save_manager,
            inventory=self.inventory,
            show_back_button=True,
        )
        try:
            game.has_next_puzzle = self._next_puzzle_id(puzzle_id) is not None
        except Exception:
            game.has_next_puzzle = False
        game.album_progress = lambda: self._album_progress(puzzle_id)
        game.next_requested.connect(self.open_next_puzzle)
        game.language_changed.connect(self.set_language)
        game.back_requested.connect(self.return_to_library)
        self.game_screen = game
        self.stack.addWidget(game)
        self.stack.setCurrentWidget(game)

    def _album_progress(self, puzzle_id: str) -> tuple[str, int, int]:
        album = album_for(self.library.get(puzzle_id))
        members = [p.id for p in self.library.puzzles if album_for(p) == album]
        completed = self.library.database.completion_history()
        return tr(album_title(album)), sum(pid in completed for pid in members), len(members)

    def _next_puzzle_id(self, current_id: str) -> str | None:
        entries = sorted(
            self.library.entries(),
            key=lambda e: (
                e.puzzle.width * e.puzzle.height,
                e.puzzle.title.casefold(),
                e.puzzle.id,
            ),
        )
        current = next(i for i, entry in enumerate(entries) if entry.puzzle.id == current_id)
        album = album_for(entries[current].puzzle)
        ordered = entries[current + 1 :] + entries[:current]
        # Stay in the same album first so a picture collection fills up before moving on.
        for entry in sorted(ordered, key=lambda e: album_for(e.puzzle) != album):
            if entry.status in (PuzzleStatus.UNSTARTED, PuzzleStatus.IN_PROGRESS):
                return entry.puzzle.id
        return None

    def open_next_puzzle(self) -> None:
        game = self.game_screen
        if game is None or not game.session.completed or not game.save_before_exit():
            return
        try:
            next_id = self._next_puzzle_id(game.session.puzzle.id)
        except Exception as exc:
            QMessageBox.warning(self, tr("Sonraki bulmaca açılamadı"), tr(str(exc)))
            return
        if next_id is None:
            return
        if game.completion_dialog is not None:
            game.completion_dialog.accept()
        self.return_to_library()
        self.open_puzzle(next_id)

    def open_editor(self) -> None:
        if self.game_screen is not None or self.editor_screen is not None:
            return
        from .editor_screen import EditorScreen

        editor = EditorScreen(self.user_puzzles_dir, parent=self)
        editor.back_requested.connect(self.return_from_editor)
        editor.saved.connect(self._on_editor_saved)
        self.editor_screen = editor
        self.stack.addWidget(editor)
        self.stack.setCurrentWidget(editor)
        apply_theme(editor, theme_for(self).name)

    def _on_editor_saved(self, puzzle) -> None:
        try:
            self.library.add_puzzle(puzzle)
            self.collection.refresh()
        except ValueError as exc:
            QMessageBox.warning(self, tr("Bulmaca eklenemedi"), tr(str(exc)))

    def return_from_editor(self) -> None:
        editor = self.editor_screen
        if editor is None:
            return
        self.stack.setCurrentWidget(self.collection)
        self.stack.removeWidget(editor)
        editor.deleteLater()
        self.editor_screen = None
        self.collection.refresh()

    def return_to_library(self) -> None:
        game = self.game_screen
        if game is None:
            return
        game.exit_board_fullscreen()
        self.stack.setCurrentWidget(self.collection)
        self.stack.removeWidget(game)
        game.deleteLater()
        self.game_screen = None
        self.collection.refresh()

    def save_before_exit(self) -> bool:
        return self.game_screen is None or self.game_screen.save_before_exit()

    def closeEvent(self, event) -> None:
        if not self.save_before_exit():
            event.ignore()
            return
        if self.game_screen is not None:
            self.game_screen.exit_board_fullscreen()
        super().closeEvent(event)
