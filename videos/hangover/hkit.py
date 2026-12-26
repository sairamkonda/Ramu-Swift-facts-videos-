"""Drawing kit for the hangover reel (cairo + numpy; heavy pieces cached as sprites).

A night-lab look: deep indigo backgrounds with a faint grid and floating particles; an x-ray body; the liver and
the kidneys; immune cells; a blood-alcohol vial; a night-to-morning sky and clock; the sleep graph; a blister strip;
a generic breath tester; rubber stamps (అబద్ధం / నిజం); a lab flask with congener molecules; Noto emoji icons
(Apache 2.0, assets/icons). No drink glasses, bottles, pouring or cheers anywhere.
"""
import io
import math
import sys
from functools import lru_cache
from pathlib import Path

import cairocffi as cairo
import cairosvg
import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "supermoon"))
import gfx as g  # noqa: E402
import cine as cn  # noqa: E402
from gfx import W, H, blit, clamp, ease, ease_out, lerp  # noqa: E402

WHITE = (255, 255, 255)
CREAM = (255, 240, 214)
GOLD = (255, 200, 90)
AMBER = (255, 160, 60)
CORAL = (255, 120, 96)
RED = (255, 64, 72)
ROSE = (255, 110, 150)
TEAL = (60, 226, 190)
CYAN = (90, 210, 255)
ICE = (170, 220, 255)
VIOLET = (160, 120, 255)
LIME = (150, 236, 110)
INK = (8, 8, 18)
LIVER = (150, 52, 50)
LIVER_L = (205, 92, 80)
KIDNEY = (170, 70, 76)


def rgb(col, a=1.0):
    return (col[0] / 255, col[1] / 255, col[2] / 255, a)


def set_c(c, col, a=1.0):
    c.set_source_rgba(*rgb(col, a))


def mix(a, b, u):
    return tuple(int(round(a[i] + (b[i] - a[i]) * u)) for i in range(3))


def rr(c, x, y, w, h, r):
    g.rounded_rect(c, x, y, w, h, r)


@lru_cache(maxsize=None)
def icon(name, size):
    png = cairosvg.svg2png(url=str(HERE / "assets" / "icons" / f"{name}.svg"), output_width=int(size),
                           output_height=int(size))
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    return g.pil_to_surface(g.soft_shadow(im, max(4, int(size * 0.06)), 0.5, int(size * 0.04)))


# ------------------------------------------------------------------------------------------- backgrounds ---
BGS = {   # top, bottom, glow
    "lab": ((10, 12, 34), (4, 6, 16), (40, 70, 140)),
    "night": ((6, 8, 26), (14, 10, 40), (70, 50, 140)),
    "warm": ((34, 12, 14), (10, 4, 8), (150, 50, 50)),
    "teal": ((4, 26, 34), (2, 8, 14), (20, 120, 120)),
    "alarm": ((40, 6, 10), (8, 2, 6), (200, 30, 40)),
    "violet": ((24, 10, 44), (6, 4, 16), (110, 60, 190)),
}


@lru_cache(maxsize=None)
def bg_surface(kind):
    top, bot, glow = BGS[kind]
    s, c = g.new_surface(W, H)
    gr = cairo.LinearGradient(0, 0, 0, H)
    gr.add_color_stop_rgb(0, *rgb(top)[:3])
    gr.add_color_stop_rgb(1, *rgb(bot)[:3])
    c.set_source(gr)
    c.paint()
    gr = cairo.RadialGradient(540, 760, 0, 540, 760, 900)
    gr.add_color_stop_rgba(0, *rgb(glow, 0.55))
    gr.add_color_stop_rgba(1, *rgb(glow, 0.0))
    c.set_source(gr)
    c.paint()
    set_c(c, WHITE, 0.035)
    c.set_line_width(1.5)
    for x in range(0, W + 1, 60):
        c.move_to(x, 0)
        c.line_to(x, H)
    for y in range(0, H + 1, 60):
        c.move_to(0, y)
        c.line_to(W, y)
    c.stroke()
    return s


def bg(c, kind, t, particles=0.6, col=None):
    c.set_source_surface(bg_surface(kind), 0, 0)
    c.paint()
    if particles > 0:
        r = np.random.default_rng(5)
        n = 34
        xs, ys, sp, rad = r.uniform(0, W, n), r.uniform(0, H, n), r.uniform(10, 40, n), r.uniform(2, 6, n)
        dot_col = col or BGS[kind][2]
        for j in range(n):
            y = (ys[j] - t * sp[j]) % (H + 40) - 20
            x = xs[j] + 20 * math.sin(t * 0.6 + j)
            cn.add_blit(c, g.soft_dot(int(rad[j] * 2), mix(dot_col, WHITE, 0.5)), x, y, 1.0,
                        particles * (0.3 + 0.5 * (j % 3) / 2))


# ----------------------------------------------------------------------------------------------- stamps ---
@lru_cache(maxsize=None)
def stamp(text, col=RED, size=96, rot=-0.12):
    tx = g.text_pil(((text, col),), size, "k", 0, False, "Ramabhadra-Regular.ttf")
    pad = int(size * 0.35)
    w, h = tx.width + 2 * pad, tx.height + 2 * pad
    s, c = g.new_surface(w + 40, h + 40)
    rr(c, 20, 20, w, h, 22)
    set_c(c, col)
    c.set_line_width(10)
    c.stroke()
    rr(c, 34, 34, w - 28, h - 28, 14)
    c.set_line_width(3)
    c.stroke()
    im = g.surface_to_pil(s)
    im.alpha_composite(tx, (20 + pad, 20 + pad))
    # worn ink
    a = np.asarray(im).copy()
    rng = np.random.default_rng(len(text))
    holes = rng.random(a.shape[:2]) < 0.06
    a[..., 3] = np.where(holes, (a[..., 3] * 0.35).astype(np.uint8), a[..., 3])
    im = Image.fromarray(a).rotate(math.degrees(-rot), resample=Image.BICUBIC, expand=True)
    return g.pil_to_surface(im)


def stamp_in(c, spr, x, y, t, t0, sc=1.0, a=1.0):
    """A rubber stamp slamming down: big and faint, then hard and still."""
    if t < t0:
        return
    u = clamp((t - t0) / 0.16)
    k = lerp(1.8, 1.0, ease_out(u))
    blit(c, spr, x, y, k * sc, a * min(1.0, 0.3 + u))


# ------------------------------------------------------------------------------------------------ cards ---
@lru_cache(maxsize=None)
def card(lines, w=760, col=CYAN, fill=(12, 16, 34), size=56, pad=34):
    """Rounded card with Telugu lines (text, colour) centred."""
    ims = [g.text_pil(((tx, cl),), size if j == 0 else int(size * 0.8), "k", 0, False, "Ramabhadra-Regular.ttf")
           for j, (tx, cl) in enumerate(lines)]
    h = sum(im.height for im in ims) + pad * 2 + 18 * (len(ims) - 1)
    s, c = g.new_surface(w + 40, h + 40)
    rr(c, 20, 20, w, h, 34)
    set_c(c, fill, 0.92)
    c.fill_preserve()
    set_c(c, col)
    c.set_line_width(5)
    c.stroke()
    im = g.surface_to_pil(s)
    y = 20 + pad
    for tx in ims:
        im.alpha_composite(tx, (20 + (w - tx.width) // 2, y))
        y += tx.height + 18
    return g.pil_to_surface(g.soft_shadow(im, 14, 0.6, 10))


@lru_cache(maxsize=None)
def label(text, size=46, col=WHITE, fill=(10, 12, 26), border=CYAN):
    return g.pill(((text, col),), size, fill=fill, border=border, bw=4, padx=28, pady=12,
                  te_font="NotoSansTelugu-Bold.ttf")


# ---------------------------------------------------------------------------------------------- anatomy ---
def head_path(c, cx, cy, s):
    """Side profile of a head facing right (s = head height)."""
    k = s / 400
    c.move_to(cx - 120 * k, cy + 190 * k)
    c.curve_to(cx - 130 * k, cy + 120 * k, cx - 190 * k, cy + 40 * k, cx - 180 * k, cy - 60 * k)
    c.curve_to(cx - 170 * k, cy - 190 * k, cx - 40 * k, cy - 230 * k, cx + 50 * k, cy - 200 * k)
    c.curve_to(cx + 140 * k, cy - 170 * k, cx + 160 * k, cy - 90 * k, cx + 150 * k, cy - 40 * k)
    c.line_to(cx + 190 * k, cy + 20 * k)
    c.line_to(cx + 158 * k, cy + 34 * k)
    c.curve_to(cx + 170 * k, cy + 60 * k, cx + 160 * k, cy + 80 * k, cx + 150 * k, cy + 92 * k)
    c.curve_to(cx + 160 * k, cy + 110 * k, cx + 140 * k, cy + 140 * k, cx + 100 * k, cy + 130 * k)
    c.curve_to(cx + 90 * k, cy + 170 * k, cx + 40 * k, cy + 175 * k, cx + 20 * k, cy + 170 * k)
    c.line_to(cx + 20 * k, cy + 190 * k)
    c.close_path()


def throbbing_head(c, cx, cy, s, t, pulse=0.0, col=CYAN, fill_a=0.25, ache_col=RED):
    """Glowing x-ray head with a brain; pulse 0..1 adds red throbbing rings at the temple."""
    k = s / 400
    head_path(c, cx, cy, s)
    set_c(c, mix(col, INK, 0.75), fill_a + 0.5)
    c.fill_preserve()
    set_c(c, col, 0.95)
    c.set_line_width(6)
    c.stroke()
    # brain glow
    br = icon("brain", int(220 * k))
    blit(c, br, cx - 20 * k, cy - 70 * k, 1.0, 0.85)
    if pulse > 0:
        beat = 0.5 + 0.5 * math.sin(t * 9)
        cn.add_blit(c, cn.halo(int(150 * k), ache_col), cx - 40 * k, cy - 110 * k, 1.0 + 0.25 * beat,
                    0.75 * pulse)
        for j in range(3):
            ph = ((t * 1.4) + j / 3) % 1.0
            set_c(c, ache_col, pulse * (1 - ph) * 0.9)
            c.set_line_width(7 * (1 - ph) + 2)
            c.arc(cx - 40 * k, cy - 110 * k, (60 + 160 * ph) * k, math.pi * 1.05, math.pi * 1.95)
            c.stroke()


def body_path(c, cx, top, h):
    """A simple standing figure outline (front), h = total height."""
    k = h / 1000
    hr = 70 * k
    c.new_path()
    c.arc(cx, top + hr, hr, 0, 2 * math.pi)
    c.new_sub_path()
    y0 = top + 2 * hr + 14 * k
    c.move_to(cx - 30 * k, y0)
    c.line_to(cx - 150 * k, y0 + 40 * k)
    c.line_to(cx - 200 * k, y0 + 330 * k)
    c.line_to(cx - 160 * k, y0 + 340 * k)
    c.line_to(cx - 120 * k, y0 + 120 * k)
    c.line_to(cx - 110 * k, y0 + 380 * k)
    c.line_to(cx - 120 * k, y0 + 760 * k)
    c.line_to(cx - 40 * k, y0 + 760 * k)
    c.line_to(cx, y0 + 420 * k)
    c.line_to(cx + 40 * k, y0 + 760 * k)
    c.line_to(cx + 120 * k, y0 + 760 * k)
    c.line_to(cx + 110 * k, y0 + 380 * k)
    c.line_to(cx + 120 * k, y0 + 120 * k)
    c.line_to(cx + 160 * k, y0 + 340 * k)
    c.line_to(cx + 200 * k, y0 + 330 * k)
    c.line_to(cx + 150 * k, y0 + 40 * k)
    c.line_to(cx + 30 * k, y0)
    c.close_path()


def xray_body(c, cx, top, h, t, col=CYAN, a=1.0):
    body_path(c, cx, top, h)
    set_c(c, mix(col, INK, 0.8), 0.55 * a)
    c.fill_preserve()
    set_c(c, col, 0.9 * a)
    c.set_line_width(5)
    c.stroke()
    # scan line
    y = top + (t * 260) % h
    gr = cairo.LinearGradient(0, y - 40, 0, y + 40)
    gr.add_color_stop_rgba(0, *rgb(col, 0))
    gr.add_color_stop_rgba(0.5, *rgb(col, 0.35 * a))
    gr.add_color_stop_rgba(1, *rgb(col, 0))
    c.save()
    body_path(c, cx, top, h)
    c.clip()
    c.set_source(gr)
    c.rectangle(cx - 300, y - 40, 600, 80)
    c.fill()
    c.restore()


def liver_path(c, cx, cy, s):
    k = s / 400
    c.move_to(cx - 190 * k, cy - 40 * k)
    c.curve_to(cx - 170 * k, cy - 120 * k, cx - 40 * k, cy - 130 * k, cx + 60 * k, cy - 110 * k)
    c.curve_to(cx + 140 * k, cy - 95 * k, cx + 200 * k, cy - 80 * k, cx + 210 * k, cy - 60 * k)
    c.curve_to(cx + 160 * k, cy - 10 * k, cx + 60 * k, cy + 40 * k, cx - 20 * k, cy + 90 * k)
    c.curve_to(cx - 90 * k, cy + 130 * k, cx - 180 * k, cy + 110 * k, cx - 200 * k, cy + 40 * k)
    c.curve_to(cx - 210 * k, cy + 10 * k, cx - 200 * k, cy - 20 * k, cx - 190 * k, cy - 40 * k)
    c.close_path()


def liver(c, cx, cy, s, t=0.0, warn=0.0, work=0.0, a=1.0):
    """Glossy liver; warn adds a red throb, work adds a turning cog glow (it is busy)."""
    k = s / 400
    if warn > 0:
        cn.add_blit(c, cn.halo(int(s * 0.7), RED), cx, cy, 1.0 + 0.1 * math.sin(t * 8), 0.7 * warn * a)
    liver_path(c, cx, cy, s)
    gr = cairo.LinearGradient(cx, cy - 130 * k, cx, cy + 130 * k)
    base = mix(LIVER, RED, 0.35 * warn * (0.5 + 0.5 * math.sin(t * 8)))
    gr.add_color_stop_rgba(0, *rgb(mix(base, LIVER_L, 0.7), a))
    gr.add_color_stop_rgba(1, *rgb(mix(base, INK, 0.3), a))
    c.set_source(gr)
    c.fill_preserve()
    set_c(c, (255, 190, 170), 0.6 * a)
    c.set_line_width(4)
    c.stroke()
    # highlight
    c.save()
    c.translate(cx - 60 * k, cy - 70 * k)
    c.scale(1.0, 0.35)
    gr = cairo.RadialGradient(0, 0, 0, 0, 0, 90 * k)
    gr.add_color_stop_rgba(0, 1, 1, 1, 0.45 * a)
    gr.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(gr)
    c.arc(0, 0, 90 * k, 0, 2 * math.pi)
    c.fill()
    c.restore()
    if work > 0:
        cog(c, cx + 40 * k, cy + 5 * k, 46 * k, t * 1.5, GOLD, 0.9 * work * a)


def cog(c, cx, cy, r, ang, col, a=1.0, teeth=10):
    c.save()
    c.translate(cx, cy)
    c.rotate(ang)
    c.new_path()
    for j in range(teeth * 2):
        th = j * math.pi / teeth
        rr_ = r if j % 2 == 0 else r * 0.78
        c.line_to(rr_ * math.cos(th - 0.12), rr_ * math.sin(th - 0.12))
        c.line_to(rr_ * math.cos(th + 0.12), rr_ * math.sin(th + 0.12))
    c.close_path()
    set_c(c, col, a)
    c.fill()
    set_c(c, INK, a)
    c.arc(0, 0, r * 0.35, 0, 2 * math.pi)
    c.fill()
    c.restore()


def kidney(c, cx, cy, s, flip=1, a=1.0):
    k = s / 300
    c.save()
    c.translate(cx, cy)
    c.scale(flip, 1)
    c.move_to(0, -140 * k)
    c.curve_to(90 * k, -150 * k, 120 * k, -40 * k, 100 * k, 40 * k)
    c.curve_to(80 * k, 120 * k, 10 * k, 160 * k, -40 * k, 130 * k)
    c.curve_to(-70 * k, 110 * k, -50 * k, 50 * k, -20 * k, 30 * k)
    c.curve_to(0, 10 * k, 0, -20 * k, -25 * k, -40 * k)
    c.curve_to(-60 * k, -70 * k, -60 * k, -130 * k, 0, -140 * k)
    c.close_path()
    gr = cairo.LinearGradient(-60 * k, -140 * k, 100 * k, 140 * k)
    gr.add_color_stop_rgba(0, *rgb(mix(KIDNEY, WHITE, 0.25), a))
    gr.add_color_stop_rgba(1, *rgb(mix(KIDNEY, INK, 0.35), a))
    c.set_source(gr)
    c.fill_preserve()
    set_c(c, (255, 200, 200), 0.6 * a)
    c.set_line_width(4)
    c.stroke()
    c.restore()


def immune_cell(c, x, y, r, t, seed=0, col=(230, 240, 255), a=1.0, angry=0.0):
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 6.28, 7)
    c.new_path()
    n = 40
    for j in range(n + 1):
        th = j * 2 * math.pi / n
        rad = r * (1 + 0.10 * sum(math.sin(th * (m + 2) + ph[m] + t * (1.5 + m * 0.3)) for m in range(3)) / 3)
        c.line_to(x + rad * math.cos(th), y + rad * math.sin(th))
    c.close_path()
    cc = mix(col, RED, angry)
    cn.add_blit(c, cn.halo(int(r * 1.6), cc), x, y, 1.0, 0.35 * a)
    gr = cairo.RadialGradient(x - r * 0.3, y - r * 0.3, 0, x, y, r * 1.1)
    gr.add_color_stop_rgba(0, *rgb(WHITE, 0.95 * a))
    gr.add_color_stop_rgba(1, *rgb(mix(cc, INK, 0.25), 0.85 * a))
    c.set_source(gr)
    c.fill()
    set_c(c, mix(cc, (120, 60, 160), 0.6), 0.9 * a)
    c.arc(x + r * 0.15, y + r * 0.1, r * 0.38, 0, 2 * math.pi)
    c.fill()


# ---------------------------------------------------------------------------------------- vial and clock ---
def vial(c, cx, top, w, h, level, t, col=(230, 50, 70), a=1.0, ticks=True):
    """Tall glass vial (blood-alcohol meter); level 0..1."""
    rr(c, cx - w / 2, top, w, h, w / 2)
    set_c(c, (20, 24, 44), 0.85 * a)
    c.fill_preserve()
    set_c(c, ICE, 0.8 * a)
    c.set_line_width(6)
    c.stroke()
    lv = clamp(level)
    if lv > 0.002:
        y = top + h - (h - 16) * lv - 8
        c.save()
        rr(c, cx - w / 2 + 8, top + 8, w - 16, h - 16, (w - 16) / 2)
        c.clip()
        gr = cairo.LinearGradient(0, y, 0, top + h)
        gr.add_color_stop_rgba(0, *rgb(mix(col, WHITE, 0.25), 0.95 * a))
        gr.add_color_stop_rgba(1, *rgb(mix(col, INK, 0.3), 0.95 * a))
        c.set_source(gr)
        c.move_to(cx - w, top + h)
        for j in range(41):
            xx = cx - w / 2 + w * j / 40
            c.line_to(xx, y + 5 * math.sin(t * 5 + j * 0.5))
        c.line_to(cx + w, top + h)
        c.close_path()
        c.fill()
        rng = np.random.default_rng(3)
        for j in range(10):
            by = top + h - ((t * 80 + rng.uniform(0, h)) % max(10, (top + h - y)))
            bx = cx + rng.uniform(-w / 3, w / 3)
            set_c(c, WHITE, 0.35 * a)
            c.arc(bx, by, rng.uniform(3, 7), 0, 2 * math.pi)
            c.fill()
        c.restore()
    if ticks:
        set_c(c, WHITE, 0.5 * a)
        c.set_line_width(3)
        for j in range(1, 10):
            yy = top + h * j / 10
            c.move_to(cx + w / 2 - 22, yy)
            c.line_to(cx + w / 2 - 6, yy)
        c.stroke()


def clock(c, cx, cy, r, hours, a=1.0, col=WHITE, face=(14, 18, 36)):
    """Analog clock showing `hours` (float, 0..24)."""
    set_c(c, face, 0.92 * a)
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.fill_preserve()
    set_c(c, col, 0.9 * a)
    c.set_line_width(r * 0.06)
    c.stroke()
    for j in range(12):
        th = j * math.pi / 6
        c.move_to(cx + r * 0.80 * math.sin(th), cy - r * 0.80 * math.cos(th))
        c.line_to(cx + r * 0.92 * math.sin(th), cy - r * 0.92 * math.cos(th))
    c.set_line_width(r * 0.04)
    c.stroke()
    hh = (hours % 12) / 12 * 2 * math.pi
    mm = (hours % 1.0) * 2 * math.pi
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_width(r * 0.09)
    c.move_to(cx, cy)
    c.line_to(cx + r * 0.5 * math.sin(hh), cy - r * 0.5 * math.cos(hh))
    c.stroke()
    set_c(c, GOLD, a)
    c.set_line_width(r * 0.05)
    c.move_to(cx, cy)
    c.line_to(cx + r * 0.78 * math.sin(mm), cy - r * 0.78 * math.cos(mm))
    c.stroke()
    c.arc(cx, cy, r * 0.07, 0, 2 * math.pi)
    c.fill()
    c.set_line_cap(cairo.LINE_CAP_BUTT)


def sky_night_to_morning(c, u, t):
    """u = 0 deep night .. 1 bright morning."""
    top = mix((4, 6, 22), (70, 140, 220), u)
    mid = mix((14, 12, 44), (250, 170, 120), u)
    bot = mix((20, 16, 50), (255, 210, 150), u)
    gr = cairo.LinearGradient(0, 0, 0, H)
    gr.add_color_stop_rgb(0, *rgb(top)[:3])
    gr.add_color_stop_rgb(0.6, *rgb(mid)[:3])
    gr.add_color_stop_rgb(1, *rgb(bot)[:3])
    c.set_source(gr)
    c.paint()
    st = clamp(1 - u * 1.8)
    if st > 0:
        rng = np.random.default_rng(11)
        for j in range(90):
            x, y = rng.uniform(0, W), rng.uniform(0, 1100)
            set_c(c, WHITE, st * (0.3 + 0.7 * (0.5 + 0.5 * math.sin(t * 2 + j))))
            c.arc(x, y, rng.uniform(1, 2.6), 0, 2 * math.pi)
            c.fill()
    if u > 0.3:
        su = clamp((u - 0.3) / 0.7)
        cn.add_blit(c, cn.halo(260, (255, 210, 140)), 820, lerp(1700, 1150, su), 1.0, 0.9 * su)


def city_skyline(c, y, col=(8, 8, 18), a=1.0, seed=2, lit=0.6, t=0.0):
    rng = np.random.default_rng(seed)
    x = -20
    set_c(c, col, a)
    rects = []
    while x < W + 20:
        bw = rng.uniform(70, 150)
        bh = rng.uniform(120, 420)
        rects.append((x, y - bh, bw, bh))
        x += bw + rng.uniform(4, 16)
    for (rx, ry, rw, rh) in rects:
        c.rectangle(rx, ry, rw, rh + 400)
    c.fill()
    if lit > 0:
        for (rx, ry, rw, rh) in rects:
            for wy in np.arange(ry + 20, y - 10, 34):
                for wx in np.arange(rx + 12, rx + rw - 14, 26):
                    if rng.random() < 0.35:
                        set_c(c, (255, 214, 140), lit * a * (0.5 + 0.5 * rng.random()))
                        c.rectangle(wx, wy, 12, 16)
                        c.fill()


# --------------------------------------------------------------------------------------------- sleep graph ---
SLEEP_PTS = [  # (x 0..1 across the night, stage 0 = awake .. 3 = deep)
    (0.00, 0), (0.04, 1), (0.08, 3), (0.20, 3), (0.26, 2), (0.32, 3), (0.42, 3), (0.48, 2),
    (0.52, 0), (0.55, 1), (0.60, 0), (0.63, 1), (0.68, 2), (0.71, 0), (0.75, 1), (0.80, 0),
    (0.84, 1), (0.88, 0), (0.92, 1), (0.96, 0), (1.00, 0)]


def sleep_graph(c, x0, y0, w, h, u, t, a=1.0):
    """Hypnogram drawn left to right up to u; the second half is broken (waking up again and again)."""
    rr(c, x0 - 30, y0 - 30, w + 60, h + 60, 26)
    set_c(c, (10, 12, 30), 0.85 * a)
    c.fill_preserve()
    set_c(c, VIOLET, 0.6 * a)
    c.set_line_width(3)
    c.stroke()
    set_c(c, WHITE, 0.12 * a)
    c.set_line_width(2)
    for j in range(4):
        yy = y0 + h * j / 3
        c.move_to(x0, yy)
        c.line_to(x0 + w, yy)
    c.stroke()
    pts = [(x0 + w * px, y0 + h * st / 3) for px, st in SLEEP_PTS]
    upto = x0 + w * clamp(u)
    c.save()
    c.rectangle(x0 - 10, y0 - 20, upto - x0 + 10, h + 40)
    c.clip()
    c.set_line_width(8)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for j in range(1, len(pts)):
        (xa, ya), (xb, yb) = pts[j - 1], pts[j]
        broken = SLEEP_PTS[j][0] > 0.5
        set_c(c, CORAL if broken else TEAL, a)
        c.move_to(xa, ya)
        c.line_to(xb, ya)
        c.line_to(xb, yb)
        c.stroke()
    c.restore()
    # pen tip
    if 0 < u < 1:
        cn.add_blit(c, g.soft_dot(26, WHITE), upto, y0 + h * 0.5, 1.0, 0.6 * a)


# -------------------------------------------------------------------------------------------- medicines ---
def tablet_strip(c, cx, cy, s, a=1.0, popped=0):
    """A generic blister strip (2 x 4), no brand."""
    w, h = s, s * 0.46
    c.save()
    c.translate(cx, cy)
    c.rotate(-0.12)
    rr(c, -w / 2, -h / 2, w, h, 18)
    gr = cairo.LinearGradient(0, -h / 2, 0, h / 2)
    gr.add_color_stop_rgba(0, *rgb((225, 230, 240), a))
    gr.add_color_stop_rgba(1, *rgb((160, 168, 184), a))
    c.set_source(gr)
    c.fill()
    for i in range(4):
        for j in range(2):
            x = -w / 2 + w * (i + 0.5) / 4
            y = -h / 2 + h * (j + 0.5) / 2
            if i * 2 + j < popped:
                set_c(c, (90, 96, 110), a)
                c.arc(x, y, h * 0.2, 0, 2 * math.pi)
                c.fill()
                continue
            gr = cairo.RadialGradient(x - 8, y - 8, 0, x, y, h * 0.22)
            gr.add_color_stop_rgba(0, 1, 1, 1, a)
            gr.add_color_stop_rgba(1, 0.86, 0.88, 0.92, a)
            c.set_source(gr)
            c.arc(x, y, h * 0.2, 0, 2 * math.pi)
            c.fill()
            set_c(c, (150, 156, 170), a)
            c.set_line_width(2)
            c.move_to(x - h * 0.12, y)
            c.line_to(x + h * 0.12, y)
            c.stroke()
    c.restore()


def warning_sign(c, cx, cy, s, t, a=1.0):
    k = 1.0 + 0.06 * math.sin(t * 10)
    blit(c, icon("warning", int(s)), cx, cy, k, a)


def breath_tester(c, cx, cy, s, reading, red=0.0, t=0.0, a=1.0):
    """Generic handheld breath tester with a mouthpiece and an LCD reading."""
    k = s / 500
    c.save()
    c.translate(cx, cy)
    # mouthpiece
    rr(c, -24 * k, -300 * k, 48 * k, 90 * k, 12 * k)
    set_c(c, (230, 236, 244), a)
    c.fill()
    # body
    rr(c, -110 * k, -220 * k, 220 * k, 440 * k, 60 * k)
    gr = cairo.LinearGradient(-110 * k, 0, 110 * k, 0)
    gr.add_color_stop_rgba(0, *rgb((40, 46, 66), a))
    gr.add_color_stop_rgba(1, *rgb((18, 20, 32), a))
    c.set_source(gr)
    c.fill_preserve()
    set_c(c, (120, 130, 160), a)
    c.set_line_width(4 * k)
    c.stroke()
    # screen
    scr = mix((60, 220, 150), (255, 60, 70), red)
    rr(c, -80 * k, -170 * k, 160 * k, 110 * k, 14 * k)
    set_c(c, mix(scr, INK, 0.75), a)
    c.fill()
    tx = g.text_pil(((reading, scr),), int(54 * k), "k", 0, False)
    blit(c, g.pil_to_surface(tx), 0, -115 * k, 1.0, a)
    # buttons and LED
    for j, col in enumerate(((90, 100, 130), (90, 100, 130))):
        set_c(c, col, a)
        c.arc((-40 + 80 * j) * k, 40 * k, 22 * k, 0, 2 * math.pi)
        c.fill()
    led = mix((60, 220, 150), (255, 50, 60), red)
    blink = 1.0 if red < 0.5 else (0.5 + 0.5 * (math.sin(t * 14) > 0))
    cn.add_blit(c, cn.halo(int(40 * k), led), 0, 140 * k, 1.0, 0.9 * a * blink)
    set_c(c, led, a * blink)
    c.arc(0, 140 * k, 14 * k, 0, 2 * math.pi)
    c.fill()
    c.restore()


def police_lights(c, t, a=1.0, y=0):
    """Red and blue glows alternating at the top of the frame."""
    ph = (t * 3.2) % 1.0
    ra, ba = (1.0, 0.25) if ph < 0.5 else (0.25, 1.0)
    cn.add_blit(c, cn.halo(520, (255, 40, 50)), 140, y + 120, 1.0, 0.75 * ra * a)
    cn.add_blit(c, cn.halo(520, (40, 90, 255)), 940, y + 120, 1.0, 0.75 * ba * a)


# ------------------------------------------------------------------------------------------------- lab ---
def flask(c, cx, cy, s, level, t, col=(120, 70, 30), a=1.0, mols=0.0):
    """Erlenmeyer flask with a liquid; mols 0..1 grows a cloud of congener molecules."""
    k = s / 500
    c.save()
    c.translate(cx, cy)
    c.new_path()
    c.move_to(-50 * k, -240 * k)
    c.line_to(-50 * k, -90 * k)
    c.line_to(-200 * k, 200 * k)
    c.curve_to(-215 * k, 230 * k, -200 * k, 250 * k, -170 * k, 250 * k)
    c.line_to(170 * k, 250 * k)
    c.curve_to(200 * k, 250 * k, 215 * k, 230 * k, 200 * k, 200 * k)
    c.line_to(50 * k, -90 * k)
    c.line_to(50 * k, -240 * k)
    c.close_path()
    path = c.copy_path()
    set_c(c, (16, 22, 40), 0.75 * a)
    c.fill()
    c.save()
    c.append_path(path)
    c.clip()
    ly = 250 * k - 400 * k * level
    gr = cairo.LinearGradient(0, ly, 0, 250 * k)
    gr.add_color_stop_rgba(0, *rgb(mix(col, WHITE, 0.15), 0.9 * a))
    gr.add_color_stop_rgba(1, *rgb(mix(col, INK, 0.4), 0.95 * a))
    c.set_source(gr)
    c.rectangle(-260 * k, ly + 6 * math.sin(t * 3), 520 * k, 600 * k)
    c.fill()
    rng = np.random.default_rng(8)
    for j in range(int(40 * mols)):
        mx, my = rng.uniform(-150, 150) * k, rng.uniform(ly / k + 20, 230) * k
        molecule(c, mx + 6 * math.sin(t * 2 + j), my + 6 * math.cos(t * 1.7 + j), 14 * k, j, a * clamp(mols * 3 - j / 14))
    c.restore()
    c.append_path(path)
    set_c(c, ICE, 0.9 * a)
    c.set_line_width(6 * k)
    c.stroke()
    set_c(c, WHITE, 0.25 * a)
    c.set_line_width(10 * k)
    c.move_to(-150 * k, 190 * k)
    c.line_to(-40 * k, -40 * k)
    c.stroke()
    c.restore()


def molecule(c, x, y, r, seed, a=1.0):
    cols = (GOLD, CORAL, LIME, VIOLET)
    rng = np.random.default_rng(seed)
    pts = [(x, y)] + [(x + r * 2.2 * math.cos(th), y + r * 2.2 * math.sin(th))
                      for th in rng.uniform(0, 6.28, 2)]
    set_c(c, WHITE, 0.6 * a)
    c.set_line_width(max(1.5, r * 0.3))
    for px, py in pts[1:]:
        c.move_to(x, y)
        c.line_to(px, py)
    c.stroke()
    for j, (px, py) in enumerate(pts):
        set_c(c, cols[(seed + j) % 4], a)
        c.arc(px, py, r * (1.0 if j == 0 else 0.7), 0, 2 * math.pi)
        c.fill()


def people_grid(c, x0, y0, cols, rows, gap, r, u, col=CYAN, a=1.0):
    """A grid of little person dots that fills in as u goes 0..1."""
    n = cols * rows
    shown = int(n * clamp(u))
    for j in range(shown):
        x = x0 + (j % cols) * gap
        y = y0 + (j // cols) * gap
        set_c(c, col, a)
        c.arc(x, y - r * 0.9, r * 0.45, 0, 2 * math.pi)
        c.fill()
        rr(c, x - r * 0.55, y - r * 0.35, r * 1.1, r * 1.2, r * 0.4)
        c.fill()


def tap_lock(c, cx, cy, s, open_k, t, a=1.0):
    """A water tap held shut by a padlock (the hormone); open_k 0..1 unlocks it and water runs."""
    k = s / 300
    c.save()
    c.translate(cx, cy)
    set_c(c, (200, 210, 225), a)
    rr(c, -150 * k, -40 * k, 200 * k, 60 * k, 20 * k)
    c.fill()
    rr(c, 20 * k, -40 * k, 60 * k, 130 * k, 20 * k)
    c.fill()
    rr(c, -70 * k, -100 * k, 40 * k, 70 * k, 10 * k)
    c.fill()
    rr(c, -120 * k, -110 * k, 140 * k, 26 * k, 12 * k)
    c.fill()
    # lock
    lk = icon("locked", int(130 * k))
    dy = -60 * k * ease(open_k)
    blit(c, lk, -50 * k + 40 * k * ease(open_k), -150 * k + dy, 1.0, a * (1 - 0.8 * open_k))
    if open_k > 0.3:
        ww = clamp((open_k - 0.3) / 0.4)
        set_c(c, (110, 190, 255), 0.8 * a * ww)
        c.rectangle(34 * k, 90 * k, 32 * k, 340 * k * ww)
        c.fill()
        for j in range(6):
            yy = 90 * k + ((t * 600 + j * 60) % (360 * k))
            blit(c, icon("droplet", int(50 * k)), 50 * k + 14 * math.sin(j), yy, 1.0, a * ww)
    c.restore()


def meter_bar(c, x, y, w, h, u, col, label_txt=None, a=1.0):
    rr(c, x, y, w, h, h / 2)
    set_c(c, (16, 20, 38), 0.9 * a)
    c.fill_preserve()
    set_c(c, WHITE, 0.3 * a)
    c.set_line_width(3)
    c.stroke()
    if u > 0.01:
        rr(c, x + 6, y + 6, (w - 12) * clamp(u), h - 12, (h - 12) / 2)
        set_c(c, col, a)
        c.fill()


# --------------------------------------------------------------------------------------------- avatar bg ---
@lru_cache(maxsize=None)
def party_bg_fx():
    """Party-night bokeh for the avatar's navy backdrop (float RGB, added where the backdrop shows)."""
    rgb_ = np.zeros((H, W, 3), np.float32)
    yy = np.linspace(0, 1, H)[:, None, None]
    rgb_ += np.array([0.35, 0.12, 0.55], np.float32)[None, None, :] * (0.25 + 0.35 * (1 - yy))
    r = np.random.default_rng(31)
    pal = [(1.0, 0.45, 0.75), (0.4, 0.8, 1.0), (1.0, 0.8, 0.35), (0.6, 0.5, 1.0)]
    Y, X = np.mgrid[0:H, 0:W]
    for _ in range(26):
        x, y, rad = r.uniform(0, W), r.uniform(80, 1500), r.uniform(30, 90)
        col = np.array(pal[r.integers(0, 4)], np.float32)
        x0, x1 = int(max(0, x - rad * 1.3)), int(min(W, x + rad * 1.3))
        y0, y1 = int(max(0, y - rad * 1.3)), int(min(H, y + rad * 1.3))
        d = np.sqrt((X[y0:y1, x0:x1] - x) ** 2 + (Y[y0:y1, x0:x1] - y) ** 2) / rad
        rgb_[y0:y1, x0:x1] += col * (np.clip(1.15 - d, 0, 1) ** 1.5)[..., None] * r.uniform(0.25, 0.6)
    return np.clip(rgb_, 0, 1).astype(np.float32)


def lower_panel(c, y0, a=1.0, col=(10, 10, 26)):
    if a <= 0:
        return
    gr = cairo.LinearGradient(0, y0 - 220, 0, y0)
    gr.add_color_stop_rgba(0, *rgb(col, 0))
    gr.add_color_stop_rgba(1, *rgb(col, 0.8 * a))
    c.set_source(gr)
    c.rectangle(0, y0 - 220, W, 220)
    c.fill()
    gr = cairo.LinearGradient(0, y0, 0, H)
    gr.add_color_stop_rgba(0, *rgb(mix(col, (60, 40, 110), 0.4), a))
    gr.add_color_stop_rgba(1, *rgb(col, a))
    c.set_source(gr)
    c.rectangle(0, y0, W, H - y0)
    c.fill()
    gr = cairo.LinearGradient(0, 0, W, 0)
    gr.add_color_stop_rgba(0, *rgb(CYAN, 0))
    gr.add_color_stop_rgba(0.5, *rgb(CYAN, 0.9 * a))
    gr.add_color_stop_rgba(1, *rgb(CYAN, 0))
    c.set_source(gr)
    c.rectangle(0, y0 - 2, W, 5)
    c.fill()


# ------------------------------------------------------------------------------------------------- titles ---
@lru_cache(maxsize=None)
def te_title(s, size, col=WHITE, glow=GOLD, glow_a=0.55, font="Ramabhadra-Regular.ttf", stroke=0):
    """Telugu (and Latin) title sprite with soft shadow and glow, shaped with raqm."""
    im = g.text_pil(((s, col),), size, "k", stroke, False, font)
    pad = int(size * 0.5)
    big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    big.alpha_composite(im, (pad, pad))
    al = big.split()[3]
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    sh.putalpha(al.filter(ImageFilter.GaussianBlur(size * 0.10)).point(lambda v: int(v * 0.8)))
    out = sh
    if glow:
        gl = Image.new("RGBA", big.size, tuple(glow) + (0,))
        gl.putalpha(al.filter(ImageFilter.GaussianBlur(size * 0.30)).point(lambda v: int(min(255, v * glow_a * 1.5))))
        out = Image.alpha_composite(out, gl)
    out = Image.alpha_composite(out, big)
    return g.pil_to_surface(out.crop(out.getbbox()))


def draw_te(c, s, x, y, t, t0, t1=None, size=110, col=WHITE, glow=GOLD, slam=False, a=1.0, maxw=980):
    if t < t0 or (t1 is not None and t >= t1):
        return
    u = t - t0
    al = min(1.0, u / (0.10 if slam else 0.3))
    if t1 is not None:
        al *= min(1.0, (t1 - t) / 0.2)
    k = (1.0 + 0.3 * (1 - ease_out(min(1.0, u / 0.18)))) if slam else (1.05 - 0.05 * ease_out(min(1.0, u / 0.7)))
    k *= 1.0 + 0.01 * u
    spr = te_title(s, size, tuple(col), tuple(glow) if glow else None)
    if spr.get_width() * k > maxw:
        k = maxw / spr.get_width()
    blit(c, spr, x, y + (0 if slam else 12 * (1 - min(1.0, u / 0.4))), k, al * a)


@lru_cache(maxsize=None)
def chip(text, size=44, col=CYAN, fill=(10, 12, 28), fg=WHITE, border=True):
    return g.pill(((text, fg),), size, fill=fill, border=col if border else None, bw=4, padx=30, pady=14,
                  te_font="NotoSansTelugu-Bold.ttf")


@lru_cache(maxsize=None)
def logo_disc(size):
    im = Image.open(HERE.parents[1] / "brand" / "the-ramu-swift-facts-logo.webp").convert("RGBA")
    side = min(im.size)
    im = im.crop(((im.width - side) // 2, (im.height - side) // 2, (im.width + side) // 2,
                  (im.height + side) // 2)).resize((size, size), Image.LANCZOS)
    m = Image.new("L", (size, size), 0)
    from PIL import ImageDraw
    ImageDraw.Draw(m).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    return out


@lru_cache(maxsize=None)
def cta_pill(platform, done=False):
    """The Follow (Instagram) / Subscribe (YouTube) pill with the logo; done=True is the tapped state."""
    if platform == "youtube":
        txt, fill, fg = ("Subscribed" if done else "Subscribe"), ((60, 60, 70) if done else (230, 32, 40)), WHITE
    else:
        txt, fill, fg = ("Following" if done else "Follow"), ((60, 60, 70) if done else (46, 210, 130)), \
            (WHITE if done else (6, 20, 30))
    lg = logo_disc(112)
    tx = g.text_pil(((txt, fg),), 58, "x", 0, False)
    w = 30 + lg.width + 26 + tx.width + 48
    hgt = 150
    s, c = g.new_surface(w + 48, hgt + 48)
    rr(c, 24, 24, w, hgt, hgt / 2)
    set_c(c, (10, 12, 26), 0.92)
    c.fill_preserve()
    set_c(c, fill)
    c.set_line_width(5)
    c.stroke()
    bx = 24 + 30 + lg.width + 14
    rr(c, bx, 24 + 22, w - (bx - 24) - 22, hgt - 44, (hgt - 44) / 2)
    set_c(c, fill)
    c.fill()
    im = g.surface_to_pil(s)
    im.alpha_composite(lg, (24 + 22, 24 + (hgt - lg.height) // 2))
    inner_w = w - (bx - 24) - 22
    im.alpha_composite(tx, (bx + (inner_w - tx.width) // 2, 24 + (hgt - tx.height) // 2 - 2))
    return g.pil_to_surface(g.soft_shadow(im, 14, 0.6, 8))
