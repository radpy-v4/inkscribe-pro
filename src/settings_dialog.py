"""Native PySide6 Settings & Gemini API Key dialog."""

import os

from PySide6.QtCore import QSize, Qt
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
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .engine import tanima_dili_seceneklerini_olustur
from .i18n import get_i18n, t
from .icons import get_assets_dir, svg_icon


class AyarlarDialog(QDialog):
    """Kullanıcının config.json düzenlemeden API anahtarı, kalem ve kısayol ayarlarını yönetmesini sağlar."""

    def __init__(self, config_mgr, app_controller=None, parent=None):
        super().__init__(parent if isinstance(parent, QWidget) else None)
        self.config = config_mgr
        self.app_controller = app_controller
        self.i18n = get_i18n(app_dir=getattr(config_mgr, "app_dir", None))
        self.setWindowTitle(t("settings.title"))
        self.setMinimumWidth(540)
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self._arayuz_kur()
        self._degerleri_doldur()

    def _arayuz_kur(self):
        icons_dir = os.path.join(get_assets_dir(), "icons").replace("\\", "/")
        up_svg = f"{icons_dir}/spin-up.svg"
        down_svg = f"{icons_dir}/spin-down.svg"
        self.setStyleSheet(
            f"""
            QDialog {{ background-color: #0f172a; color: #e2e8f0; font-family: 'Segoe UI'; font-size: 9.5pt; }}
            QLabel {{ color: #cbd5e1; }}
            QLineEdit, QComboBox, QDoubleSpinBox {{
                background-color: #1e293b; color: #f8fafc;
                border: 1px solid #334155; border-radius: 5px; padding: 5px 8px;
            }}
            QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{ border-color: #38bdf8; }}
            QComboBox {{ padding-right: 26px; }}
            QComboBox::drop-down {{
                subcontrol-origin: border;
                subcontrol-position: top right;
                width: 24px;
                background-color: #1e293b;
                border-left: 1px solid #334155;
                border-top-right-radius: 4px;
                border-bottom-right-radius: 4px;
            }}
            QComboBox::drop-down:hover {{ background-color: #0f2b48; }}
            QComboBox::down-arrow {{
                image: url("{down_svg}");
                width: 12px;
                height: 12px;
            }}
            QComboBox QAbstractItemView {{
                background-color: #0f172a;
                color: #e2e8f0;
                border: 1px solid #38bdf8;
                selection-background-color: #0284c7;
                selection-color: #ffffff;
                outline: 0;
            }}
            QDoubleSpinBox {{ padding-right: 24px; }}
            QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{
                subcontrol-origin: border;
                width: 22px;
                background-color: #1e293b;
                border-left: 1px solid #334155;
            }}
            QDoubleSpinBox::up-button {{
                subcontrol-position: top right;
                border-top-right-radius: 4px;
                border-bottom: 1px solid #334155;
            }}
            QDoubleSpinBox::down-button {{
                subcontrol-position: bottom right;
                border-bottom-right-radius: 4px;
            }}
            QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {{
                background-color: #0f2b48;
            }}
            QDoubleSpinBox::up-arrow {{
                image: url("{up_svg}");
                width: 11px;
                height: 11px;
            }}
            QDoubleSpinBox::down-arrow {{
                image: url("{down_svg}");
                width: 11px;
                height: 11px;
            }}
            QPushButton {{
                background-color: #1e293b; color: #38bdf8;
                border: 1px solid #38bdf8; border-radius: 5px; padding: 5px 12px; font-weight: bold;
            }}
            QPushButton:hover {{ background-color: #0f2b48; }}
            QCheckBox {{ color: #e2e8f0; spacing: 8px; padding: 3px 0; }}
            QTabWidget::pane {{
                border: 1px solid #1e293b; border-radius: 6px;
                background-color: #0b1120; padding: 10px;
            }}
            QTabBar::tab {{
                background-color: #1e293b; color: #94a3b8;
                border: 1px solid #334155; border-bottom: none;
                border-top-left-radius: 6px; border-top-right-radius: 6px;
                padding: 7px 14px; margin-right: 4px; font-weight: bold;
            }}
            QTabBar::tab:selected {{
                background-color: #0b1120; color: #38bdf8; border-color: #38bdf8;
            }}
            QTabBar::tab:hover:!selected {{ background-color: #26354d; color: #e2e8f0; }}
            QSlider::groove:horizontal {{ height: 5px; background: #1e293b; border-radius: 2px; }}
            QSlider::sub-page:horizontal {{ background: #38bdf8; border-radius: 2px; }}
            QSlider::handle:horizontal {{
                background: #e2e8f0; border: 1px solid #38bdf8;
                width: 14px; height: 14px; margin: -5px 0; border-radius: 7px;
            }}
            """
        )

        root_layout = QVBoxLayout(self)
        root_layout.setSpacing(12)

        self.tabs = QTabWidget()
        self.tabs.setIconSize(QSize(15, 15))

        # --- TAB 1: Genel / General ---
        tab_genel = QWidget()
        form_genel = QFormLayout(tab_genel)
        form_genel.setSpacing(11)
        form_genel.setContentsMargins(8, 8, 8, 8)

        ui_lang_row = QHBoxLayout()
        self.combo_ui_lang = QComboBox()
        self.btn_import_lang = QPushButton(t("settings.import_lang"))
        self.btn_import_lang.clicked.connect(self._dil_dosyasi_yukle)
        ui_lang_row.addWidget(self.combo_ui_lang, 1)
        ui_lang_row.addWidget(self.btn_import_lang)
        form_genel.addRow(t("settings.ui_lang"), ui_lang_row)

        self.lbl_lang_status = QLabel("")
        self.lbl_lang_status.setStyleSheet("color: #34d399; font-size: 8.5pt;")
        self.lbl_lang_status.setVisible(False)
        form_genel.addRow("", self.lbl_lang_status)

        self.combo_recog_lang = QComboBox()
        self.combo_recog_lang.setEditable(True)
        form_genel.addRow(t("settings.recog_lang"), self.combo_recog_lang)

        self.lbl_recog_lang_note = QLabel("")
        self.lbl_recog_lang_note.setWordWrap(True)
        self.lbl_recog_lang_note.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
        form_genel.addRow("", self.lbl_recog_lang_note)

        dir_row = QHBoxLayout()
        self.edit_notes_dir = QLineEdit()
        self.btn_pick_dir = QPushButton(t("settings.browse"))
        self.btn_pick_dir.clicked.connect(self._klasor_sec)
        dir_row.addWidget(self.edit_notes_dir, 1)
        dir_row.addWidget(self.btn_pick_dir)
        form_genel.addRow(t("settings.notes_dir"), dir_row)

        att_row = QHBoxLayout()
        self.edit_attachments_dir = QLineEdit()
        self.edit_attachments_dir.setPlaceholderText(t("settings.attachments_placeholder"))
        self.btn_pick_attachments = QPushButton(t("settings.browse"))
        self.btn_pick_attachments.clicked.connect(self._ekler_klasoru_sec)
        att_row.addWidget(self.edit_attachments_dir, 1)
        att_row.addWidget(self.btn_pick_attachments)
        form_genel.addRow(t("settings.attachments_dir"), att_row)

        self.combo_hedef = QComboBox()
        self.combo_hedef.addItem(t("tray.out_both"), "cift")
        self.combo_hedef.addItem(t("tray.out_screen"), "ekran")
        self.combo_hedef.addItem(t("tray.out_txt"), "txt")
        form_genel.addRow(t("settings.output"), self.combo_hedef)

        self.spin_bekleme = QDoubleSpinBox()
        self.spin_bekleme.setRange(0.0, 5.0)
        self.spin_bekleme.setSingleStep(0.5)
        self.spin_bekleme.setSuffix(t("settings.delay_suffix"))
        form_genel.addRow(t("settings.delay"), self.spin_bekleme)

        self.tabs.addTab(tab_genel, svg_icon("settings", "#38bdf8", 15), t("settings.tab_general"))

        # --- TAB 2: Görünüm / Appearance ---
        tab_gorunum = QWidget()
        v_gorunum = QVBoxLayout(tab_gorunum)
        v_gorunum.setSpacing(12)
        v_gorunum.setContentsMargins(8, 8, 8, 8)
        form_gorunum = QFormLayout()
        form_gorunum.setSpacing(12)

        pad_op_row = QHBoxLayout()
        self.slider_pad_opaklik = QSlider(Qt.Orientation.Horizontal)
        self.slider_pad_opaklik.setRange(15, 100)
        self.lbl_pad_opaklik_val = QLabel("85%")
        self.lbl_pad_opaklik_val.setFixedWidth(40)
        self.slider_pad_opaklik.valueChanged.connect(lambda v: self.lbl_pad_opaklik_val.setText(f"{v}%"))
        pad_op_row.addWidget(self.slider_pad_opaklik, 1)
        pad_op_row.addWidget(self.lbl_pad_opaklik_val)
        form_gorunum.addRow(t("settings.pad_opacity"), pad_op_row)

        full_op_row = QHBoxLayout()
        self.slider_tam_opaklik = QSlider(Qt.Orientation.Horizontal)
        self.slider_tam_opaklik.setRange(10, 100)
        self.lbl_tam_opaklik_val = QLabel("36%")
        self.lbl_tam_opaklik_val.setFixedWidth(40)
        self.slider_tam_opaklik.valueChanged.connect(lambda v: self.lbl_tam_opaklik_val.setText(f"{v}%"))
        full_op_row.addWidget(self.slider_tam_opaklik, 1)
        full_op_row.addWidget(self.lbl_tam_opaklik_val)
        form_gorunum.addRow(t("settings.full_opacity"), full_op_row)
        v_gorunum.addLayout(form_gorunum)

        self.chk_hayalet = QCheckBox(t("settings.chk_ghost"))
        self.chk_kilitli = QCheckBox(t("settings.chk_lock"))
        v_gorunum.addWidget(self.chk_hayalet)
        v_gorunum.addWidget(self.chk_kilitli)
        v_gorunum.addStretch(1)

        self.tabs.addTab(tab_gorunum, svg_icon("contrast-2", "#38bdf8", 15), t("settings.tab_appearance"))

        # --- TAB 3: Kalem & Jestler / Pen & Gestures ---
        tab_kalem = QWidget()
        v_kalem = QVBoxLayout(tab_kalem)
        v_kalem.setSpacing(10)
        v_kalem.setContentsMargins(8, 8, 8, 8)
        form_kalem = QFormLayout()
        form_kalem.setSpacing(10)

        self.spin_min_basinc = QDoubleSpinBox()
        self.spin_min_basinc.setRange(0.0, 0.5)
        self.spin_min_basinc.setSingleStep(0.01)
        self.spin_min_basinc.setDecimals(2)
        form_kalem.addRow(t("settings.min_pressure"), self.spin_min_basinc)
        v_kalem.addLayout(form_kalem)

        self.chk_basinc = QCheckBox(t("settings.chk_pressure"))
        self.chk_titreme = QCheckBox(t("settings.chk_filter"))
        self.chk_palm = QCheckBox(t("settings.chk_palm"))
        self.chk_jestler = QCheckBox(t("settings.chk_gestures"))
        self.chk_turkce_sezgi = QCheckBox(t("settings.chk_tr_hint"))
        for chk in (self.chk_basinc, self.chk_titreme, self.chk_palm, self.chk_jestler, self.chk_turkce_sezgi):
            v_kalem.addWidget(chk)
        v_kalem.addStretch(1)

        self.tabs.addTab(tab_kalem, svg_icon("pencil", "#38bdf8", 15), t("settings.tab_pen"))

        # --- TAB 4: AI & Kısayollar / AI & Hotkeys ---
        tab_ai = QWidget()
        form_ai = QFormLayout(tab_ai)
        form_ai.setSpacing(10)
        form_ai.setContentsMargins(8, 8, 8, 8)

        key_row = QHBoxLayout()
        self.edit_api_key = QLineEdit()
        self.edit_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.edit_api_key.setPlaceholderText(t("settings.api_key_placeholder"))
        self.btn_toggle_key = QPushButton(t("settings.show"))
        self.btn_toggle_key.setCheckable(True)
        self.btn_toggle_key.toggled.connect(self._anahtar_gorunurluk_degistir)
        key_row.addWidget(self.edit_api_key, 1)
        key_row.addWidget(self.btn_toggle_key)
        form_ai.addRow(t("settings.api_key"), key_row)

        self.lbl_key_status = QLabel("")
        self.lbl_key_status.setWordWrap(True)
        self.lbl_key_status.setStyleSheet("color: #94a3b8; font-size: 8.5pt;")
        form_ai.addRow("", self.lbl_key_status)

        model_row = QHBoxLayout()
        self.combo_model = QComboBox()
        self.combo_model.setEditable(True)
        self.btn_fetch_models = QPushButton(t("settings.fetch_models"))
        self.btn_fetch_models.clicked.connect(self._modelleri_api_den_cek)
        model_row.addWidget(self.combo_model, 1)
        model_row.addWidget(self.btn_fetch_models)
        form_ai.addRow(t("settings.model"), model_row)

        self.edit_hk_toggle = QLineEdit()
        self.edit_hk_full = QLineEdit()
        self.edit_hk_out = QLineEdit()
        self.edit_hold_to_draw = QLineEdit()
        self.edit_hold_to_draw.setPlaceholderText("ctrl+shift")
        form_ai.addRow(t("settings.hk_toggle"), self.edit_hk_toggle)
        form_ai.addRow(t("settings.hk_full"), self.edit_hk_full)
        form_ai.addRow(t("settings.hk_out"), self.edit_hk_out)
        form_ai.addRow(t("settings.hold_to_draw"), self.edit_hold_to_draw)

        self.tabs.addTab(
            tab_ai,
            svg_icon("sparkles", "#34d399", 15),
            t("settings.tab_ai_keys").replace("&", "&&"),
        )

        root_layout.addWidget(self.tabs)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if save_btn is not None:
            save_btn.setText(t("settings.save"))
        if cancel_btn is not None:
            cancel_btn.setText(t("settings.cancel"))
        buttons.accepted.connect(self._kaydet_ve_kapat)
        buttons.rejected.connect(self.reject)
        root_layout.addWidget(buttons)

    def _anahtar_gorunurluk_degistir(self, checked):
        mode = QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        self.edit_api_key.setEchoMode(mode)
        self.btn_toggle_key.setText(t("settings.hide") if checked else t("settings.show"))

    def _ui_dil_listesini_doldur(self, secili_kod=None):
        self.combo_ui_lang.clear()
        self.combo_ui_lang.addItem(t("settings.ui_lang_auto"), "auto")
        for code, name in self.i18n.available_languages():
            self.combo_ui_lang.addItem(f"{name} ({code})", code)
        hedef = secili_kod if secili_kod is not None else getattr(self.config, "ui_dili", "auto")
        idx = self.combo_ui_lang.findData(str(hedef or "auto").lower())
        self.combo_ui_lang.setCurrentIndex(idx if idx >= 0 else 0)

    def _dil_dosyasi_yukle(self):
        dosya, _ = QFileDialog.getOpenFileName(
            self,
            t("settings.import_lang_title"),
            "",
            "JSON (*.json)",
        )
        if not dosya:
            return
        try:
            code, name = self.i18n.import_language_file(dosya)
            self._ui_dil_listesini_doldur(secili_kod=code)
            self.lbl_lang_status.setStyleSheet("color: #34d399; font-size: 8.5pt;")
            self.lbl_lang_status.setText(t("settings.import_lang_ok", name=name, code=code))
            self.lbl_lang_status.setVisible(True)
        except Exception as exc:
            self.lbl_lang_status.setStyleSheet("color: #f87171; font-size: 8.5pt;")
            self.lbl_lang_status.setText(t("settings.import_lang_err", err=exc))
            self.lbl_lang_status.setVisible(True)

    def _modelleri_api_den_cek(self):
        from .engine import GeminiVisionRecognizer

        key = self.edit_api_key.text().strip()
        if not key:
            self.lbl_key_status.setStyleSheet("color: #f87171; font-size: 8.5pt;")
            self.lbl_key_status.setText(t("settings.api_need_key"))
            return

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            ok, modeller, hata = GeminiVisionRecognizer.modelleri_listele(key)
        finally:
            QApplication.restoreOverrideCursor()

        if not ok:
            self.lbl_key_status.setStyleSheet("color: #f87171; font-size: 8.5pt;")
            self.lbl_key_status.setText(t("settings.api_fail", err=hata))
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
        self.lbl_key_status.setText(t("settings.api_ok", count=len(modeller)))

    def _klasor_sec(self):
        secilen = QFileDialog.getExistingDirectory(self, t("settings.notes_dir"), self.edit_notes_dir.text())
        if secilen:
            self.edit_notes_dir.setText(secilen)

    def _ekler_klasoru_sec(self):
        baslangic = self.edit_attachments_dir.text() or self.edit_notes_dir.text()
        secilen = QFileDialog.getExistingDirectory(self, t("settings.attachments_dir"), baslangic)
        if secilen:
            self.edit_attachments_dir.setText(secilen)

    def _degerleri_doldur(self):
        self._ui_dil_listesini_doldur()

        self.combo_recog_lang.clear()
        engine = getattr(self.app_controller, "engine", None)
        win_ink = getattr(engine, "windows_ink", None)
        installed = win_ink.available_recognizers() if (win_ink is not None and hasattr(win_ink, "available_recognizers")) else []
        options, is_dynamic = tanima_dili_seceneklerini_olustur(installed)
        for label, code in options:
            shown = t("settings.recog_lang_auto") if code == "auto" else label
            self.combo_recog_lang.addItem(shown, code)
        if is_dynamic:
            self.lbl_recog_lang_note.setText(t("settings.recog_lang_note_dynamic", count=len(installed)))
        else:
            self.lbl_recog_lang_note.setText(t("settings.recog_lang_note_empty"))
        cur_recog = str(getattr(self.config, "tanima_dili", "auto") or "auto")
        r_idx = self.combo_recog_lang.findData(cur_recog)
        if r_idx >= 0:
            self.combo_recog_lang.setCurrentIndex(r_idx)
        else:
            self.combo_recog_lang.setCurrentText(cur_recog)

        self.edit_api_key.setText(self.config.gemini_api_key or "")
        if self.config.api_key_env_den_mi:
            self.lbl_key_status.setText(t("settings.key_env"))
            self.edit_api_key.setReadOnly(True)
        elif self.config.keyring_status == "hazir":
            self.lbl_key_status.setText(t("settings.key_keyring"))
        else:
            self.lbl_key_status.setText(t("settings.key_status", status=self.config.keyring_status))

        modeller = list(dict.fromkeys([self.config.gemini_model] + list(self.config.model_adaylari)))
        self.combo_model.addItems(modeller)
        self.combo_model.setCurrentText(self.config.gemini_model)

        self.edit_notes_dir.setText(self.config.notes_dir)
        self.edit_attachments_dir.setText(getattr(self.config, "attachments_dir", ""))
        self.spin_bekleme.setValue(float(self.config.bekleme_suresi))

        idx = self.combo_hedef.findData(self.config.cikis_hedefi)
        if idx >= 0:
            self.combo_hedef.setCurrentIndex(idx)

        self.spin_min_basinc.setValue(float(getattr(self.config, "min_basinc_esigi", 0.05)))
        pad_op = int(round(max(0.15, min(1.0, float(getattr(self.config, "pad_opaklik", 0.85)))) * 100))
        tam_op = int(round(max(0.10, min(1.0, float(getattr(self.config, "tam_ekran_opaklik", 0.36)))) * 100))
        self.slider_pad_opaklik.setValue(pad_op)
        self.lbl_pad_opaklik_val.setText(f"{pad_op}%")
        self.slider_tam_opaklik.setValue(tam_op)
        self.lbl_tam_opaklik_val.setText(f"{tam_op}%")
        self.edit_hk_toggle.setText(self.config.hotkey_toggle)
        self.edit_hk_full.setText(self.config.hotkey_fullscreen)
        self.edit_hk_out.setText(self.config.hotkey_output_mode)
        self.edit_hold_to_draw.setText(getattr(self.config, "hold_to_draw_key", "ctrl+shift"))

        self.chk_basinc.setChecked(bool(getattr(self.config, "basinc_duyarliligi_aktif", True)))
        self.chk_titreme.setChecked(bool(getattr(self.config, "titreme_filtresi_aktif", True)))
        self.chk_palm.setChecked(bool(getattr(self.config, "palm_rejection_aktif", True)))
        self.chk_jestler.setChecked(bool(getattr(self.config, "navigasyon_jestleri_aktif", False)))
        self.chk_turkce_sezgi.setChecked(bool(getattr(self.config, "ink_turkce_sezgisi_aktif", False)))
        self.chk_hayalet.setChecked(bool(getattr(self.config, "hayalet_tuval_aktif", True)))
        self.chk_kilitli.setChecked(bool(getattr(self.config, "pad_kilitli", False)))

    def _kaydet_ve_kapat(self):
        self.config.ui_dili = self.combo_ui_lang.currentData() or "auto"
        recog_data = self.combo_recog_lang.currentData()
        recog_text = self.combo_recog_lang.currentText().strip()
        if recog_data is not None and self.combo_recog_lang.itemText(self.combo_recog_lang.currentIndex()) == recog_text:
            self.config.tanima_dili = str(recog_data)
        else:
            self.config.tanima_dili = recog_text or "auto"

        if not self.config.api_key_env_den_mi:
            self.config.gemini_api_key = self.edit_api_key.text().strip()
        model_text = self.combo_model.currentText().strip()
        if model_text:
            self.config.gemini_model = model_text
            if model_text not in self.config.model_adaylari:
                self.config.model_adaylari.insert(0, model_text)

        self.config.notes_dir = self.edit_notes_dir.text().strip()
        self.config.attachments_dir = self.edit_attachments_dir.text().strip()
        bekleme = float(self.spin_bekleme.value())
        self.config.bekleme_suresi = 0.0 if bekleme <= 0.05 else max(0.4, min(bekleme, 5.0))
        self.config.cikis_hedefi = self.combo_hedef.currentData() or "cift"
        self.config.min_basinc_esigi = float(self.spin_min_basinc.value())
        self.config.pad_opaklik = round(self.slider_pad_opaklik.value() / 100.0, 2)
        self.config.tam_ekran_opaklik = round(self.slider_tam_opaklik.value() / 100.0, 2)
        self.config.hotkey_toggle = self.edit_hk_toggle.text().strip() or "<ctrl>+<alt>+n"
        self.config.hotkey_fullscreen = self.edit_hk_full.text().strip() or "<ctrl>+<alt>+m"
        self.config.hotkey_output_mode = self.edit_hk_out.text().strip() or "<ctrl>+<alt>+o"
        self.config.hold_to_draw_key = self.edit_hold_to_draw.text().strip()
        self.config.basinc_duyarliligi_aktif = self.chk_basinc.isChecked()
        self.config.titreme_filtresi_aktif = self.chk_titreme.isChecked()
        self.config.palm_rejection_aktif = self.chk_palm.isChecked()
        self.config.navigasyon_jestleri_aktif = self.chk_jestler.isChecked()
        self.config.ink_turkce_sezgisi_aktif = self.chk_turkce_sezgi.isChecked()
        self.config.hayalet_tuval_aktif = self.chk_hayalet.isChecked()
        self.config.pad_kilitli = self.chk_kilitli.isChecked()
        self.config.kaydet()

        if self.app_controller is not None and hasattr(self.app_controller, "ayarlari_uygula"):
            self.app_controller.ayarlari_uygula()
        self.accept()
