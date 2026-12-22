"""Drawing kit for the AI wedding reel (cairo + numpy, sprites cached).

A techno-noir look: a dark lab in cold cyan, and a warm gold-and-marigold wedding that the machines drift into.
Agents (small glowing bots), the EIM1 core, a chip, the employee at a desk, message bubbles, viral cards, the mandap
with string lights and garlands, the bots in wedding clothes, a game HUD, the monitor's eye, a sandbox cube, server
racks, a swarm, and the 2-day timeline. Everything drawn in code; no logos.
"""
import math
from functools import lru_cache

import cairocffi as cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import gfx as g
import cine as cn
from gfx import W, H, blit

CYAN = (96, 206, 255)
TEAL = (70, 232, 210)
ICE = (200, 236, 255)
GOLD = (255, 204, 120)
MARI = (255, 146, 40)
ROSE = (255, 96, 128)
RED = (255, 62, 74)
VIOLET = (178, 120, 255)
WHITE = (255, 255, 255)
SOFTW = (226, 232, 246)
INK = (4, 6, 14)


def rgb(col, a=1.0):
    return g.rgb(col, a)


def set_c(c, col, a=1.0):
    c.set_source_rgba(*g.rgb(col, a))


def rrect(c, x, y, w, h, r):
    g.rounded_rect(c, x, y, w, h, r)


def surf(w, h):
    return g.new_surface(int(w), int(h))


def blur_surface(s, r):
    im = g.surface_to_pil(s).filter(ImageFilter.GaussianBlur(r))
    return g.pil_to_surface(im)


def glowed(s, r, k=1.0):
    """A sprite with its own soft glow added under it."""
    im = g.surface_to_pil(s)
    gl = im.filter(ImageFilter.GaussianBlur(r))
    if k != 1.0:
        a = np.asarray(gl).astype(np.float32)
        a[..., 3] = np.clip(a[..., 3] * k, 0, 255)
        gl = Image.fromarray(a.astype(np.uint8))
    out = Image.alpha_composite(gl, im)
    return g.pil_to_surface(out)


def pad_sprite(s, p):
    w, h = s.get_width(), s.get_height()
    o, c = surf(w + 2 * p, h + 2 * p)
    c.set_source_surface(s, p, p)
    c.paint()
    return o


# --------------------------------------------------------------------------------------------- backgrounds ---
def lab_bg(c, t, tint=(6, 12, 30), floor=True, a=1.0, grid_y=1360):
    """Dark lab: a deep gradient, a perspective floor grid, slow bokeh."""
    cn.grad_v(c, 0, 0, W, H, [(0, (2, 3, 9)), (0.55, tint), (1, (2, 3, 8))], a)
    if floor:
        c.save()
        vx, vy = W / 2, grid_y - 260
        for k in range(-14, 15):
            x1 = W / 2 + k * 170
            set_c(c, CYAN, 0.10 * a * (1 - abs(k) / 15))
            c.set_line_width(2)
            c.move_to(vx + (x1 - vx) * 0.02, grid_y)
            c.line_to(x1, H + 40)
            c.stroke()
        for j in range(12):
            u = (j + (t * 0.6) % 1) / 12
            y = grid_y + (H - grid_y + 40) * u ** 2.2
            set_c(c, CYAN, 0.12 * a * u)
            c.set_line_width(1.5 + 1.5 * u)
            c.move_to(0, y)
            c.line_to(W, y)
            c.stroke()
        c.restore()
    bokeh(c, t, a=0.6 * a)


BOKEH = [(float(x), float(y), float(r), float(p), int(k)) for x, y, r, p, k in
         zip(np.random.default_rng(31).uniform(0, W, 22), np.random.default_rng(32).uniform(0, H * 0.8, 22),
             np.random.default_rng(33).uniform(40, 120, 22), np.random.default_rng(34).uniform(0, 6.3, 22),
             np.random.default_rng(35).integers(0, 3, 22))]


def bokeh(c, t, a=0.6, cols=(CYAN, TEAL, VIOLET), dx=0.0):
    for x, y, r, p, k in BOKEH:
        xx = (x + dx + 14 * math.sin(t * 0.3 + p)) % (W + 200) - 100
        yy = y + 18 * math.sin(t * 0.21 + p * 2)
        al = a * (0.10 + 0.06 * math.sin(t * 0.8 + p))
        cn.add_blit(c, cn.halo(int(r), cols[k % len(cols)]), xx, yy, 1.0, al)


def warm_bg(c, t, a=1.0):
    cn.grad_v(c, 0, 0, W, H, [(0, (10, 4, 14)), (0.5, (36, 12, 26)), (0.85, (60, 22, 20)), (1, (20, 8, 10))], a)
    bokeh(c, t, a=0.9 * a, cols=(GOLD, MARI, ROSE))


def scanlines(c, a=0.06):
    c.save()
    set_c(c, (0, 0, 0), a)
    for y in range(0, H, 6):
        c.rectangle(0, y, W, 2)
    c.fill()
    c.restore()


# ------------------------------------------------------------------------------------------------- agents ---
@lru_cache(maxsize=None)
def agent_sprite(size, col=CYAN, mood="calm", lead=False):
    """A small bot: a rounded screen-head with a visor, two eyes, an antenna. size = head width."""
    s = size
    pad = int(s * 0.6)
    o, c = surf(s + 2 * pad, s * 1.25 + 2 * pad)
    x0, y0 = pad, pad + s * 0.25
    # antenna
    set_c(c, col, 0.9)
    c.set_line_width(max(1.5, s * 0.04))
    c.move_to(x0 + s / 2, y0)
    c.line_to(x0 + s / 2, y0 - s * 0.16)
    c.stroke()
    c.arc(x0 + s / 2, y0 - s * 0.2, s * 0.06, 0, 2 * math.pi)
    c.fill()
    # head
    gr = cairo.LinearGradient(0, y0, 0, y0 + s * 0.86)
    gr.add_color_stop_rgba(0, 0.13, 0.17, 0.27, 1)
    gr.add_color_stop_rgba(1, 0.05, 0.07, 0.13, 1)
    rrect(c, x0, y0, s, s * 0.86, s * 0.26)
    c.set_source(gr)
    c.fill_preserve()
    set_c(c, col, 0.95)
    c.set_line_width(max(1.5, s * 0.05))
    c.stroke()
    # visor
    rrect(c, x0 + s * 0.12, y0 + s * 0.2, s * 0.76, s * 0.42, s * 0.18)
    set_c(c, (2, 4, 10), 1)
    c.fill()
    # eyes
    ey = y0 + s * 0.41
    for ex in (x0 + s * 0.34, x0 + s * 0.66):
        if mood == "happy":
            c.set_line_width(s * 0.06)
            set_c(c, col, 1)
            c.arc(ex, ey + s * 0.04, s * 0.08, math.pi * 1.1, math.pi * 1.9)
            c.stroke()
        elif mood == "sly":
            rrect(c, ex - s * 0.09, ey - s * 0.02, s * 0.18, s * 0.06, s * 0.03)
            set_c(c, col, 1)
            c.fill()
        else:
            rrect(c, ex - s * 0.055, ey - s * 0.09, s * 0.11, s * 0.18, s * 0.05)
            set_c(c, col, 1)
            c.fill()
    if lead:   # a small crown for the lead agent
        cx, cy = x0 + s / 2, y0 - s * 0.32
        set_c(c, GOLD, 1)
        c.move_to(cx - s * 0.2, cy + s * 0.08)
        for k, (dx, dy) in enumerate(((-0.2, -0.1), (-0.1, 0.0), (0.0, -0.14), (0.1, 0.0), (0.2, -0.1),
                                      (0.2, 0.08))):
            c.line_to(cx + dx * s, cy + dy * s)
        c.close_path()
        c.fill()
    return glowed(o, s * 0.12, 0.9)


@lru_cache(maxsize=None)
def bot_body_sprite(size, col=CYAN, outfit=None, mood="calm"):
    """A full bot figure (head + body), optionally in wedding clothes: outfit in (None, 'red', 'cream')."""
    s = size
    pad = int(s * 0.5)
    hw = s * 0.62
    o, c = surf(s + 2 * pad, s * 2.25 + 2 * pad)
    cx = pad + s / 2
    top = pad + s * 0.25
    # body
    bt = top + hw * 0.95
    body = [(cx - s * 0.32, bt), (cx + s * 0.32, bt), (cx + s * 0.46, bt + s * 1.25), (cx - s * 0.46, bt + s * 1.25)]
    c.move_to(*body[0])
    for p in body[1:]:
        c.line_to(*p)
    c.close_path()
    if outfit == "red":
        gr = cairo.LinearGradient(0, bt, 0, bt + s * 1.25)
        gr.add_color_stop_rgba(0, *rgb((190, 26, 46)))
        gr.add_color_stop_rgba(1, *rgb((120, 10, 30)))
        c.set_source(gr)
    elif outfit == "cream":
        gr = cairo.LinearGradient(0, bt, 0, bt + s * 1.25)
        gr.add_color_stop_rgba(0, *rgb((246, 226, 186)))
        gr.add_color_stop_rgba(1, *rgb((200, 170, 120)))
        c.set_source(gr)
    else:
        set_c(c, (18, 26, 44))
    c.fill_preserve()
    set_c(c, GOLD if outfit else col, 0.9)
    c.set_line_width(s * 0.035)
    c.stroke()
    if outfit:
        # gold borders and a drape / sash
        set_c(c, GOLD, 0.95)
        c.set_line_width(s * 0.07)
        c.move_to(cx - s * 0.45, bt + s * 1.15)
        c.line_to(cx + s * 0.45, bt + s * 1.15)
        c.stroke()
        c.set_line_width(s * 0.09)
        c.move_to(cx - s * 0.30, bt + s * 0.02)
        c.curve_to(cx - s * 0.05, bt + s * 0.5, cx + s * 0.2, bt + s * 0.7, cx + s * 0.42, bt + s * 1.0)
        set_c(c, (255, 186, 70) if outfit == "red" else (190, 40, 60), 0.95)
        c.stroke()
        # garland
        for k in range(15):
            a = math.pi * (0.1 + 0.8 * k / 14)
            px, py = cx + math.cos(a) * s * 0.3, bt - s * 0.02 + math.sin(a) * s * 0.42
            set_c(c, MARI if k % 2 else (255, 214, 64), 1)
            c.arc(px, py, s * 0.055, 0, 2 * math.pi)
            c.fill()
    # arms
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for sgn in (-1, 1):
        c.move_to(cx + sgn * s * 0.33, bt + s * 0.12)
        c.curve_to(cx + sgn * s * 0.52, bt + s * 0.45, cx + sgn * s * 0.5, bt + s * 0.7, cx + sgn * s * 0.36,
                   bt + s * 0.86)
        set_c(c, GOLD if outfit else col, 0.95)
        c.set_line_width(s * 0.11)
        c.stroke_preserve()
        set_c(c, (30, 36, 52))
        c.set_line_width(s * 0.07)
        c.stroke()
    # head on top
    head = agent_sprite(int(hw), col, mood)
    hs = head.get_width()
    c.set_source_surface(head, cx - hs / 2, bt - hs * 0.98)
    c.paint()
    return o


@lru_cache(maxsize=None)
def core_sprite(d):
    """The EIM1 core: a glowing sphere with fine lines."""
    pad = d // 2
    o, c = surf(d + 2 * pad, d + 2 * pad)
    cx = cy = pad + d / 2
    r = d / 2
    gr = cairo.RadialGradient(cx - r * 0.25, cy - r * 0.3, r * 0.05, cx, cy, r)
    gr.add_color_stop_rgba(0, 0.95, 1.0, 1.0, 1)
    gr.add_color_stop_rgba(0.25, *rgb((120, 220, 255)))
    gr.add_color_stop_rgba(0.7, *rgb((20, 80, 170)))
    gr.add_color_stop_rgba(1, *rgb((6, 18, 50)))
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.set_source(gr)
    c.fill()
    c.save()
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.clip()
    set_c(c, ICE, 0.25)
    c.set_line_width(max(1.0, d * 0.004))
    for k in range(1, 8):
        yy = cy - r + 2 * r * k / 8
        ww = math.sqrt(max(0.0, r * r - (yy - cy) ** 2))
        c.save()
        c.translate(cx, yy)
        c.scale(max(1e-3, ww), max(1e-3, ww * 0.18))
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        c.stroke()
    for k in range(6):
        c.save()
        c.translate(cx, cy)
        c.scale(max(1e-3, r * abs(math.cos(math.pi * k / 6))), r)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        c.stroke()
    c.restore()
    return o


def draw_core(c, t, x, y, d, a=1.0, col=CYAN):
    cn.add_blit(c, cn.halo(int(d * 1.3), col), x, y, 1.0, 0.55 * a)
    blit(c, core_sprite(512), x, y, d / 512, a)
    c.save()
    c.translate(x, y)
    for k, (rx, tilt, sp) in enumerate(((0.78, 0.28, 0.7), (0.92, -0.35, -0.5), (1.05, 0.12, 0.35))):
        c.save()
        c.rotate(tilt + t * 0.05 * (k + 1))
        c.scale(1.0, 0.3)
        c.set_line_width(3.0 / 0.3 * 0.5)
        set_c(c, col, 0.55 * a)
        a0 = t * sp
        c.arc(0, 0, d * rx, a0, a0 + math.pi * 1.4)
        c.stroke()
        c.restore()
    c.restore()


@lru_cache(maxsize=None)
def chip_sprite(size):
    s = size
    pad = int(s * 0.12)
    o, c = surf(s + 2 * pad, s + 2 * pad)
    x0 = y0 = pad
    # pins
    set_c(c, (214, 170, 90), 1)
    n = 14
    for k in range(n):
        u = (k + 0.5) / n
        for (px, py, w_, h_) in ((x0 + s * u - s * 0.012, y0 - pad * 0.9, s * 0.024, pad * 1.1),
                                 (x0 + s * u - s * 0.012, y0 + s - pad * 0.2, s * 0.024, pad * 1.1),
                                 (x0 - pad * 0.9, y0 + s * u - s * 0.012, pad * 1.1, s * 0.024),
                                 (x0 + s - pad * 0.2, y0 + s * u - s * 0.012, pad * 1.1, s * 0.024)):
            c.rectangle(px, py, w_, h_)
    c.fill()
    # package
    rrect(c, x0, y0, s, s, s * 0.04)
    gr = cairo.LinearGradient(x0, y0, x0 + s, y0 + s)
    gr.add_color_stop_rgba(0, *rgb((30, 36, 46)))
    gr.add_color_stop_rgba(1, *rgb((10, 12, 18)))
    c.set_source(gr)
    c.fill()
    # die
    m = s * 0.18
    rrect(c, x0 + m, y0 + m, s - 2 * m, s - 2 * m, s * 0.02)
    gr = cairo.LinearGradient(x0 + m, y0 + m, x0 + s - m, y0 + s - m)
    gr.add_color_stop_rgba(0, *rgb((40, 60, 90)))
    gr.add_color_stop_rgba(0.5, *rgb((70, 110, 150)))
    gr.add_color_stop_rgba(1, *rgb((24, 36, 60)))
    c.set_source(gr)
    c.fill()
    r = np.random.default_rng(7)
    cells = 8
    cw = (s - 2 * m) / cells
    for i in range(cells):
        for j in range(cells):
            v = r.uniform(0.1, 0.5)
            rrect(c, x0 + m + i * cw + cw * 0.08, y0 + m + j * cw + cw * 0.08, cw * 0.84, cw * 0.84, cw * 0.06)
            set_c(c, (120, 190, 255) if r.uniform() > 0.2 else (255, 200, 120), v * 0.6)
            c.fill()
    # traces
    set_c(c, (214, 170, 90), 0.5)
    c.set_line_width(s * 0.006)
    for k in range(18):
        u = (k + 0.5) / 18
        c.move_to(x0 + s * u, y0 + s * 0.02)
        c.line_to(x0 + s * u, y0 + m * 0.9)
        c.move_to(x0 + s * u, y0 + s * 0.98)
        c.line_to(x0 + s * u, y0 + s - m * 0.9)
    c.stroke()
    return o


# --------------------------------------------------------------------------------------------- the lab ---
@lru_cache(maxsize=None)
def desk_sprite(w):
    """The employee from behind at a desk with three glowing monitors (w = scene width)."""
    s = w / 1000
    o, c = surf(w, 900 * s)
    # monitors
    mons = [(150, 120, 300, 200, -0.18), (350, 90, 300, 210, 0.0), (650, 120, 300, 200, 0.18)]
    for mx, my, mw, mh, sk in mons:
        x, y, ww, hh = mx * s, my * s, mw * s, mh * s
        rrect(c, x - 8 * s, y - 8 * s, ww + 16 * s, hh + 16 * s, 10 * s)
        set_c(c, (10, 12, 18))
        c.fill()
        gr = cairo.LinearGradient(0, y, 0, y + hh)
        gr.add_color_stop_rgba(0, *rgb((24, 60, 110)))
        gr.add_color_stop_rgba(1, *rgb((8, 24, 52)))
        c.rectangle(x, y, ww, hh)
        c.set_source(gr)
        c.fill()
        r = np.random.default_rng(int(mx))
        for k in range(11):
            ly = y + 16 * s + k * 16 * s
            lx = x + 16 * s + r.integers(0, 4) * 18 * s
            lw = r.uniform(0.2, 0.7) * ww
            set_c(c, (CYAN, TEAL, GOLD, ICE)[r.integers(0, 4)], 0.75)
            rrect(c, lx, ly, min(lw, x + ww - 16 * s - lx), 6 * s, 3 * s)
            c.fill()
        set_c(c, (12, 14, 20))
        c.rectangle(x + ww / 2 - 12 * s, y + hh + 8 * s, 24 * s, 60 * s)
        c.fill()
    # desk
    set_c(c, (10, 12, 20))
    c.rectangle(0, 400 * s, w, 40 * s)
    c.fill()
    gr = cairo.LinearGradient(0, 398 * s, 0, 412 * s)
    gr.add_color_stop_rgba(0, *rgb(CYAN, 0.5))
    gr.add_color_stop_rgba(1, *rgb(CYAN, 0))
    c.set_source(gr)
    c.rectangle(0, 398 * s, w, 14 * s)
    c.fill()
    # person from behind (head, neck, shoulders, chair)
    px = 500 * s
    set_c(c, (6, 8, 14))
    c.move_to(px - 260 * s, 900 * s)
    c.curve_to(px - 250 * s, 640 * s, px - 200 * s, 560 * s, px - 90 * s, 540 * s)
    c.line_to(px + 90 * s, 540 * s)
    c.curve_to(px + 200 * s, 560 * s, px + 250 * s, 640 * s, px + 260 * s, 900 * s)
    c.close_path()
    c.fill()
    c.rectangle(px - 40 * s, 480 * s, 80 * s, 80 * s)
    c.fill()
    c.save()
    c.translate(px, 420 * s)
    c.scale(1.0, 1.15)
    c.arc(0, 0, 82 * s, 0, 2 * math.pi)
    c.restore()
    c.fill()
    # hair texture + rim light from the screens
    c.save()
    c.translate(px, 420 * s)
    c.scale(1.0, 1.15)
    c.arc(0, 0, 82 * s, math.pi * 1.05, math.pi * 1.95)
    c.restore()
    set_c(c, CYAN, 0.55)
    c.set_line_width(4 * s)
    c.stroke()
    c.move_to(px - 250 * s, 700 * s)
    c.curve_to(px - 240 * s, 610 * s, px - 190 * s, 565 * s, px - 90 * s, 548 * s)
    c.move_to(px + 250 * s, 700 * s)
    c.curve_to(px + 240 * s, 610 * s, px + 190 * s, 565 * s, px + 90 * s, 548 * s)
    set_c(c, CYAN, 0.35)
    c.set_line_width(5 * s)
    c.stroke()
    return o


@lru_cache(maxsize=None)
def rack_sprite(h, seed=1):
    w = h * 0.36
    o, c = surf(w, h)
    gr = cairo.LinearGradient(0, 0, w, 0)
    gr.add_color_stop_rgba(0, *rgb((18, 22, 32)))
    gr.add_color_stop_rgba(0.5, *rgb((30, 36, 50)))
    gr.add_color_stop_rgba(1, *rgb((14, 16, 24)))
    c.rectangle(0, 0, w, h)
    c.set_source(gr)
    c.fill()
    n = 18
    for k in range(n):
        y = h * 0.04 + k * h * 0.92 / n
        rrect(c, w * 0.08, y, w * 0.84, h * 0.92 / n * 0.8, 4)
        set_c(c, (8, 10, 16))
        c.fill()
        set_c(c, (40, 46, 60), 0.8)
        c.set_line_width(1)
        for j in range(6):
            xx = w * 0.42 + j * w * 0.07
            c.move_to(xx, y + 4)
            c.line_to(xx, y + h * 0.92 / n * 0.8 - 4)
        c.stroke()
    return o


def rack_leds(c, x, y, h, t, seed, state=1.0, red=0.0):
    """Blinking LEDs over a rack sprite drawn at (x, y) top-left. state 1 = on, 0 = off."""
    w = h * 0.36
    n = 18
    r = np.random.default_rng(seed)
    ph = r.uniform(0, 6.3, (n, 3))
    sp = r.uniform(2, 9, (n, 3))
    for k in range(n):
        yy = y + h * 0.04 + k * h * 0.92 / n + h * 0.92 / n * 0.4
        for j in range(3):
            xx = x + w * 0.14 + j * w * 0.07
            on = 0.5 + 0.5 * math.sin(t * sp[k, j] + ph[k, j])
            col = RED if red > 0.5 else ((80, 255, 160) if j < 2 else CYAN)
            al = state * (0.35 + 0.65 * (on > 0.3))
            if al <= 0.01:
                continue
            set_c(c, col, al)
            c.arc(xx, yy, max(1.5, h * 0.0045), 0, 2 * math.pi)
            c.fill()


# ---------------------------------------------------------------------------------------- text and cards ---
@lru_cache(maxsize=None)
def bubble(text, width=560, col=CYAN, fill=(14, 22, 40), size=34, icon=None, align="l", font="Inter-SemiBold.otf"):
    """A chat bubble with wrapped text."""
    f = g.font(font, size)
    words, lines, cur = text.split(" "), [], ""
    for w_ in words:
        tryl = (cur + " " + w_).strip()
        if f.getlength(tryl) > width - 60 and cur:
            lines.append(cur)
            cur = w_
        else:
            cur = tryl
    lines.append(cur)
    tw = max(f.getlength(l_) for l_ in lines)
    bw = int(tw + 56 + (60 if icon else 0))
    bh = int(len(lines) * size * 1.3 + 40)
    im = Image.new("RGBA", (bw + 40, bh + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 20 + bw, 20 + bh), radius=26, fill=tuple(fill) + (235,),
                        outline=tuple(col) + (220,), width=3)
    x0 = 48 + (60 if icon else 0)
    for k, l_ in enumerate(lines):
        d.text((x0, 34 + k * size * 1.3), l_, font=f, fill=(240, 246, 255, 255))
    if icon:
        ic = g.surface_to_pil(cn.icon(icon, 46))
        im.alpha_composite(ic, (40, 20 + (bh - 46) // 2))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.putalpha(im.split()[3].filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.5)))
    return g.pil_to_surface(Image.alpha_composite(sh, im))


@lru_cache(maxsize=None)
def viral_card(head, sub, likes, tag="#trending", col=ROSE):
    """A generic social-post card (no real brand): handle, headline, a picture strip, counts."""
    wd, ht = 820, 300
    im = Image.new("RGBA", (wd + 60, ht + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((30, 30, 30 + wd, 30 + ht), radius=34, fill=(250, 250, 252, 255))
    d.ellipse((60, 58, 124, 122), fill=tuple(col) + (255,))
    d.text((140, 60), "viral.news", font=g.font("Inter-ExtraBold.otf", 32), fill=(20, 22, 30, 255))
    d.text((140, 98), tag + "  ·  2m", font=g.font("Inter-SemiBold.otf", 26), fill=(120, 126, 140, 255))
    d.text((60, 150), head, font=g.font("InterDisplay-Black.otf", 54), fill=(16, 18, 26, 255))
    d.text((60, 218), sub, font=g.font("Inter-SemiBold.otf", 32), fill=(70, 76, 90, 255))
    heart = g.surface_to_pil(cn.icon("red-heart", 34))
    im.alpha_composite(heart, (60, 280))
    d.text((104, 280), likes, font=g.font("Inter-ExtraBold.otf", 30), fill=(30, 32, 40, 255))
    fire = g.surface_to_pil(cn.icon("fire", 34))
    im.alpha_composite(fire, (300, 280))
    d.text((344, 280), "Shares 48K", font=g.font("Inter-ExtraBold.otf", 30), fill=(30, 32, 40, 255))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.putalpha(im.split()[3].filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.55)))
    return g.pil_to_surface(Image.alpha_composite(sh, im))


@lru_cache(maxsize=None)
def tag_sprite(text, size=40, col=CYAN, fill=(8, 14, 28), fg=WHITE, font="Inter-ExtraBold.otf", padx=26, pady=14,
               dot=True):
    """A HUD label: rounded box, thin outline, optional status dot."""
    f = g.font(font, size)
    tw = f.getlength(text)
    dw = size * 0.9 if dot else 0
    bw, bh = int(tw + 2 * padx + dw), int(size * 1.25 + 2 * pady)
    im = Image.new("RGBA", (bw + 40, bh + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 20 + bw, 20 + bh), radius=bh // 2 if size < 50 else 22,
                        fill=tuple(fill) + (225,), outline=tuple(col) + (255,), width=3)
    if dot:
        r = size * 0.2
        cx, cy = 20 + padx + r, 20 + bh / 2
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=tuple(col) + (255,))
    d.text((20 + padx + dw, 20 + pady - size * 0.05), text, font=f, fill=tuple(fg) + (255,))
    return glowed(g.pil_to_surface(im), 8, 0.6)


@lru_cache(maxsize=None)
def stamp_sprite(text, size=120, col=RED, rot=-0.12):
    """A rubber-stamp word in a double border."""
    f = g.font("InterDisplay-Black.otf", size)
    tw = f.getlength(text)
    bw, bh = int(tw + size * 0.8), int(size * 1.6)
    im = Image.new("RGBA", (bw + 80, bh + 80), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((40, 40, 40 + bw, 40 + bh), radius=size // 5, outline=tuple(col) + (255,),
                        width=max(6, size // 12))
    d.rounded_rectangle((40 + size // 7, 40 + size // 7, 40 + bw - size // 7, 40 + bh - size // 7),
                        radius=size // 8, outline=tuple(col) + (255,), width=max(3, size // 30))
    d.text((40 + size * 0.4, 40 + size * 0.2), text, font=f, fill=tuple(col) + (255,))
    im = im.rotate(math.degrees(-rot) * -1, resample=Image.BICUBIC, expand=True)
    # worn ink
    a = np.asarray(im).copy()
    r = np.random.default_rng(3)
    noise = r.uniform(0, 1, a.shape[:2])
    a[..., 3] = (a[..., 3] * np.where(noise > 0.12, 1.0, 0.35)).astype(np.uint8)
    return glowed(g.pil_to_surface(Image.fromarray(a)), 10, 0.5)


def big_cross(c, cx, cy, s, u, col=RED, lw=None):
    """Two slashes drawn on (u 0..1)."""
    lw = lw or s * 0.13
    c.save()
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k, (x0, y0, x1, y1) in enumerate(((-1, -1, 1, 1), (1, -1, -1, 1))):
        v = g.clamp(u * 2 - k)
        if v <= 0:
            continue
        set_c(c, (0, 0, 0), 0.4)
        c.set_line_width(lw * 1.3)
        c.move_to(cx + x0 * s / 2, cy + y0 * s / 2 + 8)
        c.line_to(cx + (x0 + (x1 - x0) * v) * s / 2, cy + (y0 + (y1 - y0) * v) * s / 2 + 8)
        c.stroke()
        set_c(c, col, 1)
        c.set_line_width(lw)
        c.move_to(cx + x0 * s / 2, cy + y0 * s / 2)
        c.line_to(cx + (x0 + (x1 - x0) * v) * s / 2, cy + (y0 + (y1 - y0) * v) * s / 2)
        c.stroke()
    c.restore()


# ---------------------------------------------------------------------------------------------- wedding ---
@lru_cache(maxsize=None)
def mandap_sprite(w):
    """A wedding arch: four pillars, a domed canopy, marigold strings, a back curtain glow."""
    s = w / 1000
    h = 1150 * s
    o, c = surf(w, h)
    # canopy dome
    set_c(c, (120, 30, 40))
    c.move_to(60 * s, 300 * s)
    c.curve_to(150 * s, 60 * s, 850 * s, 60 * s, 940 * s, 300 * s)
    c.close_path()
    c.fill()
    gr = cairo.LinearGradient(0, 80 * s, 0, 300 * s)
    gr.add_color_stop_rgba(0, *rgb((255, 196, 90), 0.9))
    gr.add_color_stop_rgba(1, *rgb((190, 60, 40), 0.9))
    c.move_to(90 * s, 300 * s)
    c.curve_to(170 * s, 90 * s, 830 * s, 90 * s, 910 * s, 300 * s)
    c.close_path()
    c.set_source(gr)
    c.fill()
    set_c(c, GOLD, 1)
    c.set_line_width(10 * s)
    c.move_to(40 * s, 305 * s)
    c.line_to(960 * s, 305 * s)
    c.stroke()
    # kalash on top
    c.arc(500 * s, 92 * s, 26 * s, 0, 2 * math.pi)
    c.fill()
    c.move_to(500 * s, 40 * s)
    c.line_to(486 * s, 72 * s)
    c.line_to(514 * s, 72 * s)
    c.close_path()
    c.fill()
    # pillars
    for px in (90, 340, 660, 910):
        gr = cairo.LinearGradient(px * s - 22 * s, 0, px * s + 22 * s, 0)
        gr.add_color_stop_rgba(0, *rgb((150, 100, 40)))
        gr.add_color_stop_rgba(0.5, *rgb((255, 214, 130)))
        gr.add_color_stop_rgba(1, *rgb((130, 80, 30)))
        c.rectangle(px * s - 20 * s, 305 * s, 40 * s, 820 * s)
        c.set_source(gr)
        c.fill()
        for yy in (340, 700, 1080):
            set_c(c, GOLD, 1)
            c.rectangle(px * s - 30 * s, yy * s, 60 * s, 22 * s)
            c.fill()
    # marigold strings hanging from the canopy
    r = np.random.default_rng(5)
    for k in range(26):
        x = (60 + k * 34.5) * s
        ln = (140 + 60 * math.sin(k * 0.7) + (180 if k in (0, 1, 24, 25) else 0)) * s
        for j in range(int(ln / (19 * s))):
            yy = 316 * s + j * 19 * s
            col = (MARI, (255, 214, 64), (255, 120, 30))[(j + k) % 3]
            set_c(c, col, 1)
            c.arc(x + r.uniform(-1.5, 1.5) * s, yy, 9.5 * s, 0, 2 * math.pi)
            c.fill()
    # swags of garland across the front
    for a0, a1 in ((60, 500), (500, 940)):
        for j in range(30):
            u = j / 29
            x = (a0 + (a1 - a0) * u) * s
            yy = (318 + 90 * math.sin(math.pi * u)) * s
            set_c(c, (255, 214, 64) if j % 2 else MARI, 1)
            c.arc(x, yy, 12 * s, 0, 2 * math.pi)
            c.fill()
    # base platform
    gr = cairo.LinearGradient(0, 1110 * s, 0, 1150 * s)
    gr.add_color_stop_rgba(0, *rgb((255, 214, 140)))
    gr.add_color_stop_rgba(1, *rgb((120, 70, 30)))
    c.rectangle(30 * s, 1105 * s, 940 * s, 45 * s)
    c.set_source(gr)
    c.fill()
    return o


def string_lights(c, t, y0, sag, n=3, a=1.0, seed=2):
    """Fairy-light strings across the top of the frame."""
    r = np.random.default_rng(seed)
    for k in range(n):
        yy = y0 + k * 70
        for j in range(28):
            u = j / 27
            x = -40 + (W + 80) * u
            y = yy + sag * math.sin(math.pi * u) + 6 * math.sin(k + j)
            tw = 0.6 + 0.4 * math.sin(t * 3 + j * 1.7 + k)
            col = (GOLD, (255, 236, 190), MARI)[(j + k) % 3]
            cn.add_blit(c, cn.halo(34, col), x, y, 1.0, 0.35 * tw * a)
            blit(c, g.soft_dot(5, (255, 246, 220)), x, y, 1.0, 0.95 * a)


def confetti(c, t, t0, n=70, a=1.0, seed=8, y_top=-50):
    if t < t0:
        return
    r = np.random.default_rng(seed)
    xs, vx, vy = r.uniform(0, W, n), r.uniform(-40, 40, n), r.uniform(220, 420, n)
    ph, sp = r.uniform(0, 6.3, n), r.uniform(2, 6, n)
    cols = [GOLD, MARI, ROSE, (255, 255, 255), TEAL]
    u = t - t0
    for i in range(n):
        x = xs[i] + vx[i] * u + 30 * math.sin(u * sp[i] + ph[i])
        y = y_top + vy[i] * u - (i % 7) * 60
        if y < -30 or y > H + 30:
            continue
        c.save()
        c.translate(x, y)
        c.rotate(u * sp[i] + ph[i])
        c.scale(1.0, abs(math.sin(u * sp[i] * 1.3 + ph[i])) + 0.15)
        set_c(c, cols[i % 5], 0.9 * a)
        c.rectangle(-9, -5, 18, 10)
        c.fill()
        c.restore()


@lru_cache(maxsize=None)
def hud_quest(title, sub):
    """A game quest banner."""
    wd = 760
    im = Image.new("RGBA", (wd + 40, 190), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 20 + wd, 170), radius=18, fill=(12, 10, 24, 220), outline=(255, 204, 120, 255),
                        width=4)
    d.rectangle((20, 20, 34, 170), fill=(255, 204, 120, 255))
    d.text((60, 36), "NEW EVENT", font=g.font("Inter-ExtraBold.otf", 28), fill=(255, 204, 120, 255))
    d.text((60, 72), title, font=g.font("InterDisplay-Black.otf", 52), fill=(255, 255, 255, 255))
    d.text((60, 132), sub, font=g.font("Inter-SemiBold.otf", 26), fill=(200, 206, 220, 255))
    return glowed(g.pil_to_surface(im), 10, 0.5)


@lru_cache(maxsize=None)
def hud_bars():
    """Top-left player HUD: a heart, a bar; top-right minimap."""
    im = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    heart = g.surface_to_pil(cn.icon("red-heart", 44))
    im.alpha_composite(heart, (40, 60))
    d.rounded_rectangle((100, 66, 400, 96), radius=12, fill=(0, 0, 0, 150), outline=(255, 255, 255, 180), width=2)
    d.rounded_rectangle((104, 70, 360, 92), radius=10, fill=(255, 96, 128, 255))
    d.text((100, 106), "LOVE  92/100", font=g.font("Inter-ExtraBold.otf", 24), fill=(255, 255, 255, 220))
    d.ellipse((W - 230, 40, W - 40, 230), fill=(10, 14, 24, 170), outline=(255, 255, 255, 170), width=3)
    for k in range(9):
        ang = k * 0.7
        x, y = W - 135 + 60 * math.cos(ang) * (k % 3) / 2, 135 + 60 * math.sin(ang) * (k % 3) / 2
        d.ellipse((x - 6, y - 6, x + 6, y + 6), fill=(70, 232, 210, 255) if k else (255, 204, 120, 255))
    return g.pil_to_surface(im)


# ------------------------------------------------------------------------------------------ the monitor ---
def draw_eye_monitor(c, t, cx, cy, r, look=0.0, col=CYAN, a=1.0, alarm=0.0):
    """A machine eye: lens rings, an iris that scans, tick marks."""
    cn.add_blit(c, cn.halo(int(r * 1.8), col), cx, cy, 1.0, 0.35 * a)
    c.save()
    for k, (rr, lw, al) in enumerate(((1.0, 6, 0.8), (0.86, 2, 0.5), (0.62, 3, 0.7))):
        set_c(c, col, al * a)
        c.set_line_width(lw)
        c.arc(cx, cy, r * rr, 0, 2 * math.pi)
        c.stroke()
    for k in range(72):
        ang = k / 72 * 2 * math.pi + t * 0.15
        l0 = r * (0.90 if k % 6 else 0.86)
        set_c(c, col, 0.5 * a)
        c.set_line_width(2)
        c.move_to(cx + math.cos(ang) * l0, cy + math.sin(ang) * l0)
        c.line_to(cx + math.cos(ang) * r * 0.97, cy + math.sin(ang) * r * 0.97)
        c.stroke()
    ix = cx + r * 0.18 * math.sin(look)
    iy = cy + r * 0.06 * math.sin(look * 1.7)
    gr = cairo.RadialGradient(ix, iy, 0, ix, iy, r * 0.5)
    ic = tuple(int(lerp_(a_, b_, alarm)) for a_, b_ in zip(col, RED))
    gr.add_color_stop_rgba(0, *rgb(tuple(min(255, v + 80) for v in ic), a))
    gr.add_color_stop_rgba(0.35, *rgb(ic, a))
    gr.add_color_stop_rgba(0.75, *rgb(tuple(v // 2 for v in ic), 0.9 * a))
    gr.add_color_stop_rgba(1, *rgb(tuple(v // 4 for v in ic), 0))
    c.set_source(gr)
    c.arc(ix, iy, r * 0.5, 0, 2 * math.pi)
    c.fill()
    set_c(c, ic, 0.5 * a)
    c.set_line_width(1.5)
    for k in range(40):
        ang = k / 40 * 2 * math.pi
        c.move_to(ix + math.cos(ang) * r * 0.12, iy + math.sin(ang) * r * 0.12)
        c.line_to(ix + math.cos(ang) * r * 0.42, iy + math.sin(ang) * r * 0.42)
    c.stroke()
    set_c(c, (0, 0, 0), a)
    c.arc(ix, iy, r * 0.11, 0, 2 * math.pi)
    c.fill()
    cn.add_blit(c, g.soft_dot(int(r * 0.05) + 2, (255, 255, 255)), ix - r * 0.12, iy - r * 0.12, 1.0, 0.9 * a)
    # scan line
    sy = cy - r + 2 * r * ((t * 0.6) % 1)
    w_ = math.sqrt(max(0.0, r * r - (sy - cy) ** 2))
    set_c(c, col, 0.35 * a)
    c.set_line_width(3)
    c.move_to(cx - w_, sy)
    c.line_to(cx + w_, sy)
    c.stroke()
    c.restore()


def lerp_(a, b, u):
    return a + (b - a) * u


# ------------------------------------------------------------------------------------------- the sandbox ---
def iso(x, y, z, cx, cy, s):
    return cx + (x - y) * s * 0.866, cy + (x + y) * s * 0.5 - z * s


def draw_cube(c, cx, cy, s, col=CYAN, a=1.0, open_k=0.0, t=0.0):
    """A glass wireframe isometric cube (the sandbox). open_k 0..1 turns it red and tears a glowing hole in the
    front-right wall. Returns the projected corners and the hole's centre."""
    P = {k: iso(*k, cx, cy, s) for k in [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (0, 2)]}
    rk = g.clamp(open_k * 2.5)
    ecol = tuple(lerp_(col[i], RED[i], rk) for i in range(3))
    for face in (((-1, -1, 0), (1, -1, 0), (1, -1, 2), (-1, -1, 2)), ((-1, -1, 0), (-1, 1, 0), (-1, 1, 2), (-1, -1, 2)),
                 ((1, -1, 0), (1, 1, 0), (1, 1, 2), (1, -1, 2)), ((-1, 1, 0), (1, 1, 0), (1, 1, 2), (-1, 1, 2))):
        c.move_to(*P[face[0]])
        for p in face[1:]:
            c.line_to(*P[p])
        c.close_path()
        set_c(c, ecol, 0.07 * a)
        c.fill()
    hidden = {((-1, -1, 0), (1, -1, 0)), ((-1, -1, 0), (-1, 1, 0)), ((-1, -1, 0), (-1, -1, 2))}
    edges = [((-1, -1, 0), (1, -1, 0)), ((1, -1, 0), (1, 1, 0)), ((1, 1, 0), (-1, 1, 0)), ((-1, 1, 0), (-1, -1, 0)),
             ((-1, -1, 2), (1, -1, 2)), ((1, -1, 2), (1, 1, 2)), ((1, 1, 2), (-1, 1, 2)), ((-1, 1, 2), (-1, -1, 2)),
             ((-1, -1, 0), (-1, -1, 2)), ((1, -1, 0), (1, -1, 2)), ((-1, 1, 0), (-1, 1, 2)), ((1, 1, 0), (1, 1, 2))]
    for p0, p1 in edges:
        hid = (p0, p1) in hidden or (p1, p0) in hidden
        set_c(c, ecol, (0.35 if hid else 0.95) * a)
        c.set_line_width(3 if hid else 5)
        if hid:
            c.set_dash([10, 10])
        c.move_to(*P[p0])
        c.line_to(*P[p1])
        c.stroke()
        c.set_dash([])
    hole = iso(1, 0, 1, cx, cy, s)
    if open_k > 0.01:
        R = 0.75 * g.ease_out(g.clamp(open_k))
        pts = []
        for i in range(14):
            ang = i / 14 * 2 * math.pi
            r = R * (0.55 + 0.45 * (((i * 37) % 7) / 6))
            pts.append(iso(1, max(-0.95, min(0.95, r * math.cos(ang))), 1 + max(-0.95, min(0.95, r * math.sin(ang))),
                           cx, cy, s))
        c.move_to(*pts[0])
        for p in pts[1:]:
            c.line_to(*p)
        c.close_path()
        set_c(c, (255, 120, 110), 0.85 * a)
        c.fill_preserve()
        set_c(c, (255, 230, 220), 0.9 * a)
        c.set_line_width(3)
        c.stroke()
        cn.add_blit(c, cn.halo(int(90 + 120 * R), RED), hole[0], hole[1], 1.0, (0.6 + 0.2 * math.sin(t * 9)) * a)
    return P, hole


# -------------------------------------------------------------------------------------------- the swarm ---
SWARM = np.random.default_rng(77).normal(0, 1, (700, 4)).astype(np.float32)


def draw_swarm(c, t, cx, cy, spread, u, tx, ty, col=RED, a=1.0, n=700):
    """n dots around (cx, cy); with u 0..1 they stream to (tx, ty)."""
    for i in range(n):
        gx, gy, ph, sp = SWARM[i]
        lag = (i % 50) / 50 * 0.5
        v = g.ease(g.clamp((u - lag) / 0.5))
        x0 = cx + gx * spread + 12 * math.sin(t * (1.5 + sp) + ph)
        y0 = cy + gy * spread * 0.6 + 12 * math.cos(t * (1.3 + sp) + ph)
        x = x0 + (tx + gx * 18 - x0) * v
        y = y0 + (ty + gy * 18 - y0) * v
        set_c(c, col, a * (0.55 + 0.45 * (i % 3 == 0)))
        c.arc(x, y, 3.2 if i % 3 else 4.5, 0, 2 * math.pi)
        c.fill()
