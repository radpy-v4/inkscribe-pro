"""Drawing-session state, pressure-aware stroke rendering, and WinRT InkPoint builders."""

from dataclasses import dataclass
import math
from PIL import Image, ImageDraw


@dataclass(frozen=True)
class StrokePoint:
    """Single stylus or mouse sample carrying normalized pen pressure (0.0..1.0)."""

    x: float
    y: float
    pressure: float = 0.5


def point_pressure(pt, default=0.5):
    val = getattr(pt, "pressure", default)
    try:
        return max(0.0, min(1.0, float(val)))
    except (TypeError, ValueError):
        return default


def stroke_width_for_pressure(base_width, pressure, pressure_enabled=True):
    """Map normalized pen pressure (0..1) to a natural stroke width multiplier."""
    if not pressure_enabled:
        return float(base_width)
    p = max(0.0, min(1.0, float(pressure)))
    # Smooth range from 0.45x (very light) to 1.85x (firm press); 0.5 mouse default ~ 1.0x
    scale = 0.45 + (p ** 0.85) * 1.40
    return max(1.0, float(base_width) * scale)


def stroke_intersects_bbox(stroke_pts, kutu):
    """Return True if a stroke's bounding box intersects (kx1, ky1, kx2, ky2)."""
    if not stroke_pts:
        return False
    kx1, ky1, kx2, ky2 = kutu
    xs = [p.x for p in stroke_pts]
    ys = [p.y for p in stroke_pts]
    return not (max(xs) < kx1 or min(xs) > kx2 or max(ys) < ky1 or min(ys) > ky2)


def scale_strokes(strokes, old_size, new_size):
    """Rescale stroke lists proportionally while preserving pen pressure."""
    eski_w, eski_h = old_size
    yeni_w, yeni_h = new_size
    if eski_w <= 0 or eski_h <= 0:
        return [list(s) for s in strokes]
    sx = yeni_w / eski_w
    sy = yeni_h / eski_h
    return [
        [StrokePoint(float(p.x) * sx, float(p.y) * sy, point_pressure(p)) for p in stroke]
        for stroke in strokes
    ]


def render_strokes_to_pil(strokes, size, base_width=3.0, pressure_enabled=True, supersample=2):
    """
    Render pressure-aware black-on-white strokes into a PIL RGB image for Gemini Vision.
    Uses 2x supersampling downscaled with LANCZOS for crisp anti-aliased strokes.
    """
    w = max(1, int(size[0]))
    h = max(1, int(size[1]))
    ss = max(1, int(supersample))
    img = Image.new("RGB", (w * ss, h * ss), "white")
    draw = ImageDraw.Draw(img)

    for pts in strokes:
        if not pts:
            continue
        if len(pts) == 1:
            p0 = pts[0]
            r = max(1.0, stroke_width_for_pressure(base_width, point_pressure(p0), pressure_enabled) * ss * 0.5)
            cx, cy = p0.x * ss, p0.y * ss
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill="black")
            continue

        for i in range(1, len(pts)):
            p_prev = pts[i - 1]
            p_curr = pts[i]
            avg_p = 0.5 * (point_pressure(p_prev) + point_pressure(p_curr))
            width_px = max(1, int(round(stroke_width_for_pressure(base_width, avg_p, pressure_enabled) * ss)))
            r = width_px * 0.5
            x1, y1 = p_prev.x * ss, p_prev.y * ss
            x2, y2 = p_curr.x * ss, p_curr.y * ss
            draw.line([x1, y1, x2, y2], fill="black", width=width_px)
            draw.ellipse([x2 - r, y2 - r, x2 + r, y2 + r], fill="black")
            if i == 1:
                draw.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill="black")

    if ss > 1:
        return img.resize((w, h), Image.Resampling.LANCZOS)
    return img


def render_cropped_strokes_to_pil(strokes, padding=16, base_width=3.0, pressure_enabled=True, supersample=2):
    """Render strokes tightly cropped to their bounding box plus uniform padding."""
    all_pts = [p for stroke in (strokes or []) for p in stroke]
    if not all_pts:
        return None
    min_x = min(p.x for p in all_pts)
    max_x = max(p.x for p in all_pts)
    min_y = min(p.y for p in all_pts)
    max_y = max(p.y for p in all_pts)
    pad = max(0.0, float(padding))
    ox = min_x - pad
    oy = min_y - pad
    shifted = [
        [StrokePoint(float(p.x) - ox, float(p.y) - oy, point_pressure(p)) for p in stroke]
        for stroke in strokes
        if stroke
    ]
    w = max(1, int(math.ceil((max_x - min_x) + 2.0 * pad)))
    h = max(1, int(math.ceil((max_y - min_y) + 2.0 * pad)))
    return render_strokes_to_pil(
        shifted,
        (w, h),
        base_width=base_width,
        pressure_enabled=pressure_enabled,
        supersample=supersample,
    )


def build_winrt_stroke_container(strokes, inking_module, foundation_module, logger=None, pressure_enabled=True):
    """
    Build a WinRT InkStrokeContainer from strokes, feeding real pen pressure
    through InkPoint + create_stroke_from_ink_points when supported.
    """
    if not inking_module:
        return None
    container = inking_module.InkStrokeContainer()
    builder = inking_module.InkStrokeBuilder()
    has_ink_point = (
        pressure_enabled
        and foundation_module is not None
        and hasattr(inking_module, "InkPoint")
        and hasattr(builder, "create_stroke_from_ink_points")
    )

    identity_matrix = None
    if has_ink_point:
        try:
            import winrt.windows.foundation.numerics as numerics
            identity_matrix = numerics.Matrix3x2(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
        except Exception:
            has_ink_point = False

    for pts in strokes:
        if not pts:
            continue
        try:
            if has_ink_point:
                ink_points = [
                    inking_module.InkPoint(
                        foundation_module.Point(float(p.x), float(p.y)),
                        max(0.01, min(1.0, point_pressure(p))),
                    )
                    for p in pts
                ]
                stroke = builder.create_stroke_from_ink_points(ink_points, identity_matrix)
            else:
                win_pts = (
                    [foundation_module.Point(float(p.x), float(p.y)) for p in pts]
                    if foundation_module is not None
                    else pts
                )
                stroke = builder.create_stroke(win_pts)
            container.add_stroke(stroke)
        except Exception as exc:
            if logger is not None:
                logger.warning("[Ink] Vuruş oluşturulamadı: %s", exc)
    return container


class UndoManager:
    """Bounded stack of drawing-session snapshots."""

    def __init__(self, limit=20):
        self.limit = limit
        self.snapshots = []

    def clear(self):
        self.snapshots = []

    def add(self, image, strokes):
        if image is None:
            return
        snapshot = (
            image.copy(),
            [list(points) for points in strokes],
        )
        self.snapshots.append(snapshot)
        if len(self.snapshots) > self.limit:
            self.snapshots.pop(0)

    def pop(self):
        return self.snapshots.pop() if self.snapshots else None

    def latest(self):
        return self.snapshots[-1] if self.snapshots else None
