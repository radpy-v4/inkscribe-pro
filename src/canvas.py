"""Pressure-sensitive, anti-aliased PySide6 drawing canvas with QTabletEvent & eraser support."""

import time
from PySide6.QtCore import Qt, QEvent, QPointF, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPointingDevice, QTabletEvent
from PySide6.QtWidgets import QWidget

from .session import (
    StrokePoint,
    point_pressure,
    stroke_intersects_bbox,
    stroke_width_for_pressure,
)


class InkCanvasWidget(QWidget):
    """
    Hardware-smooth PySide6 drawing surface:
    - Captures real stylus pressure (0.0..1.0) and back-eraser via QTabletEvent
    - Filters micro hover/feather touches below min_pressure
    - Supports palm rejection (ignores stray touch events; suppresses synthetic mouse duplicates)
    - Renders anti-aliased variable-width neon cyan ink using QPainter
    """

    stroke_started = Signal()
    stroke_finished = Signal(list, float)  # (list[StrokePoint], elapsed_seconds)
    strokes_erased = Signal(list, int)     # (remaining_strokes, removed_count)

    def __init__(self, parent=None, titreme_filtresi=None):
        super().__init__(parent)
        self.titreme_filtresi = titreme_filtresi
        self.strokes = []          # Confirmed list[list[StrokePoint]]
        self.active_stroke = []    # Currently drawn list[StrokePoint]

        self.tam_ekran_mi = False
        self.pad_opaklik = 0.85
        self.tam_ekran_opaklik = 0.36
        self.basinc_duyarliligi_aktif = True
        self.min_basinc_esigi = 0.05
        self.palm_rejection_aktif = True

        self._drawing = False
        self._tablet_active = False
        self._erasing = False
        self._eraser_pos = None
        self._eraser_removed_total = 0
        self._stroke_start_monotonic = 0.0
        self._last_tablet_monotonic = 0.0

        self.setAttribute(Qt.WidgetAttribute.WA_TabletTracking, True)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, False)
        self.setMouseTracking(False)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def set_strokes(self, strokes):
        self.strokes = [list(s) for s in strokes]
        self.active_stroke = []
        self.update()

    def clear_visuals(self):
        self.strokes = []
        self.active_stroke = []
        self._drawing = False
        self._erasing = False
        self._eraser_pos = None
        self.update()

    def _base_width(self):
        return 4.5 if self.tam_ekran_mi else 3.0

    def _begin_stroke(self, x, y, pressure, now):
        self._drawing = True
        self._stroke_start_monotonic = now
        self.stroke_started.emit()
        if self.titreme_filtresi is not None:
            pt = self.titreme_filtresi.baslat_basincli(x, y, pressure=pressure, t=now)
        else:
            pt = StrokePoint(float(x), float(y), float(pressure))
        self.active_stroke = [pt]
        self.update()

    def _extend_stroke(self, x, y, pressure, now):
        if not self._drawing:
            return
        if self.titreme_filtresi is not None:
            pt = self.titreme_filtresi.filtrele_basincli(x, y, pressure=pressure, t=now)
        else:
            pt = StrokePoint(float(x), float(y), float(pressure))
        if pt is None:
            return
        self.active_stroke.append(pt)
        self.update()

    def _finish_stroke(self, now):
        if not self._drawing:
            return
        self._drawing = False
        if self.titreme_filtresi is not None:
            self.titreme_filtresi.sifirla()
        elapsed = max(0.0, now - self._stroke_start_monotonic)
        pts = list(self.active_stroke)
        self.active_stroke = []
        self.update()
        if pts:
            self.stroke_finished.emit(pts, elapsed)

    def _erase_at(self, x, y, radius=14.0):
        self._eraser_pos = QPointF(x, y)
        if not self.strokes:
            self.update()
            return
        kutu = (x - radius, y - radius, x + radius, y + radius)
        kalan = [s for s in self.strokes if not stroke_intersects_bbox(s, kutu)]
        removed = len(self.strokes) - len(kalan)
        if removed > 0:
            self._eraser_removed_total += removed
            self.strokes = kalan
            self.strokes_erased.emit(list(self.strokes), removed)
        self.update()

    def tabletEvent(self, event: QTabletEvent):
        now = time.monotonic()
        self._last_tablet_monotonic = now
        pos = event.position()
        x, y = float(pos.x()), float(pos.y())
        pressure = max(0.0, min(1.0, float(event.pressure())))
        is_eraser = event.pointerType() == QPointingDevice.PointerType.Eraser
        ev_type = event.type()

        if is_eraser:
            if ev_type == QEvent.Type.TabletPress:
                self._tablet_active = True
                self._erasing = True
                self._eraser_removed_total = 0
                self.stroke_started.emit()
                self._erase_at(x, y)
            elif ev_type == QEvent.Type.TabletMove and self._erasing:
                self._erase_at(x, y)
            elif ev_type == QEvent.Type.TabletRelease:
                self._tablet_active = False
                self._erasing = False
                self._eraser_pos = None
                self.update()
            event.accept()
            return

        min_p = float(self.min_basinc_esigi) if self.basinc_duyarliligi_aktif else 0.0

        if ev_type == QEvent.Type.TabletPress:
            self._tablet_active = True
            if pressure >= min_p or not self.basinc_duyarliligi_aktif:
                self._begin_stroke(x, y, pressure if pressure > 0.0 else 0.5, now)
        elif ev_type == QEvent.Type.TabletMove and self._tablet_active:
            if self._drawing:
                if pressure >= min_p or not self.basinc_duyarliligi_aktif:
                    self._extend_stroke(x, y, pressure, now)
            elif pressure >= min_p:
                self._begin_stroke(x, y, pressure, now)
        elif ev_type == QEvent.Type.TabletRelease:
            self._tablet_active = False
            self._finish_stroke(now)

        event.accept()

    def _mouse_synthesized_recently(self, now):
        return self._tablet_active or (now - self._last_tablet_monotonic) < 0.15

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        now = time.monotonic()
        if self._mouse_synthesized_recently(now):
            event.accept()
            return
        pos = event.position()
        self._begin_stroke(float(pos.x()), float(pos.y()), 0.5, now)
        event.accept()

    def mouseMoveEvent(self, event):
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return super().mouseMoveEvent(event)
        now = time.monotonic()
        if self._mouse_synthesized_recently(now):
            event.accept()
            return
        pos = event.position()
        self._extend_stroke(float(pos.x()), float(pos.y()), 0.5, now)
        event.accept()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mouseReleaseEvent(event)
        now = time.monotonic()
        if self._mouse_synthesized_recently(now):
            event.accept()
            return
        self._finish_stroke(now)
        event.accept()

    def _draw_stroke(self, painter: QPainter, pts, color: QColor):
        if not pts:
            return
        base_w = self._base_width()
        if len(pts) == 1:
            p0 = pts[0]
            w = stroke_width_for_pressure(base_w, point_pressure(p0), self.basinc_duyarliligi_aktif)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            r = w * 0.5
            painter.drawEllipse(QPointF(p0.x, p0.y), r, r)
            return

        if not self.basinc_duyarliligi_aktif:
            pen = QPen(color, base_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            path = QPainterPath(QPointF(pts[0].x, pts[0].y))
            for i in range(1, len(pts)):
                path.lineTo(QPointF(pts[i].x, pts[i].y))
            painter.drawPath(path)
            return

        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(1, len(pts)):
            p_prev = pts[i - 1]
            p_curr = pts[i]
            avg_p = 0.5 * (point_pressure(p_prev) + point_pressure(p_curr))
            width = stroke_width_for_pressure(base_w, avg_p, True)
            pen = QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.drawLine(QPointF(p_prev.x, p_prev.y), QPointF(p_curr.x, p_curr.y))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Adjustable translucent backdrop for both Fullscreen and Mini Pad
        opaklik = float(self.tam_ekran_opaklik if self.tam_ekran_mi else self.pad_opaklik)
        alpha = max(25, min(255, int(round(opaklik * 255))))
        bg_color = QColor(15, 23, 42, alpha)
        painter.fillRect(self.rect(), bg_color)

        # Subtle ruled guide lines in Mini Pad mode for comfortable handwriting alignment
        if not self.tam_ekran_mi:
            guide_alpha = max(24, min(90, int(round(70 * max(0.35, opaklik)))))
            guide_pen = QPen(QColor(51, 65, 85, guide_alpha), 1.0, Qt.PenStyle.DashLine)
            painter.setPen(guide_pen)
            step = 56
            y = step
            while y < self.height() - 16:
                painter.drawLine(14, y, self.width() - 14, y)
                y += step

        ink_color = QColor("#00ffcc")
        for stroke in self.strokes:
            self._draw_stroke(painter, stroke, ink_color)
        if self.active_stroke:
            self._draw_stroke(painter, self.active_stroke, ink_color)

        if self._erasing and self._eraser_pos is not None:
            eraser_pen = QPen(QColor("#f87171"), 1.5, Qt.PenStyle.DashLine)
            painter.setPen(eraser_pen)
            painter.setBrush(QColor(248, 113, 113, 45))
            painter.drawEllipse(self._eraser_pos, 14.0, 14.0)

        painter.end()
