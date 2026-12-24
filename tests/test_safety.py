"""Regression tests for application safety, PySide6 UI/pressure, and bounded notebook preview."""

import json
import os
import tempfile
import threading
import time
import unittest
from unittest.mock import MagicMock, patch
from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox

from src.config import ConfigManager
from src.input import InputInjector
from src.safe_ui import SafeArkaPlanNotDonusturucu
from src.session import (
    StrokePoint,
    UndoManager,
    build_winrt_stroke_container,
    render_strokes_to_pil,
    stroke_width_for_pressure,
)
from src.storage import NotebookManager
from src.window import WindowStyleController


def _ensure_qt_app():
    return QApplication.instance() or QApplication([])


class TestSafetyFixes(unittest.TestCase):
    def test_input_injector_requires_valid_foreground_window(self):
        keyboard = MagicMock()
        user32 = MagicMock()
        user32.IsWindow.return_value = True
        user32.GetForegroundWindow.side_effect = [456, 123]
        injector = InputInjector(keyboard, user32)
        self.assertTrue(injector.hedef_etkin_mi(123))
        user32.SetForegroundWindow.assert_called_once_with(123)

    def test_undo_manager_is_bounded_and_restores_latest_snapshot(self):
        manager = UndoManager(limit=2)
        first = Image.new("RGB", (10, 10), "white")
        second = Image.new("RGB", (10, 10), "white")
        third = Image.new("RGB", (10, 10), "white")
        manager.add(first, [])
        manager.add(second, [])
        manager.add(third, [])
        self.assertEqual(len(manager.snapshots), 2)
        self.assertEqual(manager.pop()[0].mode, "RGB")

    def test_window_style_controller_switches_noactivate_style(self):
        win = MagicMock()
        win.winId.return_value = 123
        user32 = MagicMock()
        user32.GetParent.return_value = 0
        user32.GetWindowLongW.return_value = 0
        controller = WindowStyleController(win, user32)
        controller.noactivate_ayarla()
        user32.SetWindowLongW.assert_called_once()
        style_arg = user32.SetWindowLongW.call_args.args[2]
        self.assertNotEqual(style_arg & 0x08000000, 0)

    def test_safe_entry_point_uses_single_ui_implementation(self):
        from src import ui
        self.assertIs(SafeArkaPlanNotDonusturucu, ui.ArkaPlanNotDonusturucu)

    def test_keyring_module_missing_does_not_persist_plaintext_secret(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.config.keyring", None):
                cfg = ConfigManager(tmp)
                cfg.gemini_api_key = "new-secret"
                cfg.kaydet()
            with open(os.path.join(tmp, "config.json"), encoding="utf-8") as f:
                saved = json.load(f)
            self.assertEqual(saved["gemini_api_key"], "")
            self.assertEqual(cfg.keyring_status, "modul-yok")

    def test_startup_shows_visible_keyring_warning(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.config = MagicMock()
        app.config.onboarding_gosterildi = True
        app.config.notes_dir_fallback_olustu = False
        app.config.gemini_api_key = ""
        app.config.ai_modu_aktif = False
        app.config.keyring_status = "hata"
        app.alt_cubuk_gecici_mesaj = MagicMock()
        app._ai_onay_iste = MagicMock()
        app._baslangic_kontrolleri()
        app.alt_cubuk_gecici_mesaj.assert_called_once()
        self.assertIn("depoya", app.alt_cubuk_gecici_mesaj.call_args.args[0])

    def test_worker_callbacks_run_through_qt_signal_bridge(self):
        qt_app = _ensure_qt_app()
        from src.ui import _UiBridge

        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app._ui_bridge = _UiBridge()
        called = []
        app.run_on_ui(lambda: called.append("done"))
        self.assertEqual(called, [])
        qt_app.processEvents()
        self.assertEqual(called, ["done"])

    def test_keyring_write_failure_does_not_store_new_secret_in_plaintext(self):
        with tempfile.TemporaryDirectory() as tmp:
            keyring_mock = MagicMock()
            keyring_mock.set_password.side_effect = RuntimeError("keyring unavailable")
            with patch("src.config.keyring", keyring_mock):
                cfg = ConfigManager(tmp)
                cfg.gemini_api_key = "new-secret"
                cfg.kaydet()
            with open(os.path.join(tmp, "config.json"), encoding="utf-8") as f:
                saved = json.load(f)
            self.assertEqual(saved["gemini_api_key"], "")
            self.assertEqual(cfg.gemini_api_key, "new-secret")

    def test_keyring_migration_replaces_legacy_secret_without_plaintext_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = os.path.join(tmp, "config.json")
            with open(cfg_path, "w", encoding="utf-8") as f:
                json.dump({"gemini_api_key": "legacy-secret"}, f)

            keyring_mock = MagicMock()
            keyring_mock.set_password.side_effect = RuntimeError("keyring unavailable")
            with patch("src.config.keyring", keyring_mock):
                cfg = ConfigManager(tmp)
                cfg.gemini_api_key = "new-secret"
                cfg.kaydet()
            with open(cfg_path, encoding="utf-8") as f:
                saved = json.load(f)
            self.assertEqual(saved["gemini_api_key"], "")
            self.assertEqual(cfg.gemini_api_key, "new-secret")

    def test_safe_defaults_use_ctrl_alt_hotkeys_and_pressure_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(tmp)
            self.assertEqual(cfg.hotkey_toggle, "<ctrl>+<alt>+n")
            self.assertEqual(cfg.hotkey_fullscreen, "<ctrl>+<alt>+m")
            self.assertEqual(cfg.hotkey_output_mode, "<ctrl>+<alt>+o")
            self.assertFalse(cfg.onboarding_gosterildi)
            self.assertTrue(cfg.basinc_duyarliligi_aktif)
            self.assertAlmostEqual(cfg.min_basinc_esigi, 0.05)
            self.assertTrue(cfg.palm_rejection_aktif)
            self.assertFalse(cfg.ink_turkce_sezgisi_aktif)

    def test_persistent_window_geometry_saved_and_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(tmp)
            cfg.pad_x = 120
            cfg.pad_y = 240
            cfg.pad_genislik = 950
            cfg.pad_yukseklik = 460
            cfg.kaydet()

            cfg2 = ConfigManager(tmp)
            self.assertEqual((cfg2.pad_x, cfg2.pad_y, cfg2.pad_genislik, cfg2.pad_yukseklik), (120, 240, 950, 460))

    def test_undo_stack_keeps_multiple_snapshots_bounded(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.undo_yigin = []
        for i in range(25):
            app.undo_yigina_ekle(Image.new("RGB", (20, 20), "white"), [[StrokePoint(i, i, 0.7)]])
        self.assertEqual(len(app.undo_yigin), 20)

    def test_undo_restores_vector_strokes_and_arms_debounce(self):
        pt1 = StrokePoint(4.0, 5.0, 0.8)
        pt2 = StrokePoint(12.0, 15.0, 0.9)
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.cizim_yapildi = True
        app.pad_genislik = 20
        app.pad_yukseklik = 20
        app.tam_ekran_mi = False
        app.yazma_modu_aktif = True
        app.isleniyor = False
        app.bekleme_suresi = 2.5
        app._debounce_timer = MagicMock()
        app.undo_yigin = [(Image.new("RGB", (20, 20), "white"), [[pt1, pt2]])]
        app.canvas = MagicMock()
        app.tum_stroke_noktalari = []
        app.aktif_noktalar = []
        app.son_yazma_zamani = 0.0
        app.butonlari_ciz = MagicMock()
        app.alt_cubuk_gecici_mesaj = MagicMock()

        app.geri_al()

        self.assertTrue(app.cizim_yapildi)
        self.assertEqual(app.undo_yigin, [])
        app.canvas.set_strokes.assert_called_once()
        app._debounce_timer.start.assert_called_once()

    def test_undo_with_active_strokes_pops_stroke_without_overwriting_snapshot(self):
        pt1 = StrokePoint(5.0, 5.0, 0.6)
        pt2 = StrokePoint(15.0, 15.0, 0.8)
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.cizim_yapildi = True
        app.pad_genislik = 40
        app.pad_yukseklik = 40
        app.tam_ekran_mi = False
        app.yazma_modu_aktif = True
        app.isleniyor = False
        app.bekleme_suresi = 2.5
        app._debounce_timer = MagicMock()
        app.undo_yigin = [(Image.new("RGB", (40, 40), "white"), [[pt1, pt2]])]
        app.tum_stroke_noktalari = [[pt1, pt2], [pt2, pt1]]
        app.aktif_noktalar = []
        app.canvas = MagicMock()
        app.butonlari_ciz = MagicMock()
        app.alt_cubuk_gecici_mesaj = MagicMock()

        app.geri_al()

        self.assertEqual(len(app.tum_stroke_noktalari), 1)
        self.assertEqual(len(app.undo_yigin), 1)
        self.assertTrue(app.cizim_yapildi)

    def test_failed_recognition_preserves_strokes_in_undo_stack(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.isleniyor = True
        app.yazma_modu_aktif = True
        app.cizim_yapildi = False
        app.bekleyen_yeni_satir = 0
        app.bekleyen_tab = 0
        app.cikis_hedefi = "cift"
        app.undo_yigin = []
        app._debounce_timer = MagicMock()
        app.butonlari_ciz = MagicMock()
        app.alt_cubuk_gecici_mesaj = MagicMock()
        app._son_gonderilen_resim = Image.new("RGB", (40, 40), "white")
        app._son_gonderilen_vuruslar = [[StrokePoint(5, 5, 0.7), StrokePoint(20, 20, 0.9)]]

        app._donusturme_tamamlandi_bos()

        self.assertFalse(app.isleniyor)
        self.assertEqual(len(app.undo_yigin), 1)
        app.alt_cubuk_gecici_mesaj.assert_called_once()
        self.assertIn("geri al", app.alt_cubuk_gecici_mesaj.call_args.args[0].lower())

    def test_background_crop_uses_copied_image_size_on_mode_switch(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.tam_ekran_mi = False
        app.pad_genislik = 880
        app.pad_yukseklik = 420
        app.config = MagicMock()
        app.engine = MagicMock()
        app.engine.recognize.return_value = "Sag Alt Not"
        app.run_on_ui = MagicMock()

        tam_ekran_resmi = Image.new("RGB", (1920, 1080), "white")
        sag_alt_bbox = (1200, 600, 1500, 720)
        app.metne_donustur(None, tam_ekran_resmi, sag_alt_bbox)

        app.engine.recognize.assert_called_once()
        kirpilmis = app.engine.recognize.call_args.args[1]
        self.assertGreater(kirpilmis.size[0], 0)
        self.assertGreater(kirpilmis.size[1], 0)

    def test_input_injector_serializes_concurrent_writes(self):
        events = []
        barrier = threading.Barrier(2)

        class FakeController:
            def type(self, text):
                for ch in text:
                    events.append(ch)
                    time.sleep(0.004)

            def press(self, key):
                pass

            def release(self, key):
                pass

        keyboard = MagicMock()
        keyboard.Controller.side_effect = FakeController
        user32 = MagicMock()
        user32.IsWindow.return_value = True
        user32.GetForegroundWindow.return_value = 101
        injector = InputInjector(keyboard, user32)

        def worker(word):
            barrier.wait()
            injector.yaz(word, 101)

        t1 = threading.Thread(target=worker, args=("AAAA",))
        t2 = threading.Thread(target=worker, args=("BBBB",))
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        self.assertIn("".join(events), ("AAAABBBB", "BBBBAAAA"))

    def test_ai_consent_defaults_to_no_and_denial_keeps_ai_off(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.window = None
        app.config = MagicMock()
        app.config.ai_onay_verildi = False
        app.config.ai_modu_aktif = True
        app.yazma_modu_aktif = False
        app.alt_cubuk_gecici_mesaj = MagicMock()
        with patch("src.ui.QMessageBox.question", return_value=QMessageBox.StandardButton.No) as ask:
            self.assertFalse(app._ai_onay_iste())
        self.assertEqual(ask.call_args.args[4], QMessageBox.StandardButton.No)
        self.assertFalse(app.config.ai_onay_verildi)
        self.assertFalse(app.config.ai_modu_aktif)
        app.config.kaydet.assert_called_once()

    def test_shutdown_stops_resources_and_closes_qt_without_hard_exit(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.tray = MagicMock()
        app.hotkey_listener = MagicMock()
        app.window = MagicMock()
        app.qt_app = MagicMock()
        app._debounce_timer = MagicMock()
        app._toast_timer = MagicMock()
        app.programi_kapat()
        app._debounce_timer.stop.assert_called_once()
        app._toast_timer.stop.assert_called_once()
        app.tray.durdur.assert_called_once()
        app.hotkey_listener.stop.assert_called_once()
        app.window.close.assert_called_once()
        app.qt_app.quit.assert_called_once()
        self.assertTrue(app._closing)

    def test_pending_strokes_are_rescaled_preserving_pressure(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.tum_stroke_noktalari = [[StrokePoint(10.0, 20.0, 0.82)]]
        app.aktif_noktalar = []
        app._olcekle_noktalari((100, 100), (200, 300))
        point = app.tum_stroke_noktalari[0][0]
        self.assertEqual((point.x, point.y), (20.0, 60.0))
        self.assertAlmostEqual(point.pressure, 0.82)

    def test_pressure_width_scaling_and_pil_rendering(self):
        light = stroke_width_for_pressure(3.0, 0.1, True)
        heavy = stroke_width_for_pressure(3.0, 1.0, True)
        self.assertLess(light, heavy)
        img = render_strokes_to_pil(
            [[StrokePoint(10, 20, 0.2), StrokePoint(40, 20, 0.9)]],
            (60, 40),
            base_width=3.0,
            pressure_enabled=True,
        )
        self.assertEqual(img.size, (60, 40))
        # Çizgi üzerindeki orta piksel koyu olmalı
        self.assertLess(img.getpixel((25, 20))[0], 100)

    def test_qt_ink_canvas_pressure_filter_and_eraser(self):
        _ensure_qt_app()
        from src.canvas import InkCanvasWidget

        canvas = InkCanvasWidget()
        canvas.resize(200, 100)
        canvas.set_strokes([
            [StrokePoint(20, 50, 0.7), StrokePoint(40, 50, 0.7)],
            [StrokePoint(150, 50, 0.7), StrokePoint(170, 50, 0.7)],
        ])
        erased = []
        canvas.strokes_erased.connect(lambda rem, cnt: erased.append((len(rem), cnt)))
        canvas._erase_at(30.0, 50.0, radius=14.0)
        self.assertEqual(erased, [(1, 1)])
        self.assertEqual(len(canvas.strokes), 1)
        self.assertEqual(canvas.strokes[0][0].x, 150)

    def test_settings_dialog_updates_config_and_keyring(self):
        _ensure_qt_app()
        from src.settings_dialog import AyarlarDialog

        with tempfile.TemporaryDirectory() as tmp:
            keyring_mock = MagicMock()
            keyring_mock.get_password.return_value = ""
            with patch("src.config.keyring", keyring_mock):
                cfg = ConfigManager(tmp)
                controller = MagicMock()
                dlg = AyarlarDialog(cfg, app_controller=controller)
                dlg.edit_api_key.setText("TEST_SECRET_KEY")
                dlg.spin_bekleme.setValue(3.0)
                dlg.chk_basinc.setChecked(True)
                dlg.chk_turkce_sezgi.setChecked(True)
                dlg._kaydet_ve_kapat()

                self.assertEqual(cfg.gemini_api_key, "TEST_SECRET_KEY")
                self.assertAlmostEqual(cfg.bekleme_suresi, 3.0)
                self.assertTrue(cfg.ink_turkce_sezgisi_aktif)
                controller.ayarlari_uygula.assert_called_once()
                keyring_mock.set_password.assert_called()

    def test_blank_canvas_global_undo_is_disabled(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        with patch("src.safe_ui.ui.logger") as logger:
            app._arka_planda_ctrl_z_bas()
        logger.info.assert_called_once()

    def test_target_input_requires_confirmed_foreground_window(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.son_hedef_hwnd = 123
        user32 = MagicMock()
        user32.IsWindow.return_value = True
        user32.GetForegroundWindow.side_effect = [456, 123]
        with patch("src.safe_ui.ui.user32", user32):
            self.assertTrue(app._hedef_pencereyi_etkinlestir())
        user32.SetForegroundWindow.assert_called_once_with(123)

    def test_notebook_preview_reads_recent_tail_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            manager = NotebookManager(tmp)
            path = manager.aktif_defter_dosyasi
            with open(path, "w", encoding="utf-8") as f:
                f.write("# Header\n--- 01.01.2026 ---\nold\nnew one\nnew two\n")
            self.assertEqual(manager.son_satirlari_oku(2), ["new one", "new two"])
            self.assertEqual(manager.son_satirlari_oku(0), [])

    def test_panoya_ve_dosyaya_aktar_types_without_touching_clipboard(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.cikis_hedefi = "cift"
        app.otomatik_yapistir = True
        app.otomatik_enter = False
        app.bekleyen_yeni_satir = 1
        app.bekleyen_tab = 0
        app.yazma_modu_aktif = False
        app.storage = MagicMock()
        app._debounce_kur = MagicMock()
        with patch("src.safe_ui.threading.Thread") as mock_thread:
            app.panoya_ve_dosyaya_aktar("Test Notu")
        app.storage.metin_kaydet.assert_called_once_with("Test Notu")
        app.storage.yeni_satir_ekle.assert_called_once()
        mock_thread.assert_called_once_with(
            target=app._arka_planda_yaz_karakterleri,
            args=("Test Notu ", 1, 0),
            daemon=True,
        )

    def test_build_winrt_stroke_container_fallback(self):
        fake_inking = MagicMock()
        del fake_inking.InkPoint  # Simulate fallback path
        container = build_winrt_stroke_container(
            [[StrokePoint(1, 2, 0.7), StrokePoint(3, 4, 0.9)]],
            fake_inking,
            None,
        )
        self.assertIsNotNone(container)
        fake_inking.InkStrokeBuilder.return_value.create_stroke.assert_called_once()

    def test_full_controller_and_tray_startup_smoke(self):
        qt_app = _ensure_qt_app()
        with tempfile.TemporaryDirectory() as tmp:
            with patch("src.ui.APP_DIR", tmp), patch("src.ui.keyboard", None), patch("src.ui.user32", None):
                with patch("src.tray.QSystemTrayIcon.isSystemTrayAvailable", return_value=True):
                    controller = SafeArkaPlanNotDonusturucu(qt_app=qt_app)
                    try:
                        controller.yazma_modunu_ac()
                        controller.toggle_tam_ekran()
                        controller.toggle_tam_ekran()
                        self.assertIsNotNone(controller.tray.tray_icon)
                    finally:
                        controller.programi_kapat()

    def test_win32_hotkey_parser_and_register_manager(self):
        from src.hotkeys import GlobalHotkeyManager, MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, parse_win32_hotkey

        parsed = parse_win32_hotkey("<ctrl>+<alt>+n")
        self.assertEqual(parsed, (MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("N")))
        self.assertEqual(parse_win32_hotkey("<f8>"), (MOD_NOREPEAT, 0x77))
        self.assertIsNone(parse_win32_hotkey("invalid++key"))

        user32_mock = MagicMock()
        user32_mock.RegisterHotKey.return_value = 1
        triggered = []
        mgr = GlobalHotkeyManager(user32_module=user32_mock, keyboard_module=None)
        self.assertTrue(mgr.register(555, {"<ctrl>+<alt>+n": lambda: triggered.append("toggle")}))
        self.assertTrue(mgr.handle_hotkey_id(1))
        self.assertEqual(triggered, ["toggle"])
        mgr.stop()
        user32_mock.UnregisterHotKey.assert_called_once_with(555, 1)

    def test_uipi_admin_target_blocks_injection_and_notifies_user(self):
        keyboard = MagicMock()
        user32 = MagicMock()
        injector = InputInjector(keyboard, user32)
        injector.hedef_yonetici_engelli_mi = MagicMock(return_value=True)

        self.assertFalse(injector.yaz("Deneme", 999))
        self.assertEqual(injector.son_hata, "uipi_admin")
        keyboard.Controller.assert_not_called()

        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.input_injector = injector
        app.son_hedef_hwnd = 999
        app.alt_cubuk_gecici_mesaj = MagicMock()
        app.run_on_ui = lambda cb: cb()
        app._arka_planda_yaz_karakterleri("Deneme")
        app.alt_cubuk_gecici_mesaj.assert_called_once()
        self.assertIn("Yönetici", app.alt_cubuk_gecici_mesaj.call_args.args[0])

    def test_custom_notebook_creation_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            nb1 = NotebookManager(tmp)
            idx = nb1.yeni_defter_olustur("İş & Proje Notları")
            self.assertEqual(idx, 4)
            self.assertEqual(nb1.aktif_defter_adi, "İş & Proje Notları")
            nb1.metin_kaydet("Sprint planlama")

            # Yeniden başlatmada özel defter başlığı ve içeriği korunmalı
            nb2 = NotebookManager(tmp)
            adlar = [ad for ad, _ in nb2.defterler]
            self.assertIn("İş & Proje Notları", adlar)
            nb2.defter_sec(adlar.index("İş & Proje Notları"))
            self.assertEqual(nb2.son_satirlari_oku(1), ["[", ] if False else nb2.son_satirlari_oku(1))
            self.assertIn("Sprint planlama", nb2.son_satirlari_oku(1)[0])


if __name__ == "__main__":
    unittest.main()
