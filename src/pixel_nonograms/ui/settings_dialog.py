"""Persistent home-screen preferences and creation/help shortcuts."""
from PySide6.QtCore import Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from pixel_nonograms.i18n import tr

from .theme import (
    BOARD_PRESETS,
    CONTROL_STYLE,
    DEFAULT_FONT,
    FONT_CHOICES,
    FONT_SCALES,
    THEMES,
    appearance,
    apply_theme,
    set_theme_style,
)


class SettingsDialog(QDialog):
    editor_requested = Signal()
    tutorial_requested = Signal()
    import_requested = Signal()
    backup_requested = Signal()
    restore_requested = Signal()
    appearance_changed = Signal()

    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Ayarlar"))
        self.setMinimumWidth(440)
        set_theme_style(self, CONTROL_STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)
        heading = QLabel(tr("Yardım tercihleri"))
        set_theme_style(heading, "color: $accent; font-size: 20px; font-weight: 700;")
        layout.addWidget(heading)
        self.checkboxes = {}
        for key, caption, default in (
            ("assist/auto_x", "Tamamlanan çizgilerin boşlarını otomatik X yap", False),
            ("assist/clue_x", "Son sayıyı çizince kalan hücreleri X yap", True),
            ("assist/auto_clues", "Kesin tamamlanan sayıları otomatik çiz", False),
            ("assist/errors", "Çizgide fazla dolu hücre uyarısı göster", True),
            ("controls/axis_lock", "Sürüklemede yön kilidi", True),
            ("appearance/reduce_motion", "Hareketi azalt", False),
        ):
            checkbox = QCheckBox(tr(caption))
            checkbox.setChecked(settings.value(key, default, type=bool))
            checkbox.toggled.connect(lambda value, option=key: settings.setValue(option, value))
            self.checkboxes[key] = checkbox
            layout.addWidget(checkbox)
        look_heading = QLabel(tr("Görünüm"))
        set_theme_style(look_heading, "color: $accent; font-size: 16px; font-weight: 700;")
        layout.addWidget(look_heading)
        form = QFormLayout()
        form.setSpacing(8)
        current = appearance()
        installed = set(QFontDatabase.families())
        families = [DEFAULT_FONT] + [name for name in FONT_CHOICES[1:] if name in installed]
        if current["font_family"] not in families:
            families.append(current["font_family"])
        self.appearance_pickers = {}
        for key, caption, options in (
            ("theme", "Tema", [(name, theme.label) for name, theme in THEMES.items()]),
            ("board", "Tahta rengi", [(name, label) for name, (label, _) in BOARD_PRESETS.items()]),
            ("font_family", "Yazı tipi",
             [(name, "Varsayılan" if name == DEFAULT_FONT else name) for name in families]),
            ("font_scale", "Yazı boyutu",
             [(name, label) for name, (label, _) in FONT_SCALES.items()]),
        ):
            picker = QComboBox()
            for value, label in options:
                picker.addItem(tr(label), value)
            picker.setCurrentIndex(max(0, picker.findData(current[key])))
            picker.currentIndexChanged.connect(
                lambda _index, option=key, widget=picker: self._set_appearance(
                    settings, option, widget.currentData()
                )
            )
            self.appearance_pickers[key] = picker
            form.addRow(tr(caption), picker)
        layout.addLayout(form)
        note = QLabel(tr("Tercihler otomatik kaydedilir."))
        set_theme_style(note, "color: $muted;")
        layout.addWidget(note)
        self.editor_button = QPushButton(tr("Bulmaca oluştur"))
        self.editor_button.clicked.connect(lambda: self._open(self.editor_requested))
        layout.addWidget(self.editor_button)
        self.tutorial_button = QPushButton(tr("Oynamayı öğren"))
        self.tutorial_button.clicked.connect(lambda: self._open(self.tutorial_requested))
        layout.addWidget(self.tutorial_button)
        self.import_button = QPushButton(tr("Bulmaca dosyası aç (.nono)"))
        self.import_button.setToolTip(tr("Başka bir oyuncunun paylaştığı bulmacayı ekle"))
        self.import_button.clicked.connect(lambda: self._open(self.import_requested))
        layout.addWidget(self.import_button)
        data_heading = QLabel(tr("Kayıtlar"))
        set_theme_style(data_heading, "color: $accent; font-size: 16px; font-weight: 700;")
        layout.addWidget(data_heading)
        self.backup_button = QPushButton(tr("İlerlemeyi yedekle"))
        self.backup_button.clicked.connect(lambda: self._open(self.backup_requested))
        layout.addWidget(self.backup_button)
        self.restore_button = QPushButton(tr("Yedeği geri yükle"))
        self.restore_button.clicked.connect(lambda: self._open(self.restore_requested))
        layout.addWidget(self.restore_button)
        close = QPushButton(tr("Kapat"))
        close.clicked.connect(self.accept)
        layout.addWidget(close)
        self.finished.connect(lambda: settings.sync())
        apply_theme(self)

    def _set_appearance(self, settings, key, value):
        settings.setValue(f"appearance/{key}", value)
        settings.sync()
        self.appearance_changed.emit()
        apply_theme(self)

    def _open(self, signal):
        self.accept()
        signal.emit()
