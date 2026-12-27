"""PySide6 main window & workflow controller for InkScribe Pro."""

import ctypes
import os
import threading
import time
from PIL import Image, ImageChops

from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizeGrip,
    QSlider,
    QVBoxLayout,
    QWidget,
)

try:
    from pynput import keyboard
except ImportError:
    keyboard = None

try:
    import winrt.windows.foundation as foundation
    import winrt.windows.ui.input.inking as inking
except Exception:
    inking = None
    foundation = None

from .canvas import InkCanvasWidget
from .config import APP_DIR, DEBUG_KAYDET, ConfigManager, logger, setup_logging
from .engine import RecognitionEngine
from .filter import TitremeFiltresi
from .gestures import (
    dikey_cizgi_jesti_mi,
    enter_kancasi_jesti_mi,
    karalama_jesti_mi,
    sagdan_sola_cizgi_jesti_mi,
    soldan_saga_cizgi_jesti_mi,
)
from .hotkeys import GlobalHotkeyManager, extract_wm_hotkey_id
from .i18n import set_global_language, t
from .icons import app_icon, app_pixmap, svg_icon, svg_pixmap
from .input import InputInjector
from .session import (
    StrokePoint,
    UndoManager,
    build_winrt_stroke_container,
    render_cropped_strokes_to_pil,
    render_strokes_to_pil,
    scale_strokes,
    stroke_intersects_bbox,
)
from .settings_dialog import AyarlarDialog
from .storage import (
    NotebookManager,
    benzersiz_png_yolu_uret,
    en_yakin_basligi_bul,
    eskiz_dosya_adi_temizle,
    goreceli_markdown_baglantisi_olustur,
)
from .tray import TrayManager
from .window import RawInputPenDetector, WindowStyleController, handle_wm_mouseactivate, hold_to_draw_aktif_mi

user32 = getattr(ctypes.windll, "user32", None) if hasattr(ctypes, "windll") else None
Point = StrokePoint


class _UiBridge(QObject):
    """Thread-safe Qt signal bridge delivering worker callbacks to the UI thread."""

    call_requested = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.call_requested.connect(self._execute, Qt.ConnectionType.QueuedConnection)

    def _execute(self, callback):
        try:
            callback()
        except Exception:
            logger.exception("[UI Bridge] Arayüz callback'i başarısız oldu.")


class _DraggableHeader(QFrame):
    """Top title bar supporting drag-to-move in Mini Pad mode."""

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._controller = controller
        self._dragging = False
        self._drag_offset = None

    def mousePressEvent(self, event):
        if (
            not self._controller.tam_ekran_mi
            and not getattr(self._controller.config, "pad_kilitli", False)
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self._controller.window.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and self._drag_offset is not None:
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            self._controller.window.move(new_pos)
            self._controller.pad_x = new_pos.x()
            self._controller.pad_y = new_pos.y()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging:
            self._dragging = False
            self._drag_offset = None
            self._controller._pencere_geometrisini_kaydet()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class _InkScribeWindow(QWidget):
    """Frameless PySide6 window delegating resize, key, and paint hooks to the controller."""

    def __init__(self, controller):
        super().__init__()
        self._controller = controller

    def paintEvent(self, event):
        if not self._controller.tam_ekran_mi:
            painter = QPainter(self)
            painter.setPen(QPen(QColor("#38bdf8"), 2))
            painter.drawRect(self.rect().adjusted(1, 1, -1, -1))
            painter.end()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._controller._pencere_yeniden_boyutlandi()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if not self._controller.tam_ekran_mi:
            self._controller._pencere_geometrisini_kaydet()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self._controller.programi_kapat()
            else:
                self._controller.yazma_modunu_kapat()
            event.accept()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._controller.aninda_donustur()
            event.accept()
            return
        if event.matches(QKeySequence.StandardKey.Undo):
            self._controller.geri_al()
            event.accept()
            return
        super().keyPressEvent(event)

    def nativeEvent(self, event_type, message):
        ma_res = handle_wm_mouseactivate(
            event_type,
            message,
            noactivate=not getattr(self._controller, "tam_ekran_mi", False),
        )
        if ma_res is not None:
            return ma_res
        hk_id = extract_wm_hotkey_id(event_type, message)
        if hk_id is not None:
            mgr = getattr(self._controller, "hotkey_listener", None)
            if mgr is not None and hasattr(mgr, "handle_hotkey_id") and mgr.handle_hotkey_id(hk_id):
                return True, 0
        raw_det = getattr(self._controller, "raw_input_detector", None)
        if raw_det is not None:
            kaynak = raw_det.parse_wm_input(event_type, message)
            if kaynak is not None:
                self._controller._raw_input_olayi(kaynak)
        return super().nativeEvent(event_type, message)


def _buton_stili(renk, bg_renk, hover_bg=None):
    hover = hover_bg or bg_renk
    return (
        f"QPushButton {{ background-color: {bg_renk}; color: {renk}; "
        f"border: 1px solid {renk}; border-radius: 5px; padding: 3px 8px; "
        f"font-family: 'Segoe UI'; font-size: 9pt; font-weight: bold; }}"
        f"QPushButton:hover {{ background-color: {hover}; }}"
    )


_TOOLTIP_STILI = (
    "QToolTip { background-color: #0f172a; color: #f8fafc; "
    "border: 1px solid #38bdf8; border-radius: 4px; padding: 4px 8px; "
    "font-family: 'Segoe UI'; font-size: 9pt; }"
)

_MENU_STILI = (
    "QMenu { background-color: #0f172a; color: #e2e8f0; border: 1px solid #0284c7; "
    "border-radius: 6px; padding: 4px; min-width: 230px; font-family: 'Segoe UI'; font-size: 9.5pt; }"
    "QMenu::item { padding: 6px 20px 6px 10px; border-radius: 4px; }"
    "QMenu::item:selected { background-color: #0284c7; color: #ffffff; }"
    "QMenu::separator { height: 1px; background: #1e293b; margin: 4px 8px; }"
)


class _FloatingBubble(QWidget):
    """Katlanmış durumda ekranda yüzen, sürüklenebilir, tek tıkla pedi orijinal konumunda açan simge."""

    def __init__(self, controller):
        super().__init__()
        self._controller = controller
        self._press_global = None
        self._drag_offset = None
        self._dragged = False
        self._hovered = False

        self.setFixedSize(52, 52)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(t("tip.bubble"))
        self._styles = WindowStyleController(self, user32)

    def showEvent(self, event):
        super().showEvent(event)
        self._styles.noactivate_ayarla()

    def nativeEvent(self, event_type, message):
        ma_res = handle_wm_mouseactivate(event_type, message, noactivate=True)
        if ma_res is not None:
            return ma_res
        return super().nativeEvent(event_type, message)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        bg = QColor(14, 116, 144, 235) if self._hovered else QColor(15, 23, 42, 230)
        border = QColor("#00ffcc") if self._hovered else QColor("#38bdf8")
        painter.setBrush(bg)
        painter.setPen(QPen(border, 2.2))
        painter.drawEllipse(3, 3, self.width() - 6, self.height() - 6)

        pm = app_pixmap(34)
        if pm is not None:
            x = (self.width() - 34) // 2
            y = (self.height() - 34) // 2
            painter.drawPixmap(x, y, pm)
        else:
            font = QFont("Segoe UI Emoji", 17)
            painter.setFont(font)
            painter.setPen(QColor("#f8fafc"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "✍️")
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_global = event.globalPosition().toPoint()
            self._drag_offset = self._press_global - self.frameGeometry().topLeft()
            self._dragged = False
            event.accept()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self._sag_tik_menusu_goster(event.globalPosition().toPoint())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press_global is not None and self._drag_offset is not None:
            cur = event.globalPosition().toPoint()
            if (cur - self._press_global).manhattanLength() >= 6:
                self._dragged = True
            if self._dragged:
                new_pos = cur - self._drag_offset
                self.move(new_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._press_global is not None:
            was_dragged = self._dragged
            self._press_global = None
            self._drag_offset = None
            self._dragged = False
            if was_dragged:
                self._controller._bubble_konumunu_kaydet()
            else:
                self._controller.yuzer_simgeyi_ac()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _sag_tik_menusu_goster(self, global_pos):
        menu = QMenu(self)
        menu.setStyleSheet(_MENU_STILI)
        menu.addAction(svg_icon("pencil", "#38bdf8", 15), t("menu.restore_pad")).triggered.connect(
            self._controller.yuzer_simgeyi_ac
        )
        menu.addSeparator()
        menu.addAction(svg_icon("x", "#ef4444", 15), t("menu.hide_completely")).triggered.connect(
            self._controller.yazma_modunu_kapat
        )
        menu.exec(global_pos)


class ArkaPlanNotDonusturucu:
    """Grafik tabletler ve dokunmatik ekranlar için basınç duyarlı PySide6 iş akışı kontrolcüsü."""

    def __init__(self, qt_app=None):
        self._closing = False
        self.qt_app = qt_app or QApplication.instance()
        self.window = _InkScribeWindow(self)
        self.root = self.window
        self._ui_bridge = _UiBridge(self.window)
        self.undo_manager = UndoManager(limit=20)
        self.input_injector = InputInjector(keyboard, user32)
        self.window_styles = WindowStyleController(self.window, user32)

        # Çekirdek modüller
        self.config = ConfigManager(APP_DIR)
        set_global_language(getattr(self.config, "ui_dili", "auto"), app_dir=self.config.app_dir)
        self.storage = NotebookManager(self.config.notes_dir)
        self.engine = RecognitionEngine()
        if getattr(self.engine, "windows_ink", None) is not None and hasattr(self.engine.windows_ink, "set_language"):
            self.engine.windows_ink.set_language(getattr(self.config, "tanima_dili", "auto"))
        self.tray = TrayManager(self)

        # Ekran boyutları
        screen = QApplication.primaryScreen()
        geo = screen.availableGeometry() if screen else None
        self.ekran_genislik = geo.width() if geo else 1920
        self.ekran_yukseklik = geo.height() if geo else 1080
        self.dpi_scale = float(self.window.devicePixelRatioF() or 1.0)

        # Çift mod ve kalıcı Mini Pad geometrisi
        self.tam_ekran_mi = False
        self.pad_genislik = self.config.pad_genislik or 880
        self.pad_yukseklik = self.config.pad_yukseklik or 420
        self.pad_genislik = max(680, min(self.pad_genislik, self.ekran_genislik))
        self.pad_yukseklik = max(280, min(self.pad_yukseklik, self.ekran_yukseklik))
        default_x = max(20, self.ekran_genislik - self.pad_genislik - 30)
        default_y = max(20, self.ekran_yukseklik - self.pad_yukseklik - 60)
        self.pad_x = self._ekrana_sigdir(self.config.pad_x, default_x, self.ekran_genislik - self.pad_genislik)
        self.pad_y = self._ekrana_sigdir(self.config.pad_y, default_y, self.ekran_yukseklik - self.pad_yukseklik)

        # Çizim durumu ve zamanlayıcı bayrakları
        self.titreme_filtresi = TitremeFiltresi(aktif=getattr(self.config, "titreme_filtresi_aktif", True))
        self.aktif_noktalar = []
        self.tum_stroke_noktalari = []
        self.stroke_baslangic_zamani = 0.0
        self.son_yazma_zamani = time.monotonic()
        self.bekleme_suresi = float(getattr(self.config, "bekleme_suresi", 2.5))

        self.isleniyor = False
        self.yazma_modu_aktif = False
        self.cizim_yapildi = False
        self.bekleyen_yeni_satir = 0
        self.bekleyen_tab = 0
        self.son_hedef_hwnd = None
        self.otomatik_yapistir = True
        self.otomatik_enter = False
        self.cikis_hedefi = getattr(self.config, "cikis_hedefi", "cift")

        # son gönderilen çizim kurtarma tamponu
        self._son_gonderilen_resim = None
        self._son_gonderilen_vuruslar = []
        self._toast_aktif = False
        self._son_boyut = (self.pad_genislik, self.pad_yukseklik)

        # Qt zamanlayıcıları
        self._debounce_timer = QTimer(self.window)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.timeout.connect(self._otomatik_donustur_tetikle)

        self._toast_timer = QTimer(self.window)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._toast_temizle_ve_guncelle)

        # Arayüz kurulumu
        self.raw_input_detector = RawInputPenDetector(user32_module=user32, logger=logger)
        self._son_kalem_raw_zamani = 0.0
        self._son_mouse_raw_zamani = 0.0
        self.katli_mi = False
        self.floating_bubble = _FloatingBubble(self)
        self.window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.window.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
        if not self.qt_app.styleSheet():
            self.qt_app.setStyleSheet(_TOOLTIP_STILI)
        self.window.setMinimumSize(680, 280)
        ic = app_icon(64)
        if ic is not None and not ic.isNull():
            self.window.setWindowIcon(ic)
            self.qt_app.setWindowIcon(ic)
        self._arayuz_olustur()
        self.dil_metinlerini_yenile()
        self._canvas_ayarlarini_senkronla()
        self.pencere_boyutunu_guncelle()

        # Global kısayollar ve tepsi
        self.hotkey_listener = None
        self._global_kisayollari_kur()
        self.tray.baslat()

        hk_t = self.config.hotkey_toggle.upper().replace("<", "").replace(">", "")
        hk_f = self.config.hotkey_fullscreen.upper().replace("<", "").replace(">", "")
        hk_o = self.config.hotkey_output_mode.upper().replace("<", "").replace(">", "")
        logger.info("[3/3] PySide6 Dinleyici aktif!")
        logger.info(f"      [{hk_t}] = Not Pedini Göster/Gizle | [{hk_f}] = Mini/Tam Ekran | [{hk_o}] = Çıkış Modu")

        QTimer.singleShot(150, self.yazma_modunu_ac)
        QTimer.singleShot(400, self._baslangic_kontrolleri)

    def setWindowIcon(self, icon):
        if getattr(self, "window", None) is not None:
            self.window.setWindowIcon(icon)

    @staticmethod
    def _ekrana_sigdir(deger, varsayilan, ust_sinir):
        if deger is None:
            return varsayilan
        return max(0, min(int(deger), max(0, int(ust_sinir))))

    def _arayuz_olustur(self):
        root_layout = QVBoxLayout(self.window)
        root_layout.setContentsMargins(2, 2, 2, 2)
        root_layout.setSpacing(0)

        # 1. Üst başlık ve aksiyon çubuğu
        self.header = _DraggableHeader(self, self.window)
        self.header.setFixedHeight(44)
        self.header.setStyleSheet("background-color: #1e293b; border-bottom: 1px solid #334155;")
        h_layout = QHBoxLayout(self.header)
        h_layout.setContentsMargins(10, 4, 8, 4)
        h_layout.setSpacing(6)

        self.lbl_logo = QLabel()
        self.lbl_logo.setStyleSheet("border: none; background: transparent;")
        logo_pm = app_pixmap(22)
        if logo_pm is not None:
            self.lbl_logo.setPixmap(logo_pm)
        h_layout.addWidget(self.lbl_logo)

        self.lbl_baslik = QLabel("INKSCRIBE PRO")
        self.lbl_baslik.setStyleSheet(
            "color: #38bdf8; font-family: 'Segoe UI'; font-size: 9.5pt; font-weight: bold; border: none;"
        )
        h_layout.addWidget(self.lbl_baslik)

        ic_size = QSize(15, 15)

        self.btn_defter = QPushButton()
        self.btn_defter.setIcon(svg_icon("notebook", "#38bdf8", 15))
        self.btn_defter.setIconSize(ic_size)
        self.btn_defter.setToolTip("Aktif not defterini değiştir, yeni defter aç veya TXT dosyasını görüntüle")
        self.btn_defter.setStyleSheet(_buton_stili("#38bdf8", "#0f2b48", "#164e63"))
        self.btn_defter.clicked.connect(self._defter_menusu_goster)
        h_layout.addWidget(self.btn_defter)

        h_layout.addStretch(1)

        self.btn_tab = QPushButton("Tab")
        self.btn_tab.setIcon(svg_icon("indent-increase", "#a78bfa", 15))
        self.btn_tab.setIconSize(ic_size)
        self.btn_tab.setToolTip("Aktif uygulamaya Tab tuşu gönder (girinti ekle)")
        self.btn_tab.setStyleSheet(_buton_stili("#a78bfa", "#4c1d95", "#5b21b6"))
        self.btn_tab.clicked.connect(self._tab_butonu_tiklandi)
        h_layout.addWidget(self.btn_tab)

        self.btn_ai = QPushButton()
        self.btn_ai.setIconSize(ic_size)
        self.btn_ai.setToolTip("Gemini Vision AI Hibrit modunu aç/kapat (çevrimdışı Windows Ink ↔ çevrimiçi AI)")
        self.btn_ai.clicked.connect(lambda: self.toggle_ai_modu())
        h_layout.addWidget(self.btn_ai)

        self.btn_gonder = QPushButton("Gönder")
        self.btn_gonder.setIcon(svg_icon("corner-down-left", "#34d399", 15))
        self.btn_gonder.setIconSize(ic_size)
        self.btn_gonder.setToolTip("Tuvaldeki el yazısını hemen metne dönüştür ve aktar (Enter)")
        self.btn_gonder.setStyleSheet(_buton_stili("#34d399", "#064e3b", "#065f46"))
        self.btn_gonder.clicked.connect(self.aninda_donustur)
        h_layout.addWidget(self.btn_gonder)

        self.btn_eskiz = QPushButton("Eskiz")
        self.btn_eskiz.setIcon(svg_icon("photo", "#38bdf8", 15))
        self.btn_eskiz.setIconSize(ic_size)
        self.btn_eskiz.setToolTip("Çizimi kırpılmış PNG olarak kaydet ve Markdown bağlantısı (![...](...)) ekle")
        self.btn_eskiz.setStyleSheet(_buton_stili("#38bdf8", "#0f2b48", "#164e63"))
        self.btn_eskiz.clicked.connect(self.eskiz_olarak_kaydet)
        h_layout.addWidget(self.btn_eskiz)

        self.btn_geri_al = QPushButton()
        self.btn_geri_al.setIcon(svg_icon("arrow-back-up", "#38bdf8", 16))
        self.btn_geri_al.setIconSize(QSize(16, 16))
        self.btn_geri_al.setToolTip("Son çizgiyi veya silinen tuvali geri al (Ctrl+Z)")
        self.btn_geri_al.setStyleSheet(_buton_stili("#38bdf8", "#0369a1", "#0284c7"))
        self.btn_geri_al.clicked.connect(self.geri_al)
        h_layout.addWidget(self.btn_geri_al)

        self.btn_temizle = QPushButton("Temizle")
        self.btn_temizle.setIcon(svg_icon("eraser", "#f59e0b", 15))
        self.btn_temizle.setIconSize(ic_size)
        self.btn_temizle.setToolTip("Tuvali temizle (Geri Al veya Ctrl+Z ile geri alınabilir)")
        self.btn_temizle.setStyleSheet(_buton_stili("#f59e0b", "#78350f", "#92400e"))
        self.btn_temizle.clicked.connect(lambda: self.ekrani_temizle(yedekle=True))
        h_layout.addWidget(self.btn_temizle)

        self.btn_hayalet = QPushButton()
        self.btn_hayalet.setIconSize(QSize(16, 16))
        self.btn_hayalet.setToolTip("Hayalet Tuval: Mouse alttaki uygulamaya geçer, kalem tuvale yazar")
        self.btn_hayalet.clicked.connect(self.toggle_hayalet_tuval)
        h_layout.addWidget(self.btn_hayalet)

        self.btn_kilitle = QPushButton()
        self.btn_kilitle.setIconSize(QSize(16, 16))
        self.btn_kilitle.setToolTip("Mini Pad konumunu ve boyutunu kilitle/aç")
        self.btn_kilitle.clicked.connect(self.toggle_pad_kilidi)
        h_layout.addWidget(self.btn_kilitle)

        self.btn_ayarlar = QPushButton()
        self.btn_ayarlar.setIcon(svg_icon("settings", "#cbd5e1", 16))
        self.btn_ayarlar.setIconSize(QSize(16, 16))
        self.btn_ayarlar.setToolTip("Ayarlar ve API Anahtarı")
        self.btn_ayarlar.setStyleSheet(_buton_stili("#cbd5e1", "#334155", "#475569"))
        self.btn_ayarlar.clicked.connect(self.ayarlari_ac)
        h_layout.addWidget(self.btn_ayarlar)

        self.btn_mod = QPushButton()
        self.btn_mod.setIcon(svg_icon("maximize", "#94a3b8", 16))
        self.btn_mod.setIconSize(QSize(16, 16))
        self.btn_mod.setToolTip("Tam Ekran / Yüzen Mini Pad (Ctrl+Alt+M)")
        self.btn_mod.setStyleSheet(_buton_stili("#94a3b8", "#334155", "#475569"))
        self.btn_mod.clicked.connect(self.toggle_tam_ekran)
        h_layout.addWidget(self.btn_mod)

        self.btn_kapat = QPushButton()
        self.btn_kapat.setIcon(svg_icon("x", "#ef4444", 16))
        self.btn_kapat.setIconSize(QSize(16, 16))
        self.btn_kapat.setToolTip("Yüzer simgeye küçült (tıklayınca orijinal konumunda açılır; tamamen gizle: Ctrl+Alt+N)")
        self.btn_kapat.setStyleSheet(_buton_stili("#ef4444", "#7f1d1d", "#991b1b"))
        self.btn_kapat.clicked.connect(self.yuzer_simgeye_katla)
        h_layout.addWidget(self.btn_kapat)

        root_layout.addWidget(self.header)

        # 2. Basınç duyarlı çizim tuvali
        self.canvas = InkCanvasWidget(self.window, titreme_filtresi=self.titreme_filtresi)
        self.canvas.stroke_started.connect(self._vurus_basladi)
        self.canvas.stroke_finished.connect(self._vurus_bitti)
        self.canvas.strokes_erased.connect(self._silgi_ile_silindi)
        root_layout.addWidget(self.canvas, 1)

        # 3. Alt durum, önizleme ve kontrol çubuğu
        self.footer = QFrame(self.window)
        self.footer.setFixedHeight(42)
        self.footer.setStyleSheet("background-color: #0b1120; border-top: 1px solid #1e293b;")
        f_layout = QHBoxLayout(self.footer)
        f_layout.setContentsMargins(12, 4, 4, 4)
        f_layout.setSpacing(8)

        self.lbl_durum = QLabel("")
        self.lbl_durum.setStyleSheet(
            "color: #94a3b8; font-family: 'Segoe UI'; font-size: 9pt; border: none;"
        )
        f_layout.addWidget(self.lbl_durum, 1)

        self.lbl_hold_to_draw = QLabel(t("status.hold_to_draw"))
        self.lbl_hold_to_draw.setStyleSheet(
            "background-color: #064e3b; color: #34d399; border: 1px solid #34d399; "
            "border-radius: 4px; padding: 2px 7px; font-family: 'Segoe UI'; font-size: 8.5pt; font-weight: bold;"
        )
        self.lbl_hold_to_draw.setVisible(False)
        f_layout.addWidget(self.lbl_hold_to_draw)

        self._hold_to_draw_aktif = False
        self.hold_timer = QTimer(self.window)
        self.hold_timer.setInterval(50)
        self.hold_timer.timeout.connect(self._hold_to_draw_durumunu_guncelle)

        self.lbl_opaklik_ikon = QLabel()
        self.lbl_opaklik_ikon.setToolTip("Yazım alanı opaklığı")
        self.lbl_opaklik_ikon.setStyleSheet("border: none; background: transparent;")
        op_pm = svg_pixmap("contrast-2", "#94a3b8", 14)
        if op_pm is not None:
            self.lbl_opaklik_ikon.setPixmap(op_pm)
        f_layout.addWidget(self.lbl_opaklik_ikon)

        self.lbl_opaklik = QLabel("85%")
        self.lbl_opaklik.setToolTip("Yazım alanı opaklığı")
        self.lbl_opaklik.setStyleSheet(
            "color: #94a3b8; font-family: 'Segoe UI'; font-size: 8.5pt; font-weight: bold; border: none;"
        )
        f_layout.addWidget(self.lbl_opaklik)

        self.slider_opaklik = QSlider(Qt.Orientation.Horizontal, self.footer)
        self.slider_opaklik.setRange(15, 100)
        self.slider_opaklik.setFixedWidth(78)
        self.slider_opaklik.setToolTip("Yazım alanı opaklığını ayarla (15% - 100%)")
        self.slider_opaklik.setStyleSheet(
            "QSlider { background: transparent; border: none; }"
            "QSlider::groove:horizontal { height: 4px; background: #1e293b; border-radius: 2px; }"
            "QSlider::sub-page:horizontal { background: #38bdf8; border-radius: 2px; }"
            "QSlider::handle:horizontal { background: #e2e8f0; border: 1px solid #38bdf8; "
            "width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; }"
        )
        self.slider_opaklik.valueChanged.connect(self._opaklik_degisti)
        self.slider_opaklik.sliderReleased.connect(self._opaklik_kaydet)
        f_layout.addWidget(self.slider_opaklik)

        self.btn_sure = QPushButton()
        self.btn_sure.setIcon(svg_icon("clock", "#38bdf8", 14))
        self.btn_sure.setIconSize(QSize(14, 14))
        self.btn_sure.setToolTip("Yazmayı bıraktıktan sonra otomatik aktarım bekleme süresini değiştir")
        self.btn_sure.setStyleSheet(_buton_stili("#38bdf8", "#0f2b48", "#164e63"))
        self.btn_sure.clicked.connect(self.dongu_bekleme_suresi)
        f_layout.addWidget(self.btn_sure)

        self.btn_cikis = QPushButton()
        self.btn_cikis.setIconSize(QSize(14, 14))
        self.btn_cikis.setToolTip("Aktarım hedefini değiştir (Ekran+TXT / Sadece Ekran / Sadece TXT) — Ctrl+Alt+O")
        self.btn_cikis.clicked.connect(lambda: self.cikis_hedefi_degistir())
        f_layout.addWidget(self.btn_cikis)

        self.size_grip = QSizeGrip(self.footer)
        self.size_grip.setFixedSize(16, 16)
        f_layout.addWidget(self.size_grip, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignRight)

        root_layout.addWidget(self.footer)

    def _pencere_yeniden_boyutlandi(self):
        if not hasattr(self, "canvas"):
            return
        yeni_boyut = (self.canvas.width(), self.canvas.height())
        if not self.tam_ekran_mi:
            self.pad_genislik = self.window.width()
            self.pad_yukseklik = self.window.height()
        if self._son_boyut[0] > 0 and self._son_boyut[1] > 0 and self._son_boyut != yeni_boyut:
            if self.tum_stroke_noktalari and yeni_boyut[0] > 0 and yeni_boyut[1] > 0:
                self._olcekle_noktalari(self._son_boyut, yeni_boyut)
                self._cizimleri_yeniden_olustur()
        if yeni_boyut[0] > 0 and yeni_boyut[1] > 0:
            self._son_boyut = yeni_boyut

    def _aktif_opaklik_al(self):
        if self.tam_ekran_mi:
            return max(0.10, min(1.0, float(getattr(self.config, "tam_ekran_opaklik", 0.36))))
        return max(0.15, min(1.0, float(getattr(self.config, "pad_opaklik", 0.85))))

    def _opaklik_gorunumunu_guncelle(self, opaklik):
        yuzde = int(round(opaklik * 100))
        if hasattr(self, "lbl_opaklik"):
            self.lbl_opaklik.setText(f"{yuzde}%")
        bar_alpha = max(175, min(255, int(round(opaklik * 255))))
        if hasattr(self, "header"):
            self.header.setStyleSheet(
                f"background-color: rgba(30, 41, 59, {bar_alpha}); border-bottom: 1px solid #334155;"
            )
        if hasattr(self, "footer"):
            self.footer.setStyleSheet(
                f"background-color: rgba(11, 17, 32, {bar_alpha}); border-top: 1px solid #1e293b;"
            )

    def _opaklik_degisti(self, yuzde):
        alt_sinir = 10 if self.tam_ekran_mi else 15
        yuzde = max(alt_sinir, min(100, int(yuzde)))
        opaklik = round(yuzde / 100.0, 2)
        if self.tam_ekran_mi:
            self.config.tam_ekran_opaklik = opaklik
        else:
            self.config.pad_opaklik = opaklik
        if hasattr(self, "canvas") and isinstance(self.canvas, InkCanvasWidget):
            self.canvas.pad_opaklik = float(getattr(self.config, "pad_opaklik", 0.85))
            self.canvas.tam_ekran_opaklik = float(getattr(self.config, "tam_ekran_opaklik", 0.36))
            self.canvas.update()
        self._opaklik_gorunumunu_guncelle(opaklik)
        if hasattr(self, "slider_opaklik") and not self.slider_opaklik.isSliderDown():
            self.config.kaydet()

    def _opaklik_kaydet(self):
        self.config.kaydet()

    def _canvas_ayarlarini_senkronla(self):
        if getattr(self, "titreme_filtresi", None) is not None:
            self.titreme_filtresi.aktif = bool(getattr(self.config, "titreme_filtresi_aktif", True))
        pad_opaklik = max(0.15, min(1.0, float(getattr(self.config, "pad_opaklik", 0.85))))
        tam_opaklik = max(0.10, min(1.0, float(getattr(self.config, "tam_ekran_opaklik", 0.36))))
        if hasattr(self, "canvas") and isinstance(self.canvas, InkCanvasWidget):
            self.canvas.tam_ekran_mi = self.tam_ekran_mi
            self.canvas.pad_opaklik = pad_opaklik
            self.canvas.tam_ekran_opaklik = tam_opaklik
            self.canvas.basinc_duyarliligi_aktif = bool(getattr(self.config, "basinc_duyarliligi_aktif", True))
            self.canvas.min_basinc_esigi = float(getattr(self.config, "min_basinc_esigi", 0.05))
            self.canvas.palm_rejection_aktif = bool(getattr(self.config, "palm_rejection_aktif", True))
            self.canvas.update()
        aktif_opaklik = tam_opaklik if self.tam_ekran_mi else pad_opaklik
        if hasattr(self, "slider_opaklik"):
            min_yuzde = 10 if self.tam_ekran_mi else 15
            self.slider_opaklik.blockSignals(True)
            self.slider_opaklik.setRange(min_yuzde, 100)
            self.slider_opaklik.setValue(int(round(aktif_opaklik * 100)))
            self.slider_opaklik.setToolTip(
                t("tip.opacity_slider", min=min_yuzde)
            )
            self.slider_opaklik.blockSignals(False)
        self._opaklik_gorunumunu_guncelle(aktif_opaklik)
        kilitli = bool(getattr(self.config, "pad_kilitli", False))
        if hasattr(self, "size_grip"):
            self.size_grip.setVisible(not kilitli and not self.tam_ekran_mi)
        if not bool(getattr(self.config, "hayalet_tuval_aktif", True)):
            self._tiklama_gecirgen_guncelle(False)

    def _tiklama_gecirgen_guncelle(self, aktif, force=False):
        controller = getattr(self, "window_styles", None)
        if controller is not None and hasattr(controller, "tiklama_gecirgen_ayarla"):
            controller.tiklama_gecirgen_ayarla(aktif, force=force)

    def _imlec_arayuz_cubugunda_mi(self, global_pos=None):
        pos = global_pos if global_pos is not None else QCursor.pos()
        for widget_name in ("header", "footer"):
            w = getattr(self, widget_name, None)
            if w is not None and hasattr(w, "isVisible") and w.isVisible():
                local = w.mapFromGlobal(pos)
                if w.rect().contains(local):
                    return True
        return False

    def _hold_timer_durumu(self, aktif):
        timer = getattr(self, "hold_timer", None)
        if aktif:
            if timer is not None and not timer.isActive():
                timer.start()
        else:
            if timer is not None and timer.isActive():
                timer.stop()
            self._hold_to_draw_aktif = False
            if hasattr(self, "lbl_hold_to_draw"):
                self.lbl_hold_to_draw.setVisible(False)

    def _hold_to_draw_durumunu_guncelle(self):
        if not getattr(self, "yazma_modu_aktif", False):
            aktif = False
        else:
            key_spec = getattr(self.config, "hold_to_draw_key", "ctrl+shift")
            aktif = hold_to_draw_aktif_mi(key_spec, user32)
        if aktif != getattr(self, "_hold_to_draw_aktif", False):
            self._hold_to_draw_aktif = aktif
            if hasattr(self, "lbl_hold_to_draw"):
                self.lbl_hold_to_draw.setVisible(aktif)
            if aktif:
                self._tiklama_gecirgen_guncelle(False)
            elif bool(getattr(self.config, "hayalet_tuval_aktif", True)) and getattr(self, "yazma_modu_aktif", False):
                cubukta = self._imlec_arayuz_cubugunda_mi()
                self._tiklama_gecirgen_guncelle(not cubukta)

    def _raw_input_olayi(self, kaynak):
        if not getattr(self, "yazma_modu_aktif", False):
            self._tiklama_gecirgen_guncelle(False)
            return
        if getattr(self, "_hold_to_draw_aktif", False):
            self._tiklama_gecirgen_guncelle(False)
            return
        if not bool(getattr(self.config, "hayalet_tuval_aktif", True)):
            self._tiklama_gecirgen_guncelle(False)
            return
        now = time.monotonic()
        if kaynak == "pen":
            self._son_kalem_raw_zamani = now
            self._tiklama_gecirgen_guncelle(False)
            return
        if kaynak == "mouse":
            if (now - getattr(self, "_son_kalem_raw_zamani", 0.0)) < 0.25:
                return
            if (now - getattr(self, "_son_mouse_raw_zamani", 0.0)) < 0.008:
                return
            self._son_mouse_raw_zamani = now
            cubukta = self._imlec_arayuz_cubugunda_mi()
            self._tiklama_gecirgen_guncelle(not cubukta)

    def toggle_hayalet_tuval(self):
        yeni = not bool(getattr(self.config, "hayalet_tuval_aktif", True))
        self.config.hayalet_tuval_aktif = yeni
        self.config.kaydet()
        if not yeni:
            self._tiklama_gecirgen_guncelle(False, force=True)
        self.butonlari_ciz()
        self.alt_cubuk_gecici_mesaj(t("toast.ghost_on") if yeni else t("toast.ghost_off"), sure=2.8)

    def toggle_pad_kilidi(self):
        yeni = not bool(getattr(self.config, "pad_kilitli", False))
        self.config.pad_kilitli = yeni
        self.config.kaydet()
        self._canvas_ayarlarini_senkronla()
        self.butonlari_ciz()
        self.alt_cubuk_gecici_mesaj(t("toast.locked") if yeni else t("toast.unlocked"), sure=2.2)

    def _kullanilabilir_ekran_alani(self):
        screen = self.qt_app.primaryScreen() if getattr(self, "qt_app", None) is not None else None
        if screen is not None:
            geo = screen.availableGeometry()
            return geo.x(), geo.y(), geo.width(), geo.height()
        return 0, 0, getattr(self, "ekran_genislik", 1920), getattr(self, "ekran_yukseklik", 1080)

    def _bubble_konumunu_kaydet(self):
        bubble = getattr(self, "floating_bubble", None)
        if bubble is None:
            return
        self.config.bubble_x = int(bubble.x())
        self.config.bubble_y = int(bubble.y())
        self.config.kaydet()

    def yuzer_simgeye_katla(self):
        """Ana paneli gizleyip ekranda yüzen simgeye küçültür; orijinal konum korunur."""
        self._debounce_iptal()
        if not self.tam_ekran_mi and getattr(self, "window", None) is not None and self.window.isVisible():
            self._pencere_geometrisini_kaydet()
        self.katli_mi = True
        self.yazma_modu_aktif = False
        self._hold_timer_durumu(False)
        self._tiklama_gecirgen_guncelle(False)
        if getattr(self, "window", None) is not None:
            self.window.hide()
        bubble = getattr(self, "floating_bubble", None)
        if bubble is not None:
            ex, ey, ew, eh = self._kullanilabilir_ekran_alani()
            bx = getattr(self.config, "bubble_x", None)
            by = getattr(self.config, "bubble_y", None)
            if bx is None or by is None:
                bx = min(ex + ew - bubble.width() - 20, max(ex + 12, self.pad_x + self.pad_genislik - bubble.width()))
                by = min(ey + eh - bubble.height() - 20, max(ey + 12, self.pad_y + self.pad_yukseklik - bubble.height()))
            else:
                bx = max(ex, min(int(bx), ex + ew - bubble.width()))
                by = max(ey, min(int(by), ey + eh - bubble.height()))
            bubble.move(bx, by)
            bubble.show()
            bubble.raise_()
        logger.info(">> [Yüzer Simge] Panel yüzer simgeye katlandı.")

    def yuzer_simgeyi_ac(self):
        """Yüzer simgeden ana paneli tam olarak orijinal konumunda ve boyutunda geri açar."""
        self.katli_mi = False
        bubble = getattr(self, "floating_bubble", None)
        if bubble is not None:
            bubble.hide()
        self.yazma_modu_aktif = True
        self._hold_timer_durumu(True)
        self.pencere_boyutunu_guncelle()
        if getattr(self, "window", None) is not None:
            self.window.show()
            self.window.raise_()
            if self.tam_ekran_mi:
                self.window.activateWindow()
                self.window.setFocus()
            else:
                self.noactivate_ayarla()
        self.butonlari_ciz()
        if getattr(self, "cizim_yapildi", False):
            self._debounce_kur()
        logger.info(">> [Yüzer Simge] Panel orijinal konumunda geri açıldı.")

    def _pencere_geometrisini_kaydet(self):
        if self.tam_ekran_mi or getattr(self, "_closing", False) or getattr(self, "window", None) is None:
            return
        self.config.pad_x = int(self.window.x())
        self.config.pad_y = int(self.window.y())
        self.config.pad_genislik = int(self.window.width())
        self.config.pad_yukseklik = int(self.window.height())
        self.config.kaydet()

    def _yakala_hedef_pencere(self):
        if not user32 or getattr(self, "window", None) is None:
            return
        try:
            cur_hwnd = user32.GetForegroundWindow()
            my_hwnd = int(self.window.winId())
            parent_hwnd = user32.GetParent(my_hwnd) if my_hwnd else None
            if cur_hwnd and cur_hwnd not in (my_hwnd, parent_hwnd):
                self.son_hedef_hwnd = cur_hwnd
        except Exception:
            pass

    def _global_kisayollari_kur(self):
        if self.hotkey_listener is not None:
            try:
                self.hotkey_listener.stop()
            except Exception:
                pass
            self.hotkey_listener = None

        if user32 is None and keyboard is None:
            return

        def _toggle_tetiklendi():
            self._yakala_hedef_pencere()
            self.run_on_ui(self.toggle_yazma_modu)

        hk_toggle = getattr(self.config, "hotkey_toggle", "<ctrl>+<alt>+n") or "<ctrl>+<alt>+n"
        hk_full = getattr(self.config, "hotkey_fullscreen", "<ctrl>+<alt>+m") or "<ctrl>+<alt>+m"
        hk_out = getattr(self.config, "hotkey_output_mode", "<ctrl>+<alt>+o") or "<ctrl>+<alt>+o"
        if hk_toggle.strip().lower() == hk_full.strip().lower():
            hk_toggle, hk_full = "<ctrl>+<alt>+n", "<ctrl>+<alt>+m"

        def _harita_olustur(t_key, f_key, o_key):
            mapping = {
                t_key: _toggle_tetiklendi,
                f_key: lambda: self.run_on_ui(self.toggle_tam_ekran),
            }
            if o_key and o_key.strip().lower() not in (t_key.strip().lower(), f_key.strip().lower()):
                mapping[o_key] = lambda: self.run_on_ui(self.cikis_hedefi_degistir)
            return mapping

        hwnd = int(self.window.winId()) if getattr(self, "window", None) is not None else 0
        mgr = GlobalHotkeyManager(user32_module=user32, keyboard_module=keyboard, logger=logger)
        if mgr.register(hwnd, _harita_olustur(hk_toggle, hk_full, hk_out)):
            self.hotkey_listener = mgr
            return

        logger.warning(f"[Hotkey Hatası] '{hk_toggle}' kaydedilemedi; varsayılanlar deneniyor.")
        if mgr.register(hwnd, _harita_olustur("<ctrl>+<alt>+n", "<ctrl>+<alt>+m", "<ctrl>+<alt>+o")):
            self.hotkey_listener = mgr

    def run_on_ui(self, callback):
        """Worker thread'lerinden ana Qt arayüz thread'ine güvenli çağrı iletir."""
        bridge = getattr(self, "_ui_bridge", None)
        if bridge is not None:
            bridge.call_requested.emit(callback)
        else:
            callback()

    def _baslangic_kontrolleri(self):
        if not getattr(self.config, "onboarding_gosterildi", False):
            self.alt_cubuk_gecici_mesaj(
                "İpucu: Ctrl+Alt+N not pedini açar. ⚙️ ile API anahtarını ayarlayabilirsiniz.",
                sure=5.0,
            )
            self.config.onboarding_gosterildi = True
            self.config.kaydet()

        keyring_status = getattr(self.config, "keyring_status", "hazir")
        if keyring_status == "modul-yok":
            self.alt_cubuk_gecici_mesaj(
                "⚠️ Güvenli anahtar depolama kullanılamıyor. API anahtarı kaydedilmiyor.",
                sure=6.0,
            )
        elif keyring_status == "hata":
            self.alt_cubuk_gecici_mesaj(
                "⚠️ API anahtarı güvenli depoya yazılamadı. Ayrıntılar loglarda.",
                sure=6.0,
            )
        if getattr(self.config, "notes_dir_fallback_olustu", False):
            self.alt_cubuk_gecici_mesaj(
                f"⚠️ notes_dir erişilemedi! Notlar ({self.config.app_dir}) dizinine kaydediliyor.",
                sure=5.0,
            )

        if self.config.gemini_api_key and not getattr(self.config, "ai_onay_verildi", False) and self.config.ai_modu_aktif:
            self._ai_onay_iste()

    def _ai_onay_iste(self):
        """Kullanıcıdan el yazısı görüntülerinin Google Gemini API'ye iletilmesi için açık onay ister."""
        baslik = "InkScribe Pro - AI Bulut Tanıma Onayı"
        soru = (
            "Gemini Vision AI modu ile Türkçe el yazısı tanıma kalitesini artırabilirsiniz.\n\n"
            "GİZLİLİK VE VERİ BİLDİRİMİ:\n"
            "Bu özellik aktifken, tabletinizde yazdığınız el yazısı görsel kırpıntıları "
            "metne dönüştürülmek üzere şifreli bağlantıyla Google Cloud (Gemini API) sunucularına iletilir.\n\n"
            "El yazısı görüntülerinizin Google'a iletilmesini onaylıyor musunuz?"
        )
        parent = getattr(self, "window", None)
        if not isinstance(parent, QWidget):
            parent = None
        sonuc = QMessageBox.question(
            parent,
            baslik,
            soru,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        onay = sonuc == QMessageBox.StandardButton.Yes

        self.config.ai_onay_verildi = onay
        self.config.ai_modu_aktif = onay
        self.config.kaydet()
        if onay:
            logger.info(">> [Gizlilik Onayı] Kullanıcı Gemini Vision bulut tanımayı ONAYLADI.")
            self.alt_cubuk_gecici_mesaj("✅ Gemini Vision AI aktif edildi.", sure=2.5)
        else:
            logger.info(">> [Gizlilik Onayı] Kullanıcı reddetti. AI Modu kapatıldı (%100 Çevrimdışı).")
            self.alt_cubuk_gecici_mesaj("ℹ️ AI Modu kapatıldı. Sadece çevrimdışı Windows Ink kullanılacak.", sure=3.5)
        if self.yazma_modu_aktif:
            self.butonlari_ciz()
        return onay

    def ayarlari_ac(self):
        """Ayarlar ve API Anahtarı penceresini açar."""
        self._tiklama_gecirgen_guncelle(False)
        dlg = AyarlarDialog(self.config, app_controller=self, parent=getattr(self, "window", None))
        dlg.exec()

    def ayarlari_uygula(self):
        """Ayarlar penceresinden kaydedilen yeni değerleri anında uygular."""
        set_global_language(getattr(self.config, "ui_dili", "auto"), app_dir=self.config.app_dir)
        win_ink = getattr(getattr(self, "engine", None), "windows_ink", None)
        if win_ink is not None and hasattr(win_ink, "set_language"):
            win_ink.set_language(getattr(self.config, "tanima_dili", "auto"))
        self.bekleme_suresi = float(self.config.bekleme_suresi)
        self.cikis_hedefi = self.config.cikis_hedefi
        if os.path.abspath(self.storage.app_dir) != os.path.abspath(self.config.notes_dir):
            self.storage = NotebookManager(self.config.notes_dir)
        self.dil_metinlerini_yenile()
        self._canvas_ayarlarini_senkronla()
        self._global_kisayollari_kur()
        if self.config.gemini_api_key and self.config.ai_modu_aktif and not self.config.ai_onay_verildi:
            self._ai_onay_iste()
        self.butonlari_ciz()
        self.alt_cubuk_gecici_mesaj(t("toast.settings_saved"), sure=2.2)

    def dil_metinlerini_yenile(self):
        """Aktif arayüz diline göre tüm buton metinlerini ve tooltip'lerini canlı günceller."""
        if hasattr(self, "btn_defter"):
            self.btn_defter.setToolTip(t("tip.notebook"))
        if hasattr(self, "btn_tab"):
            self.btn_tab.setText(t("btn.tab"))
            self.btn_tab.setToolTip(t("tip.tab"))
        if hasattr(self, "btn_ai"):
            self.btn_ai.setToolTip(t("tip.ai"))
        if hasattr(self, "btn_gonder"):
            self.btn_gonder.setText(t("btn.send"))
            self.btn_gonder.setToolTip(t("tip.send"))
        if hasattr(self, "btn_eskiz"):
            self.btn_eskiz.setText(t("btn.sketch"))
            self.btn_eskiz.setToolTip(t("tip.sketch"))
        if hasattr(self, "btn_geri_al"):
            self.btn_geri_al.setToolTip(t("tip.undo"))
        if hasattr(self, "btn_temizle"):
            self.btn_temizle.setText(t("btn.clear"))
            self.btn_temizle.setToolTip(t("tip.clear"))
        if hasattr(self, "btn_ayarlar"):
            self.btn_ayarlar.setToolTip(t("tip.settings"))
        if hasattr(self, "btn_mod"):
            self.btn_mod.setToolTip(t("tip.mode"))
        if hasattr(self, "btn_kapat"):
            self.btn_kapat.setToolTip(t("tip.close"))
        if hasattr(self, "lbl_opaklik_ikon"):
            self.lbl_opaklik_ikon.setToolTip(t("tip.opacity"))
        if hasattr(self, "lbl_opaklik"):
            self.lbl_opaklik.setToolTip(t("tip.opacity"))
        if hasattr(self, "lbl_hold_to_draw"):
            self.lbl_hold_to_draw.setText(t("status.hold_to_draw"))
        if hasattr(self, "btn_sure"):
            self.btn_sure.setToolTip(t("tip.delay"))
        if hasattr(self, "btn_cikis"):
            self.btn_cikis.setToolTip(t("tip.output"))
        if getattr(self, "floating_bubble", None) is not None:
            self.floating_bubble.setToolTip(t("tip.bubble"))

    def noactivate_ayarla(self):
        controller = getattr(self, "window_styles", None)
        if controller is None:
            controller = WindowStyleController(getattr(self, "window", None), user32)
        controller.noactivate_ayarla()

    def noactivate_kaldir(self):
        controller = getattr(self, "window_styles", None)
        if controller is None:
            controller = WindowStyleController(getattr(self, "window", None), user32)
        controller.noactivate_kaldir()

    def mevcut_boyut(self):
        canvas = getattr(self, "canvas", None)
        if canvas is not None and isinstance(canvas, InkCanvasWidget):
            cw, ch = canvas.width(), canvas.height()
            if cw > 10 and ch > 10:
                return cw, ch
        if getattr(self, "tam_ekran_mi", False):
            return self.ekran_genislik, self.ekran_yukseklik
        return getattr(self, "pad_genislik", 880), getattr(self, "pad_yukseklik", 420)

    def pencere_boyutunu_guncelle(self):
        was_visible = self.window.isVisible()
        if self.tam_ekran_mi:
            flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
            self.window.setWindowFlags(flags)
            self.window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
            self.window.setGeometry(0, 0, self.ekran_genislik, self.ekran_yukseklik)
            self.noactivate_kaldir()
        else:
            flags = (
                Qt.WindowType.FramelessWindowHint
                | Qt.WindowType.WindowStaysOnTopHint
                | Qt.WindowType.Tool
                | Qt.WindowType.WindowDoesNotAcceptFocus
            )
            self.window.setWindowFlags(flags)
            self.window.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            self.window.setGeometry(self.pad_x, self.pad_y, self.pad_genislik, self.pad_yukseklik)
            self.noactivate_ayarla()
        self._canvas_ayarlarini_senkronla()
        raw_det = getattr(self, "raw_input_detector", None)
        if raw_det is not None and getattr(self, "window", None) is not None and hasattr(self.window, "winId"):
            new_hwnd = int(self.window.winId())
            hwnd_changed = bool(raw_det._registered and raw_det._hwnd != new_hwnd)
            if not raw_det._registered or hwnd_changed:
                raw_det.register(new_hwnd)
            if hwnd_changed and getattr(self, "hotkey_listener", None) is not None:
                self._global_kisayollari_kur()
        self._tiklama_gecirgen_guncelle(False, force=True)
        if was_visible or self.yazma_modu_aktif:
            self.window.show()
            if self.tam_ekran_mi:
                self.window.activateWindow()
                self.window.setFocus()
            else:
                self.noactivate_ayarla()

    def _undo_yoneticisi_al(self):
        manager = getattr(self, "undo_manager", None)
        if manager is None:
            manager = UndoManager(limit=20)
            self.undo_manager = manager
        return manager

    @property
    def undo_yigin(self):
        return self._undo_yoneticisi_al().snapshots

    @undo_yigin.setter
    def undo_yigin(self, snapshots):
        mgr = self._undo_yoneticisi_al()
        mgr.snapshots = list(snapshots or [])

    @property
    def son_silinen_resim(self):
        latest = self._undo_yoneticisi_al().latest()
        return latest[0] if latest else None

    @property
    def son_silinen_stroke_noktalari(self):
        latest = self._undo_yoneticisi_al().latest()
        return latest[1] if latest else []

    def tamponu_temizle(self):
        self._undo_yoneticisi_al().clear()

    def undo_yigina_ekle(self, resim, stroke_noktalari):
        self._undo_yoneticisi_al().add(resim, stroke_noktalari)

    def stroke_noktalarindan_resim_uret(self, stroke_listesi):
        boyut = self.mevcut_boyut()
        tam_ekran = getattr(self, "tam_ekran_mi", False)
        base_w = 4.5 if tam_ekran else 3.0
        basinc = bool(getattr(self.config, "basinc_duyarliligi_aktif", True)) if getattr(self, "config", None) else True
        return render_strokes_to_pil(stroke_listesi, boyut, base_width=base_w, pressure_enabled=basinc, supersample=2)

    def _olcekle_noktalari(self, eski_boyut, yeni_boyut):
        self.tum_stroke_noktalari = scale_strokes(self.tum_stroke_noktalari, eski_boyut, yeni_boyut)
        if getattr(self, "aktif_noktalar", None):
            scaled = scale_strokes([self.aktif_noktalar], eski_boyut, yeni_boyut)
            self.aktif_noktalar = scaled[0] if scaled else []

    def _cizimleri_yeniden_olustur(self):
        canvas = getattr(self, "canvas", None)
        if canvas is not None and hasattr(canvas, "set_strokes"):
            canvas.set_strokes(self.tum_stroke_noktalari)
        self.cizim_yapildi = bool(self.tum_stroke_noktalari)
        if getattr(self, "yazma_modu_aktif", False):
            self.butonlari_ciz()

    def toggle_tam_ekran(self):
        old_size = self.mevcut_boyut()
        strokes = [list(pts) for pts in self.tum_stroke_noktalari]
        self.tam_ekran_mi = not self.tam_ekran_mi
        self.pencere_boyutunu_guncelle()
        new_size = self.mevcut_boyut()
        self.tum_stroke_noktalari = scale_strokes(strokes, old_size, new_size)
        self.aktif_noktalar = []
        if self.titreme_filtresi:
            self.titreme_filtresi.sifirla()
        self._cizimleri_yeniden_olustur()
        if self.cizim_yapildi:
            self._debounce_kur()
        logger.info(f">> [Mod Değişti] {'Tam Ekran (Saydam)' if self.tam_ekran_mi else 'Yüzen Mini Pad'}")

    def toggle_yazma_modu(self):
        if self.yazma_modu_aktif:
            self.yazma_modunu_kapat()
        else:
            self.yazma_modunu_ac()

    def yazma_modunu_ac(self):
        self.katli_mi = False
        bubble = getattr(self, "floating_bubble", None)
        if bubble is not None:
            bubble.hide()
        self.yazma_modu_aktif = True
        self._hold_timer_durumu(True)
        self.cizim_yapildi = False
        self.pencere_boyutunu_guncelle()
        self.ekrani_temizle(yedekle=False)
        self.window.show()
        self.window.raise_()
        if self.tam_ekran_mi:
            self.window.activateWindow()
            self.window.setFocus()
        else:
            self.noactivate_ayarla()
        self.butonlari_ciz()
        logger.info(f">> [{'TAM EKRAN' if self.tam_ekran_mi else 'MİNİ PAD'} AÇIK] Defter: {self.storage.aktif_defter_adi}")

    def yazma_modunu_kapat(self):
        self.katli_mi = False
        self.yazma_modu_aktif = False
        self._hold_timer_durumu(False)
        self._tiklama_gecirgen_guncelle(False)
        bubble = getattr(self, "floating_bubble", None)
        if bubble is not None:
            bubble.hide()
        self.window.hide()
        self.ekrani_temizle(yedekle=False)
        logger.info("<< [NOT PEDİ GİZLENDİ]")

    def defter_sec(self, index):
        self.storage.defter_sec(index)
        if self.yazma_modu_aktif:
            self.butonlari_ciz()

    def _defter_menusu_goster(self):
        menu = QMenu(self.window)
        menu.setStyleSheet(_MENU_STILI)
        for idx, (ad, _) in enumerate(self.storage.defterler):
            aktif_mi = idx == self.storage.aktif_defter_index
            isaret = " ✓" if aktif_mi else ""
            act = menu.addAction(
                svg_icon("notebook", "#38bdf8" if aktif_mi else "#94a3b8", 15),
                f"{ad}{isaret}",
            )
            act.triggered.connect(lambda checked=False, i=idx: self.defter_sec(i))
        menu.addSeparator()
        menu.addAction(svg_icon("plus", "#34d399", 15), t("menu.new_notebook")).triggered.connect(
            self.yeni_defter_diyalogu_ac
        )
        menu.addAction(svg_icon("file-text", "#fbbf24", 15), t("menu.open_txt")).triggered.connect(
            self.storage.notlar_dosyasini_ac
        )
        menu.addAction(svg_icon("folder-open", "#fbbf24", 15), t("menu.open_folder")).triggered.connect(
            self.storage.defterler_klasorunu_ac
        )
        menu.exec(self.btn_defter.mapToGlobal(self.btn_defter.rect().bottomLeft()))

    def yeni_defter_diyalogu_ac(self):
        parent = getattr(self, "window", None)
        if not isinstance(parent, QWidget):
            parent = None
        ad, ok = QInputDialog.getText(parent, "InkScribe Pro — Yeni Defter", "Yeni not defteri adı:")
        if not ok or not ad.strip():
            return
        try:
            self.storage.yeni_defter_olustur(ad.strip())
            if self.yazma_modu_aktif:
                self.butonlari_ciz()
            self.alt_cubuk_gecici_mesaj(f"📓 '{self.storage.aktif_defter_adi}' defteri hazır.", sure=2.5)
        except ValueError as exc:
            self.alt_cubuk_gecici_mesaj(f"⚠️ {exc}", sure=3.0)

    def toggle_ai_modu(self, icon=None, item=None):
        if not self.config.gemini_api_key:
            self.alt_cubuk_gecici_mesaj("⚠️ API anahtarı yok — ⚙️ Ayarlar'dan ekleyebilirsiniz.", sure=4.0)
            self.config.ai_modu_aktif = False
            self.config.kaydet()
            if self.yazma_modu_aktif:
                self.butonlari_ciz()
            return

        if not self.config.ai_modu_aktif:
            if not getattr(self.config, "ai_onay_verildi", False):
                if not self._ai_onay_iste():
                    return
            else:
                self.config.ai_modu_aktif = True
                self.config.kaydet()
                self.alt_cubuk_gecici_mesaj("⚡ AI Modu: Açık (Online Hibrit)", sure=2.0)
        else:
            self.config.ai_modu_aktif = False
            self.config.kaydet()
            self.alt_cubuk_gecici_mesaj("💻 AI Modu: Kapalı (%100 Çevrimdışı)", sure=2.0)

        if self.yazma_modu_aktif:
            self.butonlari_ciz()

    def otomatik_yapistir_degistir(self, icon=None, item=None):
        self.otomatik_yapistir = not self.otomatik_yapistir
        logger.info(f">> [Auto-Type] Otomatik Yazım: {'Açık' if self.otomatik_yapistir else 'Kapalı'}")

    def otomatik_enter_degistir(self, icon=None, item=None):
        self.otomatik_enter = not self.otomatik_enter
        logger.info(f">> [Auto-Enter] Otomatik Enter: {'Açık' if self.otomatik_enter else 'Kapalı'}")

    def cikis_hedefi_degistir(self, yeni_hedef=None):
        sirali = ["cift", "ekran", "txt"]
        if yeni_hedef in sirali:
            self.cikis_hedefi = yeni_hedef
        else:
            idx = sirali.index(self.cikis_hedefi) if self.cikis_hedefi in sirali else 0
            self.cikis_hedefi = sirali[(idx + 1) % len(sirali)]
        self.config.cikis_hedefi = self.cikis_hedefi
        self.config.kaydet()
        mesajlar = {
            "cift": "🎯 Çıkış Modu: Hem Ekran Hem TXT (Çift)",
            "ekran": "🖥️ Çıkış Modu: Sadece Ekran (İmlece Yaz)",
            "txt": "📝 Çıkış Modu: Sadece TXT (Sessiz Defter)",
        }
        self.alt_cubuk_gecici_mesaj(mesajlar[self.cikis_hedefi], sure=2.2)
        if self.yazma_modu_aktif:
            self.butonlari_ciz()

    def bekleme_suresi_ayarla(self, yeni_sure):
        try:
            val = float(yeni_sure)
            self.bekleme_suresi = 0.0 if val <= 0.05 else max(0.4, min(val, 5.0))
            self.config.bekleme_suresi = self.bekleme_suresi
            self.config.kaydet()
            self.butonlari_ciz()
            if self.bekleme_suresi <= 0.0:
                self.alt_cubuk_gecici_mesaj("⏱️ Manuel Gönderim: [↵ Gönder] ile aktarılır.", sure=3.0)
            else:
                self.alt_cubuk_gecici_mesaj(f"⏱️ Yazma bekleme süresi: {self.bekleme_suresi:.1f} sn", sure=2.5)
        except Exception as exc:
            logger.error(f"Bekleme süresi ayar hatası: {exc}")

    def dongu_bekleme_suresi(self):
        kademeler = [1.5, 2.5, 3.5, 5.0, 0.0]
        yeni = 2.5
        for i, k in enumerate(kademeler):
            if abs(self.bekleme_suresi - k) < 0.2:
                yeni = kademeler[(i + 1) % len(kademeler)]
                break
        self.bekleme_suresi_ayarla(yeni)

    def toggle_navigasyon_jestleri(self):
        self.config.navigasyon_jestleri_aktif = not getattr(self.config, "navigasyon_jestleri_aktif", False)
        self.config.kaydet()
        durum = "Açık (Enter ↵ / Tab ⇥)" if self.config.navigasyon_jestleri_aktif else "Kapalı (Güvenli Mod)"
        self.alt_cubuk_gecici_mesaj(f"✍️ Gezinme Jestleri: {durum}", sure=3.0)

    def _tab_butonu_tiklandi(self):
        threading.Thread(target=self._arka_planda_tab_bas, args=(1,), daemon=True).start()
        self.alt_cubuk_gecici_mesaj("⇥ Tab tuşu basıldı.")

    def programi_kapat(self):
        if getattr(self, "_closing", False):
            return
        self._closing = True
        logger.info("InkScribe Pro kapatılıyor...")
        for timer_name in ("_debounce_timer", "_toast_timer", "hold_timer"):
            timer = getattr(self, timer_name, None)
            if timer is not None:
                try:
                    timer.stop()
                except Exception:
                    pass
        if getattr(self, "tray", None):
            try:
                self.tray.durdur()
            except Exception:
                pass
        listener = getattr(self, "hotkey_listener", None)
        if listener:
            try:
                listener.stop()
            except Exception:
                pass
        raw_det = getattr(self, "raw_input_detector", None)
        if raw_det is not None:
            try:
                raw_det.unregister()
            except Exception:
                pass
        bubble = getattr(self, "floating_bubble", None)
        if bubble is not None:
            try:
                bubble.close()
            except Exception:
                pass
        win = getattr(self, "window", None)
        if win is not None:
            try:
                win.close()
            except Exception:
                pass
        app = getattr(self, "qt_app", None) or QApplication.instance()
        if app is not None:
            app.quit()

    def alt_cubuk_gecici_mesaj(self, mesaj, sure=2.2):
        gorunur = False
        win = getattr(self, "window", None)
        if win is not None:
            try:
                gorunur = win.isVisible() and self.yazma_modu_aktif
            except Exception:
                gorunur = False
        if not gorunur:
            if getattr(self, "tray", None):
                self.tray.notify(mesaj, "InkScribe Pro")
            return
        self._toast_aktif = True
        if hasattr(self, "lbl_durum"):
            self.lbl_durum.setText(mesaj)
            self.lbl_durum.setStyleSheet(
                "color: #f87171; font-family: 'Segoe UI'; font-size: 9pt; font-weight: bold; border: none;"
            )
        timer = getattr(self, "_toast_timer", None)
        if timer is not None:
            timer.start(int(sure * 1000))

    def _toast_temizle_ve_guncelle(self):
        self._toast_aktif = False
        if self.yazma_modu_aktif:
            self.butonlari_ciz()

    def butonlari_ciz(self):
        if not hasattr(self, "btn_defter"):
            return
        ad = self.storage.aktif_defter_adi
        self.btn_defter.setText(f"{ad} ▾")

        if self.config.ai_modu_aktif:
            self.btn_ai.setText(t("btn.ai_on"))
            self.btn_ai.setIcon(svg_icon("sparkles", "#34d399", 15))
            self.btn_ai.setStyleSheet(_buton_stili("#34d399", "#065f46", "#047857"))
        else:
            self.btn_ai.setText(t("btn.ai_off"))
            self.btn_ai.setIcon(svg_icon("cpu", "#9ca3af", 15))
            self.btn_ai.setStyleSheet(_buton_stili("#9ca3af", "#374151", "#4b5563"))

        if hasattr(self, "btn_hayalet"):
            if getattr(self.config, "hayalet_tuval_aktif", True):
                self.btn_hayalet.setIcon(svg_icon("pointer", "#38bdf8", 16))
                self.btn_hayalet.setStyleSheet(_buton_stili("#38bdf8", "#0f2b48", "#164e63"))
                self.btn_hayalet.setToolTip(t("tip.ghost_on"))
            else:
                self.btn_hayalet.setIcon(svg_icon("pointer-off", "#94a3b8", 16))
                self.btn_hayalet.setStyleSheet(_buton_stili("#94a3b8", "#334155", "#475569"))
                self.btn_hayalet.setToolTip(t("tip.ghost_off"))

        if hasattr(self, "btn_kilitle"):
            if getattr(self.config, "pad_kilitli", False):
                self.btn_kilitle.setIcon(svg_icon("pinned", "#fbbf24", 16))
                self.btn_kilitle.setStyleSheet(_buton_stili("#fbbf24", "#78350f", "#92400e"))
                self.btn_kilitle.setToolTip(t("tip.lock_on"))
            else:
                self.btn_kilitle.setIcon(svg_icon("pin", "#94a3b8", 16))
                self.btn_kilitle.setStyleSheet(_buton_stili("#94a3b8", "#334155", "#475569"))
                self.btn_kilitle.setToolTip(t("tip.lock_off"))

        if hasattr(self, "btn_mod"):
            self.btn_mod.setIcon(
                svg_icon("minimize" if self.tam_ekran_mi else "maximize", "#94a3b8", 16)
            )

        sure_txt = t("btn.manual") if self.bekleme_suresi <= 0.05 else t("btn.seconds", sec=self.bekleme_suresi)
        self.btn_sure.setText(sure_txt)

        if self.cikis_hedefi == "ekran":
            self.btn_cikis.setText(t("btn.out_screen"))
            self.btn_cikis.setIcon(svg_icon("device-desktop", "#34d399", 14))
            self.btn_cikis.setStyleSheet(_buton_stili("#34d399", "#065f46", "#047857"))
        elif self.cikis_hedefi == "txt":
            self.btn_cikis.setText(t("btn.out_txt"))
            self.btn_cikis.setIcon(svg_icon("file-text", "#fbbf24", 14))
            self.btn_cikis.setStyleSheet(_buton_stili("#fbbf24", "#78350f", "#92400e"))
        else:
            self.btn_cikis.setText(t("btn.out_both"))
            self.btn_cikis.setIcon(svg_icon("target", "#38bdf8", 14))
            self.btn_cikis.setStyleSheet(_buton_stili("#38bdf8", "#0369a1", "#0284c7"))

        if getattr(self, "_toast_aktif", False):
            return

        if self.isleniyor:
            self.lbl_durum.setText(t("status.recognizing"))
            self.lbl_durum.setStyleSheet(
                "color: #38bdf8; font-family: 'Segoe UI'; font-size: 9pt; font-weight: bold; border: none;"
            )
            return

        if self.cikis_hedefi == "ekran":
            self.lbl_durum.setText(t("status.screen_only"))
            self.lbl_durum.setStyleSheet("color: #34d399; font-family: 'Segoe UI'; font-size: 9pt; border: none;")
        else:
            sonlar = self.storage.son_satirlari_oku(2)
            onizleme = "  |  ".join(sonlar) if sonlar else t("status.empty_notebook")
            self.lbl_durum.setText(t("status.last_prefix", preview=onizleme))
            self.lbl_durum.setStyleSheet("color: #64748b; font-family: 'Segoe UI'; font-size: 9pt; border: none;")

    # --- Geri Alma (Birleşik ↶ / Ctrl+Z / ←) ---
    def _son_aktif_vurusu_geri_al(self):
        self.tum_stroke_noktalari.pop()
        self._cizimleri_yeniden_olustur()
        if not self.tum_stroke_noktalari:
            self.cizim_yapildi = False
            self._debounce_iptal()
        else:
            self._debounce_kur()
        self.alt_cubuk_gecici_mesaj("↶ Son çizgi geri alındı.")

    def geri_al(self):
        """Aktif vuruş varsa son vuruşu siler; tuval boşsa yığındaki son silinen çizimi geri yükler."""
        if self.cizim_yapildi and getattr(self, "tum_stroke_noktalari", None):
            self._son_aktif_vurusu_geri_al()
            return

        snapshot = self._undo_yoneticisi_al().pop()
        if snapshot is None:
            self.alt_cubuk_gecici_mesaj("⚠️ Geri alınacak çizim bulunamadı.")
            return

        snap_image, strokes = snapshot
        self.tum_stroke_noktalari = [list(pts) for pts in strokes]
        self.aktif_noktalar = []
        mevcut_boyut = self.mevcut_boyut()
        if snap_image is not None and snap_image.size != mevcut_boyut:
            self._olcekle_noktalari(snap_image.size, mevcut_boyut)

        self._cizimleri_yeniden_olustur()
        self.son_yazma_zamani = time.monotonic()
        if self.cizim_yapildi:
            self._debounce_kur()
        logger.info(">> [Geri Alındı] Yığındaki son çizim tuvale geri yüklendi.")

    def ekrani_temizle(self, yedekle=True):
        self._debounce_iptal()
        if yedekle and self.cizim_yapildi and self.tum_stroke_noktalari:
            resim = self.stroke_noktalarindan_resim_uret(self.tum_stroke_noktalari)
            self.undo_yigina_ekle(resim, self.tum_stroke_noktalari)
        if getattr(self, "titreme_filtresi", None):
            self.titreme_filtresi.sifirla()
        self.tum_stroke_noktalari = []
        self.aktif_noktalar = []
        self.cizim_yapildi = False
        canvas = getattr(self, "canvas", None)
        if canvas is not None and hasattr(canvas, "clear_visuals"):
            canvas.clear_visuals()
        if self.yazma_modu_aktif:
            self.butonlari_ciz()

    # --- Tuval Olayları ---
    def _vurus_basladi(self):
        self._debounce_iptal()
        self._son_kalem_raw_zamani = time.monotonic()
        self._tiklama_gecirgen_guncelle(False)
        self._yakala_hedef_pencere()
        self.stroke_baslangic_zamani = time.monotonic()

    def _silgi_ile_silindi(self, kalan_vuruslar, silinen_sayisi):
        if self.tum_stroke_noktalari:
            resim = self.stroke_noktalarindan_resim_uret(self.tum_stroke_noktalari)
            self.undo_yigina_ekle(resim, self.tum_stroke_noktalari)
        self.tum_stroke_noktalari = [list(s) for s in kalan_vuruslar]
        self.cizim_yapildi = bool(self.tum_stroke_noktalari)
        self.son_yazma_zamani = time.monotonic()
        if self.cizim_yapildi:
            self._debounce_kur()
        else:
            self._debounce_iptal()
        logger.info(f">> [Silgi] Kalem silgisi ile {silinen_sayisi} vuruş silindi.")

    def _vurus_bitti(self, noktalar, gecen_sure):
        self.son_yazma_zamani = time.monotonic()
        self.aktif_noktalar = list(noktalar)
        self.stroke_baslangic_zamani = self.son_yazma_zamani - float(gecen_sure)

        if self.jestleri_kontrol_et():
            self.aktif_noktalar = []
            return

        pts = list(self.aktif_noktalar)
        if len(pts) == 1:
            p = pts[0]
            p_val = getattr(p, "pressure", 0.5)
            pts = [
                StrokePoint(p.x, p.y, p_val),
                StrokePoint(p.x + 1.0, p.y + 1.0, p_val),
                StrokePoint(p.x, p.y + 2.0, p_val),
            ]
        elif len(pts) == 2:
            p1, p2 = pts[0], pts[1]
            if abs(p1.x - p2.x) < 2 and abs(p1.y - p2.y) < 2:
                pts.append(StrokePoint(p2.x + 1.0, p2.y + 1.0, getattr(p2, "pressure", 0.5)))

        if len(pts) >= 2:
            self.tum_stroke_noktalari.append(pts)
            self.cizim_yapildi = True
            canvas = getattr(self, "canvas", None)
            if canvas is not None and hasattr(canvas, "set_strokes"):
                canvas.set_strokes(self.tum_stroke_noktalari)

        self.aktif_noktalar = []
        self._debounce_kur()

    # --- Jestler ---
    def _jest_karalama_isle(self):
        if not getattr(self.config, "karalama_silme_aktif", True) or not karalama_jesti_mi(self.aktif_noktalar):
            return False
        pad = 6.0 * getattr(self, "dpi_scale", 1.0)
        xs = [p.x for p in self.aktif_noktalar]
        ys = [p.y for p in self.aktif_noktalar]
        kutu = (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)

        if self.tum_stroke_noktalari:
            kalan = [s for s in self.tum_stroke_noktalari if not stroke_intersects_bbox(s, kutu)]
            silinen = len(self.tum_stroke_noktalari) - len(kalan)
            if 0 < silinen < len(self.tum_stroke_noktalari):
                resim = self.stroke_noktalarindan_resim_uret(self.tum_stroke_noktalari)
                self.undo_yigina_ekle(resim, self.tum_stroke_noktalari)
                self.aktif_noktalar = []
                self.tum_stroke_noktalari = kalan
                self._cizimleri_yeniden_olustur()
                self._debounce_kur()
                logger.info(f">> [JEST] Karalama: Kesişen {silinen} çizgi silindi.")
                return True

        logger.info(">> [JEST] Karalama: Ekran temizlendi! (Geri almak için ↶)")
        self.aktif_noktalar = []
        self.ekrani_temizle(yedekle=True)
        return True

    def _bos_tuvalde_yeni_satir_uygula(self):
        self.bekleyen_yeni_satir += 1
        adet = self.bekleyen_yeni_satir
        self.bekleyen_yeni_satir = 0
        hedef = getattr(self, "cikis_hedefi", "cift")
        if hedef in ("cift", "txt"):
            for _ in range(adet):
                self.storage.yeni_satir_ekle()
        if hedef in ("cift", "ekran"):
            threading.Thread(target=self._arka_planda_enter_bas, args=(adet,), daemon=True).start()
        self.ekrani_temizle(yedekle=False)

    def _jest_enter_isle(self, gecen_sure, scale):
        if enter_kancasi_jesti_mi(self.aktif_noktalar, gecen_sure, scale=scale):
            jest_adi = "Enter Kancası (↵)"
        elif dikey_cizgi_jesti_mi(self.aktif_noktalar, gecen_sure, dy_min=int(70 * scale), dx_max=int(45 * scale)):
            jest_adi = "Dikey Çizgi"
        else:
            return False

        logger.info(f">> [JEST] {jest_adi}: Enter (Yeni Satır)!")
        self.aktif_noktalar = []
        if self.isleniyor:
            self.bekleyen_yeni_satir += 1
        elif self.tum_stroke_noktalari:
            self.bekleyen_yeni_satir += 1
            self.tetikle_donusturme()
        else:
            self._bos_tuvalde_yeni_satir_uygula()
        return True

    def _jest_geri_al_isle(self, gecen_sure, scale):
        if not sagdan_sola_cizgi_jesti_mi(self.aktif_noktalar, gecen_sure, scale=scale):
            return False
        logger.info(">> [JEST] Sağdan Sola Çizgi (←): Geri Al!")
        self.aktif_noktalar = []
        if self.tum_stroke_noktalari or getattr(self, "undo_yigin", None) or getattr(self, "son_silinen_resim", None):
            self.geri_al()
        else:
            self._arka_planda_ctrl_z_bas()
        return True

    def _jest_tab_isle(self, gecen_sure, scale):
        if not soldan_saga_cizgi_jesti_mi(self.aktif_noktalar, gecen_sure, scale=scale):
            return False
        logger.info(">> [JEST] Soldan Sağa Çizgi (→): Tab Tuşu!")
        self.aktif_noktalar = []
        if self.isleniyor:
            self.bekleyen_tab += 1
        elif self.tum_stroke_noktalari:
            self.bekleyen_tab += 1
            self.tetikle_donusturme()
        else:
            self._tab_butonu_tiklandi()
        return True

    def jestleri_kontrol_et(self):
        if self._jest_karalama_isle():
            return True
        if not getattr(self.config, "navigasyon_jestleri_aktif", False):
            return False
        gecen_sure = time.monotonic() - self.stroke_baslangic_zamani
        scale = getattr(self, "dpi_scale", 1.0)
        return (
            self._jest_enter_isle(gecen_sure, scale)
            or self._jest_geri_al_isle(gecen_sure, scale)
            or self._jest_tab_isle(gecen_sure, scale)
        )

    # --- Debounce ve Tanıma Akışı ---
    def _debounce_iptal(self):
        timer = getattr(self, "_debounce_timer", None)
        if timer is not None:
            timer.stop()

    def _debounce_kur(self):
        self._debounce_iptal()
        if not self.cizim_yapildi or getattr(self, "isleniyor", False):
            return
        bekleme = getattr(self, "bekleme_suresi", 2.5)
        if bekleme <= 0.05:
            return
        gecen = time.monotonic() - getattr(self, "son_yazma_zamani", time.monotonic())
        kalan_ms = int(max(0.06, bekleme - gecen) * 1000)
        timer = getattr(self, "_debounce_timer", None)
        if timer is not None:
            timer.start(kalan_ms)

    def _otomatik_donustur_tetikle(self):
        canvas = getattr(self, "canvas", None)
        ciziyor = getattr(canvas, "_drawing", False) if canvas is not None else False
        if self.yazma_modu_aktif and self.cizim_yapildi and not ciziyor and not self.isleniyor:
            self.tetikle_donusturme()

    def aninda_donustur(self):
        if self.isleniyor:
            return
        if not self.cizim_yapildi:
            hedef = getattr(self, "cikis_hedefi", "cift")
            if hedef in ("cift", "txt"):
                self.storage.yeni_satir_ekle()
            if hedef in ("cift", "ekran"):
                threading.Thread(target=self._arka_planda_enter_bas, args=(1,), daemon=True).start()
            self.alt_cubuk_gecici_mesaj("↵ Yeni satıra geçildi.", sure=1.5)
        else:
            self.tetikle_donusturme()

    def _aktif_hedef_pencere_basligi(self):
        if not user32:
            return ""
        hwnd = getattr(self, "son_hedef_hwnd", None)
        if hwnd:
            try:
                if not user32.IsWindow(int(hwnd)):
                    hwnd = None
            except Exception:
                hwnd = None
        if not hwnd:
            try:
                cur_hwnd = user32.GetForegroundWindow()
                my_hwnd = int(self.window.winId()) if getattr(self, "window", None) is not None else None
                if cur_hwnd and cur_hwnd != my_hwnd:
                    hwnd = cur_hwnd
            except Exception:
                hwnd = None
        if not hwnd:
            return ""
        try:
            length = int(user32.GetWindowTextLengthW(int(hwnd)))
            if length <= 0:
                return ""
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(int(hwnd), buf, length + 1)
            return buf.value.strip()
        except Exception:
            return ""

    def _harici_ekler_dizini_ve_goreceli_kok(self):
        raw = str(getattr(self.config, "attachments_dir", "") or "").strip()
        base_dir = getattr(self.config, "notes_dir", None) or self.storage.defterler_dizini
        if raw:
            if os.path.isabs(raw):
                hedef_dizin = os.path.abspath(raw)
                rel_prefix = os.path.basename(os.path.normpath(hedef_dizin)) or "attachments"
            else:
                hedef_dizin = os.path.abspath(os.path.join(base_dir, raw))
                rel_prefix = raw.replace("\\", "/").strip("/") or "attachments"
        else:
            hedef_dizin = os.path.join(base_dir, "attachments")
            rel_prefix = "attachments"
        return hedef_dizin, rel_prefix

    def eskiz_olarak_kaydet(self):
        """Save current strokes as a tightly cropped PNG and insert a portable Markdown link."""
        self._debounce_iptal()
        if not self.cizim_yapildi or not self.tum_stroke_noktalari:
            self.alt_cubuk_gecici_mesaj(t("toast.sketch_empty"), sure=2.0)
            return

        basinc_aktif = bool(getattr(self.config, "basinc_duyarliligi_aktif", True))
        img = render_cropped_strokes_to_pil(
            self.tum_stroke_noktalari,
            padding=16,
            base_width=3.0,
            pressure_enabled=basinc_aktif,
            supersample=2,
        )
        if img is None:
            self.alt_cubuk_gecici_mesaj(t("toast.sketch_empty"), sure=2.0)
            return

        hedef = getattr(self, "cikis_hedefi", "cift")
        yaz_ekrana = hedef in ("cift", "ekran")
        kaydet_txt = hedef in ("cift", "txt")
        ts = time.strftime("%Y%m%d_%H%M%S")
        kaydedilen_ad = ""

        try:
            if kaydet_txt:
                not_dosyasi = self.storage.aktif_defter_dosyasi
                not_dizini = os.path.dirname(not_dosyasi)
                baslik = en_yakin_basligi_bul(not_dosyasi, varsayilan_ad=self.storage.aktif_defter_adi)
                kok_ad = eskiz_dosya_adi_temizle(baslik, max_uzunluk=50, varsayilan="eskiz")
                yerel_png_yolu, yerel_dosya_adi = benzersiz_png_yolu_uret(not_dizini, kok_ad, zaman_damgasi=ts)
                img.save(yerel_png_yolu, format="PNG")
                yerel_md = goreceli_markdown_baglantisi_olustur(baslik, yerel_png_yolu, not_dizini)
                self.storage.eskiz_kaydet(yerel_md)
                kaydedilen_ad = yerel_dosya_adi

            if yaz_ekrana:
                pencere_basligi = self._aktif_hedef_pencere_basligi()
                harici_kok = eskiz_dosya_adi_temizle(pencere_basligi or "eskiz", max_uzunluk=50, varsayilan="eskiz")
                ekler_dizini, rel_prefix = self._harici_ekler_dizini_ve_goreceli_kok()
                harici_png_yolu, harici_dosya_adi = benzersiz_png_yolu_uret(ekler_dizini, harici_kok, zaman_damgasi=ts)
                img.save(harici_png_yolu, format="PNG")
                harici_md = goreceli_markdown_baglantisi_olustur(
                    pencere_basligi or harici_kok,
                    harici_png_yolu,
                    ekler_dizini,
                    rel_yol_override=f"{rel_prefix}/{harici_dosya_adi}",
                )
                threading.Thread(
                    target=self._arka_planda_yaz_karakterleri,
                    args=(harici_md + "\n",),
                    daemon=True,
                ).start()
                if not kaydedilen_ad:
                    kaydedilen_ad = harici_dosya_adi

            self.ekrani_temizle(yedekle=True)
            self.alt_cubuk_gecici_mesaj(t("toast.sketch_saved", name=kaydedilen_ad), sure=2.5)
        except Exception as exc:
            logger.error("[Eskiz Kayıt Hatası]: %s", exc)
            self.alt_cubuk_gecici_mesaj(t("toast.sketch_error"), sure=3.0)

    def tetikle_donusturme(self):
        self._debounce_iptal()
        if not self.cizim_yapildi or not self.tum_stroke_noktalari:
            return

        strokes_copy = [list(pts) for pts in self.tum_stroke_noktalari]
        islem_resmi = self.stroke_noktalarindan_resim_uret(strokes_copy)
        bbox = ImageChops.invert(islem_resmi).getbbox()
        if not bbox:
            self.cizim_yapildi = False
            return

        basinc_aktif = bool(getattr(self.config, "basinc_duyarliligi_aktif", True))
        stroke_container = build_winrt_stroke_container(
            strokes_copy, inking, foundation, logger=logger, pressure_enabled=basinc_aktif
        )

        # Başarısız tanımada yazı kaybını önlemek için yedekte tut
        self._son_gonderilen_resim = islem_resmi.copy()
        self._son_gonderilen_vuruslar = strokes_copy
        self.isleniyor = True

        if self.tam_ekran_mi:
            self.yazma_modu_aktif = False
            self.window.hide()

        self.ekrani_temizle(yedekle=False)
        if self.yazma_modu_aktif:
            self.butonlari_ciz()

        threading.Thread(
            target=self.metne_donustur,
            args=(stroke_container, islem_resmi, bbox),
            daemon=True,
        ).start()

    def metne_donustur(self, stroke_container, resim, bbox):
        metin_bulundu = False
        try:
            pad = 20
            w, h = resim.size
            crop_area = (
                max(0, bbox[0] - pad),
                max(0, bbox[1] - pad),
                min(w, bbox[2] + pad),
                min(h, bbox[3] + pad),
            )
            kirpilmis = resim.crop(crop_area)

            kw, kh = kirpilmis.size
            if kh < 120:
                scale = 135.0 / max(1, kh)
                kirpilmis = kirpilmis.resize((max(60, int(kw * scale)), 135), Image.Resampling.LANCZOS)

            if DEBUG_KAYDET:
                kirpilmis.save(os.path.join(APP_DIR, "debug_son_cizim.png"))

            metin = self.engine.recognize(stroke_container, kirpilmis, self.config)
            if metin:
                metin_bulundu = True
                logger.info(f">> [DÖNÜŞÜM BAŞARILI]: {len(metin)} karakter aktarılıyor.")
                self.run_on_ui(lambda: self.hedefe_ve_dosyaya_aktar(metin))
            else:
                logger.warning("[Uyarı] Metin algılanamadı.")
        except Exception as exc:
            logger.error(f"[Tanıma Hatası]: {exc}")
            self.run_on_ui(lambda: self.alt_cubuk_gecici_mesaj("⚠️ Tanıma sırasında hata oluştu — ↶ ile geri alabilirsiniz."))
        finally:
            if not metin_bulundu:
                self.run_on_ui(self._donusturme_tamamlandi_bos)

    def _donusturme_tamamlandi_bos(self):
        """Tanıma başarısız olduğunda son gönderilen vuruşları UndoManager'a kurtarır."""
        self.isleniyor = False
        if getattr(self, "_son_gonderilen_vuruslar", None):
            self.undo_yigina_ekle(self._son_gonderilen_resim, self._son_gonderilen_vuruslar)
            self._son_gonderilen_resim = None
            self._son_gonderilen_vuruslar = []
            self.alt_cubuk_gecici_mesaj("⚠️ Metin algılanamadı — [↶] ile yazınızı geri alabilirsiniz.", sure=4.0)

        hedef = getattr(self, "cikis_hedefi", "cift")
        if self.bekleyen_yeni_satir > 0:
            adet = self.bekleyen_yeni_satir
            self.bekleyen_yeni_satir = 0
            if hedef in ("cift", "txt"):
                for _ in range(adet):
                    self.storage.yeni_satir_ekle()
            if hedef in ("cift", "ekran"):
                threading.Thread(target=self._arka_planda_enter_bas, args=(adet,), daemon=True).start()
        if self.bekleyen_tab > 0:
            adet = self.bekleyen_tab
            self.bekleyen_tab = 0
            if hedef in ("cift", "ekran"):
                threading.Thread(target=self._arka_planda_tab_bas, args=(adet,), daemon=True).start()

        if self.yazma_modu_aktif:
            self.butonlari_ciz()
        self._debounce_kur()

    # --- Hedef Pencereye Yazma ---
    def _hedef_pencereyi_etkinlestir(self):
        injector = getattr(self, "input_injector", None) or InputInjector(keyboard, user32)
        return injector.hedef_etkin_mi(getattr(self, "son_hedef_hwnd", None))

    def _arka_planda_yaz_karakterleri(self, metin, enter_adet=0, tab_adet=0):
        injector = getattr(self, "input_injector", None) or InputInjector(keyboard, user32)
        if not injector.yaz(
            metin,
            getattr(self, "son_hedef_hwnd", None),
            enter_count=enter_adet,
            tab_count=tab_adet,
        ):
            if getattr(injector, "son_hata", "") == "uipi_admin":
                logger.warning("[Auto-Type] Hedef pencere Yönetici (Admin) modunda (UIPI engeli).")
                self.run_on_ui(
                    lambda: self.alt_cubuk_gecici_mesaj(
                        "⚠️ Hedef pencere Yönetici modunda (Windows engeli); yalnızca deftere yazıldı.",
                        sure=4.0,
                    )
                )
            else:
                logger.warning("[Auto-Type] Hedef pencere doğrulanamadı; gönderim iptal edildi.")

    def hedefe_ve_dosyaya_aktar(self, metin):
        """Tanınan metni deftere kaydeder ve panoyu ezmeden doğrudan Unicode karakter olarak yazar."""
        hedef = getattr(self, "cikis_hedefi", "cift")
        yaz_ekrana = hedef in ("cift", "ekran")
        kaydet_txt = hedef in ("cift", "txt")
        enter_adet = self.bekleyen_yeni_satir
        tab_adet = self.bekleyen_tab
        self.bekleyen_yeni_satir = 0
        self.bekleyen_tab = 0
        self._son_gonderilen_resim = None
        self._son_gonderilen_vuruslar = []

        try:
            if kaydet_txt:
                self.storage.metin_kaydet(metin)
                for _ in range(enter_adet):
                    self.storage.yeni_satir_ekle()
            if yaz_ekrana:
                gonderilecek_enter = enter_adet + (
                    1 if (getattr(self, "otomatik_enter", False) and enter_adet == 0) else 0
                )
                if getattr(self, "otomatik_yapistir", True):
                    text_to_type = metin if metin.endswith((" ", "\n", "\t")) else metin + " "
                    threading.Thread(
                        target=self._arka_planda_yaz_karakterleri,
                        args=(text_to_type, gonderilecek_enter, tab_adet),
                        daemon=True,
                    ).start()
                elif gonderilecek_enter > 0 or tab_adet > 0:
                    threading.Thread(
                        target=self._arka_planda_yaz_karakterleri,
                        args=("", gonderilecek_enter, tab_adet),
                        daemon=True,
                    ).start()
            self.isleniyor = False
            if self.yazma_modu_aktif:
                self.butonlari_ciz()
        except Exception as exc:
            self.isleniyor = False
            logger.error("[Aktarım Hatası]: %s", exc)
            self.alt_cubuk_gecici_mesaj("⚠️ Metin aktarılırken hata oluştu.")
        finally:
            self._debounce_kur()

    def _arka_planda_enter_bas(self, adet=1):
        self._arka_planda_yaz_karakterleri("", enter_adet=adet)

    def _arka_planda_tab_bas(self, adet=1):
        self._arka_planda_yaz_karakterleri("", tab_adet=adet)

    def _arka_planda_ctrl_z_bas(self):
        logger.info("[Undo] Global Ctrl+Z jesti devre dışı; başka uygulamaya tuş gönderilmedi.")


def main():
    import sys

    setup_logging(APP_DIR)
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    controller = ArkaPlanNotDonusturucu(qt_app=app)
    app._inkscribe_controller = controller
    if "--self-test" in sys.argv:
        QTimer.singleShot(350, controller.programi_kapat)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
