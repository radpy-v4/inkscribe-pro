"""Unit tests for src/icons.py (HiDPI Tabler SVG & custom app icon loader)."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from PIL import Image
from PySide6.QtWidgets import QApplication

from src import icons


def _ensure_qt_app():
    return QApplication.instance() or QApplication([])


class TestIconsModule(unittest.TestCase):
    def setUp(self):
        _ensure_qt_app()
        icons._PIXMAP_CACHE.clear()
        icons._ICON_CACHE.clear()

    def test_get_assets_dir_dev_and_frozen(self):
        dev_dir = icons.get_assets_dir()
        self.assertTrue(os.path.isdir(dev_dir))
        self.assertTrue(os.path.isfile(os.path.join(dev_dir, "app_icon.svg")))

        with tempfile.TemporaryDirectory() as tmp:
            frozen_assets = os.path.join(tmp, "assets")
            os.makedirs(frozen_assets)
            with patch.object(sys, "frozen", True, create=True), patch.object(
                sys, "_MEIPASS", tmp, create=True
            ):
                self.assertEqual(icons.get_assets_dir(), frozen_assets)

    def test_svg_pixmap_and_icon_render_hidpi_and_cache(self):
        pm1 = icons.svg_pixmap("notebook", color="#38bdf8", size=16)
        self.assertIsNotNone(pm1)
        self.assertFalse(pm1.isNull())
        self.assertEqual(pm1.width(), 32)
        self.assertEqual(pm1.height(), 32)
        self.assertAlmostEqual(pm1.devicePixelRatio(), 2.0)

        pm2 = icons.svg_pixmap("notebook", color="#38bdf8", size=16)
        self.assertIs(pm1, pm2)

        ic1 = icons.svg_icon("notebook", color="#38bdf8", size=16)
        self.assertIsNotNone(ic1)
        self.assertFalse(ic1.isNull())
        ic2 = icons.svg_icon("notebook", color="#38bdf8", size=16)
        self.assertIs(ic1, ic2)

    def test_missing_or_corrupt_svg_returns_safe_fallback(self):
        self.assertIsNone(icons.svg_pixmap("does_not_exist_xyz", size=16))
        empty_ic = icons.svg_icon("does_not_exist_xyz", size=16)
        self.assertIsNotNone(empty_ic)
        self.assertTrue(empty_ic.isNull())

        with tempfile.TemporaryDirectory() as tmp:
            icons_dir = os.path.join(tmp, "icons")
            os.makedirs(icons_dir)
            with open(os.path.join(icons_dir, "broken.svg"), "w", encoding="utf-8") as f:
                f.write("not valid svg <<<")
            with patch.object(icons, "get_assets_dir", return_value=tmp):
                self.assertIsNone(icons.svg_pixmap("broken", size=16))

    def test_app_pixmap_and_icon_svg_and_png_fallback(self):
        pm = icons.app_pixmap(32)
        self.assertIsNotNone(pm)
        self.assertFalse(pm.isNull())
        self.assertEqual(pm.width(), 64)

        ic = icons.app_icon(64)
        self.assertIsNotNone(ic)
        self.assertFalse(ic.isNull())

        # PNG fallback when app_icon.svg is absent
        icons._PIXMAP_CACHE.clear()
        icons._ICON_CACHE.clear()
        with tempfile.TemporaryDirectory() as tmp:
            png_path = os.path.join(tmp, "app_icon.png")
            Image.new("RGBA", (64, 64), (56, 189, 248, 255)).save(png_path, "PNG")
            with patch.object(icons, "get_assets_dir", return_value=tmp):
                pm_png = icons.app_pixmap(24)
                self.assertIsNotNone(pm_png)
                self.assertFalse(pm_png.isNull())
                self.assertAlmostEqual(pm_png.devicePixelRatio(), 2.0)

    def test_all_bundled_icons_render_cleanly(self):
        icons_dir = os.path.join(icons.get_assets_dir(), "icons")
        svg_files = [
            os.path.splitext(f)[0]
            for f in sorted(os.listdir(icons_dir))
            if f.lower().endswith(".svg")
        ]
        self.assertGreaterEqual(len(svg_files), 20)
        for name in svg_files:
            ic = icons.svg_icon(name, color="#38bdf8", size=16)
            self.assertIsNotNone(ic, f"None icon for {name}")
            self.assertFalse(ic.isNull(), f"Null icon for {name}")


if __name__ == "__main__":
    unittest.main()
