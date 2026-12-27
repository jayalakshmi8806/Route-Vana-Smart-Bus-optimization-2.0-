"""Generate RouteVana PNG app icons, mark, and multi-size favicon.ico."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable, Tuple

from PIL import Image, ImageDraw

BRAND_DIR = Path(__file__).resolve().parent.parent / "assets" / "brand"

DEEP_FOREST = (16, 45, 43)      # #102D2B
ECO_GREEN = (37, 183, 121)      # #25B779
MOBILITY_BLUE = (23, 59, 101)   # #173B65
WHITE = (255, 255, 255)         # #FFFFFF


def _lerp_color(c1: Tuple[int, int, int], c2: Tuple[int, int, int], t: float) -> Tuple[int, int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * t)),
        int(round(c1[1] + (c2[1] - c1[1]) * t)),
        int(round(c1[2] + (c2[2] - c1[2]) * t)),
        255,
    )


def _cubic_bezier(
    p0: Tuple[float, float],
    p1: Tuple[float, float],
    p2: Tuple[float, float],
    p3: Tuple[float, float],
    steps: int = 36,
) -> list[Tuple[float, float]]:
    pts: list[Tuple[float, float]] = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (u**3) * p0[0] + 3 * (u**2) * t * p1[0] + 3 * u * (t**2) * p2[0] + (t**3) * p3[0]
        y = (u**3) * p0[1] + 3 * (u**2) * t * p1[1] + 3 * u * (t**2) * p2[1] + (t**3) * p3[1]
        pts.append((x, y))
    return pts


def _draw_thick_polyline(
    draw: ImageDraw.ImageDraw,
    points: Iterable[Tuple[float, float]],
    width: float,
    color_fn,
) -> None:
    pts = list(points)
    radius = width / 2.0
    total = max(len(pts) - 1, 1)
    for idx in range(len(pts) - 1):
        p_start = pts[idx]
        p_end = pts[idx + 1]
        dist = math.hypot(p_end[0] - p_start[0], p_end[1] - p_start[1])
        substeps = max(int(math.ceil(dist / 2.0)), 1)
        for s in range(substeps + 1):
            frac = s / substeps
            t = (idx + frac) / total
            cx = p_start[0] + (p_end[0] - p_start[0]) * frac
            cy = p_start[1] + (p_end[1] - p_start[1]) * frac
            fill = color_fn(t)
            draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=fill)


def _draw_circle_with_stroke(
    draw: ImageDraw.ImageDraw,
    center: Tuple[float, float],
    radius: float,
    fill: Tuple[int, int, int, int],
    stroke: Tuple[int, int, int, int],
    stroke_width: float,
) -> None:
    cx, cy = center
    outer = radius + stroke_width / 2.0
    inner = max(radius - stroke_width / 2.0, 1.0)
    draw.ellipse([cx - outer, cy - outer, cx + outer, cy + outer], fill=stroke)
    draw.ellipse([cx - inner, cy - inner, cx + inner, cy + inner], fill=fill)


def render_route_mark(size: int, dark_surface: bool = False, with_squircle_bg: bool = False) -> Image.Image:
    scale = 4
    canvas_size = size * scale
    img = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    if with_squircle_bg:
        grad_small = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
        grad_px = grad_small.load()
        for y in range(128):
            for x in range(128):
                t = (x + y) / (2.0 * 127.0)
                grad_px[x, y] = _lerp_color(DEEP_FOREST, MOBILITY_BLUE, t)
        bg = grad_small.resize((canvas_size, canvas_size), Image.Resampling.BILINEAR)
        mask = Image.new("L", (canvas_size, canvas_size), 0)
        mask_draw = ImageDraw.Draw(mask)
        corner_r = int(round(canvas_size * (112.0 / 512.0)))
        mask_draw.rounded_rectangle([0, 0, canvas_size - 1, canvas_size - 1], radius=corner_r, fill=255)
        img = Image.composite(bg, img, mask)
        draw = ImageDraw.Draw(img)

    pad = canvas_size * 0.125 if with_squircle_bg else 0.0
    unit = (canvas_size - 2 * pad) / 128.0

    def pt(x: float, y: float) -> Tuple[float, float]:
        return (pad + x * unit, pad + y * unit)

    spine_and_loop = (
        [pt(34, 102), pt(34, 40)]
        + _cubic_bezier(pt(34, 40), pt(34, 29), pt(43, 22), pt(54, 22))
        + [pt(72, 22)]
        + _cubic_bezier(pt(72, 22), pt(89, 22), pt(98, 32), pt(98, 46))
        + _cubic_bezier(pt(98, 46), pt(98, 60), pt(88, 70), pt(72, 70))
        + [pt(34, 70)]
    )

    stroke_w = 14.0 * unit
    if dark_surface:
        _draw_thick_polyline(draw, spine_and_loop, stroke_w, lambda t: _lerp_color(WHITE, ECO_GREEN, min(t * 1.8, 1.0)))
    else:
        _draw_thick_polyline(draw, spine_and_loop, stroke_w, lambda t: _lerp_color(MOBILITY_BLUE, ECO_GREEN, min(t * 1.8, 1.0)))

    leg = [pt(56, 70), pt(95, 102)]
    _draw_thick_polyline(draw, leg, stroke_w, lambda _t: (*ECO_GREEN, 255))

    if dark_surface:
        _draw_circle_with_stroke(draw, pt(34, 102), 9.0 * unit, (*WHITE, 255), (*DEEP_FOREST, 255), 3.5 * unit)
        _draw_circle_with_stroke(draw, pt(34, 70), 8.0 * unit, (*DEEP_FOREST, 255), (*WHITE, 255), 4.0 * unit)
        _draw_circle_with_stroke(draw, pt(95, 102), 9.0 * unit, (*ECO_GREEN, 255), (*DEEP_FOREST, 255), 3.5 * unit)
    else:
        _draw_circle_with_stroke(draw, pt(34, 102), 9.0 * unit, (*MOBILITY_BLUE, 255), (*WHITE, 255), 3.5 * unit)
        _draw_circle_with_stroke(draw, pt(34, 70), 8.0 * unit, (*WHITE, 255), (*DEEP_FOREST, 255), 4.0 * unit)
        _draw_circle_with_stroke(draw, pt(95, 102), 9.0 * unit, (*ECO_GREEN, 255), (*WHITE, 255), 3.5 * unit)

    return img.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    BRAND_DIR.mkdir(parents=True, exist_ok=True)

    render_route_mark(512, dark_surface=False, with_squircle_bg=False).save(BRAND_DIR / "routevana-mark-512.png")
    icon_1024 = render_route_mark(1024, dark_surface=True, with_squircle_bg=True)
    icon_1024.save(BRAND_DIR / "routevana-app-icon-1024.png")
    icon_1024.resize((512, 512), Image.Resampling.LANCZOS).save(BRAND_DIR / "routevana-app-icon-512.png")
    icon_1024.resize((192, 192), Image.Resampling.LANCZOS).save(BRAND_DIR / "routevana-app-icon-192.png")
    icon_1024.resize((32, 32), Image.Resampling.LANCZOS).save(BRAND_DIR / "favicon-32.png")
    icon_1024.resize((16, 16), Image.Resampling.LANCZOS).save(BRAND_DIR / "favicon-16.png")

    icon_1024.save(
        BRAND_DIR / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64)],
    )
    print(f"Generated brand PNG/ICO assets in {BRAND_DIR}")


if __name__ == "__main__":
    main()
