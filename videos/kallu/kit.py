"""Drawing kit for the kallu reel (cairo + numpy; heavy pieces cached as sprites).

Skies for dawn, day, dusk, a winter night and rain; the palmyra (తాటి చెట్టు) with fan leaves, male flower spikes
or fruit bunches; the date palm (ఈత) from the Nipah reel; the tapper (గౌడన్న) with his మోకు; the flower stalk that
gets sliced; the కల్లు pot; yeast cells, bubbles and the alcohol meter; the kallu calendar wheel; ముంజలు; Telugu
titles with glow; the avatar's lower panel.
"""
import math
import sys
from functools import lru_cache
from pathlib import Path

import cairocffi as cairo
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
SAFFRON = (255, 150, 50)
ROSE = (255, 110, 120)
CORAL = (255, 128, 96)
LEAFG = (128, 170, 86)
TEAL = (70, 222, 170)
ICE = (170, 220, 255)
SKYB = (120, 190, 255)
RED = (255, 70, 70)
INK = (8, 8, 14)
BARK = (74, 62, 56)
BARK_D = (38, 32, 30)
FAN = (86, 128, 66)
FAN_D = (48, 82, 42)
FAN_L = (150, 186, 100)
FRUIT = (52, 30, 44)
SPIKE = (150, 110, 58)
SAP = (250, 246, 232)


def rgb(col, a=1.0):
    return (col[0] / 255, col[1] / 255, col[2] / 255, a)


def set_c(c, col, a=1.0):
    c.set_source_rgba(*rgb(col, a))


def mix(a, b, u):
    return tuple(int(round(a[i] + (b[i] - a[i]) * u)) for i in range(3))


def rr(c, x, y, w, h, r):
    g.rounded_rect(c, x, y, w, h, r)


# ---------------------------------------------------------------------------------------------- skies ---
SKIES = {   # top, middle, horizon, sun colour
    "dawn": ((26, 30, 74), (150, 74, 110), (255, 170, 96), (255, 214, 150)),
    "gold": ((40, 70, 130), (220, 130, 90), (255, 196, 120), (255, 232, 170)),
    "day": ((60, 130, 210), (130, 190, 235), (225, 236, 230), (255, 250, 220)),
    "dusk": ((20, 22, 60), (120, 50, 90), (250, 120, 70), (255, 190, 120)),
    "night": ((4, 8, 24), (10, 22, 52), (30, 50, 86), (230, 240, 255)),
    "winter": ((6, 14, 34), (28, 52, 86), (96, 130, 160), (220, 236, 255)),
    "rain": ((30, 36, 46), (58, 66, 78), (100, 108, 118), (200, 205, 210)),
    "warm": ((40, 16, 10), (110, 50, 24), (200, 110, 50), (255, 200, 120)),
}


@lru_cache(maxsize=None)
def sky_surface(kind, horizon=1250):
    top, mid, hor, sun = SKIES[kind]
    s, c = g.new_surface(W, H)
    gr = cairo.LinearGradient(0, 0, 0, horizon)
    gr.add_color_stop_rgb(0, *rgb(top)[:3])
    gr.add_color_stop_rgb(0.55, *rgb(mid)[:3])
    gr.add_color_stop_rgb(1, *rgb(hor)[:3])
    c.set_source(gr)
    c.rectangle(0, 0, W, horizon)
    c.fill()
    gr = cairo.LinearGradient(0, horizon, 0, H)
    gr.add_color_stop_rgb(0, *rgb(mix(hor, (0, 0, 0), 0.55))[:3])
    gr.add_color_stop_rgb(1, *rgb(mix(top, (0, 0, 0), 0.6))[:3])
    c.set_source(gr)
    c.rectangle(0, horizon, W, H - horizon)
    c.fill()
    return s


def sky(c, kind, t=0.0, horizon=1250, sun=None, stars=0.0, clouds=0.0):
    """Paint a sky; sun = (x, y, r) draws a glowing sun (or the moon for night kinds)."""
    c.set_source_surface(sky_surface(kind, horizon), 0, 0)
    c.paint()
    if stars > 0:
        cn.draw_stars(c, t, 3, a=stars, hmax=horizon - 200)
    if sun:
        x, y, r = sun
        col = SKIES[kind][3]
        cn.add_blit(c, cn.halo(int(r * 7), col), x, y, 1.0, 0.75)
        cn.add_blit(c, cn.halo(int(r * 2.2), col), x, y, 1.0, 0.9)
        set_c(c, mix(col, WHITE, 0.4))
        c.arc(x, y, r, 0, 2 * math.pi)
        c.fill()
    if clouds > 0:
        for j in range(6):
            x = (j * 260 + t * (8 + 4 * j)) % (W + 600) - 300
            y = 260 + 110 * j % 5 * 60
            blit(c, cloud_sprite(j % 3, kind), x, y, 1.0, clouds * 0.6)


@lru_cache(maxsize=None)
def cloud_sprite(seed, kind):
    r = np.random.default_rng(seed + 40)
    s, c = g.new_surface(620, 220)
    col = mix(SKIES[kind][2], WHITE, 0.25)
    for _ in range(14):
        x, y, rad = r.uniform(110, 510), r.uniform(100, 150), r.uniform(40, 90)
        gr = cairo.RadialGradient(x, y, 0, x, y, rad)
        gr.add_color_stop_rgba(0, *rgb(col, 0.35))
        gr.add_color_stop_rgba(1, *rgb(col, 0))
        c.set_source(gr)
        c.arc(x, y, rad, 0, 2 * math.pi)
        c.fill()
    return s


def ground(c, y, col=(14, 12, 10), a=1.0):
    set_c(c, col, a)
    c.rectangle(0, y, W, H - y)
    c.fill()


def haze(c, y, h, col, a):
    gr = cairo.LinearGradient(0, y - h / 2, 0, y + h / 2)
    gr.add_color_stop_rgba(0, *rgb(col, 0))
    gr.add_color_stop_rgba(0.5, *rgb(col, a))
    gr.add_color_stop_rgba(1, *rgb(col, 0))
    c.set_source(gr)
    c.rectangle(0, y - h / 2, W, h)
    c.fill()


# --------------------------------------------------------------------------------------- the palmyra ---
def fan_leaf(c, x, y, ang, r, squash, col, col_d, col_l=None, nseg=22, spread=2.6, rng=None, lw=1.0):
    """A palmyra fan leaf: a stiff petiole to (x, y) and a pleated fan of radius r opening along ang.
    squash < 1 tilts the fan away from the camera."""
    rng = rng or np.random.default_rng(1)
    c.save()
    c.translate(x, y)
    c.rotate(ang)
    c.scale(1.0, squash)
    a0 = -spread / 2
    for i in range(nseg):
        u0 = a0 + spread * i / nseg
        u1 = a0 + spread * (i + 1) / nseg
        um = (u0 + u1) / 2
        rr_ = r * (0.86 + 0.14 * math.cos(um * 0.9)) * rng.uniform(0.92, 1.04)
        tip = rr_ * rng.uniform(1.04, 1.16)
        c.move_to(0, 0)
        c.line_to(math.cos(u0) * rr_, math.sin(u0) * rr_)
        c.line_to(math.cos(um) * tip, math.sin(um) * tip)
        c.line_to(math.cos(u1) * rr_, math.sin(u1) * rr_)
        c.close_path()
        shade = 0.5 + 0.5 * math.cos(i * math.pi)          # pleats: alternating light and dark
        set_c(c, mix(col_d, col, 0.45 + 0.55 * shade))
        c.fill()
    if col_l:
        c.set_line_width(max(1.0, r * 0.012) * lw)
        for i in range(0, nseg + 1, 2):
            u = a0 + spread * i / nseg
            set_c(c, col_l, 0.55)
            c.move_to(r * 0.08 * math.cos(u), r * 0.08 * math.sin(u))
            c.line_to(math.cos(u) * r * 0.9, math.sin(u) * r * 0.9)
            c.stroke()
    c.restore()


def petiole(c, x0, y0, x1, y1, w, col):
    set_c(c, col)
    c.set_line_width(w)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x0, y0)
    c.curve_to(x0 + (x1 - x0) * 0.4, y0 + (y1 - y0) * 0.2 - 10, x0 + (x1 - x0) * 0.7, y1 - 6, x1, y1)
    c.stroke()


def palmyra_crown(c, cx, cy, size, sil=False, seed=1, sex=None, ripe=0.0, sway=0.0, rim=None):
    """Crown of a palmyra at (cx, cy): fan leaves on stiff petioles, a few dry leaves hanging below.
    sex: None, 'male' (long flower spikes) or 'female' (fruit bunches); ripe 0..1 colours the fruit."""
    r = np.random.default_rng(seed)
    if sil:
        cols = (INK, INK, None)
        pet = INK
    else:
        cols = (FAN, FAN_D, FAN_L)
        pet = (70, 84, 50)
    # dry hanging leaves
    for k in range(4):
        ang = math.pi / 2 + r.uniform(-0.9, 0.9)
        L = size * r.uniform(0.35, 0.55)
        ex, ey = cx + math.cos(ang) * L * 0.5, cy + L * 0.7
        dcol = INK if sil else (118, 92, 54)
        petiole(c, cx, cy + size * 0.05, ex, ey, size * 0.02, dcol)
        fan_leaf(c, ex, ey, ang, size * 0.22, 0.45, dcol, mix(dcol, (0, 0, 0), 0.4), None, 14, 1.6, r)
    leaves = []
    n = 17
    for k in range(n):
        ang = -math.pi / 2 + (k - (n - 1) / 2) * (2.9 / (n - 1)) + r.uniform(-0.08, 0.08) + sway * 0.04
        L = size * r.uniform(0.32, 0.44)
        leaves.append((abs(ang + math.pi / 2), ang, L))
    leaves.sort(reverse=True)           # outer, drooping leaves first; the upright centre on top
    for _, ang, L in leaves:
        droop = 0.18 * (abs(ang + math.pi / 2) / 1.45) ** 1.5
        ex = cx + math.cos(ang) * L
        ey = cy + math.sin(ang) * L + droop * L * 1.2
        petiole(c, cx, cy, ex, ey, size * 0.022, pet)
        fang = math.atan2(ey - cy, ex - cx) + droop * 0.8
        fan_leaf(c, ex, ey, fang, size * r.uniform(0.27, 0.34), r.uniform(0.55, 0.95), cols[0], cols[1], cols[2],
                 22, 2.5, r)
    if sex == "male":
        for k in range(6):
            ang = math.pi / 2 + r.uniform(-0.9, 0.9)
            L = size * r.uniform(0.16, 0.24)
            x0, y0 = cx + r.uniform(-0.06, 0.06) * size, cy + size * 0.03
            for j in range(3):          # a branched spike: three fingers
                a2 = ang + (j - 1) * 0.16
                x1, y1 = x0 + math.cos(a2) * L, y0 + math.sin(a2) * L
                set_c(c, INK if sil else SPIKE)
                c.set_line_width(size * 0.028)
                c.set_line_cap(cairo.LINE_CAP_ROUND)
                c.move_to(x0, y0)
                c.line_to(x1, y1)
                c.stroke()
                if not sil:
                    set_c(c, (205, 160, 90), 0.8)
                    c.set_line_width(size * 0.008)
                    c.move_to(x0 + (x1 - x0) * 0.3 - 2, y0 + (y1 - y0) * 0.3)
                    c.line_to(x1 - 2, y1)
                    c.stroke()
    if sex == "female":
        fcol = mix(FRUIT, (196, 92, 30), ripe)
        for k in range(4):
            ang = math.pi / 2 + (k - 1.5) * 0.5
            bx, by = cx + math.cos(ang) * size * 0.16, cy + math.sin(ang) * size * 0.14 + size * 0.03
            set_c(c, INK if sil else (90, 74, 44))
            c.set_line_width(size * 0.018)
            c.move_to(cx, cy + size * 0.02)
            c.line_to(bx, by)
            c.stroke()
            for j in range(7):
                fx = bx + r.uniform(-1, 1) * size * 0.06
                fy = by + r.uniform(-0.3, 1.2) * size * 0.05
                fr = size * r.uniform(0.032, 0.042)
                if sil:
                    set_c(c, INK)
                    c.arc(fx, fy, fr, 0, 2 * math.pi)
                    c.fill()
                    continue
                gr = cairo.RadialGradient(fx - fr * 0.35, fy - fr * 0.35, fr * 0.1, fx, fy, fr)
                gr.add_color_stop_rgb(0, *rgb(mix(fcol, WHITE, 0.35))[:3])
                gr.add_color_stop_rgb(1, *rgb(fcol)[:3])
                c.set_source(gr)
                c.arc(fx, fy, fr, 0, 2 * math.pi)
                c.fill()
                set_c(c, (190, 170, 80) if ripe < 0.5 else (230, 150, 60))
                c.arc(fx, fy - fr * 0.8, fr * 0.42, math.pi, 2 * math.pi)
                c.fill()
    if rim:
        pass


def palmyra_trunk(c, bx, by, tx, ty, w0, w1, sil=False, light=0.0, rings=True):
    c.move_to(bx - w0 * 1.15, by)
    c.curve_to(bx - w0, by - (by - ty) * 0.15, tx - w1 * 1.05, ty + (by - ty) * 0.35, tx - w1, ty)
    c.line_to(tx + w1, ty)
    c.curve_to(tx + w1 * 1.05, ty + (by - ty) * 0.35, bx + w0, by - (by - ty) * 0.15, bx + w0 * 1.15, by)
    c.close_path()
    if sil:
        set_c(c, INK)
        c.fill()
        return
    gr = cairo.LinearGradient(bx - w0, 0, bx + w0, 0)
    gr.add_color_stop_rgb(0, *rgb(BARK_D)[:3])
    gr.add_color_stop_rgb(0.35 + 0.3 * light, *rgb(mix(BARK, (190, 150, 110), light * 0.5))[:3])
    gr.add_color_stop_rgb(1, *rgb(BARK_D)[:3])
    c.set_source(gr)
    c.fill()
    if rings:
        n = int((by - ty) / max(8, w0 * 0.5))
        for k in range(1, n):
            u = k / n
            y = by - (by - ty) * u
            x = bx + (tx - bx) * u
            hw = w0 + (w1 - w0) * u
            set_c(c, (30, 24, 22), 0.55)
            c.set_line_width(max(1.0, hw * 0.08))
            c.move_to(x - hw * 0.95, y)
            c.curve_to(x - hw * 0.3, y + hw * 0.18, x + hw * 0.3, y + hw * 0.18, x + hw * 0.95, y)
            c.stroke()


@lru_cache(maxsize=None)
def palmyra_sprite(h, seed=1, sil=False, sex=None, ripe=0.0, lean=0.0, pot=False, light=0.0):
    """A whole palmyra, base at the bottom centre of the sprite. Returns a surface; the crown centre sits at
    (w/2 + lean*h, h*0.3)."""
    w = int(h * 0.8)
    s, c = g.new_surface(w, h + 10)
    bx, by = w / 2, h
    tx, ty = bx + lean * h, h * 0.3
    size = h * 0.34
    palmyra_trunk(c, bx, by, tx, ty + size * 0.02, h * 0.026, h * 0.02, sil, light)
    if pot and not sil:
        g.draw_pot(c, tx + size * 0.08, ty + size * 0.16, size * 0.1, size * 0.11, 0.6)
    palmyra_crown(c, tx, ty, size, sil, seed, sex, ripe)
    if pot and sil:
        set_c(c, INK)
        c.arc(tx + size * 0.1, ty + size * 0.22, size * 0.05, 0, 2 * math.pi)
        c.fill()
    return s


def palm_row(c, t, y, kinds, sil=True, drift=0.0, scale=1.0, a=1.0):
    """A row of palmyras along a horizon line y; kinds = ((x, h, seed), ...)."""
    for x, hh, seed in kinds:
        spr = palmyra_sprite(int(hh * scale), seed, sil)
        blit(c, spr, x + drift, y - spr.get_height() / 2 + 6, 1.0, a)


@lru_cache(maxsize=None)
def date_palm_sprite(h, pot=True, foam=0.6):
    return g.palm_sprite(h, 0, pot, foam)


# --------------------------------------------------------------------------------------- the tapper ---
SKIN = (150, 96, 64)
LUNGI = (236, 224, 196)
TOWEL = (226, 76, 52)


def limb(c, pts, w, col):
    set_c(c, col)
    c.set_line_width(w)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.stroke()


def tapper(c, x, y, s, phase=0.0, sil=False, facing=1, knife=False, trunk_w=None):
    """గౌడన్న climbing, side view: x is the trunk's near edge, y his hips, s about his height.
    facing=1 puts him left of the trunk, facing it. phase 0..1 moves the hands and feet alternately (one cycle =
    one hitch up the trunk). The మోకు is the rope loop round his back and the trunk."""
    f = facing
    sk = INK if sil else SKIN
    sk2 = INK if sil else mix(SKIN, (0, 0, 0), 0.25)
    lu = INK if sil else LUNGI
    tw = INK if sil else TOWEL
    rope = INK if sil else (206, 172, 104)
    tw_ = trunk_w if trunk_w else s * 0.22
    u = 0.5 + 0.5 * math.sin(phase * 2 * math.pi)
    hx, hy = x - f * s * 0.20, y
    shx, shy = x - f * s * 0.13, y - s * 0.40
    # far leg and far arm (darker)
    limb(c, [(hx, hy), (x - f * s * 0.40, y + s * (0.10 + 0.10 * u)), (x - f * s * 0.02, y + s * (0.24 + 0.08 * u))],
         s * 0.075, sk2)
    limb(c, [(shx, shy + s * 0.04), (x - f * s * 0.02, y - s * (0.30 + 0.10 * u))], s * 0.055, sk2)
    # the మోకు: a loop from the small of his back round the trunk
    set_c(c, rope)
    c.set_line_width(s * 0.032)
    c.save()
    c.translate(x + f * (tw_ - s * 0.27) / 2, y - s * 0.12)
    c.scale(1.0, 0.22)
    c.arc(0, 0, (tw_ + s * 0.27) / 2, 0, 2 * math.pi)
    c.restore()
    c.stroke()
    # torso
    c.move_to(hx - f * s * 0.07, hy + s * 0.02)
    c.curve_to(hx - f * s * 0.10, hy - s * 0.20, shx - f * s * 0.10, shy + s * 0.05, shx - f * s * 0.06, shy - s * 0.02)
    c.line_to(shx + f * s * 0.08, shy + s * 0.01)
    c.curve_to(shx + f * s * 0.07, shy + s * 0.15, hx + f * s * 0.08, hy - s * 0.15, hx + f * s * 0.07, hy + s * 0.02)
    c.close_path()
    set_c(c, sk)
    c.fill()
    # lungi tucked up at the knees
    c.move_to(hx - f * s * 0.09, hy - s * 0.06)
    c.line_to(hx + f * s * 0.09, hy - s * 0.06)
    c.line_to(hx + f * s * 0.04, hy + s * 0.14)
    c.line_to(hx - f * s * 0.20, hy + s * 0.12)
    c.close_path()
    set_c(c, lu)
    c.fill()
    if not sil:
        set_c(c, (150, 140, 120), 0.5)
        c.set_line_width(2)
        for k_ in range(3):
            c.move_to(hx - f * s * (0.08 - 0.05 * k_), hy - s * 0.05)
            c.line_to(hx - f * s * (0.14 - 0.06 * k_), hy + s * 0.12)
        c.stroke()
    # waist band and the knife case on his hip
    limb(c, [(hx - f * s * 0.09, hy - s * 0.07), (hx + f * s * 0.09, hy - s * 0.07)], s * 0.035, tw)
    if not sil:
        set_c(c, (100, 66, 36))
        rr(c, hx - f * s * 0.12 - s * 0.045, hy - s * 0.08, s * 0.09, s * 0.17, s * 0.02)
        c.fill()
        set_c(c, (200, 204, 210))
        c.rectangle(hx - f * s * 0.12 - s * 0.03, hy - s * 0.11, s * 0.012, s * 0.04)
        c.rectangle(hx - f * s * 0.12 + s * 0.01, hy - s * 0.11, s * 0.012, s * 0.04)
        c.fill()
    # near leg: knee out, foot against the trunk
    limb(c, [(hx, hy + s * 0.02), (x - f * s * 0.44, y + s * (0.20 - 0.10 * u)), (x - f * s * 0.02, y + s * (0.36 - 0.08 * u))],
         s * 0.08, sk)
    # head with the towel tied round it
    hdx, hdy = shx - f * s * 0.03, shy - s * 0.13
    set_c(c, sk)
    c.arc(hdx, hdy, s * 0.075, 0, 2 * math.pi)
    c.fill()
    set_c(c, tw)
    c.arc(hdx, hdy - s * 0.02, s * 0.082, math.pi * 1.0, math.pi * 2.0)
    c.fill()
    limb(c, [(hdx - f * s * 0.07, hdy - s * 0.02), (hdx - f * s * 0.13, hdy + s * 0.05)], s * 0.03, tw)
    # near arm reaching up the trunk
    limb(c, [(shx, shy + s * 0.03), (shx + f * s * 0.02, shy - s * (0.12 + 0.06 * (1 - u))),
             (x - f * s * 0.01, y - s * (0.58 + 0.10 * (1 - u)))], s * 0.06, sk)
    if knife and not sil:
        knife(c, x - f * s * 0.02, y - s * (0.6 + 0.1 * (1 - u)), -0.9 * f, s * 0.3)


def tapper_standing(c, x, y, s, sil=True):
    """A standing silhouette of the tapper with pots hanging from a pole on his shoulder."""
    col = INK if sil else SKIN
    limb(c, [(x - s * 0.06, y), (x - s * 0.04, y - s * 0.45)], s * 0.08, col)
    limb(c, [(x + s * 0.06, y), (x + s * 0.04, y - s * 0.45)], s * 0.08, col)
    limb(c, [(x, y - s * 0.42), (x, y - s * 0.78)], s * 0.17, col)
    c.arc(x, y - s * 0.9, s * 0.085, 0, 2 * math.pi)
    set_c(c, col)
    c.fill()
    limb(c, [(x - s * 0.45, y - s * 0.78), (x + s * 0.45, y - s * 0.80)], s * 0.025, col)
    for px in (-0.42, 0.42):
        limb(c, [(x + px * s, y - s * 0.78), (x + px * s, y - s * 0.62)], s * 0.012, col)
        set_c(c, col)
        c.arc(x + px * s, y - s * 0.55, s * 0.08, 0, 2 * math.pi)
        c.fill()
    limb(c, [(x - s * 0.08, y - s * 0.74), (x - s * 0.3, y - s * 0.78)], s * 0.05, col)


# ------------------------------------------------------------------------------------ stalk close-up ---
def stalk(c, x0, y0, x1, y1, w, cut=0.0, fresh=1.0, sil=False):
    """The palmyra flower stalk (పూత కొమ్మ) from (x0, y0) to its cut tip (x1, y1); fresh 0..1 = how wet and pale
    the cut face is (it darkens as it heals)."""
    ang = math.atan2(y1 - y0, x1 - x0)
    nx, ny = -math.sin(ang), math.cos(ang)
    c.move_to(x0 + nx * w * 0.7, y0 + ny * w * 0.7)
    c.line_to(x1 + nx * w * 0.5, y1 + ny * w * 0.5)
    c.line_to(x1 - nx * w * 0.5, y1 - ny * w * 0.5)
    c.line_to(x0 - nx * w * 0.7, y0 - ny * w * 0.7)
    c.close_path()
    if sil:
        set_c(c, INK)
        c.fill()
        return
    gr = cairo.LinearGradient(x1 + nx * w, y1 + ny * w, x1 - nx * w, y1 - ny * w)
    gr.add_color_stop_rgb(0, *rgb((70, 96, 54))[:3])
    gr.add_color_stop_rgb(0.45, *rgb((150, 170, 100))[:3])
    gr.add_color_stop_rgb(1, *rgb((50, 70, 40))[:3])
    c.set_source(gr)
    c.fill()
    # binding (the stalk is tied before tapping)
    for k in range(3):
        u = 0.25 + 0.12 * k
        bx_, by_ = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        set_c(c, (170, 130, 70))
        c.set_line_width(w * 0.12)
        c.move_to(bx_ + nx * w * 0.66, by_ + ny * w * 0.66)
        c.line_to(bx_ - nx * w * 0.66, by_ - ny * w * 0.66)
        c.stroke()
    # cut face: an ellipse at the tip
    c.save()
    c.translate(x1, y1)
    c.rotate(ang)
    c.scale(0.32, 1.0)
    face = mix((120, 90, 60), (250, 236, 200), fresh)
    set_c(c, face)
    c.arc(0, 0, w * 0.5, 0, 2 * math.pi)
    c.fill()
    if fresh > 0.3:
        set_c(c, WHITE, 0.5 * fresh)
        c.arc(-w * 0.1, -w * 0.15, w * 0.18, 0, 2 * math.pi)
        c.fill()
    c.restore()


def drop(c, x, y, r, a=1.0, col=SAP):
    c.move_to(x, y - r * 2.2)
    c.curve_to(x + r * 0.2, y - r * 1.2, x + r, y - r * 0.6, x + r, y)
    c.arc(x, y, r, 0, math.pi)
    c.curve_to(x - r, y - r * 0.6, x - r * 0.2, y - r * 1.2, x, y - r * 2.2)
    c.close_path()
    set_c(c, col, a * 0.92)
    c.fill()
    set_c(c, WHITE, a * 0.8)
    c.arc(x - r * 0.35, y - r * 0.2, r * 0.25, 0, 2 * math.pi)
    c.fill()


def knife(c, x, y, ang, s, a=1.0):
    c.save()
    c.translate(x, y)
    c.rotate(ang)
    # blade (a curved tapping knife)
    c.move_to(0, 0)
    c.curve_to(s * 0.3, -s * 0.12, s * 0.75, -s * 0.12, s, s * 0.02)
    c.curve_to(s * 0.7, s * 0.08, s * 0.3, s * 0.1, 0, s * 0.08)
    c.close_path()
    gr = cairo.LinearGradient(0, -s * 0.1, 0, s * 0.1)
    gr.add_color_stop_rgba(0, 0.95, 0.96, 1.0, a)
    gr.add_color_stop_rgba(1, 0.55, 0.58, 0.64, a)
    c.set_source(gr)
    c.fill()
    set_c(c, (100, 64, 36), a)
    rr(c, -s * 0.45, -s * 0.04, s * 0.47, s * 0.13, s * 0.05)
    c.fill()
    c.restore()


# ------------------------------------------------------------------------------------- pot and glass ---
def pot(c, cx, top, w, foam=0.0):
    g.draw_pot(c, cx, top, w, w * 1.1, foam)


@lru_cache(maxsize=None)
def soda_glass(w=260, fizz=1.0):
    """A tall glass of fizzy lemony drink (no brand): pale yellow-green with bubbles and a lemon slice."""
    hh = int(w * 1.6)
    s, c = g.new_surface(w + 80, hh + 80)
    ox, oy = 40, 40
    c.move_to(ox, oy)
    c.line_to(ox + w, oy)
    c.line_to(ox + w * 0.88, oy + hh)
    c.line_to(ox + w * 0.12, oy + hh)
    c.close_path()
    gr = cairo.LinearGradient(ox, 0, ox + w, 0)
    gr.add_color_stop_rgba(0, 0.80, 0.92, 0.55, 0.85)
    gr.add_color_stop_rgba(0.5, 0.95, 1.0, 0.75, 0.9)
    gr.add_color_stop_rgba(1, 0.70, 0.86, 0.45, 0.85)
    c.set_source(gr)
    c.fill_preserve()
    set_c(c, WHITE, 0.8)
    c.set_line_width(5)
    c.stroke()
    r = np.random.default_rng(5)
    for _ in range(int(40 * fizz)):
        bx = ox + w * r.uniform(0.2, 0.8)
        by = oy + hh * r.uniform(0.08, 0.95)
        br = r.uniform(3, 9)
        set_c(c, WHITE, 0.75)
        c.set_line_width(2)
        c.arc(bx, by, br, 0, 2 * math.pi)
        c.stroke()
    # lemon slice on the rim
    lx, ly, lr = ox + w * 0.85, oy + 6, w * 0.22
    set_c(c, (250, 226, 80))
    c.arc(lx, ly, lr, 0, 2 * math.pi)
    c.fill()
    set_c(c, (255, 246, 170))
    c.arc(lx, ly, lr * 0.8, 0, 2 * math.pi)
    c.fill()
    set_c(c, (250, 226, 80))
    c.set_line_width(3)
    for k in range(8):
        a = k * math.pi / 4
        c.move_to(lx, ly)
        c.line_to(lx + math.cos(a) * lr * 0.8, ly + math.sin(a) * lr * 0.8)
        c.stroke()
    return s


@lru_cache(maxsize=None)
def beer_mug(w=200):
    hh = int(w * 1.2)
    s, c = g.new_surface(w + 120, hh + 80)
    ox, oy = 30, 50
    rr(c, ox, oy, w, hh, 18)
    gr = cairo.LinearGradient(ox, 0, ox + w, 0)
    gr.add_color_stop_rgb(0, 0.85, 0.55, 0.10)
    gr.add_color_stop_rgb(0.5, 1.0, 0.75, 0.25)
    gr.add_color_stop_rgb(1, 0.8, 0.5, 0.1)
    c.set_source(gr)
    c.fill()
    set_c(c, WHITE)
    for k in range(5):
        c.arc(ox + w * (0.1 + 0.2 * k), oy + 4, w * 0.14, 0, 2 * math.pi)
        c.fill()
    c.set_line_width(w * 0.09)
    set_c(c, (240, 200, 120))
    c.arc(ox + w + w * 0.05, oy + hh * 0.5, w * 0.26, -math.pi / 2, math.pi / 2)
    c.stroke()
    return s


# ----------------------------------------------------------------------------------------- the yeast ---
@lru_cache(maxsize=None)
def yeast_sprite(r=40, seed=0, bud=True):
    """A cartoon yeast cell: oval, glossy, with a small bud."""
    s, c = g.new_surface(r * 4, r * 4)
    cx, cy = r * 2, r * 2
    for (x, y, rad) in ((cx, cy, r),) + (((cx + r * 0.85, cy - r * 0.6, r * 0.45),) if bud else ()):
        gr = cairo.RadialGradient(x - rad * 0.3, y - rad * 0.3, rad * 0.1, x, y, rad)
        gr.add_color_stop_rgb(0, 1.0, 0.95, 0.80)
        gr.add_color_stop_rgb(0.7, 0.92, 0.78, 0.45)
        gr.add_color_stop_rgb(1, 0.70, 0.52, 0.25)
        c.set_source(gr)
        c.save()
        c.translate(x, y)
        c.scale(1.0, 0.85)
        c.arc(0, 0, rad, 0, 2 * math.pi)
        c.restore()
        c.fill()
    set_c(c, (120, 80, 40), 0.6)
    c.arc(cx + r * 0.1, cy + r * 0.05, r * 0.25, 0, 2 * math.pi)
    c.fill()
    return s


def bubbles(c, t, x0, x1, y_bottom, y_top, n=30, seed=3, a=0.8, rmax=10):
    r = np.random.default_rng(seed)
    xs, ph, sp, rs = r.uniform(x0, x1, n), r.uniform(0, 1, n), r.uniform(0.3, 0.8, n), r.uniform(3, rmax, n)
    for j in range(n):
        u = (ph[j] + t * sp[j]) % 1.0
        y = y_bottom - (y_bottom - y_top) * u
        x = xs[j] + 6 * math.sin(t * 3 + j)
        set_c(c, WHITE, a * (1 - u) ** 0.5)
        c.set_line_width(2.5)
        c.arc(x, y, rs[j], 0, 2 * math.pi)
        c.stroke()


def meter(c, cx, cy, r, val, vmax=8.0, label=None, col=GOLD, a=1.0):
    """A half-dial gauge for alcohol %, needle at val."""
    c.save()
    c.set_line_width(r * 0.16)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    set_c(c, WHITE, 0.15 * a)
    c.arc(cx, cy, r, math.pi, 2 * math.pi)
    c.stroke()
    u = clamp(val / vmax)
    gr = cairo.LinearGradient(cx - r, 0, cx + r, 0)
    gr.add_color_stop_rgba(0, *rgb(TEAL, a))
    gr.add_color_stop_rgba(0.5, *rgb(GOLD, a))
    gr.add_color_stop_rgba(1, *rgb(RED, a))
    c.set_source(gr)
    if u > 0.005:
        c.arc(cx, cy, r, math.pi, math.pi + math.pi * u)
        c.stroke()
    ang = math.pi + math.pi * u
    set_c(c, WHITE, a)
    c.set_line_width(r * 0.05)
    c.move_to(cx, cy)
    c.line_to(cx + math.cos(ang) * r * 0.85, cy + math.sin(ang) * r * 0.85)
    c.stroke()
    c.arc(cx, cy, r * 0.08, 0, 2 * math.pi)
    c.fill()
    c.restore()


# ------------------------------------------------------------------------------------- calendar wheel ---
MONTHS = ["జన", "ఫిబ్ర", "మార్చి", "ఏప్రి", "మే", "జూన్", "జులై", "ఆగ", "సెప్టె", "అక్టో", "నవం", "డిసెం"]
SEASONS = [  # (name, first month index, last month index inclusive (fractional ok), colour, ring)
    ("పొద్దాడు", 1, 2.999, GOLD, 0),
    ("పరుపు", 3, 5.5, ROSE, 0),
    ("పండు తాడు", 5.5, 11.999, SAFFRON, 0),
    ("ఈత", 10.5, 13.6, ICE, 1),
]


@lru_cache(maxsize=None)
def month_label(i, size=40, col=(230, 226, 214)):
    return g.text(((MONTHS[i], col),), size, "x", 0, True, "NotoSansTelugu-Bold.ttf")


def calendar_wheel(c, cx, cy, r, rot=0.0, lit=None, show=1.0, t=0.0, focus=None):
    """The kallu calendar: twelve months round a ring, season arcs outside (thati) and inside (eetha).
    rot turns the wheel (radians); lit = set of season indices drawn bright; focus = season index pulsed."""
    if show <= 0:
        return
    c.save()
    # base disc
    gr = cairo.RadialGradient(cx, cy, r * 0.2, cx, cy, r * 1.25)
    gr.add_color_stop_rgba(0, 0.12, 0.08, 0.06, 0.85 * show)
    gr.add_color_stop_rgba(1, 0.04, 0.03, 0.03, 0.0)
    c.set_source(gr)
    c.arc(cx, cy, r * 1.25, 0, 2 * math.pi)
    c.fill()
    set_c(c, (255, 220, 160), 0.35 * show)
    c.set_line_width(3)
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.stroke()
    c.arc(cx, cy, r * 0.62, 0, 2 * math.pi)
    c.stroke()
    for i in range(12):
        a = rot - math.pi / 2 + (i + 0.5) * 2 * math.pi / 12
        a_line = rot - math.pi / 2 + i * 2 * math.pi / 12
        set_c(c, (255, 220, 160), 0.25 * show)
        c.set_line_width(2)
        c.move_to(cx + math.cos(a_line) * r * 0.62, cy + math.sin(a_line) * r * 0.62)
        c.line_to(cx + math.cos(a_line) * r, cy + math.sin(a_line) * r)
        c.stroke()
        lab = month_label(i, int(r * 0.11))
        blit(c, lab, cx + math.cos(a) * r * 0.81, cy + math.sin(a) * r * 0.81, 1.0, show)
    for j, (name, m0, m1, col, ring) in enumerate(SEASONS):
        a0 = rot - math.pi / 2 + m0 * 2 * math.pi / 12
        a1 = rot - math.pi / 2 + (m1 + 0.001) * 2 * math.pi / 12
        rad = r * 1.1 if ring == 0 else r * 0.52
        on = lit is None or j in lit
        al = (0.95 if on else 0.22) * show
        if focus == j:
            al = show * (0.8 + 0.2 * math.sin(t * 8))
            c.set_line_width(r * 0.13)
            set_c(c, col, 0.25 * show)
            c.arc(cx, cy, rad, a0, a1)
            c.stroke()
        c.set_line_width(r * (0.075 if ring == 0 else 0.06))
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        set_c(c, col, al)
        c.arc(cx, cy, rad, a0 + 0.03, a1 - 0.03)
        c.stroke()
    c.restore()


# ------------------------------------------------------------------------------------------ munjalu ---
@lru_cache(maxsize=None)
def munjalu_sprite(size=420):
    """A palmyra fruit cut open at the top: dark husk, three translucent jelly kernels (ముంజలు)."""
    s, c = g.new_surface(size, size)
    cx, cy, R = size / 2, size * 0.56, size * 0.4
    gr = cairo.RadialGradient(cx - R * 0.3, cy - R * 0.3, R * 0.1, cx, cy, R)
    gr.add_color_stop_rgb(0, *rgb((110, 70, 90))[:3])
    gr.add_color_stop_rgb(1, *rgb((40, 20, 30))[:3])
    c.set_source(gr)
    c.arc(cx, cy, R, 0, 2 * math.pi)
    c.fill()
    # cut top: the fibrous cream flesh ring
    c.save()
    c.translate(cx, cy - R * 0.35)
    c.scale(1.0, 0.55)
    set_c(c, (236, 214, 160))
    c.arc(0, 0, R * 0.92, 0, 2 * math.pi)
    c.fill()
    for k, (dx, dy) in enumerate(((-0.42, 0.1), (0.42, 0.1), (0.0, -0.38))):
        x, y, rk = dx * R, dy * R, R * 0.34
        gr = cairo.RadialGradient(x - rk * 0.3, y - rk * 0.3, rk * 0.05, x, y, rk)
        gr.add_color_stop_rgba(0, 1.0, 1.0, 0.98, 0.98)
        gr.add_color_stop_rgba(0.6, 0.88, 0.92, 0.86, 0.9)
        gr.add_color_stop_rgba(1, 0.70, 0.76, 0.66, 0.9)
        c.set_source(gr)
        c.arc(x, y, rk, 0, 2 * math.pi)
        c.fill()
        set_c(c, WHITE, 0.9)
        c.arc(x - rk * 0.35, y - rk * 0.35, rk * 0.18, 0, 2 * math.pi)
        c.fill()
    c.restore()
    return s


# ----------------------------------------------------------------------------------- small sprites ---
@lru_cache(maxsize=None)
def seedling_sprite(h=200):
    s, c = g.new_surface(int(h * 1.2), h + 10)
    cx, by = h * 0.6, h
    for ang, L in ((-2.1, 0.8), (-1.6, 1.0), (-1.1, 0.8)):
        x1, y1 = cx + math.cos(ang) * h * 0.55 * L, by + math.sin(ang) * h * 0.9 * L
        set_c(c, (110, 170, 80))
        c.move_to(cx - 6, by)
        c.curve_to(cx - 6, by - h * 0.3, x1 - 8, y1 + 20, x1, y1)
        c.curve_to(x1 + 8, y1 + 20, cx + 6, by - h * 0.3, cx + 6, by)
        c.close_path()
        c.fill()
    return s


@lru_cache(maxsize=None)
def person_sprite(h=300, col=(230, 236, 246)):
    s, c = g.new_surface(int(h * 0.5), h + 10)
    x = h * 0.25
    set_c(c, col)
    c.arc(x, h * 0.12, h * 0.09, 0, 2 * math.pi)
    c.fill()
    rr(c, x - h * 0.12, h * 0.23, h * 0.24, h * 0.4, h * 0.08)
    c.fill()
    rr(c, x - h * 0.11, h * 0.55, h * 0.09, h * 0.45, h * 0.04)
    c.fill()
    rr(c, x + h * 0.02, h * 0.55, h * 0.09, h * 0.45, h * 0.04)
    c.fill()
    return s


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
    al = min(1.0, u / (0.10 if slam else 0.35))
    if t1 is not None:
        al *= min(1.0, (t1 - t) / 0.25)
    k = (1.0 + 0.3 * (1 - ease_out(min(1.0, u / 0.2)))) if slam else (1.05 - 0.05 * ease_out(min(1.0, u / 0.8)))
    k *= 1.0 + 0.01 * u
    spr = te_title(s, size, tuple(col), tuple(glow) if glow else None)
    if spr.get_width() * k > maxw:
        k = maxw / spr.get_width()
    blit(c, spr, x, y + (0 if slam else 12 * (1 - min(1.0, u / 0.5))), k, al * a)


@lru_cache(maxsize=None)
def chip(text, size=44, col=GOLD, fill=(28, 18, 10), fg=WHITE, border=True):
    return g.pill(((text, fg),), size, fill=fill, border=col if border else None, bw=4, padx=30, pady=14,
                  te_font="NotoSansTelugu-Bold.ttf")


@lru_cache(maxsize=None)
def name_card(text, sub, col, w=300, h=210, icon=None):
    """A kallu name card for the avatar's lower panel: coloured top band, Telugu name, a small sub-label."""
    s, c = g.new_surface(w + 40, h + 40)
    ox, oy = 20, 20
    rr(c, ox, oy, w, h, 26)
    gr = cairo.LinearGradient(0, oy, 0, oy + h)
    gr.add_color_stop_rgb(0, *rgb(mix(col, (20, 14, 10), 0.72))[:3])
    gr.add_color_stop_rgb(1, *rgb((18, 12, 10))[:3])
    c.set_source(gr)
    c.fill_preserve()
    set_c(c, col)
    c.set_line_width(5)
    c.stroke()
    im = g.surface_to_pil(s)
    tx = g.text_pil(((text, WHITE),), 50 if len(text) < 7 else 42, "x", 0, True, "Ramabhadra-Regular.ttf")
    im.alpha_composite(tx, (ox + (w - tx.width) // 2, oy + int(h * 0.30)))
    if sub:
        st = g.text_pil(((sub, col),), 30, "x", 0, False, "NotoSansTelugu-Bold.ttf")
        im.alpha_composite(st, (ox + (w - st.width) // 2, oy + int(h * 0.68)))
    return g.pil_to_surface(g.soft_shadow(im, 12, 0.6, 8))


def lower_panel(c, y0, a=1.0, col=(16, 10, 8)):
    """The avatar's lower panel: an opaque dark-earth band with a gold edge and faint palm silhouettes."""
    if a <= 0:
        return
    c.save()
    gr = cairo.LinearGradient(0, y0, 0, H)
    gr.add_color_stop_rgba(0, *rgb(mix(col, (60, 36, 20), 0.5), a))
    gr.add_color_stop_rgba(1, *rgb(col, a))
    c.set_source(gr)
    c.rectangle(0, y0, W, H - y0)
    c.fill()
    for x, hh, seed in ((80, 300, 4), (230, 220, 5), (870, 280, 6), (1010, 200, 7)):
        spr = palmyra_sprite(hh, seed, True)
        c.save()
        c.rectangle(0, y0, W, H - y0)
        c.clip()
        blit(c, spr, x, H - spr.get_height() / 2 + 20, 1.0, 0.35 * a)
        c.restore()
    gr = cairo.LinearGradient(0, 0, W, 0)
    gr.add_color_stop_rgba(0, *rgb(GOLD, 0))
    gr.add_color_stop_rgba(0.5, *rgb(GOLD, 0.95 * a))
    gr.add_color_stop_rgba(1, *rgb(GOLD, 0))
    c.set_source(gr)
    c.rectangle(0, y0 - 2, W, 5)
    c.fill()
    c.restore()


def rain(c, t, a=0.6, n=160, seed=4, ang=0.18):
    r = np.random.default_rng(seed)
    xs, ys, sp, ln = r.uniform(-200, W + 200, n), r.uniform(0, H, n), r.uniform(1800, 2600, n), r.uniform(40, 90, n)
    c.set_line_width(2)
    for j in range(n):
        y = (ys[j] + t * sp[j]) % (H + 200) - 100
        x = xs[j] - (y * ang)
        set_c(c, (200, 214, 230), a * (0.4 + 0.6 * (j % 3) / 2))
        c.move_to(x, y)
        c.line_to(x - ln[j] * ang, y + ln[j])
        c.stroke()


def mist(c, t, y, a=0.5, col=(200, 220, 240)):
    for j in range(5):
        x = (j * 300 + t * 20 * (1 + j % 2)) % (W + 700) - 350
        cn.add_blit(c, cn.halo(330, col), x, y + 40 * math.sin(j * 1.7), 1.0, a * 0.35)


def fireflies(c, t, a=0.8, n=26, seed=9, y0=600, y1=1500):
    r = np.random.default_rng(seed)
    xs, ys, ph = r.uniform(0, W, n), r.uniform(y0, y1, n), r.uniform(0, 6.28, n)
    for j in range(n):
        x = xs[j] + 30 * math.sin(t * 0.7 + ph[j])
        y = ys[j] + 24 * math.cos(t * 0.5 + ph[j] * 1.3)
        al = a * (0.4 + 0.6 * (0.5 + 0.5 * math.sin(t * 3 + ph[j])))
        cn.add_blit(c, g.soft_dot(7, (255, 214, 120)), x, y, 1.0, al)
