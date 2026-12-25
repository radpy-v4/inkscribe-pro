"""Native PySide6 System Tray Icon (QSystemTrayIcon) replacing pystray."""

from .config import logger
from .i18n import t
from .icons import app_icon, svg_icon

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
        """Özel InkScribe Pro SVG uygulama ikonunu (64x64 QIcon) döndürür."""
        if QSystemTrayIcon is None:
            return None
        svg_ic = app_icon(64)
        if svg_ic is not None and not svg_ic.isNull():
            return svg_ic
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

        act_toggle = QAction(svg_icon("pencil", "#38bdf8", 16), t("tray.toggle"), self.menu)
        act_toggle.triggered.connect(self.app.toggle_yazma_modu)
        self.menu.addAction(act_toggle)

        act_full = QAction(
            svg_icon("minimize" if getattr(self.app, "tam_ekran_mi", False) else "maximize", "#94a3b8", 16),
            t("tray.fullscreen"),
            self.menu,
        )
        act_full.triggered.connect(self.app.toggle_tam_ekran)
        self.menu.addAction(act_full)

        act_undo = QAction(svg_icon("arrow-back-up", "#38bdf8", 16), t("tray.undo"), self.menu)
        act_undo.triggered.connect(self.app.geri_al)
        self.menu.addAction(act_undo)

        if hasattr(self.app, "ayarlari_ac"):
            act_settings = QAction(svg_icon("settings", "#cbd5e1", 16), t("tray.settings"), self.menu)
            act_settings.triggered.connect(self.app.ayarlari_ac)
            self.menu.addAction(act_settings)

        self.menu.addSeparator()

        # Aktarım hedefi alt menüsü
        hedef_menu = self.menu.addMenu(svg_icon("target", "#38bdf8", 16), t("tray.output"))
        hedef_group = QActionGroup(hedef_menu)
        hedef_group.setExclusive(True)
        for label, key, ic_name, ic_color in (
            (t("tray.out_both"), "cift", "target", "#38bdf8"),
            (t("tray.out_screen"), "ekran", "device-desktop", "#34d399"),
            (t("tray.out_txt"), "txt", "file-text", "#fbbf24"),
        ):
            checked = self.app.cikis_hedefi == key
            act = QAction(svg_icon(ic_name, ic_color if checked else "#94a3b8", 15), label, hedef_menu, checkable=True)
            act.setChecked(checked)
            act.triggered.connect(lambda _c=False, k=key: self.app.cikis_hedefi_degistir(k))
            hedef_group.addAction(act)
            hedef_menu.addAction(act)

        # Bekleme süresi alt menüsü
        sure_menu = self.menu.addMenu(svg_icon("clock", "#38bdf8", 16), t("tray.delay"))
        sure_group = QActionGroup(sure_menu)
        sure_group.setExclusive(True)
        for label, val in (
            (t("tray.delay_fast"), 1.5),
            (t("tray.delay_normal"), 2.5),
            (t("tray.delay_relaxed"), 3.5),
            (t("tray.delay_slow"), 5.0),
            (t("tray.delay_manual"), 0.0),
        ):
            is_checked = (self.app.bekleme_suresi <= 0.05) if val == 0.0 else (abs(self.app.bekleme_suresi - val) < 0.1)
            act = QAction(label, sure_menu, checkable=True)
            act.setChecked(is_checked)
            act.triggered.connect(lambda _c=False, v=val: self.app.bekleme_suresi_ayarla(v))
            sure_group.addAction(act)
            sure_menu.addAction(act)

        jest_on = bool(getattr(self.app.config, "navigasyon_jestleri_aktif", False))
        act_gestures = QAction(
            svg_icon("hand-finger", "#34d399" if jest_on else "#64748b", 16),
            t("tray.gestures"),
            self.menu,
            checkable=True,
        )
        act_gestures.setChecked(jest_on)
        act_gestures.triggered.connect(self.app.toggle_navigasyon_jestleri)
        self.menu.addAction(act_gestures)

        # Aktif defter alt menüsü
        defter_menu = self.menu.addMenu(svg_icon("notebook", "#38bdf8", 16), t("tray.notebooks"))
        defter_group = QActionGroup(defter_menu)
        defter_group.setExclusive(True)
        for idx, (ad, _) in enumerate(self.app.storage.defterler):
            act = QAction(ad, defter_menu, checkable=True)
            act.setChecked(self.app.storage.aktif_defter_index == idx)
            act.triggered.connect(lambda _c=False, i=idx: self.app.defter_sec(i))
            defter_group.addAction(act)
            defter_menu.addAction(act)

        if hasattr(self.app, "yeni_defter_diyalogu_ac"):
            defter_menu.addSeparator()
            act_new_nb = QAction(svg_icon("plus", "#34d399", 15), t("menu.new_notebook"), defter_menu)
            act_new_nb.triggered.connect(self.app.yeni_defter_diyalogu_ac)
            defter_menu.addAction(act_new_nb)

        act_open_file = QAction(svg_icon("file-text", "#fbbf24", 16), t("menu.open_txt"), self.menu)
        act_open_file.triggered.connect(self.app.storage.notlar_dosyasini_ac)
        self.menu.addAction(act_open_file)

        act_open_dir = QAction(svg_icon("folder-open", "#fbbf24", 16), t("menu.open_folder"), self.menu)
        act_open_dir.triggered.connect(self.app.storage.defterler_klasorunu_ac)
        self.menu.addAction(act_open_dir)

        self.menu.addSeparator()

        ai_on = bool(self.app.config.ai_modu_aktif)
        act_ai = QAction(
            svg_icon("sparkles" if ai_on else "cpu", "#34d399" if ai_on else "#64748b", 16),
            t("tray.ai"),
            self.menu,
            checkable=True,
        )
        act_ai.setChecked(ai_on)
        act_ai.triggered.connect(lambda _c=False: self.app.toggle_ai_modu())
        self.menu.addAction(act_ai)

        paste_on = bool(self.app.otomatik_yapistir)
        act_paste = QAction(
            svg_icon("keyboard", "#34d399" if paste_on else "#64748b", 16),
            t("tray.auto_type"),
            self.menu,
            checkable=True,
        )
        act_paste.setChecked(paste_on)
        act_paste.triggered.connect(lambda _c=False: self.app.otomatik_yapistir_degistir())
        self.menu.addAction(act_paste)

        enter_on = bool(self.app.otomatik_enter)
        act_enter = QAction(
            svg_icon("corner-down-left", "#34d399" if enter_on else "#64748b", 16),
            t("tray.auto_enter"),
            self.menu,
            checkable=True,
        )
        act_enter.setChecked(enter_on)
        act_enter.triggered.connect(lambda _c=False: self.app.otomatik_enter_degistir())
        self.menu.addAction(act_enter)

        startup_on = bool(self.app.config.baslangic_durumu_al())
        act_startup = QAction(
            svg_icon("rocket", "#34d399" if startup_on else "#64748b", 16),
            t("tray.startup"),
            self.menu,
            checkable=True,
        )
        act_startup.setChecked(startup_on)
        act_startup.triggered.connect(lambda _c=False: self.app.config.baslangic_durumu_degistir())
        self.menu.addAction(act_startup)

        self.menu.addSeparator()

        act_quit = QAction(svg_icon("power", "#ef4444", 16), t("tray.quit"), self.menu)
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
