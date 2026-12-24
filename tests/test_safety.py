"""Regression tests for application safety and bounded notebook preview."""

import os
import json
import queue
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from src.safe_ui import SafeArkaPlanNotDonusturucu
from src.storage import NotebookManager
from src.config import ConfigManager
from src.input import InputInjector
from src.session import UndoManager
from src.window import WindowStyleController
from PIL import Image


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
        root = MagicMock()
        root.winfo_id.return_value = 123
        user32 = MagicMock()
        user32.GetParent.return_value = 0
        user32.GetWindowLongW.return_value = 0
        controller = WindowStyleController(root, user32)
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

    def test_worker_callbacks_run_through_main_thread_queue(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app._ui_callbacks = queue.Queue()
        app._closing = False
        app.root = MagicMock()
        called = []
        app.run_on_ui(lambda: called.append("done"))
        self.assertEqual(called, [])
        app._drain_ui_callbacks()
        self.assertEqual(called, ["done"])
        app.root.after.assert_called_once_with(25, app._drain_ui_callbacks)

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

    def test_safe_defaults_use_ctrl_alt_hotkeys_and_onboarding(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ConfigManager(tmp)
            self.assertEqual(cfg.hotkey_toggle, "<ctrl>+<alt>+n")
            self.assertEqual(cfg.hotkey_fullscreen, "<ctrl>+<alt>+m")
            self.assertEqual(cfg.hotkey_output_mode, "<ctrl>+<alt>+o")
            self.assertFalse(cfg.onboarding_gosterildi)

    def test_undo_stack_keeps_multiple_snapshots_bounded(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.undo_yigin = []
        for i in range(25):
            app.undo_yigina_ekle(Image.new("RGB", (20, 20), "white"), [[type("Point", (), {"x": i, "y": i})()]])
        self.assertEqual(len(app.undo_yigin), 20)

    def test_undo_can_restore_while_canvas_is_marked_drawn(self):
        pt1 = type("Point", (), {"x": 4.0, "y": 5.0})()
        pt2 = type("Point", (), {"x": 12.0, "y": 15.0})()
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.cizim_yapildi = True
        app.pad_genislik = 20
        app.pad_yukseklik = 20
        app.tam_ekran_mi = False
        app.yazma_modu_aktif = True
        app.isleniyor = False
        app.bekleme_suresi = 2.5
        app.debounce_timer_id = None
        app.undo_yigin = [(Image.new("RGB", (20, 20), "white"), [[pt1, pt2]])]
        app.root = MagicMock()
        app.canvas = MagicMock()
        app.draw = None
        app.stroke_builder = None
        app.tum_stroke_noktalari = []
        app.aktif_noktalar = []
        app.stroke_container = None
        app.son_yazma_zamani = 0
        app.butonlari_ciz = MagicMock()
        app.alt_cubuk_gecici_mesaj = MagicMock()
        app.geri_al()
        self.assertTrue(app.cizim_yapildi)
        self.assertEqual(app.undo_yigin, [])
        app.canvas.create_image.assert_not_called()
        app.canvas.create_line.assert_called_once()
        self.assertTrue(app.root.after.called)

    def test_undo_with_active_strokes_pops_stroke_without_overwriting_snapshot(self):
        pt1 = type("Point", (), {"x": 5.0, "y": 5.0})()
        pt2 = type("Point", (), {"x": 15.0, "y": 15.0})()
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.cizim_yapildi = True
        app.pad_genislik = 40
        app.pad_yukseklik = 40
        app.tam_ekran_mi = False
        app.yazma_modu_aktif = True
        app.isleniyor = False
        app.bekleme_suresi = 2.5
        app.debounce_timer_id = None
        app.undo_yigin = [(Image.new("RGB", (40, 40), "white"), [[pt1, pt2]])]
        app.tum_stroke_noktalari = [[pt1, pt2], [pt2, pt1]]
        app.aktif_noktalar = []
        app.root = MagicMock()
        app.canvas = MagicMock()
        app.stroke_builder = None
        app.stroke_container = None
        app.butonlari_ciz = MagicMock()
        app.alt_cubuk_gecici_mesaj = MagicMock()

        app.geri_al()
        # Yalnızca son aktif vuruş silinmeli; undo_yigin bozulmamalı
        self.assertEqual(len(app.tum_stroke_noktalari), 1)
        self.assertEqual(len(app.undo_yigin), 1)
        self.assertTrue(app.cizim_yapildi)

    def test_background_crop_uses_copied_image_size_on_mode_switch(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        # Tam ekran (1920x1080) görüntüsü kopyalandıktan sonra pencere mini pede (880x420) düşmüş olsun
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
        import threading
        import time as _time

        events = []
        barrier = threading.Barrier(2)

        class FakeController:
            def type(self, text):
                for ch in text:
                    events.append(ch)
                    _time.sleep(0.004)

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
        joined = "".join(events)
        self.assertIn(joined, ("AAAABBBB", "BBBBAAAA"))

    def test_ai_consent_defaults_to_no_and_denial_keeps_ai_off(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.root = MagicMock()
        app.config = MagicMock()
        app.config.ai_onay_verildi = False
        app.config.ai_modu_aktif = True
        app.yazma_modu_aktif = False
        app.alt_cubuk_gecici_mesaj = MagicMock()
        with patch("src.safe_ui.messagebox.askyesno", return_value=False) as ask:
            self.assertFalse(app._ai_onay_iste())
        self.assertEqual(ask.call_args.kwargs["default"], "no")
        self.assertFalse(app.config.ai_onay_verildi)
        self.assertFalse(app.config.ai_modu_aktif)
        app.config.kaydet.assert_called_once()

    def test_shutdown_stops_resources_and_destroys_tk_without_hard_exit(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.tray = MagicMock()
        app.hotkey_listener = MagicMock()
        app.root = MagicMock()
        app.programi_kapat()
        app.tray.durdur.assert_called_once()
        app.hotkey_listener.stop.assert_called_once()
        app.root.destroy.assert_called_once()
        self.assertTrue(app._closing)

    def test_pending_strokes_are_rescaled(self):
        app = object.__new__(SafeArkaPlanNotDonusturucu)
        app.tum_stroke_noktalari = [[MagicMock(x=10.0, y=20.0)]]
        app.aktif_noktalar = []
        app.son_x = 10.0
        app.son_y = 20.0
        app._olcekle_noktalari((100, 100), (200, 300))
        point = app.tum_stroke_noktalari[0][0]
        self.assertEqual((point.x, point.y), (20.0, 60.0))
        self.assertEqual((app.son_x, app.son_y), (20.0, 60.0))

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
        app.ui = None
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
        app.root = MagicMock()
        app._debounce_kur = MagicMock()
        with patch("src.safe_ui.threading.Thread") as mock_thread:
            app.panoya_ve_dosyaya_aktar("Test Notu")
        app.storage.metin_kaydet.assert_called_once_with("Test Notu")
        app.storage.yeni_satir_ekle.assert_called_once()
        app.root.clipboard_clear.assert_not_called()
        app.root.clipboard_append.assert_not_called()
        mock_thread.assert_called_once_with(
            target=app._arka_planda_yaz_karakterleri,
            args=("Test Notu ", 1, 0),
            daemon=True,
        )


if __name__ == "__main__":
    unittest.main()
