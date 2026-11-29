#!/usr/bin/env python3
"""THE WORLD IN ONE PAGE — 1024x1024 broadsheet poster generator.

Pure Python 3 standard library only, fully deterministic, zero runtime network.
Step 1: Framebuffer, PNG writer, palette, drawing primitives, serif stroke font,
and proof-sheet test render.
"""

import math
import os
import struct
import zlib

# =============================================================================
# 1. CONFIGURATION & PALETTE
# =============================================================================

W = 1024
H = 1024

# Broadsheet editorial palette (RGB tuples)
PAPER = (247, 242, 231)      # Warm cream newsprint background
INK = (20, 38, 74)           # Deep navy primary ink
RED = (179, 35, 42)          # Crimson editorial accent
GREY = (90, 90, 82)          # Secondary / muted body text
RULE = (201, 194, 178)       # Light hairline rules and borders
CARD = (252, 249, 242)       # Slightly lighter card face
WHITE = (255, 255, 255)      # Pure white for inverted labels

# Source-certainty chip colours
OFFICIAL = (20, 38, 74)      # Navy
CONFIRMED = (30, 107, 79)    # Green
REPORTED = (138, 109, 26)    # Ochre
CLAIM = (179, 35, 42)        # Red

CHIP_COLORS = {
    "OFFICIAL": OFFICIAL,
    "CONFIRMED": CONFIRMED,
    "REPORTED": REPORTED,
    "CLAIM": CLAIM,
}

# Region editorial colours
REGION_COLORS = {
    "EUROPE": INK,
    "ASIA": RED,
    "MIDDLE EAST": (138, 109, 26),
    "AFRICA": (30, 107, 79),
    "NORTH AMERICA": (70, 90, 140),
    "SOUTH AMERICA": (150, 80, 30),
    "OCEANIA": (40, 120, 130),
    "GLOBAL": GREY,
}

# Panel and dark-panel tones
PALE_NAVY = (142, 159, 185)     # Unallocated parliament seats
PANEL_BG = (242, 237, 224)      # Subtle tinted panel backing
SPAIN_PP = (76, 106, 148)       # Spain PP seat dots (muted steel blue)
SPAIN_PSOE = (168, 62, 52)      # Spain PSOE seat dots (brick red)
SPAIN_VOX = (110, 118, 62)      # Spain Vox seat dots (muted olive)
SPAIN_OTHERS = (198, 192, 180)  # Spain other parties seat dots (light grey)
SEA_BLUE = (188, 206, 218)      # Strait water fill
LAND_TAN = (218, 204, 176)      # Landmass fill
LAND_EDGE = (145, 130, 104)     # Coastline hairline
DARK_RED = (129, 31, 35)        # Myanmar panel 1
DARK_BROWN = (105, 46, 39)      # Myanmar panel 2
DARK_BAR = (52, 24, 24)         # Myanmar bottom banner
SILHOUETTE_L = (86, 20, 24)     # Building silhouette on dark red
SILHOUETTE_R = (66, 33, 26)     # Building silhouette on dark brown
GOLD = (228, 176, 62)           # Flame core & accent
CREAM = PAPER                   # Cream ink on dark navy panel
MUTED_CREAM = (196, 194, 184)   # Secondary text on dark navy panel
NAVY_RULE = (52, 72, 108)       # Subtle divider on dark navy panel
RAIN_BLUE = (58, 114, 166)      # Rain gauge & flood water accent
LIGHT_BLUE = (142, 178, 208)    # Secondary flood level marks
TENNIS_YELLOW = (194, 208, 60)  # Davis Cup tennis ball fill
SLATE_BAR = (70, 90, 140)       # Secondary bar fill
TRACK_BG = (226, 220, 206)      # Subtle bar track background
NIGHT_TINT = (232, 236, 242)    # Subtle night-sky backing for drone panel


# =============================================================================
# 2. FRAMEBUFFER & PNG WRITER
# =============================================================================

BUF = bytearray(W * H * 3)


def clear_canvas(color=PAPER):
    """Fill the entire framebuffer with a solid RGB color."""
    row = bytes(color) * W
    stride = W * 3
    for y in range(H):
        off = y * stride
        BUF[off:off + stride] = row


def _png_chunk(tag, data):
    """Pack a single PNG chunk with length prefix and CRC32."""
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)


def save_png(path):
    """Write the current RGB framebuffer to a deterministic PNG file."""
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)

    ihdr = struct.pack("!IIBBBBB", W, H, 8, 2, 0, 0, 0)
    stride = W * 3
    raw_rows = [b"\x00" + bytes(BUF[y * stride:(y + 1) * stride]) for y in range(H)]
    compressed = zlib.compress(b"".join(raw_rows), level=6)

    png_bytes = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", compressed)
        + _png_chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png_bytes)


# =============================================================================
# 3. DRAWING PRIMITIVES
# =============================================================================

def set_px(x, y, color):
    """Set a single pixel with bounds clipping."""
    ix = int(x)
    iy = int(y)
    if 0 <= ix < W and 0 <= iy < H:
        idx = (iy * W + ix) * 3
        BUF[idx] = color[0]
        BUF[idx + 1] = color[1]
        BUF[idx + 2] = color[2]


def blend_px(x, y, color, alpha):
    """Alpha-blend color onto the framebuffer pixel at (x, y)."""
    if alpha <= 0.0:
        return
    ix = int(x)
    iy = int(y)
    if not (0 <= ix < W and 0 <= iy < H):
        return
    idx = (iy * W + ix) * 3
    if alpha >= 1.0:
        BUF[idx] = color[0]
        BUF[idx + 1] = color[1]
        BUF[idx + 2] = color[2]
        return
    inv = 1.0 - alpha
    BUF[idx] = int(BUF[idx] * inv + color[0] * alpha + 0.5)
    BUF[idx + 1] = int(BUF[idx + 1] * inv + color[1] * alpha + 0.5)
    BUF[idx + 2] = int(BUF[idx + 2] * inv + color[2] * alpha + 0.5)


def fill_rect(x, y, w, h, color):
    """Fill an axis-aligned rectangle with clipping."""
    x0 = max(0, int(round(x)))
    y0 = max(0, int(round(y)))
    x1 = min(W, int(round(x + w)))
    y1 = min(H, int(round(y + h)))
    if x1 <= x0 or y1 <= y0:
        return
    rw = x1 - x0
    row = bytes(color) * rw
    stride = W * 3
    row_bytes = rw * 3
    x0_3 = x0 * 3
    for py in range(y0, y1):
        off = py * stride + x0_3
        BUF[off:off + row_bytes] = row


def fill_rounded_rect(x, y, w, h, radius, color):
    """Fill an anti-aliased rounded rectangle."""
    r = max(0.0, min(float(radius), w * 0.5, h * 0.5))
    if r <= 0.5:
        fill_rect(x, y, w, h, color)
        return
    x0 = max(0, int(math.floor(x)))
    y0 = max(0, int(math.floor(y)))
    x1 = min(W, int(math.ceil(x + w)))
    y1 = min(H, int(math.ceil(y + h)))
    if x1 <= x0 or y1 <= y0:
        return
    left = x + r
    right = x + w - r
    top = y + r
    bottom = y + h - r
    for py in range(y0, y1):
        cy = py + 0.5
        dy = (top - cy) if cy < top else ((cy - bottom) if cy > bottom else 0.0)
        for px in range(x0, x1):
            cx = px + 0.5
            dx = (left - cx) if cx < left else ((cx - right) if cx > right else 0.0)
            if dx == 0.0 and dy == 0.0:
                set_px(px, py, color)
            else:
                dist = math.hypot(dx, dy)
                cov = r + 0.5 - dist
                if cov >= 1.0:
                    set_px(px, py, color)
                elif cov > 0.0:
                    blend_px(px, py, color, cov)


def stroke_rect(x, y, w, h, color, thickness=1):
    """Draw the outline of an axis-aligned rectangle."""
    t = max(1, int(round(thickness)))
    draw_hline(x, y, w, color, t)
    draw_hline(x, y + h - t, w, color, t)
    draw_vline(x, y, h, color, t)
    draw_vline(x + w - t, y, h, color, t)


def draw_hline(x, y, length, color, thickness=1):
    """Draw a horizontal line of given length and thickness."""
    if length <= 0 or thickness <= 0:
        return
    fill_rect(x, y, length, thickness, color)


def draw_vline(x, y, length, color, thickness=1):
    """Draw a vertical line of given length and thickness."""
    if length <= 0 or thickness <= 0:
        return
    fill_rect(x, y, thickness, length, color)


def filled_circle(cx, cy, r, color):
    """Draw an anti-aliased filled circle centered at (cx, cy) with radius r."""
    if r <= 0.0:
        return
    x0 = max(0, int(math.floor(cx - r - 1.0)))
    x1 = min(W - 1, int(math.ceil(cx + r + 1.0)))
    y0 = max(0, int(math.floor(cy - r - 1.0)))
    y1 = min(H - 1, int(math.ceil(cy + r + 1.0)))
    r_outer = r + 0.5
    r_inner = max(0.0, r - 0.5)
    r_outer2 = r_outer * r_outer
    r_inner2 = r_inner * r_inner
    for py in range(y0, y1 + 1):
        dy = (py + 0.5) - cy
        dy2 = dy * dy
        for px in range(x0, x1 + 1):
            dx = (px + 0.5) - cx
            d2 = dx * dx + dy2
            if d2 <= r_inner2:
                set_px(px, py, color)
            elif d2 < r_outer2:
                cov = r_outer - math.sqrt(d2)
                if cov > 0.0:
                    blend_px(px, py, color, cov)


def circle_outline(cx, cy, r, color, thickness=1.5):
    """Draw an anti-aliased circle outline centered at (cx, cy)."""
    if r <= 0.0 or thickness <= 0.0:
        return
    hw = thickness * 0.5
    outer = r + hw + 1.0
    x0 = max(0, int(math.floor(cx - outer)))
    x1 = min(W - 1, int(math.ceil(cx + outer)))
    y0 = max(0, int(math.floor(cy - outer)))
    y1 = min(H - 1, int(math.ceil(cy + outer)))
    lim = hw + 0.5
    for py in range(y0, y1 + 1):
        dy = (py + 0.5) - cy
        dy2 = dy * dy
        for px in range(x0, x1 + 1):
            dx = (px + 0.5) - cx
            d = math.sqrt(dx * dx + dy2)
            cov = lim - abs(d - r)
            if cov >= 1.0:
                set_px(px, py, color)
            elif cov > 0.0:
                blend_px(px, py, color, cov)


def draw_line(x0, y0, x1, y1, color, thickness=1.0):
    """Draw an anti-aliased line segment of any angle and thickness."""
    if thickness <= 0.0:
        return
    r = thickness * 0.5
    dx = x1 - x0
    dy = y1 - y0
    seg_len2 = dx * dx + dy * dy
    if seg_len2 < 1e-9:
        filled_circle(x0, y0, r, color)
        return

    margin = r + 1.0
    min_y = max(0, int(math.floor(min(y0, y1) - margin)))
    max_y = min(H - 1, int(math.ceil(max(y0, y1) + margin)))
    min_x_all = max(0, int(math.floor(min(x0, x1) - margin)))
    max_x_all = min(W - 1, int(math.ceil(max(x0, x1) + margin)))
    inv_len2 = 1.0 / seg_len2
    r_outer = r + 0.5
    r_outer2 = r_outer * r_outer
    r_inner = max(0.0, r - 0.5)
    r_inner2 = r_inner * r_inner

    # Tight per-scanline x-bounds avoid O(W*H) scans on long diagonal lines.
    abs_dy = abs(dy)
    seg_len = math.sqrt(seg_len2)
    x_pad = margin * seg_len / abs_dy if abs_dy > 1e-6 else (max_x_all - min_x_all + 1)

    for py in range(min_y, max_y + 1):
        cy = py + 0.5
        if abs_dy > 1e-6:
            t_y = (cy - y0) / dy
            t_clamped = 0.0 if t_y < 0.0 else (1.0 if t_y > 1.0 else t_y)
            xc = x0 + t_clamped * dx
            sx0 = max(min_x_all, int(math.floor(xc - x_pad - 1.0)))
            sx1 = min(max_x_all, int(math.ceil(xc + x_pad + 1.0)))
        else:
            sx0 = min_x_all
            sx1 = max_x_all

        pdy = cy - y0
        for px in range(sx0, sx1 + 1):
            pdx = (px + 0.5) - x0
            t = (pdx * dx + pdy * dy) * inv_len2
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
            qx = pdx - t * dx
            qy = pdy - t * dy
            d2 = qx * qx + qy * qy
            if d2 <= r_inner2:
                set_px(px, py, color)
            elif d2 < r_outer2:
                cov = r_outer - math.sqrt(d2)
                if cov > 0.0:
                    blend_px(px, py, color, cov)


def filled_polygon(points, color):
    """Fill an arbitrary polygon using 4x vertically supersampled scanlines."""
    n = len(points)
    if n < 3:
        return
    ys = [p[1] for p in points]
    min_y = max(0, int(math.floor(min(ys))))
    max_y = min(H - 1, int(math.ceil(max(ys))))
    if min_y > max_y:
        return

    # Precompute non-horizontal edges: (y_min, y_max, x_at_ymin, dx_per_dy)
    edges = []
    for i in range(n):
        x0, y0 = points[i]
        x1, y1 = points[(i + 1) % n]
        if y0 == y1:
            continue
        if y0 < y1:
            edges.append((y0, y1, x0, (x1 - x0) / (y1 - y0)))
        else:
            edges.append((y1, y0, x1, (x0 - x1) / (y0 - y1)))
    if not edges:
        return

    sub_offsets = (0.125, 0.375, 0.625, 0.875)
    for py in range(min_y, max_y + 1):
        row_cov = {}
        for off in sub_offsets:
            sy = py + off
            xs = []
            for y_lo, y_hi, x_lo, slope in edges:
                if y_lo <= sy < y_hi:
                    xs.append(x_lo + (sy - y_lo) * slope)
            if len(xs) < 2:
                continue
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                xl = xs[i]
                xr = xs[i + 1]
                if xr <= 0.0 or xl >= W:
                    continue
                xl = max(0.0, xl)
                xr = min(float(W), xr)
                ix0 = int(math.floor(xl))
                ix1 = int(math.floor(xr))
                if ix0 == ix1:
                    if 0 <= ix0 < W:
                        row_cov[ix0] = row_cov.get(ix0, 0.0) + (xr - xl)
                else:
                    if 0 <= ix0 < W:
                        row_cov[ix0] = row_cov.get(ix0, 0.0) + (ix0 + 1.0 - xl)
                    for px in range(max(0, ix0 + 1), min(W, ix1)):
                        row_cov[px] = row_cov.get(px, 0.0) + 1.0
                    if 0 <= ix1 < W:
                        row_cov[ix1] = row_cov.get(ix1, 0.0) + (xr - ix1)
        for px, acc in row_cov.items():
            alpha = acc * 0.25
            if alpha >= 0.999:
                set_px(px, py, color)
            elif alpha > 0.001:
                blend_px(px, py, color, alpha)


def filled_triangle(x0, y0, x1, y1, x2, y2, color):
    """Fill a triangle defined by three vertices."""
    filled_polygon([(x0, y0), (x1, y1), (x2, y2)], color)


def draw_dashed_hline(x, y, length, color, dash=4, gap=3, thickness=1):
    """Draw a horizontal dashed line."""
    cur = 0.0
    while cur < length:
        seg = min(float(dash), length - cur)
        draw_hline(x + cur, y, seg, color, thickness=thickness)
        cur += dash + gap


def draw_dashed_vline(x, y, length, color, dash=4, gap=3, thickness=1):
    """Draw a vertical dashed line."""
    cur = 0.0
    while cur < length:
        seg = min(float(dash), length - cur)
        draw_vline(x, y + cur, seg, color, thickness=thickness)
        cur += dash + gap


def draw_dashed_circle(cx, cy, r, color, dashes=18, thickness=1.4):
    """Draw a dashed circle outline centered at (cx, cy)."""
    if r <= 0.0 or dashes <= 0:
        return
    step = 360.0 / dashes
    arc_deg = step * 0.58
    for i in range(dashes):
        a0 = math.radians(i * step)
        a1 = math.radians(i * step + arc_deg)
        am = math.radians(i * step + arc_deg * 0.5)
        x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
        xm, ym = cx + r * math.cos(am), cy + r * math.sin(am)
        x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
        draw_line(x0, y0, xm, ym, color, thickness=thickness)
        draw_line(xm, ym, x1, y1, color, thickness=thickness)


# =============================================================================
# 4. SERIF STROKE FONT
# =============================================================================
# Grid coordinates: roughly 0..7 wide, 0..10 tall (y down):
#   cap top / ascenders: y = 0.0
#   x-height:            y = 4.0
#   baseline:            y = 8.0
#   descenders:          y = 10.0
# Each entry in GLYPHS maps a character to (advance_width, strokes), where
# strokes is a list of polylines (each polyline is a list of (x, y) tuples).


def _arc(cx, cy, rx, ry, deg0, deg1, steps=12):
    """Sample an elliptical arc from deg0 to deg1 (screen coords: y down)."""
    pts = []
    for i in range(steps + 1):
        t = i / steps
        ang = math.radians(deg0 + (deg1 - deg0) * t)
        pts.append((cx + rx * math.cos(ang), cy + ry * math.sin(ang)))
    return pts


def _dot(x, y, h=0.22):
    """Create a sturdy vertical micro-stroke so dots stay crisp at small sizes."""
    return [(x, y - h), (x, y + h)]


def _build_glyphs():
    """Construct the classic broadsheet serif glyph table."""
    g = {}

    # --- Whitespace ---
    g[" "] = (3.1, [])

    # --- Uppercase A-Z ---
    g["A"] = (6.6, [
        [(3.3, 0.0), (0.85, 8.0)],
        [(3.3, 0.0), (5.75, 8.0)],
        [(1.75, 5.4), (4.85, 5.4)],
        [(0.2, 8.0), (1.75, 8.0)],
        [(4.75, 8.0), (6.4, 8.0)],
    ])
    g["B"] = (6.2, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(0.45, 0.0), (3.55, 0.0)] + _arc(3.55, 1.9, 1.85, 1.9, -90, 90, 10) + [(1.25, 3.8)],
        [(1.25, 3.8), (3.75, 3.8)] + _arc(3.75, 5.9, 2.0, 2.1, -90, 90, 10) + [(0.45, 8.0)],
    ])
    g["C"] = (6.4, [
        _arc(3.55, 4.0, 2.7, 4.0, 40, 320, 20),
        [(5.62, 0.35), (5.62, 1.45)],
    ])
    g["D"] = (6.6, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(0.45, 0.0), (3.05, 0.0)] + _arc(3.05, 4.0, 3.0, 4.0, -90, 90, 16) + [(0.45, 8.0)],
    ])
    g["E"] = (6.0, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(0.45, 0.0), (5.2, 0.0)],
        [(5.2, 0.0), (5.2, 1.2)],
        [(1.25, 3.9), (4.35, 3.9)],
        [(4.35, 3.2), (4.35, 4.6)],
        [(0.45, 8.0), (5.4, 8.0)],
        [(5.4, 8.0), (5.4, 6.7)],
    ])
    g["F"] = (5.7, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(0.45, 0.0), (5.1, 0.0)],
        [(5.1, 0.0), (5.1, 1.2)],
        [(1.25, 4.0), (4.25, 4.0)],
        [(4.25, 3.3), (4.25, 4.7)],
        [(0.45, 8.0), (2.25, 8.0)],
    ])
    g["G"] = (6.8, [
        _arc(3.6, 4.0, 2.75, 4.0, 35, 320, 20),
        [(5.71, 0.35), (5.71, 1.45)],
        [(5.85, 6.3), (5.85, 4.45)],
        [(4.0, 4.45), (6.2, 4.45)],
    ])
    g["H"] = (6.8, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(5.55, 0.0), (5.55, 8.0)],
        [(1.25, 3.9), (5.55, 3.9)],
        [(0.45, 0.0), (2.1, 0.0)],
        [(4.7, 0.0), (6.35, 0.0)],
        [(0.45, 8.0), (2.1, 8.0)],
        [(4.7, 8.0), (6.35, 8.0)],
    ])
    g["I"] = (3.4, [
        [(1.7, 0.0), (1.7, 8.0)],
        [(0.6, 0.0), (2.8, 0.0)],
        [(0.6, 8.0), (2.8, 8.0)],
    ])
    g["J"] = (4.8, [
        [(3.35, 0.0), (3.35, 5.9)] + _arc(1.95, 5.9, 1.4, 2.1, 0, 172, 12),
        [(2.25, 0.0), (4.35, 0.0)],
        _dot(0.6, 6.15, 0.25),
    ])
    g["K"] = (6.5, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(0.45, 0.0), (2.1, 0.0)],
        [(0.45, 8.0), (2.1, 8.0)],
        [(5.4, 0.0), (1.25, 4.35)],
        [(2.55, 3.0), (5.6, 8.0)],
        [(4.55, 0.0), (6.15, 0.0)],
        [(4.75, 8.0), (6.3, 8.0)],
    ])
    g["L"] = (5.8, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(0.45, 0.0), (2.2, 0.0)],
        [(0.45, 8.0), (5.3, 8.0)],
        [(5.3, 8.0), (5.3, 6.6)],
    ])
    g["M"] = (7.8, [
        [(1.2, 0.0), (1.2, 8.0)],
        [(6.6, 0.0), (6.6, 8.0)],
        [(1.2, 0.0), (3.9, 6.7), (6.6, 0.0)],
        [(0.4, 0.0), (1.65, 0.0)],
        [(6.15, 0.0), (7.4, 0.0)],
        [(0.4, 8.0), (2.05, 8.0)],
        [(5.75, 8.0), (7.4, 8.0)],
    ])
    g["N"] = (6.8, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(5.55, 0.0), (5.55, 8.0)],
        [(1.25, 0.0), (5.55, 8.0)],
        [(0.45, 0.0), (1.65, 0.0)],
        [(4.7, 0.0), (6.35, 0.0)],
        [(0.45, 8.0), (2.1, 8.0)],
    ])
    g["O"] = (7.0, [
        _arc(3.5, 4.0, 2.85, 4.0, 0, 360, 24),
    ])
    g["P"] = (6.0, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(0.45, 8.0), (2.25, 8.0)],
        [(0.45, 0.0), (3.35, 0.0)] + _arc(3.35, 2.15, 2.05, 2.15, -90, 90, 12) + [(1.25, 4.3)],
    ])
    g["Q"] = (7.0, [
        _arc(3.5, 4.0, 2.85, 4.0, 0, 360, 24),
        [(3.3, 6.6), (4.5, 7.6), (5.5, 9.0), (6.65, 9.35)],
    ])
    g["R"] = (6.5, [
        [(1.25, 0.0), (1.25, 8.0)],
        [(0.45, 8.0), (2.2, 8.0)],
        [(0.45, 0.0), (3.3, 0.0)] + _arc(3.3, 2.1, 2.0, 2.1, -90, 90, 12) + [(1.25, 4.2)],
        [(3.3, 4.2), (5.45, 8.0)],
        [(4.9, 8.0), (6.25, 8.0)],
    ])
    g["S"] = (5.8, [
        _arc(2.9, 1.9, 2.0, 1.9, 342, 110, 14)
        + _arc(2.9, 5.95, 2.2, 2.05, -70, 165, 14),
        [(4.82, 0.3), (4.82, 1.45)],
        [(0.76, 6.5), (0.76, 7.75)],
    ])
    g["T"] = (6.2, [
        [(0.45, 0.0), (5.75, 0.0)],
        [(0.45, 0.0), (0.35, 1.25)],
        [(5.75, 0.0), (5.85, 1.25)],
        [(3.1, 0.0), (3.1, 8.0)],
        [(1.85, 8.0), (4.35, 8.0)],
    ])
    g["U"] = (6.8, [
        [(1.25, 0.0), (1.25, 5.35)]
        + _arc(3.4, 5.35, 2.15, 2.65, 180, 0, 14)
        + [(5.55, 0.0)],
        [(0.45, 0.0), (2.1, 0.0)],
        [(4.7, 0.0), (6.35, 0.0)],
    ])
    g["V"] = (6.5, [
        [(1.0, 0.0), (3.25, 8.0), (5.5, 0.0)],
        [(0.25, 0.0), (1.9, 0.0)],
        [(4.6, 0.0), (6.25, 0.0)],
    ])
    g["W"] = (8.4, [
        [(0.9, 0.0), (2.35, 8.0), (4.2, 2.1), (6.05, 8.0), (7.5, 0.0)],
        [(0.2, 0.0), (1.7, 0.0)],
        [(6.7, 0.0), (8.2, 0.0)],
    ])
    g["X"] = (6.4, [
        [(1.0, 0.0), (5.4, 8.0)],
        [(5.4, 0.0), (1.0, 8.0)],
        [(0.25, 0.0), (1.9, 0.0)],
        [(4.5, 0.0), (6.15, 0.0)],
        [(0.25, 8.0), (1.9, 8.0)],
        [(4.5, 8.0), (6.15, 8.0)],
    ])
    g["Y"] = (6.4, [
        [(1.0, 0.0), (3.2, 4.15), (5.4, 0.0)],
        [(3.2, 4.15), (3.2, 8.0)],
        [(0.25, 0.0), (1.9, 0.0)],
        [(4.5, 0.0), (6.15, 0.0)],
        [(2.05, 8.0), (4.35, 8.0)],
    ])
    g["Z"] = (6.0, [
        [(0.65, 0.0), (5.35, 0.0), (0.65, 8.0), (5.35, 8.0)],
        [(0.65, 0.0), (0.55, 1.25)],
        [(5.35, 8.0), (5.45, 6.75)],
    ])

    # --- Lowercase a-z (x-height=4.0, baseline=8.0, ascender=0.0, descender=10.0) ---
    g["a"] = (5.4, [
        _arc(2.55, 5.05, 1.75, 1.05, 205, 360, 8) + [(4.3, 8.0)],
        [(4.3, 8.0), (5.0, 8.0)],
        [(4.3, 5.85)] + _arc(2.55, 6.8, 1.75, 1.2, 315, 45, 14) + [(4.3, 7.35)],
    ])
    g["b"] = (5.8, [
        [(1.2, 0.0), (1.2, 8.0)],
        [(0.5, 0.25), (1.2, 0.0)],
        _arc(3.0, 6.0, 2.0, 2.0, -145, 145, 16),
    ])
    g["c"] = (5.0, [
        _arc(2.8, 6.0, 2.0, 2.0, 42, 325, 16),
        [(4.45, 4.35), (4.45, 5.1)],
    ])
    g["d"] = (5.8, [
        [(4.6, 0.0), (4.6, 8.0)],
        [(4.6, 8.0), (5.3, 8.0)],
        [(3.9, 0.25), (4.6, 0.0)],
        _arc(2.8, 6.0, 2.0, 2.0, 35, 325, 16),
    ])
    g["e"] = (5.2, [
        [(0.8, 5.85), (4.6, 5.85)] + _arc(2.7, 6.0, 1.9, 2.0, 355, 42, 16),
    ])
    g["f"] = (3.8, [
        [(1.8, 8.0), (1.8, 1.4)] + _arc(2.85, 1.4, 1.05, 1.4, 180, 330, 8),
        [(0.6, 4.0), (3.25, 4.0)],
        [(0.9, 8.0), (2.8, 8.0)],
    ])
    g["g"] = (5.5, [
        _arc(2.6, 5.85, 1.8, 1.85, 0, 360, 16),
        [(4.4, 4.0), (4.4, 8.2)] + _arc(2.6, 8.2, 1.8, 1.8, 0, 155, 10),
        [(4.4, 4.0), (5.05, 3.8)],
    ])
    g["h"] = (5.8, [
        [(1.2, 0.0), (1.2, 8.0)],
        [(0.5, 0.25), (1.2, 0.0)],
        [(0.5, 8.0), (1.9, 8.0)],
        _arc(2.9, 5.5, 1.7, 1.5, 200, 360, 10) + [(4.6, 8.0)],
        [(3.9, 8.0), (5.3, 8.0)],
    ])
    g["i"] = (3.0, [
        [(1.5, 4.0), (1.5, 8.0)],
        [(0.8, 4.25), (1.5, 4.0)],
        [(0.7, 8.0), (2.3, 8.0)],
        _dot(1.5, 2.0, 0.22),
    ])
    g["j"] = (3.2, [
        [(1.85, 4.0), (1.85, 8.35)] + _arc(0.95, 8.35, 0.9, 1.65, 0, 155, 8),
        [(1.15, 4.25), (1.85, 4.0)],
        _dot(1.85, 2.0, 0.22),
    ])
    g["k"] = (5.5, [
        [(1.2, 0.0), (1.2, 8.0)],
        [(0.5, 0.25), (1.2, 0.0)],
        [(0.5, 8.0), (1.9, 8.0)],
        [(4.5, 4.0), (1.2, 6.25)],
        [(2.4, 5.45), (4.65, 8.0)],
        [(3.9, 4.0), (5.05, 4.0)],
        [(4.0, 8.0), (5.2, 8.0)],
    ])
    g["l"] = (3.0, [
        [(1.5, 0.0), (1.5, 8.0)],
        [(0.8, 0.25), (1.5, 0.0)],
        [(0.7, 8.0), (2.3, 8.0)],
    ])
    g["m"] = (7.8, [
        [(1.0, 4.0), (1.0, 8.0)],
        [(0.35, 4.25), (1.0, 4.0)],
        _arc(2.45, 5.4, 1.45, 1.4, 200, 360, 8) + [(3.9, 8.0)],
        _arc(5.35, 5.4, 1.45, 1.4, 200, 360, 8) + [(6.8, 8.0)],
        [(0.4, 8.0), (1.6, 8.0)],
        [(3.3, 8.0), (4.5, 8.0)],
        [(6.2, 8.0), (7.4, 8.0)],
    ])
    g["n"] = (5.8, [
        [(1.2, 4.0), (1.2, 8.0)],
        [(0.5, 4.25), (1.2, 4.0)],
        _arc(2.9, 5.5, 1.7, 1.5, 200, 360, 10) + [(4.6, 8.0)],
        [(0.5, 8.0), (1.9, 8.0)],
        [(3.9, 8.0), (5.3, 8.0)],
    ])
    g["o"] = (5.5, [
        _arc(2.75, 6.0, 2.05, 2.0, 0, 360, 18),
    ])
    g["p"] = (5.8, [
        [(1.2, 4.0), (1.2, 10.0)],
        [(0.5, 4.25), (1.2, 4.0)],
        [(0.5, 10.0), (2.0, 10.0)],
        _arc(3.0, 6.0, 2.0, 2.0, -145, 145, 16),
    ])
    g["q"] = (5.8, [
        [(4.6, 4.0), (4.6, 10.0)],
        [(3.8, 10.0), (5.3, 10.0)],
        _arc(2.8, 6.0, 2.0, 2.0, 35, 325, 16),
    ])
    g["r"] = (4.2, [
        [(1.3, 4.0), (1.3, 8.0)],
        [(0.6, 4.25), (1.3, 4.0)],
        [(0.6, 8.0), (2.2, 8.0)],
        _arc(2.7, 5.4, 1.4, 1.4, 195, 335, 8),
    ])
    g["s"] = (4.8, [
        _arc(2.4, 4.95, 1.55, 0.95, 342, 110, 10)
        + _arc(2.4, 7.0, 1.7, 1.0, -70, 165, 10),
        [(3.88, 4.15), (3.88, 4.7)],
        [(0.76, 7.25), (0.76, 7.85)],
    ])
    g["t"] = (3.9, [
        [(1.8, 1.8), (1.8, 6.9)] + _arc(2.7, 6.9, 0.9, 1.1, 180, 55, 8),
        [(0.6, 4.0), (3.3, 4.0)],
    ])
    g["u"] = (5.8, [
        [(1.2, 4.0), (1.2, 6.5)] + _arc(2.9, 6.5, 1.7, 1.5, 180, 10, 10) + [(4.6, 6.45)],
        [(4.6, 4.0), (4.6, 8.0)],
        [(4.6, 8.0), (5.3, 8.0)],
        [(0.5, 4.0), (1.2, 4.0)],
        [(3.9, 4.0), (4.6, 4.0)],
    ])
    g["v"] = (5.4, [
        [(0.85, 4.0), (2.7, 8.0), (4.55, 4.0)],
        [(0.25, 4.0), (1.45, 4.0)],
        [(3.95, 4.0), (5.15, 4.0)],
    ])
    g["w"] = (7.4, [
        [(0.75, 4.0), (2.1, 8.0), (3.7, 4.75), (5.3, 8.0), (6.65, 4.0)],
        [(0.2, 4.0), (1.35, 4.0)],
        [(6.05, 4.0), (7.2, 4.0)],
    ])
    g["x"] = (5.4, [
        [(0.9, 4.0), (4.5, 8.0)],
        [(4.5, 4.0), (0.9, 8.0)],
        [(0.3, 4.0), (1.5, 4.0)],
        [(3.9, 4.0), (5.1, 4.0)],
        [(0.3, 8.0), (1.5, 8.0)],
        [(3.9, 8.0), (5.1, 8.0)],
    ])
    g["y"] = (5.4, [
        [(0.85, 4.0), (2.7, 7.8)],
        [(4.55, 4.0), (2.1, 9.45), (1.05, 10.0)],
        [(0.25, 4.0), (1.45, 4.0)],
        [(3.95, 4.0), (5.15, 4.0)],
    ])
    g["z"] = (5.0, [
        [(0.7, 4.85), (0.7, 4.0), (4.3, 4.0), (0.7, 8.0), (4.3, 8.0), (4.3, 7.15)],
    ])

    # --- Digits 0-9 ---
    g["0"] = (5.8, [
        _arc(2.9, 4.0, 2.15, 4.0, 0, 360, 20),
    ])
    g["1"] = (4.8, [
        [(1.2, 1.35), (2.6, 0.0), (2.6, 8.0)],
        [(1.1, 8.0), (4.1, 8.0)],
    ])
    g["2"] = (5.8, [
        _arc(2.9, 2.0, 1.95, 2.0, 195, 395, 14) + [(0.75, 8.0), (5.05, 8.0), (5.15, 6.85)],
    ])
    g["3"] = (5.8, [
        _arc(2.75, 1.9, 1.9, 1.9, 205, 450, 14),
        _arc(2.85, 5.9, 2.15, 2.1, -90, 165, 14),
    ])
    g["4"] = (5.8, [
        [(4.05, 8.0), (4.05, 0.0), (0.65, 5.6), (5.3, 5.6)],
        [(2.95, 8.0), (5.1, 8.0)],
    ])
    g["5"] = (5.8, [
        [(4.85, 0.0), (1.3, 0.0), (1.0, 3.7)] + _arc(2.9, 5.6, 2.1, 2.4, -125, 165, 16),
    ])
    g["6"] = (5.8, [
        [(0.8, 5.6)] + _arc(3.35, 4.0, 2.55, 4.0, 180, 305, 12),
        _arc(2.95, 5.6, 2.15, 2.4, 0, 360, 18),
    ])
    g["7"] = (5.8, [
        [(0.7, 0.0), (5.2, 0.0), (2.25, 8.0)],
        [(0.7, 0.0), (0.6, 1.2)],
    ])
    g["8"] = (5.8, [
        _arc(2.9, 1.9, 1.8, 1.9, 0, 360, 16),
        _arc(2.9, 5.9, 2.15, 2.1, 0, 360, 18),
    ])
    g["9"] = (5.8, [
        _arc(2.85, 2.4, 2.15, 2.4, 0, 360, 18),
        [(5.0, 2.4)] + _arc(2.45, 4.0, 2.55, 4.0, 0, 125, 12),
    ])

    # --- Punctuation & Symbols ---
    g["."] = (2.6, [
        _dot(1.3, 7.6, 0.25),
    ])
    g[","] = (2.7, [
        _dot(1.4, 7.5, 0.22),
        [(1.5, 7.6), (1.35, 8.65), (0.7, 9.45)],
    ])
    g[";"] = (2.7, [
        _dot(1.4, 4.1, 0.22),
        _dot(1.4, 7.5, 0.22),
        [(1.5, 7.6), (1.35, 8.65), (0.7, 9.45)],
    ])
    g[":"] = (2.6, [
        _dot(1.3, 4.1, 0.24),
        _dot(1.3, 7.6, 0.24),
    ])
    g["!"] = (2.8, [
        [(1.4, 0.0), (1.4, 5.55)],
        _dot(1.4, 7.6, 0.26),
    ])
    g["?"] = (5.2, [
        _arc(2.55, 1.8, 1.75, 1.8, 195, 415, 14) + [(2.55, 4.45), (2.55, 5.65)],
        _dot(2.55, 7.6, 0.26),
    ])
    g["'"] = (2.3, [
        [(1.25, 0.2), (1.15, 1.35), (0.8, 2.1)],
    ])
    g['"'] = (3.7, [
        [(1.2, 0.2), (1.1, 1.35), (0.8, 2.0)],
        [(2.6, 0.2), (2.5, 1.35), (2.2, 2.0)],
    ])
    g["-"] = (3.8, [
        [(0.65, 4.8), (3.15, 4.8)],
    ])
    g["–"] = (4.6, [
        [(0.55, 4.8), (4.05, 4.8)],
    ])
    g["—"] = (6.4, [
        [(0.45, 4.8), (5.95, 4.8)],
    ])
    g["("] = (3.4, [
        _arc(3.3, 4.5, 2.3, 4.9, 130, 230, 14),
    ])
    g[")"] = (3.4, [
        _arc(0.1, 4.5, 2.3, 4.9, -50, 50, 14),
    ])
    g["/"] = (4.4, [
        [(3.75, -0.2), (0.65, 8.8)],
    ])
    g["&"] = (6.7, [
        _arc(2.55, 1.65, 1.25, 1.65, 40, -205, 14) + [(5.35, 8.0)],
        [(4.85, 8.0), (6.15, 8.0)],
        [(3.51, 2.71), (1.15, 4.95)] + _arc(2.7, 6.0, 1.85, 2.0, 210, 25, 16) + [(5.55, 4.65)],
        [(4.95, 4.65), (6.15, 4.65)],
    ])
    g["%"] = (7.2, [
        _arc(1.9, 1.75, 1.2, 1.6, 0, 360, 14),
        [(5.8, 0.1), (1.4, 8.0)],
        _arc(5.3, 6.35, 1.2, 1.6, 0, 360, 14),
    ])
    g["+"] = (5.4, [
        [(0.8, 4.6), (4.6, 4.6)],
        [(2.7, 2.7), (2.7, 6.5)],
    ])
    g["·"] = (3.0, [
        _dot(1.5, 4.5, 0.25),
    ])
    g["•"] = (3.8, [
        _arc(1.9, 4.5, 0.72, 0.72, 0, 360, 12),
        _arc(1.9, 4.5, 0.34, 0.34, 0, 360, 8),
        _dot(1.9, 4.5, 0.15),
    ])
    g["$"] = (5.8, [
        _arc(2.9, 2.2, 1.9, 1.55, 342, 110, 12)
        + _arc(2.9, 5.7, 2.05, 1.7, -70, 165, 12),
        [(2.9, -0.55), (2.9, 8.65)],
    ])
    g["="] = (5.4, [
        [(0.8, 3.4), (4.6, 3.4)],
        [(0.8, 5.8), (4.6, 5.8)],
    ])
    g["€"] = (6.4, [
        _arc(3.65, 4.0, 2.6, 4.0, 40, 320, 18),
        [(0.45, 3.1), (4.65, 3.1)],
        [(0.45, 4.9), (4.35, 4.9)],
    ])
    g["~"] = (5.6, [
        [(0.6, 5.1), (1.8, 4.1), (3.8, 5.3), (5.0, 4.3)],
    ])

    # Accented Latin letters used in verified story copy
    def _with_accent(base_ch, accent_strokes):
        adv, base_strokes = g[base_ch]
        return (adv, list(base_strokes) + accent_strokes)

    g["á"] = _with_accent("a", [[(2.4, 2.6), (3.4, 1.5)]])
    g["é"] = _with_accent("e", [[(2.4, 2.6), (3.4, 1.5)]])
    g["í"] = _with_accent("i", [[(1.2, 2.6), (2.2, 1.5)]])
    g["ó"] = _with_accent("o", [[(2.4, 2.6), (3.4, 1.5)]])
    g["ú"] = _with_accent("u", [[(2.5, 2.6), (3.5, 1.5)]])
    g["ñ"] = _with_accent("n", [[(1.5, 2.35), (2.4, 1.8), (3.4, 2.45), (4.3, 1.9)]])
    g["ü"] = _with_accent("u", [_dot(2.0, 2.1, 0.2), _dot(3.8, 2.1, 0.2)])
    g["Á"] = _with_accent("A", [[(3.0, -0.8), (4.0, -1.8)]])
    g["É"] = _with_accent("E", [[(2.7, -0.8), (3.7, -1.8)]])
    g["Í"] = _with_accent("I", [[(1.4, -0.8), (2.4, -1.8)]])
    g["Ó"] = _with_accent("O", [[(3.2, -0.8), (4.2, -1.8)]])
    g["Ú"] = _with_accent("U", [[(3.1, -0.8), (4.1, -1.8)]])
    g["Ñ"] = _with_accent("N", [[(1.9, -1.0), (2.9, -1.5), (3.9, -0.9), (4.9, -1.4)]])
    g["Ü"] = _with_accent("U", [_dot(2.3, -1.2, 0.2), _dot(4.5, -1.2, 0.2)])

    return g


GLYPHS = _build_glyphs()

# Typography aliases for smart punctuation that may appear in news copy
_CHAR_FALLBACK = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
}

# Cache rasterized glyph coverage masks: (ch, round(size, 2), round(weight, 3))
# -> (offset_x, offset_y, mask_w, mask_h, alpha_list)
_GLYPH_CACHE = {}


def _resolve_char(ch):
    """Map a character to a known key in GLYPHS."""
    if ch in GLYPHS:
        return ch
    mapped = _CHAR_FALLBACK.get(ch)
    if mapped and mapped in GLYPHS:
        return mapped
    up = ch.upper()
    if up in GLYPHS:
        return up
    return " "


def _rasterize_glyph(ch, size, weight):
    """Rasterize a single glyph's polylines into a reusable alpha mask."""
    key = (ch, round(size, 2), round(weight, 3))
    cached = _GLYPH_CACHE.get(key)
    if cached is not None:
        return cached

    adv, strokes = GLYPHS[ch]
    if not strokes:
        res = (0, 0, 0, 0, [])
        _GLYPH_CACHE[key] = res
        return res

    scale = size / 8.0
    # Base stroke radius proportional to cap height; floor ensures 9-10px legibility.
    r_base = max(0.46, size * 0.048 * weight)
    # Thick-thin serif contrast ramps smoothly above 10px so small text stays sturdy.
    contrast = max(0.0, min(1.0, (size - 10.0) / 14.0))
    max_r = r_base * (1.0 + 0.25 * contrast)
    pad = int(math.ceil(max_r + 2.0))

    # Transform all polylines to pixel coordinates and find bounding box.
    scaled_strokes = []
    min_x = 1e9
    max_x = -1e9
    min_y = 1e9
    max_y = -1e9
    for pts in strokes:
        sp = [(px * scale, py * scale) for px, py in pts]
        scaled_strokes.append(sp)
        for sx, sy in sp:
            if sx < min_x:
                min_x = sx
            if sx > max_x:
                max_x = sx
            if sy < min_y:
                min_y = sy
            if sy > max_y:
                max_y = sy

    ox = int(math.floor(min_x)) - pad
    oy = int(math.floor(min_y)) - pad
    mw = int(math.ceil(max_x)) + pad - ox + 1
    mh = int(math.ceil(max_y)) + pad - oy + 1
    mask = [0.0] * (mw * mh)

    for pts, sp in zip(strokes, scaled_strokes):
        # Short standalone 2-point serif ticks (<= 2.6 grid units) render as crisp
        # hairlines rather than full-weight vertical stems.
        is_serif_tick = False
        if len(pts) == 2:
            g_len = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
            if 0.65 <= g_len <= 2.65:
                is_serif_tick = True

        if len(sp) == 1:
            sp = [sp[0], sp[0]]
        for i in range(len(sp) - 1):
            x0, y0 = sp[i][0] - ox, sp[i][1] - oy
            x1, y1 = sp[i + 1][0] - ox, sp[i + 1][1] - oy
            dx = x1 - x0
            dy = y1 - y0
            seg_len2 = dx * dx + dy * dy
            if seg_len2 < 1e-6:
                r = max(0.50, r_base * 1.15)
            elif is_serif_tick:
                factor = (1.0 - contrast) + contrast * 0.72
                r = max(0.46, r_base * factor)
            else:
                seg_len = math.sqrt(seg_len2)
                vert = abs(dy) / seg_len
                factor = (1.0 - contrast) + contrast * (0.72 + 0.42 * vert)
                r = max(0.46, r_base * factor)

            r_outer = r + 0.5
            r_outer2 = r_outer * r_outer
            bx0 = max(0, int(math.floor(min(x0, x1) - r_outer - 0.5)))
            bx1 = min(mw - 1, int(math.ceil(max(x0, x1) + r_outer + 0.5)))
            by0 = max(0, int(math.floor(min(y0, y1) - r_outer - 0.5)))
            by1 = min(mh - 1, int(math.ceil(max(y0, y1) + r_outer + 0.5)))
            inv_len2 = (1.0 / seg_len2) if seg_len2 >= 1e-6 else 0.0

            for py in range(by0, by1 + 1):
                pdy = (py + 0.5) - y0
                row_off = py * mw
                for px in range(bx0, bx1 + 1):
                    pdx = (px + 0.5) - x0
                    if seg_len2 >= 1e-6:
                        t = (pdx * dx + pdy * dy) * inv_len2
                        if t < 0.0:
                            t = 0.0
                        elif t > 1.0:
                            t = 1.0
                        qx = pdx - t * dx
                        qy = pdy - t * dy
                        d2 = qx * qx + qy * qy
                    else:
                        d2 = pdx * pdx + pdy * pdy
                    if d2 < r_outer2:
                        cov = r_outer - math.sqrt(d2)
                        if cov > 1.0:
                            cov = 1.0
                        idx = row_off + px
                        if cov > mask[idx]:
                            mask[idx] = cov

    res = (ox, oy, mw, mh, mask)
    _GLYPH_CACHE[key] = res
    return res


def text_width(text, size, spacing=0.0):
    """Measure the pixel width of a text string using glyph advance widths."""
    if not text:
        return 0.0
    scale = size / 8.0
    total = 0.0
    for ch in text:
        key = _resolve_char(ch)
        total += GLYPHS[key][0] * scale
    if len(text) > 1 and spacing != 0.0:
        total += spacing * (len(text) - 1)
    return total


def draw_text(text, x, y, size, color, weight=1.0, spacing=0.0):
    """Draw serif text at (x, y) where y is cap-top and size is cap height in px."""
    if not text:
        return 0.0
    scale = size / 8.0
    cx = float(x)
    iy_base = int(round(y))
    for i, ch in enumerate(text):
        key = _resolve_char(ch)
        adv = GLYPHS[key][0] * scale
        ox, oy, mw, mh, mask = _rasterize_glyph(key, size, weight)
        if mw > 0 and mh > 0:
            gx = int(round(cx)) + ox
            gy = iy_base + oy
            for ly in range(mh):
                py = gy + ly
                if py < 0 or py >= H:
                    continue
                row_off = ly * mw
                for lx in range(mw):
                    cov = mask[row_off + lx]
                    if cov > 0.0:
                        px = gx + lx
                        if 0 <= px < W:
                            blend_px(px, py, color, cov)
        cx += adv
        if i + 1 < len(text):
            cx += spacing
    return cx - float(x)


def draw_para(text, x, y, max_width, size, color, line_gap=None, weight=1.0, spacing=0.0):
    """Word-wrap text within max_width, draw it, and return total height drawn."""
    if not text:
        return 0.0
    if line_gap is None:
        line_gap = max(3.0, size * 0.55)

    lines = []
    for raw_para in text.split("\n"):
        words = raw_para.split()
        if not words:
            lines.append("")
            continue
        cur = words[0]
        for w in words[1:]:
            candidate = cur + " " + w
            if text_width(candidate, size, spacing=spacing) <= max_width:
                cur = candidate
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)

    step = size + line_gap
    for idx, line in enumerate(lines):
        if line:
            draw_text(line, x, y + idx * step, size, color, weight=weight, spacing=spacing)

    if not lines:
        return 0.0
    return len(lines) * size + (len(lines) - 1) * line_gap


def draw_label(text, x, y, size, color, weight=1.05, spacing=None):
    """Draw a letter-spaced uppercase small label and return its pixel width."""
    up = text.upper()
    sp = (size * 0.14) if spacing is None else spacing
    return draw_text(up, x, y, size, color, weight=weight, spacing=sp)


def wrap_text(text, max_width, size, spacing=0.0):
    """Return word-wrapped lines fitting within max_width."""
    if not text:
        return []
    lines = []
    for raw_para in text.split("\n"):
        words = raw_para.split()
        if not words:
            lines.append("")
            continue
        cur = words[0]
        for w in words[1:]:
            candidate = cur + " " + w
            if text_width(candidate, size, spacing=spacing) <= max_width:
                cur = candidate
            else:
                lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def draw_centered_text(text, cx, y, size, color, weight=1.0, spacing=0.0):
    """Draw serif text horizontally centered around cx."""
    tw = text_width(text, size, spacing=spacing)
    return draw_text(text, cx - tw * 0.5, y, size, color, weight=weight, spacing=spacing)


# =============================================================================
# 5. OUTPUT PATH RESOLUTION
# =============================================================================

def resolve_output_path():
    """Determine where to write entry.png per OUTPUT_DIR / /output / ./output."""
    env_dir = os.environ.get("OUTPUT_DIR", "").strip()
    if env_dir:
        out_dir = env_dir
    elif os.path.isdir("/output"):
        out_dir = "/output"
    else:
        out_dir = os.path.join(".", "output")
    return os.path.join(out_dir, "entry.png")


# =============================================================================
# 6. STORIES DATA & PAGE METADATA (verified from ../stories.md)
# =============================================================================

MASTHEAD_KICKER_PARTS = [
    "38 STORIES",
    "8 REGIONS",
    "26 FIELDS",
    "EVERY ONE FROM SUNDAY 29 NOVEMBER 2026",
]

PAPER_NAME = "THE WORLD IN ONE PAGE"
DATE_HEADLINE = "Sunday 29 November 2026"
SUBDECK_HEADLINES = [
    "Spain votes in a snap election",
    "Strikes kill 49 in Myanmar",
    "Iran says a tanker hit a mine in Hormuz",
]

REGION_TALLY = [
    ("EUROPE", 9),
    ("ASIA", 11),
    ("MIDDLE EAST", 5),
    ("AFRICA", 4),
    ("NORTH AMERICA", 2),
    ("SOUTH AMERICA", 2),
    ("OCEANIA", 2),
    ("GLOBAL", 3),
]

TIMELINE_UTC = [
    ("00:00", "UK benefit portals pass 48h offline"),
    ("04:17", "M5.0 quake off Okinawa"),
    ("08:00", "Polls open in Spain"),
    ("11:00", "Swiss polls close; Angelus in Rome"),
    ("12:00", "Everton v Liverpool kicks off"),
    ("14:00", "Davis Cup final; chess game 5"),
    ("16:00", "Qatar Grand Prix starts"),
    ("19:00", "Polls close in Spain"),
]

DAY_IN_NUMBERS = [
    ("49", "killed in Myanmar (Mrauk-U & Mobye)"),
    ("3M+", "US flyers expected by TSA Sunday"),
    ("$556M", "Zootopia 2 global opening record"),
    ("113", "Russian drones fired at Kyiv"),
    ("176", "seats for a majority in Spain"),
    ("404", "Delhi AQI reading near AIIMS"),
]

STORIES = [
    # --- FEATURED STORIES (1-13) ---
    {
        "n": 1,
        "region": "EUROPE",
        "field": "ELECTIONS",
        "chip": "OFFICIAL",
        "headline": "PP wins Spain's snap election as Vox surges",
        "summary": (
            "Feijoo's People's Party finished first on the provisional count, and with Vox the right "
            "passes the 176 seats needed to govern - ending eight years of Socialist rule and putting "
            "Vox in line for a first role in national government since Franco."
        ),
        "text": "",
        "keynums": "PP 133 · PSOE 115 · VOX 48 · MAJORITY 176",
        "why": (
            "The result decides whether Spain swings right and gives the far right a share of national power "
            "for the first time in the democratic era."
        ),
        "source": "Reuters, AP",
        "panel": "spain_seats",
    },
    {
        "n": 2,
        "region": "ASIA",
        "field": "WAR",
        "chip": "REPORTED",
        "headline": "Strikes kill 49 in Myanmar",
        "summary": (
            "Attacks on Saturday in Rakhine and Kayah states killed 49 people and wounded more than 90, "
            "residents and aid workers told Reuters on Sunday. A 500-pound bomb hit Mrauk-U, and a wedding "
            "gathering in Mobye was also struck. The reports come about a week after the World Court ruled "
            "on the Rohingya genocide case."
        ),
        "text": "",
        "keynums": "49 dead · 90+ wounded · two states",
        "why": (
            "The deadliest reported weekend of the civil war this month, landing days after the ICJ judgment "
            "raised pressure on the junta."
        ),
        "source": "Reuters",
        "panel": "myanmar_counts",
    },
    {
        "n": 3,
        "region": "MIDDLE EAST",
        "field": "ENERGY",
        "chip": "CLAIM",
        "headline": "Iran says a tanker hit a mine in Hormuz",
        "summary": (
            "Iran's armed forces claim three tankers entered a prohibited zone east of the strait with their "
            "tracking transponders off late on Saturday, Tehran time. One struck a naval mine, caught fire "
            "and was left disabled; the other two turned back. No ship was named and no casualties were reported."
        ),
        "text": "",
        "keynums": "3 tankers · 1 mined · 146 IMO incidents to 27 Nov · ~30x war-risk",
        "why": (
            "Hormuz carries a fifth of the world's oil; even an unverified mining claim moves insurance "
            "and energy markets."
        ),
        "source": "Tasnim and Mehr via Anadolu",
        "panel": "hormuz_strait",
    },
    {
        "n": 4,
        "region": "MIDDLE EAST",
        "field": "POLITICS",
        "chip": "REPORTED",
        "headline": "Netanyahu and Eisenkot open coalition talks",
        "summary": (
            "Benjamin Netanyahu and Gadi Eisenkot met on Sunday morning in Herzliya after Netanyahu's Saturday "
            "offer of a rotation deal that would make Eisenkot prime minister first. Eisenkot gave the ruling "
            "Likud party 24 hours to prove the offer is serious. Netanyahu's bloc holds 53 seats and Eisenkot's "
            "48; 61 are needed, and Eisenkot's mandate expires on 6 December."
        ),
        "text": "",
        "keynums": "53 v 48 seats · 61 needed · mandate ends 6 Dec",
        "why": "",
        "source": "Reuters, CNN",
        "panel": "israel_coalition",
    },
    {
        "n": 5,
        "region": "EUROPE",
        "field": "POLITICS",
        "chip": "OFFICIAL",
        "headline": "Swiss voters ease arms export rules",
        "summary": (
            "The yes camp won about 55% on a preliminary count, letting Bern sell arms to 36 partner countries "
            "even in wartime, with Ukraine still excluded. Voters also backed a ban on noisy private fireworks "
            "and rejected a VAT rise for pensions."
        ),
        "text": "",
        "keynums": "YES ABOUT 55% · 36 COUNTRIES · FIREWORKS BAN PASSES",
        "why": "",
        "source": "Reuters",
        "panel": "swiss_referendum",
    },
    {
        "n": 6,
        "region": "SOUTH AMERICA",
        "field": "WEATHER",
        "chip": "REPORTED",
        "headline": "El Niño floods overshadow Ecuador's local vote",
        "summary": (
            "Ecuador held local elections on Sunday that were brought forward from February to dodge the peak "
            "of El Niño. The electoral council moved 29 polling places, with 368 voting centres in risk zones "
            "and 2,500 backup sites prepared. Flooding has killed 34 people in Ecuador and affected 47,000; "
            "across the border in Peru's Piura region, a record 143 mm of rain fell in 24 hours, affecting "
            "some 2,000 families."
        ),
        "text": "",
        "keynums": "34 dead in Ecuador · 143 mm rain in Piura · 29 polling places moved",
        "why": "",
        "source": "AFP via Euronews",
        "panel": "ecuador_floods",
    },
    {
        "n": 7,
        "region": "EUROPE",
        "field": "WAR",
        "chip": "REPORTED",
        "headline": "113 drones hit Kyiv as Zelenskyy warns of a bigger attack",
        "summary": (
            "Russia fired a ballistic missile and 113 drones at Kyiv and seven other regions overnight into "
            "Sunday, wounding seven people in the capital. President Zelenskyy warned on Sunday that Russia "
            "is preparing a new mass strike. Ukraine said its drones hit an oil refinery in Russia's Krasnodar "
            "region, and Kyiv pressed allies to approve 48 Patriot interceptors."
        ),
        "text": "",
        "keynums": "113 drones · 7 wounded in Kyiv · 48 interceptors sought",
        "why": "",
        "source": "Reuters",
        "panel": "kyiv_drones",
    },
    {
        "n": 8,
        "region": "MIDDLE EAST",
        "field": "WAR",
        "chip": "REPORTED",
        "headline": "UN chief condemns strike on MSF clinic",
        "summary": (
            "UN Secretary-General António Guterres condemned on Sunday the strike that killed two Médecins "
            "Sans Frontières guards at a clinic in Gaza City on Friday night. The deaths take MSF's staff toll "
            "in the war to 17. The clinic, which treated about 1,990 patients a week, suspended its services "
            "from Sunday; Israel's military said the two men were Hamas fighters."
        ),
        "text": "",
        "keynums": "17 MSF staff killed in total · 1,990 patients a week",
        "why": "",
        "source": "CNN, MSF, WHO",
        "panel": "gaza_clinic",
    },
    {
        "n": 9,
        "region": "NORTH AMERICA",
        "field": "TRANSPORT",
        "chip": "REPORTED",
        "headline": "Thanksgiving getaway peaks with 3 million flyers",
        "summary": (
            "The TSA expected to screen more than 3 million passengers on Sunday, close to the all-time record "
            "of 3,134,613 set on 30 November 2025. About 17.6 million people flew between 24 and 30 November. "
            "A new Pacific storm crossed the country on Sunday, bringing rain from Arkansas to Maine and snow "
            "to the Rockies."
        ),
        "text": "",
        "keynums": "3M+ screened Sunday · 17.6M over the holiday period",
        "why": "",
        "source": "AP, ABC, AccuWeather",
        "panel": "us_thanksgiving",
    },
    {
        "n": 10,
        "region": "OCEANIA",
        "field": "POLITICS",
        "chip": "REPORTED",
        "headline": "Coalition storms back in Victoria",
        "summary": (
            "A day after the state election, the Liberal–National coalition had secured 50 seats by Sunday "
            "afternoon in Victoria's 88-seat assembly, where 45 seats make a majority. Jess Wilson, 36, is set "
            "to become premier — the youngest in the state's history and the first woman elected to the job. "
            "Labor's primary vote collapsed to about 18%, below One Nation's roughly 21%, and outgoing premier "
            "Ben Carroll lost his own seat of Niddrie."
        ),
        "text": "",
        "keynums": "50 of 88 seats · Labor primary vote about 18%",
        "why": "",
        "source": "AAP, ABC",
        "panel": "victoria_election",
    },
    {
        "n": 11,
        "region": "NORTH AMERICA",
        "field": "FILM",
        "chip": "REPORTED",
        "headline": "Zootopia 2 smashes animation records",
        "summary": (
            "Disney's sequel took $96.8 million in three days in North America and about $156 million over "
            "five days. Its $556 million worldwide opening is the biggest ever for an animated film, with "
            "China contributing more than $270 million. Wicked: For Good made $62.8 million in its second "
            "weekend, reaching $393.3 million worldwide."
        ),
        "text": "",
        "keynums": "$556M global opening · $270M+ from China",
        "why": "",
        "source": "AP (Comscore estimates)",
        "panel": "zootopia_boxoffice",
    },
    {
        "n": 12,
        "region": "MIDDLE EAST",
        "field": "FORMULA 1",
        "chip": "OFFICIAL",
        "headline": "Antonelli wins in Qatar as debris ruins Russell",
        "summary": (
            "Champion Kimi Antonelli took his 10th win of 2026, 31.4 seconds clear, after debris under "
            "George Russell's car cost the pole-sitter the lead at his stop. Piastri was third."
        ),
        "text": "",
        "keynums": "1 ANTONELLI · 2 RUSSELL +31.4 · 3 PIASTRI",
        "why": "",
        "source": "Formula 1, Reuters",
        "panel": "qatar_gp",
    },
    {
        "n": 13,
        "region": "EUROPE",
        "field": "TENNIS",
        "chip": "OFFICIAL",
        "headline": "Spain dethrone Italy to regain the Davis Cup",
        "summary": (
            "Musetti beat the injured Jodar, Alcaraz levelled the tie 6-2 7-6(4) over Cobolli, and "
            "Granollers and Martinez won the deciding doubles - a seventh title, the first since 2019."
        ),
        "text": "",
        "keynums": "SPAIN 2-1 ITALY · 7TH TITLE · FIRST SINCE 2019",
        "why": "",
        "source": "ATP Tour",
        "panel": "davis_cup",
    },
]

# =============================================================================
# BRIEFS (14-38) — single source of truth
# =============================================================================
BRIEFS = [
    (14, "OPEC+ agrees to hold first-quarter 2027 output targets steady as members argue over capacity — Reuters"),
    (15, "Pakistan says its troops have deployed to Saudi Arabia — Reuters"),
    (16, "Philippines challenges Chinese survey ship in its EEZ — Reuters"),
    (17, "Seoul: a Kim–Xi summit is hard to predict — Reuters"),
    (18, "Beijing: Taiwan 'reunification' cannot be stopped — Reuters"),
    (19, "UK DWP confirms cyberattack; benefit portals offline 48h+ — Reuters, PA"),
    (20, "Delhi air turns severe; AQI passes 400 near AIIMS — ANI"),
    (21, "Japan records first rise in births in 11 years — Japan Times"),
    (22, "M5.0 earthquake off Okinawa at 04:17 UTC; no damage — USGS"),
    (23, "Brazil police arrest ex-Banco Master CEO Augusto Lima — Reuters"),
    (24, "Sudan army chief accuses four neighbours of backing RSF — Sudan Tribune"),
    (25, "13 pilgrims killed in vehicle crash in Jharkhand — Madhyamam"),
    (26, "Pope Leo XIV opens Advent with Angelus in Rome — Vatican"),
    (27, "Galaxy study finds less dark matter than models predict — Nature Astronomy"),
    (28, "Bitcoin ends November near $59,000, down 23.5% — CoinGecko"),
    (29, "Von Dellingshausen wins Australian PGA at 16 under — AP"),
    (30, "Ai Suzuki wins Ricoh Cup playoff in Japan — Seoul Economic Daily"),
    (31, "Thailand to ban mining-chemical exports to Myanmar — Reuters"),
    (32, "Nigeria: SERAP gives poll body 7 days to publish audit — Punch"),
    (33, "DR Congo Ebola passes 12,000 cases; deaths near 5,900 — Radio Generation"),
    (34, "S&P raises South Africa's rating to BB+ — NM Media Africa"),
    (35, "Sindarov beats Gukesh in game five in Geneva to lead the world title match 3-2 — Chess.com"),
    (36, "Everton 1-1 Liverpool in the Merseyside derby; a Frimpong own goal cancels out Szoboszlai's opener — Reuters"),
    (37, "New Zealand lead India by 243 runs at day-three stumps in Christchurch; Jurel made 88 — ESPNcricinfo"),
    (38, "Arsenal 2-2 Manchester City; Timber's late equaliser rescues the league leaders — Reuters"),
]


# =============================================================================
# 7. DATA-CARRYING PANEL ILLUSTRATIONS (STORIES 1-3)
# =============================================================================

def draw_panel_spain_seats(rx, ry, rw, rh):
    """Draw 350-seat parliament dot grid (10x35) coloured by party with 176-majority line."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    # Top labels inside panel
    draw_label("350 SEATS", rx + 7, ry + 3.0, 6.2, INK, weight=1.15, spacing=0.5)
    maj_label = "176 = MAJORITY"
    mw = text_width(maj_label, 6.2, spacing=0.45)
    draw_text(maj_label, rx + rw - mw - 7, ry + 3.0, 6.2, RED, weight=1.15, spacing=0.45)

    # 10 rows x 35 columns = 350 seats coloured in party order (PP 133, PSOE 115, VOX 48, OTHERS 54)
    cols = 35
    rows = 10
    strip_h = 17.5
    dx = (rw - 24.0) / (cols - 1)
    top_pad = 13.0
    bot_limit = rh - strip_h - 2.8
    dy = (bot_limit - top_pad) / (rows - 1)
    grid_w = dx * (cols - 1)
    start_x = rx + (rw - grid_w) * 0.5
    start_y = ry + top_pad

    seat_idx = 0
    for c in range(cols):
        cx = start_x + c * dx
        for r in range(rows):
            cy = start_y + r * dy
            if seat_idx < 133:
                dot_col = SPAIN_PP
            elif seat_idx < 133 + 115:
                dot_col = SPAIN_PSOE
            elif seat_idx < 133 + 115 + 48:
                dot_col = SPAIN_VOX
            else:
                dot_col = SPAIN_OTHERS
            filled_circle(cx, cy, 1.25, dot_col)
            seat_idx += 1

    # Vertical red dashed threshold at 176 / 350 (50.29% across the 35 columns)
    thresh_x = start_x + (176.0 / 350.0) * grid_w
    draw_dashed_vline(thresh_x, ry + 11.0, rh - strip_h - 12.0, RED, dash=3, gap=2, thickness=1.5)
    # Small downward pointer triangle at top of threshold line
    filled_triangle(
        thresh_x - 2.6, ry + 9.5,
        thresh_x + 2.6, ry + 9.5,
        thresh_x, ry + 12.6,
        RED,
    )

    # Bottom two-line provisional count caption strip inside the panel box
    div_y = ry + rh - strip_h
    draw_hline(rx + 1, div_y, rw - 2, RULE, thickness=1)
    draw_centered_text(
        "PP 133 · PSOE 115 · VOX 48 · OTHERS 54",
        rx + rw * 0.5,
        div_y + 2.2,
        5.8,
        INK,
        weight=1.15,
        spacing=0.25,
    )
    draw_centered_text(
        "PROVISIONAL COUNT",
        rx + rw * 0.5,
        div_y + 10.0,
        5.5,
        GREY,
        weight=1.1,
        spacing=0.45,
    )


def draw_panel_myanmar_counts(rx, ry, rw, rh):
    """Draw side-by-side Mrauk-U (28) and Mobye (21) fatality panels."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    pad = 4
    gap = 4
    bar_h = 11
    panel_w = (rw - pad * 2 - gap) * 0.5
    panel_h = rh - bar_h - 5
    py = ry + 2.5

    left_x = rx + pad
    right_x = left_x + panel_w + gap

    # Left panel: Mrauk-U, Rakhine (28)
    fill_rect(left_x, py, panel_w, panel_h, DARK_RED)
    # Subtle stepped pagoda & town silhouette along base of left panel
    base_y = py + panel_h
    fill_rect(left_x + 4, base_y - 7, 14, 7, SILHOUETTE_L)
    fill_rect(left_x + 21, base_y - 10, 16, 10, SILHOUETTE_L)
    filled_triangle(left_x + 22, base_y - 10, left_x + 36, base_y - 10, left_x + 29, base_y - 16, SILHOUETTE_L)
    fill_rect(left_x + 44, base_y - 6, 20, 6, SILHOUETTE_L)
    fill_rect(left_x + 70, base_y - 9, 18, 9, SILHOUETTE_L)
    filled_triangle(left_x + 73, base_y - 9, left_x + 85, base_y - 9, left_x + 79, base_y - 15, SILHOUETTE_L)
    fill_rect(left_x + 91, base_y - 7, 12, 7, SILHOUETTE_L)

    draw_centered_text("MRAUK-U, RAKHINE", left_x + panel_w * 0.5, py + 3.5, 6.0, CREAM, weight=1.1, spacing=0.3)
    draw_centered_text("28", left_x + panel_w * 0.5, py + 14.5, 19.5, WHITE, weight=1.35, spacing=0.45)

    # Right panel: Mobye, Kayah (21)
    fill_rect(right_x, py, panel_w, panel_h, DARK_BROWN)
    # Subtle gabled town building silhouette along base of right panel
    fill_rect(right_x + 5, base_y - 8, 16, 8, SILHOUETTE_R)
    filled_triangle(right_x + 4, base_y - 8, right_x + 22, base_y - 8, right_x + 13, base_y - 13, SILHOUETTE_R)
    fill_rect(right_x + 26, base_y - 7, 22, 7, SILHOUETTE_R)
    fill_rect(right_x + 54, base_y - 9, 18, 9, SILHOUETTE_R)
    filled_triangle(right_x + 53, base_y - 9, right_x + 73, base_y - 9, right_x + 63, base_y - 15, SILHOUETTE_R)
    fill_rect(right_x + 77, base_y - 7, 22, 7, SILHOUETTE_R)

    draw_centered_text("MOBYE, KAYAH", right_x + panel_w * 0.5, py + 3.5, 6.0, CREAM, weight=1.1, spacing=0.3)
    draw_centered_text("21", right_x + panel_w * 0.5, py + 14.5, 19.5, WHITE, weight=1.35, spacing=0.45)

    # Bottom summary banner
    bar_y = ry + rh - bar_h - 1
    fill_rect(rx + 1, bar_y, rw - 2, bar_h, DARK_BAR)
    draw_centered_text("49 DEAD · 90+ WOUNDED", rx + rw * 0.5, bar_y + 2.2, 6.4, WHITE, weight=1.15, spacing=0.5)


def _draw_tanker(cx, cy, length, color):
    """Draw a flat tanker silhouette (hull trapezoid + stern bridge)."""
    hl = length * 0.5
    hull = [
        (cx - hl, cy),
        (cx + hl, cy),
        (cx + hl - 2.5, cy + 4.5),
        (cx - hl + 1.5, cy + 4.5),
    ]
    filled_polygon(hull, color)
    # Stern bridge / superstructure
    fill_rect(cx - hl + 2.5, cy - 3.2, 4.2, 3.4, color)
    # Small funnel
    fill_rect(cx - hl + 3.5, cy - 5.0, 1.8, 2.0, color)


def draw_panel_hormuz_strait(rx, ry, rw, rh):
    """Draw Strait of Hormuz diagram with 3 tankers, mine burst, and prohibited zone."""
    bar_h = 11.5
    map_h = rh - bar_h
    sy = map_h / 76.0  # proportional vertical scale relative to original 76px map

    # Strait water background
    fill_rect(rx, ry, rw, map_h, SEA_BLUE)

    # Top-left landmass (Iran coast)
    iran_poly = [
        (rx, ry),
        (rx + rw * 0.62, ry),
        (rx + rw * 0.52, ry + 15 * sy),
        (rx + rw * 0.36, ry + 23 * sy),
        (rx + rw * 0.22, ry + 21 * sy),
        (rx + rw * 0.09, ry + 32 * sy),
        (rx, ry + 35 * sy),
    ]
    filled_polygon(iran_poly, LAND_TAN)
    for i in range(1, len(iran_poly) - 1):
        draw_line(
            iran_poly[i][0], iran_poly[i][1],
            iran_poly[i + 1][0], iran_poly[i + 1][1],
            LAND_EDGE, thickness=1.0,
        )
    draw_label("IRAN", rx + 8, ry + 4, 6.0, GREY, weight=1.1, spacing=0.55)

    # Bottom-right landmass (Musandam / Oman coast)
    oman_poly = [
        (rx + rw * 0.40, ry + map_h),
        (rx + rw * 0.49, ry + map_h - 16 * sy),
        (rx + rw * 0.58, ry + map_h - 24 * sy),
        (rx + rw * 0.68, ry + map_h - 14 * sy),
        (rx + rw * 0.84, ry + map_h - 18 * sy),
        (rx + rw, ry + map_h - 14 * sy),
        (rx + rw, ry + map_h),
    ]
    filled_polygon(oman_poly, LAND_TAN)
    for i in range(0, len(oman_poly) - 2):
        draw_line(
            oman_poly[i][0], oman_poly[i][1],
            oman_poly[i + 1][0], oman_poly[i + 1][1],
            LAND_EDGE, thickness=1.0,
        )

    # Prohibited zone east of the strait (dashed red circle)
    zone_cx = rx + rw * 0.78
    zone_cy = ry + 36 * sy
    draw_dashed_circle(zone_cx, zone_cy, 13.5, RED, dashes=16, thickness=1.2)
    pz_label = "PROHIBITED ZONE"
    pzw = text_width(pz_label, 5.6, spacing=0.3)
    draw_text(pz_label, rx + rw - pzw - 5, ry + 3.0, 5.6, RED, weight=1.15, spacing=0.3)

    # Three tanker silhouettes in the channel
    # Tanker 1 (mined inside prohibited zone)
    t1x, t1y = zone_cx - 1, zone_cy + 1
    _draw_tanker(t1x, t1y, 19, INK)
    # Red flame/burst marker on mined tanker
    fx, fy = t1x + 3.0, t1y - 1.0
    burst = [
        (fx, fy - 8.5),
        (fx + 2.2, fy - 4.0),
        (fx + 6.5, fy - 5.8),
        (fx + 3.6, fy - 1.6),
        (fx + 7.2, fy + 0.9),
        (fx + 2.0, fy + 1.0),
        (fx - 2.0, fy + 1.0),
        (fx - 6.0, fy - 0.7),
        (fx - 3.0, fy - 2.7),
        (fx - 4.8, fy - 6.8),
        (fx - 1.4, fy - 4.3),
    ]
    filled_polygon(burst, RED)
    filled_triangle(fx - 1.8, fy + 0.2, fx + 1.8, fy + 0.2, fx, fy - 4.6, GOLD)

    # Tanker 2 and Tanker 3 (turning back in western channel, kept clear of AIS OFF badge)
    _draw_tanker(rx + rw * 0.46, ry + 38 * sy, 15, INK)
    _draw_tanker(rx + rw * 0.31, ry + 42 * sy, 15, INK)

    # "AIS OFF" tag in clear bottom-left water inside the strait
    tag_x = rx + 6
    tag_y = ry + map_h - 12.5
    tag_w = 38
    tag_h = 10.0
    fill_rect(tag_x, tag_y, tag_w, tag_h, CARD)
    stroke_rect(tag_x, tag_y, tag_w, tag_h, RED, thickness=1)
    draw_centered_text("AIS OFF", tag_x + tag_w * 0.5, tag_y + 2.3, 5.4, RED, weight=1.15, spacing=0.3)

    # Bottom IMO data strip
    bar_y = ry + map_h
    fill_rect(rx, bar_y, rw, bar_h, INK)
    draw_centered_text(
        "146 INCIDENTS TO 27 NOV (IMO)",
        rx + rw * 0.5,
        bar_y + 2.5,
        6.0,
        CREAM,
        weight=1.1,
        spacing=0.4,
    )

    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)


# -----------------------------------------------------------------------------
# COMPACT DATA PANELS (STORIES 4-13, ~178x30px)
# -----------------------------------------------------------------------------

def draw_panel_coalition_math(rx, ry, rw, rh):
    """Story 4 (Israel): left-label Netanyahu 53 vs Eisenkot 48 + 61 NEEDED dashed line."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    y0 = int(round(ry))
    lbl_x = rx + 4
    lbl_sz = 5.4
    lbl_sp = 0.22
    bar_x = rx + 56
    right_pad = 5
    full_bar_w = (rx + rw - right_pad) - bar_x  # 61 seats = full remaining width
    bar_h = 7

    # Row 1: NETANYAHU (53) in navy
    b1_y = y0 + 2
    b1_w = (53.0 / 61.0) * full_bar_w
    draw_text("NETANYAHU", lbl_x, b1_y + 1, lbl_sz, INK, weight=1.15, spacing=lbl_sp)
    fill_rect(bar_x, b1_y, b1_w, bar_h, INK)
    draw_text("53", bar_x + b1_w + 2.5, b1_y + 1, lbl_sz, INK, weight=1.2, spacing=0.15)

    # Row 2: EISENKOT (48) in grey-blue
    b2_y = y0 + 11
    b2_w = (48.0 / 61.0) * full_bar_w
    draw_text("EISENKOT", lbl_x, b2_y + 1, lbl_sz, INK, weight=1.15, spacing=lbl_sp)
    fill_rect(bar_x, b2_y, b2_w, bar_h, SLATE_BAR)
    draw_text("48", bar_x + b2_w + 2.5, b2_y + 1, lbl_sz, INK, weight=1.2, spacing=0.15)

    # Vertical dashed red threshold at 61 seats spanning both bar rows
    thresh_x = bar_x + full_bar_w
    draw_dashed_vline(thresh_x, b1_y, (b2_y + bar_h) - b1_y, RED, dash=2.5, gap=2.0, thickness=1.2)

    # "61 NEEDED" in red tiny caps placed below the bars, left-aligned at thresh_x (clamped)
    need_txt = "61 NEEDED"
    need_sz = 5.0
    need_sp = 0.25
    nw = text_width(need_txt, need_sz, spacing=need_sp)
    nx = min(rx + rw - nw - 4.0, thresh_x)
    draw_text(need_txt, nx, y0 + 22, need_sz, RED, weight=1.2, spacing=need_sp)


def draw_panel_swiss_poll(rx, ry, rw, rh):
    """Story 5 (Switzerland): 55/45 split bar + ballot-box outline + caption."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    # Left: small ballot-box outline with slipping ballot paper
    bx, by, bw, bh = rx + 6, ry + 13.0, 20, 14
    fill_rect(bx, by, bw, bh, CARD)
    stroke_rect(bx, by, bw, bh, INK, thickness=1)
    # Ballot slot
    fill_rect(bx + 4, by + 2.8, bw - 8, 2, INK)
    # Tilted ballot paper entering slot
    ballot = [
        (bx + 6, by + 3.2),
        (bx + 15, by + 3.2),
        (bx + 18, by - 7.8),
        (bx + 9, by - 7.8),
    ]
    filled_polygon(ballot, WHITE)
    for i in range(4):
        p0 = ballot[i]
        p1 = ballot[(i + 1) % 4]
        draw_line(p0[0], p0[1], p1[0], p1[1], INK, thickness=1.0)
    # Tiny red Swiss cross on ballot
    cx_b, cy_b = bx + 12.5, by - 2.5
    fill_rect(cx_b - 2.0, cy_b - 0.65, 4.0, 1.3, RED)
    fill_rect(cx_b - 0.65, cy_b - 2.0, 1.3, 4.0, RED)

    # Right column: split bar + labels
    sx = rx + 33
    sw = rw - 38

    # 55% YES / 45% NO split bar
    bar_y = ry + 10.2
    bar_h = 8.6
    w_yes = sw * 0.55
    w_no = sw - w_yes

    # Top labels centered over the filled YES part and the NO rest
    draw_centered_text("YES 55%", sx + w_yes * 0.5, ry + 1.8, 6.5, CONFIRMED, weight=1.2, spacing=0.2)
    draw_centered_text("NO 45%", sx + w_yes + w_no * 0.5, ry + 1.8, 6.5, RED, weight=1.2, spacing=0.2)

    fill_rect(sx, bar_y, w_yes, bar_h, CONFIRMED)
    fill_rect(sx + w_yes, bar_y, w_no, bar_h, RED)
    # 50% center tick
    mid_x = sx + sw * 0.5
    draw_vline(mid_x, bar_y - 1.3, bar_h + 2.6, INK, thickness=1)

    # Bottom caption
    draw_centered_text(
        "PRELIMINARY RESULT",
        sx + sw * 0.5,
        ry + 21.4,
        6.4,
        INK,
        weight=1.1,
        spacing=0.22,
    )


def draw_panel_flood_rain(rx, ry, rw, rh):
    """Story 6 (Ecuador/Peru): rain gauge 143 MM / 24H + 3 flood-level marks + caption."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    # Upper-left: rain gauge tube with funnel lip and graduated ticks
    gx, gy, gw, gh = rx + 7, ry + 3.2, 11, 14.8
    fill_rect(gx, gy, gw, gh, CARD)
    # Water fill (~80% full)
    fill_h = gh * 0.80
    fill_rect(gx + 1, gy + gh - fill_h, gw - 2, fill_h - 1, RAIN_BLUE)
    stroke_rect(gx, gy, gw, gh, INK, thickness=1)
    # Funnel lip at top
    draw_line(gx - 2, gy - 1.8, gx, gy, INK, thickness=1.0)
    draw_line(gx + gw + 2, gy - 1.8, gx + gw, gy, INK, thickness=1.0)
    # Graduated tick marks along right side of tube
    for k in range(1, 5):
        ty = gy + k * (gh / 5.0)
        draw_hline(gx + gw - 3.5, ty, 3.5, INK, thickness=1)

    # Upper-middle: bold "143 MM / 24H"
    draw_text("143 MM / 24H", rx + 24, ry + 6.4, 8.8, INK, weight=1.3, spacing=0.2)

    # Upper-right: three small flood-level marks (stepped river gauge)
    fx = rx + 114
    draw_vline(fx, ry + 3.2, 14.8, INK, thickness=1)
    levels = [
        (ry + 4.5, 52, RED, 1.9),         # peak flood mark
        (ry + 9.5, 44, RAIN_BLUE, 2.2),   # mid flood mark
        (ry + 14.5, 55, LIGHT_BLUE, 2.2), # base water mark
    ]
    for ly, lw, col, th in levels:
        draw_hline(fx, ly, lw, col, thickness=th)
        draw_hline(fx - 2.5, ly, 2.5, INK, thickness=1)
    # Tiny red triangle marking high-water peak
    filled_triangle(fx + 52, ry + 5.5, fx + 56, ry + 3.4, fx + 56, ry + 7.6, RED)

    # Bottom caption strip
    div_y = ry + rh - 9.8
    draw_hline(rx + 1, div_y, rw - 2, RULE, thickness=1)
    draw_centered_text(
        "ECUADOR 34 DEAD · 47,000 AFFECTED",
        rx + rw * 0.5,
        div_y + 1.8,
        6.4,
        INK,
        weight=1.1,
        spacing=0.05,
    )


def _draw_x_quad(cx, cy, r, color):
    """Draw a compact X-quad drone silhouette centered at (cx, cy)."""
    draw_line(cx - r, cy - r, cx + r, cy + r, color, thickness=1.0)
    draw_line(cx - r, cy + r, cx + r, cy - r, color, thickness=1.0)
    # Center fuselage
    filled_circle(cx, cy, 1.15, color)
    # Four rotor tips
    for dx in (-r, r):
        for dy in (-r, r):
            filled_circle(cx + dx, cy + dy, 1.0, color)


def draw_panel_drone_count(rx, ry, rw, rh):
    """Story 7 (Ukraine): big '113' + row of 10 X-quad drone silhouettes + caption."""
    fill_rect(rx, ry, rw, rh, NIGHT_TINT)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    # Big numeral "113" on left
    draw_text("113", rx + 6, ry + 2.5, 15.5, RED, weight=1.35, spacing=0.4)

    # Row of 10 simple X-quad drone silhouettes across the right
    x0 = rx + 52
    x1 = rx + rw - 8
    count = 10
    step = (x1 - x0) / (count - 1)
    base_y = ry + 10.5
    for i in range(count):
        dcx = x0 + i * step
        dcy = base_y + (-1.8 if i % 2 == 0 else 1.8)
        _draw_x_quad(dcx, dcy, 2.6, INK)

    # Bottom caption strip
    div_y = ry + rh - 9.8
    draw_hline(rx + 1, div_y, rw - 2, RULE, thickness=1)
    draw_centered_text(
        "DRONES + 1 MISSILE OVERNIGHT",
        rx + rw * 0.5,
        div_y + 1.8,
        6.4,
        INK,
        weight=1.15,
        spacing=0.18,
    )


def draw_panel_clinic_count(rx, ry, rw, rh):
    """Story 8 (Gaza): clinic building with red cross + big '1,990' + caption."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    # Left: simple clinic building outline with a red cross
    bx, by, bw, bh = rx + 12, ry + 4.0, 32, 14.5
    fill_rect(bx, by, bw, bh, CARD)
    stroke_rect(bx, by, bw, bh, INK, thickness=1)
    # Flat roof overhang
    fill_rect(bx - 2, by - 1.8, bw + 4, 2.0, INK)
    # Doorway at bottom center
    fill_rect(bx + 13, by + 9.5, 6, 5.0, INK)
    # Small side windows
    fill_rect(bx + 4, by + 9.5, 5, 3.2, PALE_NAVY)
    fill_rect(bx + 23, by + 9.5, 5, 3.2, PALE_NAVY)
    # Prominent red cross on upper facade
    ccx = bx + bw * 0.5
    ccy = by + 4.8
    fill_rect(ccx - 3.6, ccy - 1.1, 7.2, 2.2, RED)
    fill_rect(ccx - 1.1, ccy - 3.6, 2.2, 7.2, RED)

    # Right: big numeral "1,990"
    draw_centered_text("1,990", rx + 114, ry + 2.5, 15.5, INK, weight=1.35, spacing=0.4)

    # Bottom caption strip: "PATIENTS A WEEK · SERVICES HALTED"
    div_y = ry + rh - 9.8
    draw_hline(rx + 1, div_y, rw - 2, RULE, thickness=1)
    p1 = "PATIENTS A WEEK"
    p_sep = " · "
    p2 = "SERVICES HALTED"
    w1 = text_width(p1, 6.4, spacing=0.05)
    ws = text_width(p_sep, 6.4, spacing=0.05)
    w2 = text_width(p2, 6.4, spacing=0.05)
    tx = rx + (rw - (w1 + ws + w2)) * 0.5
    draw_text(p1, tx, div_y + 1.8, 6.4, INK, weight=1.1, spacing=0.05)
    draw_text(p_sep, tx + w1, div_y + 1.8, 6.4, GREY, weight=1.1, spacing=0.05)
    draw_text(p2, tx + w1 + ws, div_y + 1.8, 6.4, RED, weight=1.15, spacing=0.05)


def _draw_labeled_bar_rows(
    rx,
    ry,
    rw,
    rows,
    max_val,
    y_offset=2,
    bar_offset=7,
    row_pitch=11,
    lbl_sz=4.4,
    lbl_sp=0.36,
    bar_h=2,
    pad_x=5,
):
    """Shared label-above-bar row renderer for horizontal data-bar panels."""
    y0 = int(round(ry))
    bar_x = rx + pad_x
    track_w = rw - pad_x * 2
    for idx, (label, val, bar_color) in enumerate(rows):
        row_y = y0 + y_offset + idx * row_pitch
        draw_text(label, bar_x, row_y, lbl_sz, INK, weight=1.0, spacing=lbl_sp)
        bw = (val / max_val) * track_w
        fill_rect(bar_x, row_y + bar_offset, bw, bar_h, bar_color)


def draw_panel_tsa_record(rx, ry, rw, rh):
    """Story 9 (US Travel): label-above-bar 3.0M vs 3.13M + caption below."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    y0 = int(round(ry))
    _draw_labeled_bar_rows(
        rx,
        ry,
        rw,
        [
            ("3.0M SUNDAY", 3.00, SLATE_BAR),
            ("3.13M RECORD (2025)", 3.1346, INK),
        ],
        max_val=3.1346,
    )

    # Bottom caption clear of bars
    draw_centered_text(
        "PASSENGERS SCREENED",
        rx + rw * 0.5,
        y0 + 24,
        4.2,
        GREY,
        weight=1.0,
        spacing=0.38,
    )


def draw_panel_victoria_seats(rx, ry, rw, rh):
    """Story 10 (Australia): 88-seat 2x44 dot strip (50 navy) + 45 line + clear caption below."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    y0 = int(round(ry))
    # 2 rows x 44 columns = 88 seats, filled column-by-column left to right
    cols = 44
    rows = 2
    dx = (rw - 12.0) / (cols - 1)
    dy = 4.6
    grid_w = dx * (cols - 1)
    start_x = rx + (rw - grid_w) * 0.5
    start_y = y0 + 5.8

    seat_idx = 0
    for c in range(cols):
        cx = start_x + c * dx
        for r in range(rows):
            cy = start_y + r * dy
            col = INK if seat_idx < 50 else PALE_NAVY
            filled_circle(cx, cy, 1.25, col)
            seat_idx += 1

    # Red dashed majority line at 45 / 88 seats spanning only the dot rows
    thresh_x = start_x + (45.0 / 88.0) * grid_w
    draw_dashed_vline(thresh_x, y0 + 3.0, 10.5, RED, dash=2.5, gap=2.0, thickness=1.2)
    filled_triangle(
        thresh_x - 2.0, y0 + 1.5,
        thresh_x + 2.0, y0 + 1.5,
        thresh_x, y0 + 3.8,
        RED,
    )

    # Bottom caption strip well below dot rows with clear space above and below divider
    div_y = y0 + 16
    draw_hline(rx + 1, div_y, rw - 2, RULE, thickness=1)
    cap_sz = 6.0
    cap_sp = 0.22
    p1 = "50 OF 88 SEATS"
    p_sep = " · "
    p2 = "45 NEEDED"
    w1 = text_width(p1, cap_sz, spacing=cap_sp)
    ws = text_width(p_sep, cap_sz, spacing=cap_sp)
    w2 = text_width(p2, cap_sz, spacing=cap_sp)
    tx = rx + (rw - (w1 + ws + w2)) * 0.5
    cap_y = y0 + 20
    draw_text(p1, tx, cap_y, cap_sz, INK, weight=1.15, spacing=cap_sp)
    draw_text(p_sep, tx + w1, cap_y, cap_sz, GREY, weight=1.1, spacing=cap_sp)
    draw_text(p2, tx + w1 + ws, cap_y, cap_sz, RED, weight=1.2, spacing=cap_sp)


def draw_panel_boxoffice_bars(rx, ry, rw, rh):
    """Story 11 (Film): three proportional red bars with in-bar (rows 1-2) and right-of-bar (row 3) text."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)

    y0 = int(round(ry))
    bar_h = 9
    # Fit 3 rows cleanly inside rh (pitch=15 when room allows, clamped to (rh-bar_h)//2 for 30px panel)
    row_pitch = min(15, max(bar_h + 1, int((rh - bar_h) // 2)))
    max_val = 556.0
    txt_sz = 5.2
    txt_sp = 0.50

    rows = [
        ("$556M WORLDWIDE", 556.0, True),
        ("$270M+ CHINA", 270.0, True),
        ("$96.8M N. AMERICA (3 DAYS)", 96.8, False),
    ]

    for idx, (label, val, inside) in enumerate(rows):
        bar_y = y0 + idx * row_pitch
        bar_w = int(round((val / max_val) * rw))
        fill_rect(rx, bar_y, bar_w, bar_h, RED)
        # Ink for size 5.2 spans [-1, 5] relative to y -> bar_y + 2 centres 7px ink inside 9px bar
        text_y = bar_y + 2
        if inside:
            draw_text(label, rx + 3, text_y, txt_sz, WHITE, weight=1.3, spacing=txt_sp)
        else:
            draw_text(label, rx + bar_w + 4, text_y, txt_sz, INK, weight=1.25, spacing=txt_sp)


def draw_panel_qatar_track(rx, ry, rw, rh):
    """Story 12 (F1): Lusail circuit closed-loop polyline + chequered flag + caption."""
    fill_rect(rx, ry, rw, rh, PANEL_BG)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    # Stylized Lusail International Circuit closed loop on upper-left/center
    pts = [
        (rx + 18, ry + 16.8),  # start of main straight
        (rx + 104, ry + 16.8), # end of main straight (Turn 1)
        (rx + 116, ry + 14.5),
        (rx + 121, ry + 9.8),
        (rx + 115, ry + 4.6),
        (rx + 96, ry + 4.6),
        (rx + 85, ry + 9.6),   # infield chicane
        (rx + 73, ry + 9.6),
        (rx + 66, ry + 4.4),
        (rx + 48, ry + 4.4),
        (rx + 41, ry + 9.4),
        (rx + 28, ry + 6.2),
        (rx + 14, ry + 8.8),
        (rx + 11, ry + 14.2),
    ]
    n_pts = len(pts)
    for i in range(n_pts):
        p0 = pts[i]
        p1 = pts[(i + 1) % n_pts]
        draw_line(p0[0], p0[1], p1[0], p1[1], INK, thickness=2.0)

    # Red start/finish line across main straight
    sf_x = rx + 62
    draw_vline(sf_x, ry + 14.0, 5.6, RED, thickness=2.0)

    # Small chequered flag pattern on upper-right (6x4 squares + flagpole)
    fx, fy = rx + 142, ry + 3.6
    sq_w, sq_h = 3.8, 2.9
    draw_vline(fx - 1.5, fy, 14.8, INK, thickness=1.4)
    for r in range(4):
        for c in range(6):
            col = INK if (r + c) % 2 == 0 else WHITE
            fill_rect(fx + c * sq_w, fy + r * sq_h, sq_w, sq_h, col)
    stroke_rect(fx, fy, 6 * sq_w, 4 * sq_h, INK, thickness=1)

    # Bottom caption strip
    div_y = ry + rh - 9.8
    draw_hline(rx + 1, div_y, rw - 2, RULE, thickness=1)
    draw_centered_text(
        "ANTONELLI WINS BY 31.4S",
        rx + rw * 0.5,
        div_y + 1.8,
        6.4,
        INK,
        weight=1.15,
        spacing=0.2,
    )


def draw_panel_davis_score(rx, ry, rw, rh):
    """Story 13 (Tennis): semi-final band, clear gap, then red final strip with white text."""
    fill_rect(rx, ry, rw, rh, CARD)
    stroke_rect(rx, ry, rw, rh, RULE, thickness=1)

    # Top dark-navy semi-final band (12px tall: ry+1 .. ry+13)
    top_h = 12.0
    fill_rect(rx + 1, ry + 1, rw - 2, top_h, INK)

    # Small tennis-ball circle on left of top band
    bcx, bcy, br = rx + 10.5, ry + 7.0, 4.0
    filled_circle(bcx, bcy, br, TENNIS_YELLOW)
    seam_l = _arc(bcx - 3.8, bcy, 2.7, 3.2, -48, 48, 8)
    seam_r = _arc(bcx + 3.8, bcy, 2.7, 3.2, 132, 228, 8)
    for pts in (seam_l, seam_r):
        for i in range(len(pts) - 1):
            draw_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], WHITE, thickness=0.9)
    circle_outline(bcx, bcy, br, WHITE, thickness=0.8)

    # Row 1 score: "SF: ITA 2–1 CZE · ESP 2–0 GBR"
    r1_txt = "SF: ITA 2–1 CZE · ESP 2–0 GBR"
    r1_sz = 6.0
    r1_w = text_width(r1_txt, r1_sz, spacing=0.14)
    r1_x = rx + 18 + ((rw - 20) - r1_w) * 0.5
    draw_text(r1_txt, r1_x, ry + 4.0, r1_sz, WHITE, weight=1.15, spacing=0.14)

    # 3px clear gap (ry+13 .. ry+16), then red final strip (13px tall: ry+16 .. ry+29)
    strip_y = ry + 16.0
    strip_h = rh - 17.0
    fill_rect(rx + 1, strip_y, rw - 2, strip_h, RED)
    r2_txt = "FINAL: SPAIN 2-1 ITALY"
    draw_centered_text(
        r2_txt,
        rx + rw * 0.5,
        strip_y + (strip_h - 6.0) * 0.5,
        6.0,
        WHITE,
        weight=1.2,
        spacing=0.10,
    )


PANEL_RENDERERS = {
    "spain_seats": draw_panel_spain_seats,
    "myanmar_counts": draw_panel_myanmar_counts,
    "hormuz_strait": draw_panel_hormuz_strait,
    # Stories 4-13 (both spec names and STORIES panel keys)
    "coalition_math": draw_panel_coalition_math,
    "israel_coalition": draw_panel_coalition_math,
    "swiss_poll": draw_panel_swiss_poll,
    "swiss_referendum": draw_panel_swiss_poll,
    "flood_rain": draw_panel_flood_rain,
    "ecuador_floods": draw_panel_flood_rain,
    "drone_count": draw_panel_drone_count,
    "kyiv_drones": draw_panel_drone_count,
    "clinic_count": draw_panel_clinic_count,
    "gaza_clinic": draw_panel_clinic_count,
    "tsa_record": draw_panel_tsa_record,
    "us_thanksgiving": draw_panel_tsa_record,
    "victoria_seats": draw_panel_victoria_seats,
    "victoria_election": draw_panel_victoria_seats,
    "boxoffice_bars": draw_panel_boxoffice_bars,
    "zootopia_boxoffice": draw_panel_boxoffice_bars,
    "qatar_track": draw_panel_qatar_track,
    "qatar_gp": draw_panel_qatar_track,
    "davis_score": draw_panel_davis_score,
    "davis_cup": draw_panel_davis_score,
}


def draw_story_panel(panel_id, rx, ry, rw, rh):
    """Dispatch a story's data-carrying panel illustration."""
    fn = PANEL_RENDERERS.get(panel_id)
    if fn is not None:
        fn(rx, ry, rw, rh)


# =============================================================================
# 8. PAGE LAYOUT & RENDERERS
# =============================================================================

MARGIN = 28
CONTENT_W = W - MARGIN * 2  # 968px


def _draw_chip(x, y, label, bg_color, size=7.0, pad_x=5, pad_y=3):
    """Draw a crisp status chip with a white uppercase label; return (cw, ch)."""
    sp = size * 0.12
    lw = text_width(label.upper(), size, spacing=sp)
    cw = int(round(lw + pad_x * 2))
    ch = int(round(size + pad_y * 2))
    fill_rounded_rect(x, y, cw, ch, 2.0, bg_color)
    draw_label(label, x + pad_x, y + pad_y, size, WHITE, weight=1.1, spacing=sp)
    return cw, ch


def draw_masthead():
    """Draw masthead: kicker, paper name, double rule, date headline, sub-deck.

    Returns the y coordinate immediately below the sub-deck.
    """
    # 1. Kicker line: grey letter-spaced caps with red separators
    kicker_y = 9
    kicker_sz = 7.6
    kicker_sp = 0.95
    sep = " · "
    total_w = 0.0
    for i, part in enumerate(MASTHEAD_KICKER_PARTS):
        total_w += text_width(part, kicker_sz, spacing=kicker_sp)
        if i + 1 < len(MASTHEAD_KICKER_PARTS):
            total_w += text_width(sep, kicker_sz, spacing=kicker_sp)
    cx = (W - total_w) * 0.5
    for i, part in enumerate(MASTHEAD_KICKER_PARTS):
        cx += draw_text(part, cx, kicker_y, kicker_sz, GREY, weight=1.05, spacing=kicker_sp)
        if i + 1 < len(MASTHEAD_KICKER_PARTS):
            cx += draw_text(sep, cx, kicker_y, kicker_sz, RED, weight=1.2, spacing=kicker_sp)

    # 2. Paper name: large navy serif caps, centred
    name_y = 22
    draw_centered_text(PAPER_NAME, W * 0.5, name_y, 20.0, INK, weight=1.35, spacing=2.5)

    # 3. Double rule (thick + thin) under paper name
    draw_hline(MARGIN, 46, CONTENT_W, INK, thickness=2)
    draw_hline(MARGIN, 50, CONTENT_W, INK, thickness=1)

    # 4. Date headline: largest text on the page, navy serif, centred + thin rule
    date_y = 55
    draw_centered_text(DATE_HEADLINE, W * 0.5, date_y, 34.5, INK, weight=1.3, spacing=0.55)
    draw_hline(MARGIN, 102, CONTENT_W, RULE, thickness=1)

    # 5. Sub-deck in red serif, centred, one line
    subdeck_text = " · ".join(SUBDECK_HEADLINES)
    sub_sz = 12.6
    while text_width(subdeck_text, sub_sz, spacing=0.15) > CONTENT_W and sub_sz > 9.0:
        sub_sz -= 0.5
    draw_centered_text(subdeck_text, W * 0.5, 108, sub_sz, RED, weight=1.05, spacing=0.15)

    return 126


def draw_region_tally(y_top):
    """Draw the horizontal REGION TALLY strip with rules above and below."""
    draw_hline(MARGIN, y_top, CONTENT_W, RULE, thickness=1)

    label_sz = 7.6
    count_sz = 8.2
    sq = 7
    item_widths = []
    for reg, cnt in REGION_TALLY:
        rw = text_width(reg, label_sz, spacing=0.6)
        cw = text_width(str(cnt), count_sz, spacing=0.2)
        item_widths.append(sq + 4 + rw + 4 + cw)

    total_items_w = sum(item_widths)
    gap = (CONTENT_W - total_items_w) / (len(REGION_TALLY) - 1)
    cy = y_top + 5.5
    cx = float(MARGIN)
    for (reg, cnt), iw in zip(REGION_TALLY, item_widths):
        col = REGION_COLORS[reg]
        fill_rect(cx, cy + 0.5, sq, sq, col)
        tx = cx + sq + 4
        tx += draw_text(reg, tx, cy, label_sz, INK, weight=1.05, spacing=0.6)
        draw_text(str(cnt), tx + 4, cy - 0.3, count_sz, col, weight=1.25, spacing=0.2)
        cx += iw + gap

    y_bot = y_top + 18
    draw_hline(MARGIN, y_bot, CONTENT_W, RULE, thickness=1)
    return y_bot


def draw_timeline(y_top):
    """Draw SUNDAY IN UTC timeline strip with 8 alternating above/below anchors."""
    axis_y = y_top + 20
    top_label_y = y_top + 4.5
    bot_label_y = axis_y + 6.5

    # Left title badge "SUNDAY IN UTC"
    badge_w = 88
    badge_h = 13.5
    fill_rect(MARGIN, axis_y - badge_h * 0.5, badge_w, badge_h, INK)
    draw_centered_text("SUNDAY IN UTC", MARGIN + badge_w * 0.5, axis_y - 3.3, 6.8, WHITE, weight=1.15, spacing=0.55)

    # Horizontal axis line across remaining width
    line_x0 = MARGIN + badge_w + 8
    line_x1 = MARGIN + CONTENT_W
    draw_hline(line_x0, axis_y, line_x1 - line_x0, GREY, thickness=1)

    # 8 anchor x positions distributed along axis
    anchor_x0 = line_x0 + 26
    anchor_x1 = line_x1 - 24
    n_pts = len(TIMELINE_UTC)
    step = (anchor_x1 - anchor_x0) / (n_pts - 1)
    xs = [anchor_x0 + i * step for i in range(n_pts)]

    # Draw alternating labels (even indices above, odd indices below)
    lbl_sz = 7.4
    last_right = {True: line_x0 - 4, False: line_x0 - 4}
    for i, (tm, ev) in enumerate(TIMELINE_UTC):
        ax = xs[i]
        is_above = (i % 2 == 0)
        ly = top_label_y if is_above else bot_label_y

        # Small vertical connector tick
        if is_above:
            draw_vline(ax, axis_y - 6, 5, RULE, thickness=1)
        else:
            draw_vline(ax, axis_y + 2, 5, RULE, thickness=1)

        # Anchor dot
        filled_circle(ax, axis_y + 0.5, 2.8, RED if is_above else INK)
        filled_circle(ax, axis_y + 0.5, 1.1, PAPER)

        # Compute clamped label position so nothing overflows or collides
        tw_time = text_width(tm + " ", lbl_sz, spacing=0.1)
        tw_ev = text_width(ev, lbl_sz, spacing=0.05)
        tw_all = tw_time + tw_ev

        lx = ax - tw_all * 0.5
        min_x = max(line_x0, last_right[is_above] + 10)
        max_x = line_x1 - tw_all
        if lx < min_x:
            lx = min_x
        if lx > max_x:
            lx = max_x
        last_right[is_above] = lx + tw_all

        draw_text(tm, lx, ly, lbl_sz, RED, weight=1.25, spacing=0.1)
        draw_text(ev, lx + tw_time, ly, lbl_sz, INK, weight=1.0, spacing=0.05)

    y_bot = y_top + 40
    draw_hline(MARGIN, y_bot, CONTENT_W, INK, thickness=1)
    return y_bot


def draw_story_card(story, x, y, w, h, featured=True):
    """Draw a broadsheet story card (reusable for featured & grid cards)."""
    fill_rect(x, y, w, h, CARD)
    stroke_rect(x, y, w, h, RULE, thickness=1)

    pad_x = 7
    inner_x = x + pad_x
    inner_w = w - pad_x * 2
    cur_y = y + 4

    # Top tag row: region · field (left) + certainty chip (top-right)
    reg_col = REGION_COLORS.get(story["region"], INK)
    filled_circle(inner_x + 5.2, cur_y + 5.5, 5.2, RED)
    draw_centered_text(str(story["n"]), inner_x + 5.2, cur_y + 5.5 - 3.4, 6.8, WHITE, weight=1.25, spacing=0.1)
    tag_text = f"{story['region']} · {story['field']}"
    draw_label(tag_text, inner_x + 14.5, cur_y + 2, 7.0, reg_col, weight=1.15, spacing=0.45)

    chip_label = story["chip"]
    chip_sz = 6.4
    chip_sp = chip_sz * 0.12
    chip_w = int(round(text_width(chip_label, chip_sz, spacing=chip_sp) + 10))
    _draw_chip(x + w - pad_x - chip_w, cur_y - 1, chip_label, CHIP_COLORS[chip_label], size=chip_sz, pad_x=5, pad_y=2.2)
    cur_y += 13

    # Illustration area (below tag row, aligned cleanly across all featured cards)
    if featured and story.get("panel"):
        panel_h = 64
        draw_story_panel(story["panel"], inner_x, cur_y, inner_w, panel_h)
        cur_y += panel_h + 4

    # Headline: navy serif, sentence case
    head_sz = 15.2 if featured else 12.0
    head_h = draw_para(
        story["headline"],
        inner_x,
        cur_y,
        inner_w,
        size=head_sz,
        color=INK,
        line_gap=2.2,
        weight=1.22,
    )
    cur_y += head_h + 3

    # Summary: small serif body text, wrapped
    if story["summary"]:
        sum_sz = 8.4 if featured else 7.8
        sum_h = draw_para(
            story["summary"],
            inner_x,
            cur_y,
            inner_w,
            size=sum_sz,
            color=INK,
            line_gap=1.8,
            weight=0.98,
        )
        cur_y += sum_h + 3

    # Bottom block anchored cleanly inside the card: WHY IT MATTERS, keynums, source
    src_text = f"SOURCE: {story['source'].upper()}"
    src_sz = 6.6
    src_h = src_sz + 1.5

    kn_sz = 7.4
    kn_lines = wrap_text(story["keynums"], inner_w, kn_sz, spacing=0.05) if story["keynums"] else []
    kn_gap = 2.4
    kn_h = (len(kn_lines) * kn_sz + max(0, len(kn_lines) - 1) * kn_gap) if kn_lines else 0

    src_y = y + h - 3.0 - src_h
    kn_y = src_y - 4.2 - kn_h

    # "WHY IT MATTERS" for stories 1-3: red caps label + text right above keynums
    if story.get("why"):
        why_sz = 7.4
        why_gap = 2.2
        why_prefix = "WHY IT MATTERS "
        prefix_w = text_width(why_prefix, why_sz, spacing=0.32)
        words = story["why"].split()
        first_line = ""
        rest_idx = 0
        for idx, wd in enumerate(words):
            cand = (first_line + " " + wd).strip()
            if prefix_w + text_width(cand, why_sz) <= inner_w:
                first_line = cand
                rest_idx = idx + 1
            else:
                break
        rest_lines = wrap_text(" ".join(words[rest_idx:]), inner_w, why_sz) if rest_idx < len(words) else []
        all_why_count = 1 + len(rest_lines)
        why_h = all_why_count * why_sz + max(0, all_why_count - 1) * why_gap
        kn_rule_y = kn_y - 3.8
        why_y = kn_rule_y - 5.2 - why_h
        if why_y < cur_y + 2.5:
            why_y = cur_y + 2.5

        draw_hline(inner_x, why_y - 3.8, inner_w, RULE, thickness=1)
        draw_text(why_prefix, inner_x, why_y, why_sz, RED, weight=1.2, spacing=0.32)
        if first_line:
            draw_text(first_line, inner_x + prefix_w, why_y, why_sz, GREY, weight=1.0)
        for li, ln in enumerate(rest_lines):
            draw_text(ln, inner_x, why_y + (li + 1) * (why_sz + why_gap), why_sz, GREY, weight=1.0)

    # Key numbers line in bold-ish navy small text
    if kn_lines:
        draw_hline(inner_x, kn_y - 3.8, inner_w, RULE, thickness=1)
        for li, ln in enumerate(kn_lines):
            draw_text(ln, inner_x, kn_y + li * (kn_sz + kn_gap), kn_sz, INK, weight=1.2, spacing=0.05)

    # Source line in grey small caps
    draw_label(src_text, inner_x, src_y + 0.8, src_sz, GREY, weight=1.05, spacing=0.38)


SMALL_REGION_SHORT = {
    "MIDDLE EAST": "MID. EAST",
    "NORTH AMERICA": "N. AMERICA",
    "SOUTH AMERICA": "S. AMERICA",
}

# Word-trimmed summaries for compact 2x5 grid cards (strictly trimmed from STORIES;
# all figures and meaning unchanged). Falls back to keynums if a summary exceeds 2 lines.
SMALL_CARD_SUMMARIES = {
    4: "Rotation offer in Herzliya; Likud given 24h; mandate ends 6 Dec.",
    5: "Yes ~55%; arms to 36 partners (not Ukraine); fireworks ban passes.",
    6: "Local vote moved up: 29 polling places shifted, 368 in risk zones.",
    7: "Seven wounded in Kyiv; Krasnodar refinery hit; 48 Patriots sought.",
    8: "Strike killed two MSF guards in Gaza City; MSF war toll hits 17.",
    9: "About 17.6M flew 24–30 Nov; Pacific storm brings rain and snow.",
    10: "Jess Wilson, 36, set to be premier; Labor ~18%, One Nation ~21%.",
    11: "Biggest animated opening ever; ~$156M in five days in N. America.",
    12: "10th win of 2026, 31.4s clear; debris cost Russell; Piastri 3rd.",
    13: "Alcaraz levelled; Granollers & Martinez won doubles; 7th title.",
}


def draw_section_header(title, y_top):
    """Draw a left-aligned tiny-caps section header with a horizontal rule to the right."""
    sz = 7.6
    sp = 0.7
    # Small red editorial marker square on the left
    fill_rect(MARGIN, y_top + 1.0, 5, 5.5, RED)
    tx = MARGIN + 9
    tw = draw_label(title, tx, y_top, sz, INK, weight=1.2, spacing=sp)
    rule_x = tx + tw + 8
    rule_w = (MARGIN + CONTENT_W) - rule_x
    if rule_w > 10:
        draw_hline(rule_x, y_top + sz * 0.5, rule_w, RULE, thickness=1)
    return y_top + 11


def draw_small_story_card(story, x, y, w, h):
    """Draw a compact 2x5 grid card (stories 4-13) with data panel and metadata.

    Returns True if keynums was used instead of summary.
    """
    fill_rect(x, y, w, h, CARD)
    stroke_rect(x, y, w, h, RULE, thickness=1)

    pad_x = 5
    inner_x = x + pad_x
    inner_w = w - pad_x * 2
    reg_col = REGION_COLORS.get(story["region"], INK)
    chip_label = story["chip"]
    chip_col = CHIP_COLORS[chip_label]

    # --- Row 1: region-coloured number square + REGION · FIELD + dot & chip word ---
    row1_y = y + 2.2
    num_str = str(story["n"])
    sq_w = 12 if len(num_str) >= 2 else 10
    sq_h = 8.8
    filled_circle(inner_x + sq_w * 0.5, row1_y + sq_h * 0.5, 4.9, RED)
    draw_centered_text(num_str, inner_x + sq_w * 0.5, row1_y + sq_h * 0.5 - 3.3, 6.6, WHITE, weight=1.25, spacing=0.1)

    # Top-right chip: small coloured dot + tiny uppercase word
    chip_sz = 6.6
    chip_sp = 0.22
    chip_tw = text_width(chip_label, chip_sz, spacing=chip_sp)
    dot_r = 1.9
    chip_total_w = dot_r * 2 + 2.3 + chip_tw
    chip_x = x + w - pad_x - chip_total_w
    filled_circle(chip_x + dot_r, row1_y + sq_h * 0.5, dot_r, chip_col)
    draw_text(chip_label, chip_x + dot_r * 2 + 2.3, row1_y + 1.1, chip_sz, chip_col, weight=1.2, spacing=chip_sp)

    # Region · Field tag (abbreviate long region names only if needed to preserve gap)
    tag_x = inner_x + sq_w + 3.5
    avail_tag_w = (chip_x - 6.0) - tag_x
    tag_sz = 6.6
    tag_sp = 0.22
    full_tag = f"{story['region']} · {story['field']}"
    if text_width(full_tag, tag_sz, spacing=tag_sp) <= avail_tag_w:
        tag_text = full_tag
    else:
        short_reg = SMALL_REGION_SHORT.get(story["region"], story["region"])
        tag_text = f"{short_reg} · {story['field']}"
    draw_text(tag_text, tag_x, row1_y + 1.1, tag_sz, reg_col, weight=1.15, spacing=tag_sp)

    # --- Row 2: Headline (navy serif, sentence case, up to 2 lines) ---
    hl_slot_y = y + 11.2
    hl_slot_h = 20.8
    hl_sz = 9.8
    hl_sp = 0.0
    hl_lines = wrap_text(story["headline"], inner_w, hl_sz, spacing=hl_sp)
    if len(hl_lines) > 2:
        for cand_sz, cand_sp in ((9.4, 0.0), (9.0, -0.05), (8.6, -0.08), (8.4, 0.0)):
            cand_lines = wrap_text(story["headline"], inner_w, cand_sz, spacing=cand_sp)
            if len(cand_lines) <= 2:
                hl_sz, hl_sp, hl_lines = cand_sz, cand_sp, cand_lines
                break
    hl_gap = 1.0
    hl_total_h = len(hl_lines) * hl_sz + max(0, len(hl_lines) - 1) * hl_gap
    hl_draw_y = hl_slot_y + max(0.0, (hl_slot_h - hl_total_h) * 0.45)
    for li, ln in enumerate(hl_lines[:2]):
        draw_text(ln, inner_x, hl_draw_y + li * (hl_sz + hl_gap), hl_sz, INK, weight=1.22, spacing=hl_sp)

    # --- Row 3: Compact DATA PANEL strip (30px tall, aligned across row) ---
    panel_y = y + 34.5
    panel_h = 30.0
    if story.get("panel"):
        draw_story_panel(story["panel"], inner_x, panel_y, inner_w, panel_h)

    # --- Row 4: Short summary line(s) or keynums fallback ---
    body_y = panel_y + panel_h + 1.8
    src_y = y + h - 8.2
    body_max_h = (src_y - 1.8) - body_y
    trimmed = SMALL_CARD_SUMMARIES.get(story["n"], "")
    used_keynums = False
    body_sz = 7.7
    body_gap = 1.1
    body_lines = wrap_text(trimmed, inner_w, body_sz) if trimmed else []
    body_h = len(body_lines) * body_sz + max(0, len(body_lines) - 1) * body_gap

    if not body_lines or len(body_lines) > 2 or body_h > body_max_h + 0.5:
        used_keynums = True
        body_lines = wrap_text(story["keynums"], inner_w, body_sz)
        body_color = INK
        body_weight = 1.15
    else:
        body_color = INK
        body_weight = 0.98

    if len(body_lines) == 1:
        one_sz = 8.4
        if text_width(body_lines[0], one_sz) <= inner_w:
            draw_text(body_lines[0], inner_x, body_y + max(0.0, (body_max_h - one_sz) * 0.4), one_sz, body_color, weight=body_weight)
        else:
            draw_text(body_lines[0], inner_x, body_y + max(0.0, (body_max_h - body_sz) * 0.4), body_sz, body_color, weight=body_weight)
    else:
        for li, ln in enumerate(body_lines[:2]):
            draw_text(ln, inner_x, body_y + li * (body_sz + body_gap), body_sz, body_color, weight=body_weight)

    # --- Row 5: SOURCE line in tiny grey caps ---
    src_text = f"SOURCE: {story['source'].upper()}"
    draw_text(src_text, inner_x, src_y, 6.5, GREY, weight=1.05, spacing=0.2)

    return used_keynums


def draw_story_grid(stories, y_top):
    """Draw the 2x5 grid of illustrated small cards for stories 4-13.

    Returns (y_bottom, list_of_story_numbers_using_keynums).
    """
    col_gap = 7
    row_gap = 5
    card_w = (CONTENT_W - col_gap * 4) // 5  # 188px (5*188 + 4*7 = 968px exact)
    card_h = 94

    keynums_used = []
    for idx, story in enumerate(stories[:10]):
        row = idx // 5
        col = idx % 5
        cx = MARGIN + col * (card_w + col_gap)
        cy = y_top + row * (card_h + row_gap)
        if draw_small_story_card(story, cx, cy, card_w, card_h):
            keynums_used.append(story["n"])

    y_bot = y_top + 2 * card_h + row_gap
    return y_bot, keynums_used


def draw_day_in_numbers(x, y, w, h):
    """Draw dark navy THE DAY IN NUMBERS panel with 6 stacked big-numeral facts."""
    fill_rect(x, y, w, h, INK)

    pad_x = 12
    inner_x = x + pad_x
    inner_w = w - pad_x * 2

    # Panel title
    draw_label("THE DAY IN NUMBERS", inner_x, y + 7, 9.2, GOLD, weight=1.25, spacing=0.85)
    draw_hline(inner_x, y + 19, inner_w, NAVY_RULE, thickness=1)

    # Distribute 6 number blocks evenly in remaining height
    top_y = y + 23
    bot_y = y + h - 4
    slot_h = (bot_y - top_y) / len(DAY_IN_NUMBERS)

    for idx, (num, caption) in enumerate(DAY_IN_NUMBERS):
        sy = top_y + idx * slot_h
        draw_text(num, inner_x, sy + 1.5, 19.0, CREAM, weight=1.35, spacing=0.35)
        draw_para(caption, inner_x, sy + 23.0, inner_w, size=7.8, color=MUTED_CREAM, line_gap=1.6, weight=1.0)
        if idx + 1 < len(DAY_IN_NUMBERS):
            draw_hline(inner_x, sy + slot_h - 3.0, inner_w, NAVY_RULE, thickness=1)


def _draw_brief_line(text, x, y, size, spacing=0.0):
    """Draw one brief line, rendering any trailing ' — Source' in muted GREY."""
    sep = " — "
    if sep in text:
        body, src = text.rsplit(sep, 1)
        bw = draw_text(body, x, y, size, INK, weight=0.98, spacing=spacing)
        draw_text(sep + src, x + bw, y, size, GREY, weight=0.98, spacing=spacing)
    elif text.startswith("— "):
        draw_text(text, x, y, size, GREY, weight=0.98, spacing=spacing)
    else:
        draw_text(text, x, y, size, INK, weight=0.98, spacing=spacing)


def _wrap_brief_text(text, max_width, size, spacing=0.0):
    """Wrap brief text, preferring a clean break before '— Source' if 2 lines are needed."""
    if text_width(text, size, spacing=spacing) <= max_width:
        return [text]
    sep = " — "
    if sep in text:
        body, src = text.rsplit(sep, 1)
        src_line = "— " + src
        if (
            text_width(body, size, spacing=spacing) <= max_width
            and text_width(src_line, size, spacing=spacing) <= max_width
        ):
            return [body, src_line]
    return wrap_text(text, max_width, size, spacing=spacing)


def draw_briefs_section(x, y_top, width):
    """Draw ALSO ON SUNDAY — THE BRIEFS in two columns (14-26 left, 27-38 right).

    Returns (y_bottom, list_of_wrapped_brief_numbers).
    """
    # Section header: tiny caps on left, rule in middle, small grey note on right
    hdr_sz = 7.4
    hdr_sp = 0.65
    fill_rect(x, y_top + 1.0, 5, 5.2, RED)
    title_x = x + 9
    title_w = draw_label("ALSO ON SUNDAY — THE BRIEFS", title_x, y_top, hdr_sz, INK, weight=1.2, spacing=hdr_sp)

    note_txt = "numbered 14-38 · one line each · source on every item"
    note_sz = 7.0
    note_sp = 0.06
    note_w = text_width(note_txt, note_sz, spacing=note_sp)
    note_x = x + width - note_w
    draw_text(note_txt, note_x, y_top + 0.4, note_sz, GREY, weight=1.0, spacing=note_sp)

    rule_x = title_x + title_w + 8
    rule_w = (note_x - 8) - rule_x
    if rule_w > 6:
        draw_hline(rule_x, y_top + hdr_sz * 0.5, rule_w, RULE, thickness=1)

    # Two columns: items 14-26 down col 1, items 27-38 down col 2
    col_gap = 14
    col_w = (width - col_gap) * 0.5  # 317px when width=648
    body_y0 = y_top + 12.5

    brief_sz = 7.2       # ~9.0px full em height (cap-to-descender)
    brief_sp = -0.04
    line_step = 9.4      # clean line height keeping wrapped briefs above DATE CHECK
    wrap_step = 9.0      # full em height for wrapped continuation lines
    item_gap = 0.8       # clean breathing room between items

    col1_items = [b for b in BRIEFS if b[0] <= 26]
    col2_items = [b for b in BRIEFS if b[0] >= 27]
    wrapped_nums = []
    col_bottoms = []

    for col_idx, items in enumerate((col1_items, col2_items)):
        cx = x + col_idx * (col_w + col_gap)
        cy = body_y0
        for num, text in items:
            prefix = f"{num}. "
            prefix_w = text_width(prefix, brief_sz, spacing=brief_sp)
            lines = _wrap_brief_text(text, col_w - prefix_w, brief_sz, spacing=brief_sp)
            if len(lines) > 1:
                wrapped_nums.append(num)

            draw_text(prefix, cx, cy, brief_sz, INK, weight=1.35, spacing=brief_sp)
            _draw_brief_line(lines[0], cx + prefix_w, cy, brief_sz, spacing=brief_sp)

            if len(lines) == 1:
                cy += line_step + item_gap
            else:
                for li, ln in enumerate(lines[1:], start=1):
                    _draw_brief_line(ln, cx + prefix_w, cy + li * wrap_step, brief_sz, spacing=brief_sp)
                cy += (len(lines) - 1) * wrap_step + line_step + item_gap

        col_bottoms.append(cy)

    y_bot = max(col_bottoms) if col_bottoms else body_y0
    # Subtle vertical divider rule between the two briefs columns
    div_x = x + col_w + col_gap * 0.5
    draw_vline(div_x, body_y0, y_bot - body_y0 - 2, RULE, thickness=1)

    return y_bot, wrapped_nums


# =============================================================================
# 9. WORLD MAP PANEL (PART B), DATE CHECK BOX (PART C), FOOTER (PART D)
# =============================================================================

# 108 columns x 54 rows equirectangular world land mask ('#' = land, '.' = ocean)
WORLD_MAP_GRID = [
    "............................................................................................................",
    "............................................................................................................",
    "...............................#.......########.............................................................",
    "...........................#####....############............................................................",
    ".....................................###########..................................######....................",
    "...................####......##.......##########..........................######################............",
    ".....#####################....####....########.............#####.....#####################################..",
    "....#######################....####...#####....###.......##################################################.",
    "....#######################....#........##.............#####.############################################...",
    ".....###.....#############.....####.................##...##..####################################....##.....",
    "...............##############..#####...............###..#...####################################.....#......",
    "................#####################..............#############################################.....#......",
    ".................###################.................###########################################............",
    ".................#################...................##########..##############################.#...........",
    ".................################..................####...####..#.###########################...#...........",
    ".................###############...................###......#.############################..#..##...........",
    "..................#############.....................#####........#########################..####............",
    "...................###########.....................#######......##########################...#..............",
    "....................######...#.....................#############.####.####################..................",
    ".....................####.........................##############.####..###################.................",
    "......................###...####.................################.######...#####..######..#.................",
    ".......................#####.....................################..####.....###...####....#.................",
    "..........................###....................#################.##.......##.....####...#.................",
    "............................###.#................###################.........#.....#.#....##................",
    ".............................#######..............###################.........#...........##................",
    "...............................#######..................############..............#.#...##..................",
    "..............................#########..................##########................#...#####................",
    "..............................##########.................#########.................##..####..###............",
    "..............................#############...............########..................#.....#...####..........",
    "..............................#############...............########....................##........###.........",
    "...............................############...............########..........................................",
    "................................##########................########.##........................##.#...........",
    ".................................#########................#######..##.....................########..........",
    ".................................#########................######...##...................###########.........",
    ".................................#######..................######...#....................############........",
    ".................................######....................####.........................############........",
    "................................#######....................####.........................############........",
    "................................######.........................................................####.......#.",
    "................................####.............................................................#........#.",
    "................................###..............................................................##......##.",
    "................................##......................................................................##..",
    "................................##..........................................................................",
    "................................##..........................................................................",
    "................................##..........................................................................",
    "............................................................................................................",
    "............................................................................................................",
    "............................................................................................................",
    ".................................###........................................................................",
    ".............................#########.....................#########################################........",
    "........................################......###########################################################...",
    "############################################################################################################",
    "############################################################################################################",
    "############################################################################################################",
    "............................................................................................................",
]

# Featured story pins: (story_n, lon, lat, region, nudge_dx_px, nudge_dy_px)
MAP_FEATURED_PINS = [
    (1, -3.7, 40.4, "EUROPE", -6.5, 4.5),          # Madrid (nudged SW clear of 5/13)
    (2, 96.0, 21.9, "ASIA", 0.0, 0.0),             # Myanmar
    (3, 56.3, 26.5, "MIDDLE EAST", 6.5, -5.0),     # Hormuz (nudged NE clear of 12)
    (4, 34.8, 31.5, "MIDDLE EAST", 5.8, -5.0),     # Israel (nudged NE clear of 8 and 7)
    (5, 7.4, 46.9, "EUROPE", -3.5, -7.5),          # Bern (nudged NW clear of 1/13)
    (6, -78.6, -1.8, "SOUTH AMERICA", 0.0, 0.0),   # Ecuador
    (7, 30.5, 50.4, "EUROPE", 0.0, -3.0),          # Kyiv (nudged slightly N clear of 4)
    (8, 34.3, 31.4, "MIDDLE EAST", -5.0, 7.0),     # Gaza (nudged SW clear of 4/13)
    (9, -77.0, 38.9, "NORTH AMERICA", 0.0, 0.0),   # Washington DC
    (10, 145.0, -37.8, "OCEANIA", 0.0, 0.0),       # Melbourne
    (11, -118.2, 34.0, "NORTH AMERICA", 0.0, 0.0), # Los Angeles
    (12, 51.5, 25.4, "MIDDLE EAST", -2.5, 9.0),    # Lusail, Qatar (nudged S clear of 3)
    (13, 11.3, 44.5, "EUROPE", 2.5, 5.5),          # Bologna (nudged SE clear of 1/5)
]

# Brief location dots: (lon, lat, region)
MAP_BRIEF_DOTS = [
    (16.4, 48.2, "EUROPE"),        # Vienna
    (46.7, 24.6, "MIDDLE EAST"),   # Riyadh
    (121.0, 14.6, "ASIA"),         # Manila
    (127.0, 37.6, "ASIA"),         # Seoul
    (116.4, 39.9, "ASIA"),         # Beijing
    (-0.1, 51.5, "EUROPE"),        # London
    (77.2, 28.6, "ASIA"),          # Delhi
    (139.7, 35.7, "ASIA"),         # Tokyo
    (127.8, 26.3, "ASIA"),         # Okinawa
    (-46.6, -23.5, "SOUTH AMERICA"), # São Paulo
    (32.5, 15.6, "AFRICA"),        # Khartoum
    (85.3, 23.6, "ASIA"),          # Jharkhand
    (12.45, 41.9, "EUROPE"),       # Vatican
    (151.2, -33.9, "OCEANIA"),     # Sydney
    (131.4, 31.9, "ASIA"),         # Miyazaki
    (100.5, 13.8, "ASIA"),         # Bangkok
    (7.5, 9.1, "AFRICA"),          # Abuja
    (15.3, -4.3, "AFRICA"),        # Kinshasa
    (28.0, -26.2, "AFRICA"),       # Johannesburg
    (6.1, 46.2, "EUROPE"),         # Geneva
    (-3.0, 53.4, "EUROPE"),        # Liverpool
    (78.4, 21.1, "ASIA"),          # central India
]

DATE_CHECK_ITEMS = [
    "Taiwan local elections & nuclear vote — Sat 28 Nov",
    "Albania student protests turn violent — Sat 28 Nov",
    "Honduras bus crash, 9 dead — Sat 28 Nov",
    "OpenAI countersues Apple — filed Fri 27 Nov",
    "Falklands oil ruling against Argentina — Sat 28 Nov",
    "School blast in Kunar, Afghanistan — 28 Nov",
    "Kamchatka M6.7 quake; Mayon erupts — 28 Nov",
    "S&P turns France outlook negative — Fri 27 Nov",
    "Germany's €556bn budget passes — Fri 27 Nov",
    "Kabayel stops Hysa in title fight — Sat 28 Nov",
    "COP31 talks collapse in Antalya — 22 Nov",
]


def draw_world_map_panel(x, y, w, h):
    """Draw the WHERE IT HAPPENED dot-matrix world map panel with pins and legend."""
    # Panel outline on PAPER so ocean stays paper
    fill_rect(x, y, w, h, PAPER)
    stroke_rect(x, y, w, h, RULE, thickness=1)

    pad_x = 6
    inner_x = x + pad_x
    inner_w = w - pad_x * 2

    # Header inside panel: "WHERE IT HAPPENED" tiny caps + rule
    hdr_y = y + 4.0
    hdr_sz = 7.0
    fill_rect(inner_x, hdr_y + 0.9, 4.5, 4.8, RED)
    tw = draw_label("WHERE IT HAPPENED", inner_x + 7.5, hdr_y, hdr_sz, INK, weight=1.2, spacing=0.55)
    rule_x = inner_x + 7.5 + tw + 6
    rule_w = (inner_x + inner_w) - rule_x
    if rule_w > 4:
        draw_hline(rule_x, hdr_y + hdr_sz * 0.5, rule_w, RULE, thickness=1)

    # Reserve bottom space for 2-row 8-region legend
    legend_h = 21.0
    legend_y = y + h - legend_h
    draw_hline(inner_x, legend_y - 2.0, inner_w, RULE, thickness=1)

    # Equirectangular map viewport inside remaining space
    map_top = hdr_y + 10.5
    map_bot = legend_y - 4.0
    avail_h = map_bot - map_top
    avail_w = float(inner_w)
    # Maintain near-2:1 equirectangular aspect ratio cleanly centered in viewport
    if avail_w / max(1.0, avail_h) > 2.08:
        map_h = avail_h
        map_w = min(avail_w, map_h * 2.04)
    else:
        map_w = avail_w
        map_h = min(avail_h, map_w * 0.5)
    map_x = inner_x + (avail_w - map_w) * 0.5
    map_y = map_top + (avail_h - map_h) * 0.5

    # Subtle equator & prime-meridian hairlines in very faint rule tone
    grid_tone = (228, 222, 209)
    draw_hline(map_x, map_y + map_h * 0.5, map_w, grid_tone, thickness=1)
    draw_vline(map_x + map_w * 0.5, map_y, map_h, grid_tone, thickness=1)

    # 1. Dot-matrix world land cells in PALE_NAVY
    rows = len(WORLD_MAP_GRID)
    cols = len(WORLD_MAP_GRID[0])
    cell_w = map_w / cols
    cell_h = map_h / rows
    dot_r = min(cell_w, cell_h) * 0.36
    for r, row_str in enumerate(WORLD_MAP_GRID):
        cy = map_y + (r + 0.5) * cell_h
        for c, ch in enumerate(row_str):
            if ch == "#":
                cx = map_x + (c + 0.5) * cell_w
                filled_circle(cx, cy, dot_r, PALE_NAVY)

    def _project(lon, lat):
        px = map_x + ((lon + 180.0) / 360.0) * map_w
        py = map_y + ((90.0 - lat) / 180.0) * map_h
        return px, py

    # 2. Small dots (no number, region colour, ~3px) for the 22 brief locations
    for lon, lat, reg in MAP_BRIEF_DOTS:
        bx, by = _project(lon, lat)
        col = REGION_COLORS[reg]
        filled_circle(bx, by, 2.0, PAPER)
        filled_circle(bx, by, 1.5, col)

    # 3. Thin leader lines + true-location anchor dots for nudged featured pins
    pin_coords = []
    for n, lon, lat, reg, ndx, ndy in MAP_FEATURED_PINS:
        tx, ty = _project(lon, lat)
        px = max(map_x + 5.5, min(map_x + map_w - 5.5, tx + ndx))
        py = max(map_y + 5.5, min(map_y + map_h - 5.5, ty + ndy))
        col = REGION_COLORS[reg]
        pin_coords.append((n, tx, ty, px, py, col, ndx != 0.0 or ndy != 0.0))
        if ndx != 0.0 or ndy != 0.0:
            draw_line(tx, ty, px, py, col, thickness=0.85)
            filled_circle(tx, ty, 1.5, col)

    # 4. Numbered pins for the 13 featured stories (region colour circle + white number)
    for n, _tx, _ty, px, py, col, _nudged in pin_coords:
        s = str(n)
        is_two = len(s) >= 2
        r = 5.4 if is_two else 4.8
        filled_circle(px, py, r + 0.85, PAPER)
        filled_circle(px, py, r, col)
        num_sz = 5.4 if is_two else 5.8
        num_sp = -0.25 if is_two else 0.0
        draw_centered_text(s, px, py - num_sz * 0.52, num_sz, WHITE, weight=1.35, spacing=num_sp)

    # 5. Legend under the map inside the panel: 2 rows of 4 regions
    legend_rows = [
        ["EUROPE", "ASIA", "MIDDLE EAST", "AFRICA"],
        ["NORTH AMERICA", "SOUTH AMERICA", "OCEANIA", "GLOBAL"],
    ]
    leg_sz = 5.4
    leg_sp = 0.14
    dot_rad = 2.2
    for row_idx, r_names in enumerate(legend_rows):
        ry = legend_y + 2.0 + row_idx * 9.0
        widths = [dot_rad * 2 + 2.8 + text_width(rn, leg_sz, spacing=leg_sp) for rn in r_names]
        total_w = sum(widths)
        gap = (inner_w - total_w) / (len(r_names) - 1)
        lx = float(inner_x)
        for rn, iw in zip(r_names, widths):
            col = REGION_COLORS[rn]
            filled_circle(lx + dot_rad, ry + leg_sz * 0.48, dot_rad, col)
            draw_text(rn, lx + dot_rad * 2 + 2.8, ry, leg_sz, INK, weight=1.08, spacing=leg_sp)
            lx += iw + gap


def draw_date_check_box(x, y, w, h):
    """Draw the full-width DATE CHECK box below briefs + world map."""
    fill_rect(x, y, w, h, CARD)
    stroke_rect(x, y, w, h, RULE, thickness=1)

    pad_x = 8
    inner_x = x + pad_x
    inner_w = w - pad_x * 2

    # Top line: "DATE CHECK" in red caps + grey explanation
    top_y = y + 4.8
    top_sz = 7.3
    dc_w = draw_label("DATE CHECK", inner_x, top_y, top_sz, RED, weight=1.25, spacing=0.5)
    intro = "Only stories that happened, or were first reported, on Sunday 29 November 2026 (UTC) are on this page. Deliberately left out:"
    draw_text(intro, inner_x + dc_w + 6, top_y, top_sz, GREY, weight=1.0, spacing=0.04)

    # Three columns of left-out items (4, 4, 3 items)
    col_gap = 14
    col_w = (inner_w - col_gap * 2) / 3.0
    items_y0 = top_y + 11.8
    item_sz = 7.1
    bot_y = y + h - 11.2
    row_step = min(11.4, (bot_y - 4.0 - items_y0) / 4.0)
    cols_data = [DATE_CHECK_ITEMS[0:4], DATE_CHECK_ITEMS[4:8], DATE_CHECK_ITEMS[8:11]]
    for ci, col_items in enumerate(cols_data):
        cx = inner_x + ci * (col_w + col_gap)
        for ri, item in enumerate(col_items):
            iy = items_y0 + ri * row_step
            # Small muted bullet + item text (date suffix after ' — ' in GREY)
            filled_circle(cx + 1.5, iy + item_sz * 0.5, 1.1, RULE)
            tx = cx + 5.5
            if " — " in item:
                head, dt = item.rsplit(" — ", 1)
                hw = draw_text(head, tx, iy, item_sz, INK, weight=0.98)
                draw_text(" — " + dt, tx + hw, iy, item_sz, GREY, weight=0.98)
            else:
                draw_text(item, tx, iy, item_sz, INK, weight=0.98)

    # Subtle hairline + bottom STILL TO COME line
    draw_hline(inner_x, bot_y - 3.2, inner_w, RULE, thickness=1)
    stc_sz = 7.1
    stc_w = draw_label("STILL TO COME:", inner_x, bot_y, stc_sz, INK, weight=1.25, spacing=0.35)
    stc_body = (
        "Spain's definitive count, incl. votes from abroad, Dec 4-7 · "
        "ICC hearing on Rodrigo Duterte opens Monday 30 Nov · "
        "Thailand's chemical export ban order lands Monday · "
        "Sunday's NFL slate in the United States"
    )
    draw_text(stc_body, inner_x + stc_w + 4.5, bot_y, stc_sz, GREY, weight=1.0, spacing=0.02)


def draw_footer():
    """Draw the HOW SURE key line, bottom rule, and left/right attribution lines."""
    # Line 1: HOW SURE legend in tiny caps / colour-coded chips above bottom rule
    key_y = H - 30
    key_sz = 6.6
    key_sp = 0.25
    segments = [
        ("HOW SURE — ", INK, 1.2),
        ("OFFICIAL:", OFFICIAL, 1.25),
        (" from the source itself · ", GREY, 1.0),
        ("CONFIRMED:", CONFIRMED, 1.25),
        (" two or more independent reports · ", GREY, 1.0),
        ("REPORTED:", REPORTED, 1.25),
        (" one named source · ", GREY, 1.0),
        ("CLAIM:", CLAIM, 1.25),
        (" asserted, not independently verified", GREY, 1.0),
    ]
    total_w = sum(text_width(txt, key_sz, spacing=key_sp if col != GREY else 0.08) for txt, col, _ in segments)
    kx = MARGIN + (CONTENT_W - total_w) * 0.5
    for txt, col, wt in segments:
        sp = key_sp if col != GREY else 0.08
        kx += draw_text(txt, kx, key_y, key_sz, col, weight=wt, spacing=sp)

    # Bottom horizontal rule
    rule_y = H - 20
    draw_hline(MARGIN, rule_y, CONTENT_W, RULE, thickness=1)

    # Line 2: left/right attribution
    foot_y = H - 14
    foot_sz = 7.6
    left_txt = "Illustrations are drawings, not photographs."
    right_txt = "Compiled from wire reports filed Sunday 29 November 2026 (UTC)."
    draw_text(left_txt, MARGIN, foot_y, foot_sz, GREY, weight=1.0)
    rw = text_width(right_txt, foot_sz)
    draw_text(right_txt, MARGIN + CONTENT_W - rw, foot_y, foot_sz, GREY, weight=1.0)


def main():
    clear_canvas(PAPER)

    # 1-5: Masthead (kicker, paper name, double rule, date headline, sub-deck)
    y = draw_masthead()

    # 6: Region tally strip
    y = draw_region_tally(y + 2)

    # 7: SUNDAY IN UTC timeline strip
    y = draw_timeline(y + 2)

    # 8: FEATURED ROW — 4 equal columns across 968px (236px each + 8px gutters)
    feat_y = y + 6
    gutter = 8
    col_w = (CONTENT_W - gutter * 3) // 4  # 236px
    feat_h = 306

    for idx in range(3):
        cx = MARGIN + idx * (col_w + gutter)
        draw_story_card(STORIES[idx], cx, feat_y, col_w, feat_h, featured=True)

    # 4th column: THE DAY IN NUMBERS dark navy panel
    nums_x = MARGIN + 3 * (col_w + gutter)
    draw_day_in_numbers(nums_x, feat_y, col_w, feat_h)

    # 9: Section header + 2x5 grid of illustrated cards for stories 4-13
    sec_y = feat_y + feat_h + 5
    grid_y = draw_section_header(
        "AROUND THE WORLD — TEN MORE STORIES WITH THE NUMBERS INSIDE",
        sec_y,
    ) + 1
    grid_bot, _keynums_used = draw_story_grid(STORIES[3:13], grid_y)

    # 10: Bottom zone — BRIEFS on left (648px) + WORLD MAP PANEL on right (304px)
    briefs_y = grid_bot + 6
    briefs_w = 648
    briefs_bot, _wrapped_briefs = draw_briefs_section(MARGIN, briefs_y, briefs_w)
    row_h = max(182.0, briefs_bot - briefs_y)

    map_gap = 16
    map_x = MARGIN + briefs_w + map_gap
    map_w = CONTENT_W - briefs_w - map_gap  # 304px
    draw_world_map_panel(map_x, briefs_y, map_w, row_h)

    # 11: DATE CHECK box (full width, between briefs+map and footer)
    dc_y = briefs_y + row_h + 6
    footer_top = H - 34
    dc_h = max(62.0, footer_top - dc_y - 5.0)
    draw_date_check_box(MARGIN, dc_y, CONTENT_W, dc_h)

    # 12: Bottom footer (HOW SURE key + rule + attribution)
    draw_footer()

    out_path = resolve_output_path()
    save_png(out_path)


if __name__ == "__main__":
    main()
