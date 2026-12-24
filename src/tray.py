"""Native PySide6 System Tray Icon (QSystemTrayIcon) replacing pystray."""

from .config import logger

try:
    from PySide6.QtCore import QObject, Qt, QPointF
    from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
    from PySide6.QtWidgets import QMenu, QSystemTrayIcon
except Exception as _e:
    QObject = object
    QSystemTrayIcon = None
    logger.warning(f"[Tepsi] PySide6 QSystemTrayIcon import edilemedi: {_e}")


class TrayManager:
    """Windows sistem tepsisi simgesi (System Tray) ve sağ tık menüsünü yönetir."""

    def __init__(self, app_controller):
        self.app = app_controller
        self.tray_icon = None
        self.menu = None

    def icon_gorseli_uret(self):
        """64x64 QIcon oluşturur (koyu arka plan + camgöbeği/kehribar kalem)."""
        if QSystemTrayIcon is None:
            return None
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setBrush(QColor("#0f172a"))
        painter.setPen(QPen(QColor("#38bdf8"), 3))
        painter.drawRoundedRect(4, 4, 56, 56, 12, 12)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#38bdf8"))
        painter.drawPolygon(QPolygonF([
            QPointF(46, 14), QPointF(50, 18), QPointF(24, 48), QPointF(16, 48), QPointF(16, 40)
        ]))
        painter.setBrush(QColor("#f59e0b"))
        painter.drawPolygon(QPolygonF([
            QPointF(16, 48), QPointF(14, 52), QPointF(20, 50)
        ]))
        painter.end()
        return QIcon(pixmap)

    def baslat(self):
        if QSystemTrayIcon is None or not QSystemTrayIcon.isSystemTrayAvailable():
            logger.warning("[Tepsi] Sistem tepsisi bu ortamda kullanılamıyor.")
            return

        icon = self.icon_gorseli_uret()
        parent_qobj = getattr(self.app, "window", None)
        if not isinstance(parent_qobj, QObject):
            parent_qobj = self.app if isinstance(self.app, QObject) else None
        self.tray_icon = QSystemTrayIcon(icon, parent_qobj)
        self.tray_icon.setToolTip("InkScribe Pro")
        if hasattr(self.app, "setWindowIcon") and icon is not None:
            self.app.setWindowIcon(icon)

        self.menu = QMenu()
        self.menu.aboutToShow.connect(self._menuyu_guncelle)
        self._menuyu_guncelle()

        self.tray_icon.setContextMenu(self.menu)
        self.tray_icon.activated.connect(self._tepsi_tiklandi)
        self.tray_icon.show()

    def _tepsi_tiklandi(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.app.toggle_yazma_modu()

    def _menuyu_guncelle(self):
        if self.menu is None:
            return
        self.menu.clear()

        act_toggle = QAction("✍️ Not Pedi Göster/Gizle (Ctrl+Alt+N)", self.menu)
        act_toggle.triggered.connect(self.app.toggle_yazma_modu)
        self.menu.addAction(act_toggle)

        act_full = QAction("⛶ Tam Ekran / Mini Pad (Ctrl+Alt+M)", self.menu)
        act_full.triggered.connect(self.app.toggle_tam_ekran)
        self.menu.addAction(act_full)

        act_undo = QAction("↶ Son Çizimi Geri Al", self.menu)
        act_undo.triggered.connect(self.app.geri_al)
        self.menu.addAction(act_undo)

        if hasattr(self.app, "ayarlari_ac"):
            act_settings = QAction("⚙️ Ayarlar / API Anahtarı...", self.menu)
            act_settings.triggered.connect(self.app.ayarlari_ac)
            self.menu.addAction(act_settings)

        self.menu.addSeparator()

        # Aktarım hedefi alt menüsü
        hedef_menu = self.menu.addMenu("🎯 Aktarım Hedefi")
        hedef_group = QActionGroup(hedef_menu)
        hedef_group.setExclusive(True)
        for label, key in (
            ("🎯 Hem Ekran Hem TXT (Çift)", "cift"),
            ("🖥️ Sadece Ekran (İmlece Yaz)", "ekran"),
            ("📝 Sadece TXT (Sessiz Defter)", "txt"),
        ):
            act = QAction(label, hedef_menu, checkable=True)
            act.setChecked(self.app.cikis_hedefi == key)
            act.triggered.connect(lambda checked=False, k=key: self.app.cikis_hedefi_degistir(k))
            hedef_group.addAction(act)
            hedef_menu.addAction(act)

        # Bekleme süresi alt menüsü
        sure_menu = self.menu.addMenu("⏱️ Yazma Bekleme Süresi")
        sure_group = QActionGroup(sure_menu)
        sure_group.setExclusive(True)
        for label, val in (
            ("🐇 Hızlı (1.5 sn)", 1.5),
            ("⚖️ Normal (2.5 sn - Önerilen)", 2.5),
            ("🐢 Rahat (3.5 sn)", 3.5),
            ("🛋️ Çok Rahat (5.0 sn)", 5.0),
            ("✋ Manuel (Sadece [↵ Gönder] ile)", 0.0),
        ):
            act = QAction(label, sure_menu, checkable=True)
            is_checked = (self.app.bekleme_suresi <= 0.05) if val == 0.0 else (abs(self.app.bekleme_suresi - val) < 0.1)
            act.setChecked(is_checked)
            act.triggered.connect(lambda checked=False, v=val: self.app.bekleme_suresi_ayarla(v))
            sure_group.addAction(act)
            sure_menu.addAction(act)

        act_gestures = QAction("✍️ Gezinme Jestleri (Enter ↵ / Tab ⇥)", self.menu, checkable=True)
        act_gestures.setChecked(bool(getattr(self.app.config, "navigasyon_jestleri_aktif", False)))
        act_gestures.triggered.connect(self.app.toggle_navigasyon_jestleri)
        self.menu.addAction(act_gestures)

        # Aktif defter alt menüsü
        defter_menu = self.menu.addMenu("📁 Aktif Defter")
        defter_group = QActionGroup(defter_menu)
        defter_group.setExclusive(True)
        ikonlar = {"Genel": "📝", "Ders Notları": "📘", "Yapılacaklar": "✅", "Fikirler": "💡"}
        for idx, (ad, _) in enumerate(self.app.storage.defterler):
            act = QAction(f"{ikonlar.get(ad, '📓')} {ad}", defter_menu, checkable=True)
            act.setChecked(self.app.storage.aktif_defter_index == idx)
            act.triggered.connect(lambda checked=False, i=idx: self.app.defter_sec(i))
            defter_group.addAction(act)
            defter_menu.addAction(act)

        if hasattr(self.app, "yeni_defter_diyalogu_ac"):
            defter_menu.addSeparator()
            act_new_nb = QAction("➕ Yeni Defter Oluştur...", defter_menu)
            act_new_nb.triggered.connect(self.app.yeni_defter_diyalogu_ac)
            defter_menu.addAction(act_new_nb)

        act_open_file = QAction("📂 Bu Defteri Aç (.txt)", self.menu)
        act_open_file.triggered.connect(self.app.storage.notlar_dosyasini_ac)
        self.menu.addAction(act_open_file)

        act_open_dir = QAction("📁 Defterler Klasörünü Aç", self.menu)
        act_open_dir.triggered.connect(self.app.storage.defterler_klasorunu_ac)
        self.menu.addAction(act_open_dir)

        self.menu.addSeparator()

        act_ai = QAction("⚡ Vision AI (Gemini) Hibrit", self.menu, checkable=True)
        act_ai.setChecked(bool(self.app.config.ai_modu_aktif))
        act_ai.triggered.connect(lambda checked=False: self.app.toggle_ai_modu())
        self.menu.addAction(act_ai)

        act_paste = QAction("📋 Otomatik İmlece Yaz", self.menu, checkable=True)
        act_paste.setChecked(bool(self.app.otomatik_yapistir))
        act_paste.triggered.connect(lambda checked=False: self.app.otomatik_yapistir_degistir())
        self.menu.addAction(act_paste)

        act_enter = QAction("⏎ Otomatik Enter Tuşu", self.menu, checkable=True)
        act_enter.setChecked(bool(self.app.otomatik_enter))
        act_enter.triggered.connect(lambda checked=False: self.app.otomatik_enter_degistir())
        self.menu.addAction(act_enter)

        act_startup = QAction("🚀 Windows Açılışında Başlat", self.menu, checkable=True)
        act_startup.setChecked(bool(self.app.config.baslangic_durumu_al()))
        act_startup.triggered.connect(lambda checked=False: self.app.config.baslangic_durumu_degistir())
        self.menu.addAction(act_startup)

        self.menu.addSeparator()

        act_quit = QAction("❌ Programdan Çık", self.menu)
        act_quit.triggered.connect(self.app.programi_kapat)
        self.menu.addAction(act_quit)

    def notify(self, message, title="InkScribe Pro"):
        if self.tray_icon is not None:
            try:
                self.tray_icon.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 3000)
            except Exception as e:
                logger.debug(f"Tepsi bildirimi hatası: {e}")

    def durdur(self):
        if self.tray_icon is not None:
            try:
                self.tray_icon.hide()
            except Exception:
                pass
