"""Native PySide6 Settings & Gemini API Key dialog."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class AyarlarDialog(QDialog):
    """Kullanıcının config.json düzenlemeden API anahtarı, kalem ve kısayol ayarlarını yönetmesini sağlar."""

    def __init__(self, config_mgr, app_controller=None, parent=None):
        super().__init__(parent if isinstance(parent, QWidget) else None)
        self.config = config_mgr
        self.app_controller = app_controller
        self.setWindowTitle("InkScribe Pro — Ayarlar")
        self.setMinimumWidth(470)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self._arayuz_kur()
        self._degerleri_doldur()

    def _arayuz_kur(self):
        self.setStyleSheet(
            """
            QDialog { background-color: #0f172a; color: #e2e8f0; font-family: 'Segoe UI'; font-size: 10pt; }
            QLabel { color: #cbd5e1; }
            QLineEdit, QComboBox, QDoubleSpinBox {
                background-color: #1e293b; color: #f8fafc;
                border: 1px solid #334155; border-radius: 5px; padding: 5px 8px;
            }
            QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus { border-color: #38bdf8; }
            QPushButton {
                background-color: #1e293b; color: #38bdf8;
                border: 1px solid #38bdf8; border-radius: 5px; padding: 5px 12px; font-weight: bold;
            }
            QPushButton:hover { background-color: #0f2b48; }
            QCheckBox { color: #e2e8f0; spacing: 8px; }
            """
        )

        root_layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        # Gemini API Key (Keyring backed)
        key_row = QHBoxLayout()
        self.edit_api_key = QLineEdit()
        self.edit_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_api_key.setPlaceholderText("Google AI Studio API Anahtarı (boş = çevrimdışı mod)")
        self.btn_toggle_key = QPushButton("Göster")
        self.btn_toggle_key.setCheckable(True)
        self.btn_toggle_key.toggled.connect(self._anahtar_gorunurluk_degistir)
        key_row.addWidget(self.edit_api_key, 1)
        key_row.addWidget(self.btn_toggle_key)
        form.addRow("Gemini API Anahtarı:", key_row)

        self.lbl_key_status = QLabel("")
        self.lbl_key_status.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
        form.addRow("", self.lbl_key_status)

        # Model selection + Live API fetch/test button
        model_row = QHBoxLayout()
        self.combo_model = QComboBox()
        self.combo_model.setEditable(True)
        self.btn_fetch_models = QPushButton("🔄 Modelleri Çek / Test Et")
        self.btn_fetch_models.clicked.connect(self._modelleri_api_den_cek)
        model_row.addWidget(self.combo_model, 1)
        model_row.addWidget(self.btn_fetch_models)
        form.addRow("Gemini Modeli:", model_row)

        # Notes directory
        dir_row = QHBoxLayout()
        self.edit_notes_dir = QLineEdit()
        self.btn_pick_dir = QPushButton("Seç...")
        self.btn_pick_dir.clicked.connect(self._klasor_sec)
        dir_row.addWidget(self.edit_notes_dir, 1)
        dir_row.addWidget(self.btn_pick_dir)
        form.addRow("Notlar Klasörü:", dir_row)

        # Debounce delay
        self.spin_bekleme = QDoubleSpinBox()
        self.spin_bekleme.setRange(0.0, 5.0)
        self.spin_bekleme.setSingleStep(0.5)
        self.spin_bekleme.setSuffix(" sn (0 = Manuel)")
        form.addRow("Bekleme Süresi:", self.spin_bekleme)

        # Output mode
        self.combo_hedef = QComboBox()
        self.combo_hedef.addItem("🎯 Hem Ekran Hem TXT (Çift)", "cift")
        self.combo_hedef.addItem("🖥️ Sadece Ekran (İmlece Yaz)", "ekran")
        self.combo_hedef.addItem("📝 Sadece TXT (Sessiz Defter)", "txt")
        form.addRow("Aktarım Hedefi:", self.combo_hedef)

        # Min pressure threshold
        self.spin_min_basinc = QDoubleSpinBox()
        self.spin_min_basinc.setRange(0.0, 0.5)
        self.spin_min_basinc.setSingleStep(0.01)
        self.spin_min_basinc.setDecimals(2)
        form.addRow("Min. Kalem Basınç Eşiği:", self.spin_min_basinc)

        # Hotkeys
        self.edit_hk_toggle = QLineEdit()
        self.edit_hk_full = QLineEdit()
        self.edit_hk_out = QLineEdit()
        form.addRow("Göster/Gizle Kısayolu:", self.edit_hk_toggle)
        form.addRow("Tam Ekran Kısayolu:", self.edit_hk_full)
        form.addRow("Çıkış Modu Kısayolu:", self.edit_hk_out)

        root_layout.addLayout(form)

        # Checkboxes
        self.chk_basinc = QCheckBox("Basınç duyarlı mürekkep ve WinRT InkPoint basıncı")
        self.chk_titreme = QCheckBox("Kalem titreme önleme filtresi (Adaptive Low-Pass)")
        self.chk_palm = QCheckBox("Avuç içi reddi (Palm Rejection)")
        self.chk_jestler = QCheckBox("Gezinme jestleri (Enter ↵ / Tab ⇥ / Geri Al ←)")
        self.chk_turkce_sezgi = QCheckBox("Windows Ink Türkçe karakter sezgisi (deneysel)")
        for chk in (self.chk_basinc, self.chk_titreme, self.chk_palm, self.chk_jestler, self.chk_turkce_sezgi):
            root_layout.addWidget(chk)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._kaydet_ve_kapat)
        buttons.rejected.connect(self.reject)
        root_layout.addWidget(buttons)

    def _anahtar_gorunurluk_degistir(self, checked):
        mode = QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        self.edit_api_key.setEchoMode(mode)
        self.btn_toggle_key.setText("Gizle" if checked else "Göster")

    def _modelleri_api_den_cek(self):
        from .engine import GeminiVisionRecognizer

        key = self.edit_api_key.text().strip()
        if not key:
            self.lbl_key_status.setStyleSheet("color: #f87171; font-size: 8.5pt;")
            self.lbl_key_status.setText("⚠️ Önce geçerli bir Gemini API anahtarı girin.")
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            ok, modeller, hata = GeminiVisionRecognizer.modelleri_listele(key)
        finally:
            QApplication.restoreOverrideCursor()

        if not ok:
            self.lbl_key_status.setStyleSheet("color: #f87171; font-size: 8.5pt;")
            self.lbl_key_status.setText(f"❌ API doğrulaması başarısız: {hata}")
            return

        mevcut = self.combo_model.currentText().strip()
        self.combo_model.clear()
        self.combo_model.addItems(modeller)
        if mevcut and mevcut in modeller:
            self.combo_model.setCurrentText(mevcut)
        else:
            self.combo_model.setCurrentIndex(0)
        self.config.model_adaylari = list(modeller[:5])
        self.lbl_key_status.setStyleSheet("color: #34d399; font-size: 8.5pt;")
        self.lbl_key_status.setText(f"✅ API bağlantısı başarılı! {len(modeller)} model listelendi.")

    def _klasor_sec(self):
        secilen = QFileDialog.getExistingDirectory(self, "Notlar Klasörü Seç", self.edit_notes_dir.text())
        if secilen:
            self.edit_notes_dir.setText(secilen)

    def _degerleri_doldur(self):
        self.edit_api_key.setText(self.config.gemini_api_key or "")
        if self.config.api_key_env_den_mi:
            self.lbl_key_status.setText("🔒 GEMINI_API_KEY ortam değişkeninden okunuyor.")
            self.edit_api_key.setReadOnly(True)
        elif self.config.keyring_status == "hazir":
            self.lbl_key_status.setText("🔒 Anahtar Windows Kimlik Bilgisi Deposunda güvenle saklanır.")
        else:
            self.lbl_key_status.setText(f"⚠️ Güvenli anahtar deposu durumu: {self.config.keyring_status}")

        modeller = list(dict.fromkeys([self.config.gemini_model] + list(self.config.model_adaylari)))
        self.combo_model.addItems(modeller)
        self.combo_model.setCurrentText(self.config.gemini_model)

        self.edit_notes_dir.setText(self.config.notes_dir)
        self.spin_bekleme.setValue(float(self.config.bekleme_suresi))

        idx = self.combo_hedef.findData(self.config.cikis_hedefi)
        if idx >= 0:
            self.combo_hedef.setCurrentIndex(idx)

        self.spin_min_basinc.setValue(float(getattr(self.config, "min_basinc_esigi", 0.05)))
        self.edit_hk_toggle.setText(self.config.hotkey_toggle)
        self.edit_hk_full.setText(self.config.hotkey_fullscreen)
        self.edit_hk_out.setText(self.config.hotkey_output_mode)

        self.chk_basinc.setChecked(bool(getattr(self.config, "basinc_duyarliligi_aktif", True)))
        self.chk_titreme.setChecked(bool(getattr(self.config, "titreme_filtresi_aktif", True)))
        self.chk_palm.setChecked(bool(getattr(self.config, "palm_rejection_aktif", True)))
        self.chk_jestler.setChecked(bool(getattr(self.config, "navigasyon_jestleri_aktif", False)))
        self.chk_turkce_sezgi.setChecked(bool(getattr(self.config, "ink_turkce_sezgisi_aktif", False)))

    def _kaydet_ve_kapat(self):
        if not self.config.api_key_env_den_mi:
            self.config.gemini_api_key = self.edit_api_key.text().strip()
        model_text = self.combo_model.currentText().strip()
        if model_text:
            self.config.gemini_model = model_text
            if model_text not in self.config.model_adaylari:
                self.config.model_adaylari.insert(0, model_text)

        self.config.notes_dir = self.edit_notes_dir.text().strip()
        bekleme = float(self.spin_bekleme.value())
        self.config.bekleme_suresi = 0.0 if bekleme <= 0.05 else max(0.4, min(bekleme, 5.0))
        self.config.cikis_hedefi = self.combo_hedef.currentData() or "cift"
        self.config.min_basinc_esigi = float(self.spin_min_basinc.value())
        self.config.hotkey_toggle = self.edit_hk_toggle.text().strip() or "<ctrl>+<alt>+n"
        self.config.hotkey_fullscreen = self.edit_hk_full.text().strip() or "<ctrl>+<alt>+m"
        self.config.hotkey_output_mode = self.edit_hk_out.text().strip() or "<ctrl>+<alt>+o"
        self.config.basinc_duyarliligi_aktif = self.chk_basinc.isChecked()
        self.config.titreme_filtresi_aktif = self.chk_titreme.isChecked()
        self.config.palm_rejection_aktif = self.chk_palm.isChecked()
        self.config.navigasyon_jestleri_aktif = self.chk_jestler.isChecked()
        self.config.ink_turkce_sezgisi_aktif = self.chk_turkce_sezgi.isChecked()
        self.config.kaydet()

        if self.app_controller is not None and hasattr(self.app_controller, "ayarlari_uygula"):
            self.app_controller.ayarlari_uygula()
        self.accept()
