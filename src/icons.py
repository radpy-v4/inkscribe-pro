"""HiDPI Tabler SVG icon & custom InkScribe Pro app icon loader for PySide6."""

import os
import sys

from .config import logger

try:
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QIcon, QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer
except Exception:
    QByteArray = None
    QRectF = None
    Qt = None
    QIcon = None
    QPainter = None
    QPixmap = None
    QSvgRenderer = None

_PIXMAP_CACHE = {}
_ICON_CACHE = {}


def get_assets_dir():
    """Locate the bundled assets/ directory in both dev and PyInstaller frozen builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidate = os.path.join(sys._MEIPASS, "assets")
        if os.path.isdir(candidate):
            return candidate
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def _render_svg_bytes(svg_bytes, size):
    if QSvgRenderer is None or QPixmap is None or QPainter is None or QRectF is None:
        return None
    renderer = QSvgRenderer(QByteArray(svg_bytes))
    if not renderer.isValid():
        return None
    dpr = 2
    px_size = max(1, int(size)) * dpr
    pixmap = QPixmap(px_size, px_size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    renderer.render(painter, QRectF(0, 0, px_size, px_size))
    painter.end()
    pixmap.setDevicePixelRatio(float(dpr))
    return pixmap


def svg_pixmap(name, color="#e2e8f0", size=16):
    """Load assets/icons/<name>.svg tinted to `color` as a crisp 2x HiDPI QPixmap."""
    key = (name, str(color), int(size))
    if key in _PIXMAP_CACHE:
        return _PIXMAP_CACHE[key]
    path = os.path.join(get_assets_dir(), "icons", f"{name}.svg")
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read()
        tinted = raw.replace("currentColor", str(color))
        pm = _render_svg_bytes(tinted.encode("utf-8"), size)
        if pm is not None:
            _PIXMAP_CACHE[key] = pm
        return pm
    except Exception:
        return None


def svg_icon(name, color="#e2e8f0", size=16):
    """Return a cached QIcon rendered from assets/icons/<name>.svg tinted to `color`."""
    if QIcon is None:
        return None
    key = (name, str(color), int(size))
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    pm = svg_pixmap(name, color=color, size=size)
    icon = QIcon(pm) if pm is not None else QIcon()
    _ICON_CACHE[key] = icon
    return icon


def app_pixmap(size=32):
    """Render the custom InkScribe Pro app icon SVG (or PNG fallback) as a HiDPI QPixmap."""
    key = ("__app__", int(size))
    if key in _PIXMAP_CACHE:
        return _PIXMAP_CACHE[key]
    assets = get_assets_dir()
    svg_path = os.path.join(assets, "app_icon.svg")
    if os.path.isfile(svg_path):
        try:
            with open(svg_path, "rb") as f:
                pm = _render_svg_bytes(f.read(), size)
            if pm is not None:
                _PIXMAP_CACHE[key] = pm
                return pm
        except Exception as exc:
            logger.debug("[Icons] app_icon.svg render hatası: %s", exc)
    png_path = os.path.join(assets, "app_icon.png")
    if QPixmap is not None and os.path.isfile(png_path):
        pm = QPixmap(png_path).scaled(
            int(size) * 2,
            int(size) * 2,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        pm.setDevicePixelRatio(2.0)
        _PIXMAP_CACHE[key] = pm
        return pm
    return None


def app_icon(size=64):
    """Return a QIcon for the InkScribe Pro custom app icon."""
    if QIcon is None:
        return None
    key = ("__app__", int(size))
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    pm = app_pixmap(size=size)
    if pm is None:
        return None
    icon = QIcon(pm)
    _ICON_CACHE[key] = icon
    return icon
