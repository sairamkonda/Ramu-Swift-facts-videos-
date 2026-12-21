"""Drawing kit for the Supermoon reel's cinematic shots (cairo + numpy, everything cached as sprites).

Stars, the Moon with bloom and an anamorphic streak, film titles, silhouettes (palms, a temple gopuram, village
houses, Charminar, a city skyline, hills), the POV hand that holds the pea, the eye that closes, the Telugu-states
night map, film grain and vignette.
"""
import math
from functools import lru_cache

import cairocffi as cairo
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import gfx as g
import scenery as sc
from gfx import W, H, blit

INK = (5, 6, 14)            # silhouette black (a touch of blue)
INK2 = (12, 12, 28)         # second plane
WARM_WIN = (255, 178, 92)   # lit windows


# ------------------------------------------------------------------------------------------------- basics ---
def rng(seed):
    return np.random.default_rng(seed)


def grad_v(c, x, y, w, h, stops, a=1.0):
    gr = cairo.LinearGradient(0, y, 0, y + h)
    for pos, col in stops:
        gr.add_color_stop_rgba(pos, *g.rgb(col, a))
    c.set_source(gr)
    c.rectangle(x, y, w, h)
    c.fill()


def add_blit(c, spr, x, y, sc_=1.0, a=1.0):
    """Additive blit (bloom, light)."""
    c.save()
    c.set_operator(cairo.OPERATOR_ADD)
    blit(c, spr, x, y, sc_, a)
    c.restore()


def arr_to_surface(rgba):
    return g.pil_to_surface(Image.fromarray(rgba))


@lru_cache(maxsize=None)
def halo(r, color, k=1.0):
    """Soft light falloff (for bloom around the Moon, lamps, the sun)."""
    s, c = g.new_surface(2 * r, 2 * r)
    gr = cairo.RadialGradient(r, r, 0, r, r, r)
    for pos, al in ((0, 0.9), (0.12, 0.55), (0.25, 0.28), (0.45, 0.10), (0.7, 0.03), (1, 0)):
        gr.add_color_stop_rgba(pos, *g.rgb(color, al * k))
    c.set_source(gr)
    c.paint()
    return s


@lru_cache(maxsize=None)
def streak(w, color):
    """Anamorphic horizontal lens streak."""
    h = 40
    s, c = g.new_surface(w, h)
    gr = cairo.LinearGradient(0, 0, w, 0)
    for pos, al in ((0, 0), (0.3, 0.12), (0.47, 0.5), (0.5, 0.9), (0.53, 0.5), (0.7, 0.12), (1, 0)):
        gr.add_color_stop_rgba(pos, *g.rgb(color, al))
    c.set_source(gr)
    c.rectangle(0, 0, w, h)
    c.fill()
    m = cairo.LinearGradient(0, 0, 0, h)
    for pos, al in ((0, 0), (0.45, 1), (0.55, 1), (1, 0)):
        m.add_color_stop_rgba(pos, 0, 0, 0, al)
    s2, c2 = g.new_surface(w, h)
    c2.set_source_surface(s, 0, 0)
    c2.mask(m)
    return s2


# -------------------------------------------------------------------------------------------------- stars ---
@lru_cache(maxsize=None)
def star_layer(seed, w=W, h=H, n=900, k=1.0):
    r = rng(seed)
    acc = np.zeros((h, w, 3), np.float32)
    xs, ys = r.integers(0, w, n), r.integers(0, h, n)
    br = np.clip(r.pareto(2.0, n) * 0.25 + 0.15, 0, 3) * k
    temp = r.uniform(0, 1, n)
    col = np.stack([0.75 + 0.25 * temp, 0.82 + 0.1 * temp, 1.0 - 0.25 * temp], 1)
    for i in range(n):
        acc[ys[i], xs[i]] += col[i] * br[i]
    from scipy import ndimage
    core = np.stack([ndimage.gaussian_filter(acc[..., j], 0.55) for j in range(3)], -1) * 3.2
    glow = np.stack([ndimage.gaussian_filter(acc[..., j] * (acc[..., j] > 0.9), 2.2) for j in range(3)], -1) * 6
    rgb = np.clip(core + glow, 0, 1)
    a = np.clip(rgb.max(-1), 0, 1)
    out = np.dstack([np.where(a[..., None] > 0, rgb / np.maximum(a[..., None], 1e-4), 0), a])
    return arr_to_surface((out * 255).astype(np.uint8))


TWINKLE = [(float(x), float(y), float(p), float(s)) for x, y, p, s in
           zip(rng(9).uniform(30, W - 30, 26), rng(10).uniform(30, H * 0.62, 26), rng(11).uniform(0, 6.3, 26),
               rng(12).uniform(1.5, 3.5, 26))]


def draw_stars(c, t, seed=1, ox=0.0, oy=0.0, a=1.0, twinkle=True, hmax=None):
    if a <= 0:
        return
    lay = star_layer(seed)
    c.save()
    c.set_source_surface(lay, ox % W - W, oy)
    c.get_source().set_extend(cairo.EXTEND_REPEAT)
    c.rectangle(0, 0, W, hmax or H)
    c.clip()
    c.paint_with_alpha(a)
    c.restore()
    if twinkle:
        for x, y, p, s in TWINKLE:
            yy = y + oy
            if hmax and yy > hmax:
                continue
            k = 0.5 + 0.5 * math.sin(t * s + p)
            blit(c, g.soft_dot(4, (220, 230, 255)), (x + ox) % W, yy, 1.0, a * 0.55 * k)


# --------------------------------------------------------------------------------------------------- moon ---
SIZES = (160, 256, 384, 512, 768, 1024, 1536, 2048)


@lru_cache(maxsize=None)
def _moon(size, warm_q, gain_q, blur_q):
    L, A = sc.moon_lum()
    im = Image.fromarray(sc.tint(L, A, warm_q / 100, gain_q / 100, 1.3))
    if size != 2048:
        im = im.resize((size, size), Image.LANCZOS)
    if blur_q:
        im = im.filter(ImageFilter.GaussianBlur(blur_q / 2))
    return g.pil_to_surface(im)


def moon_color(warm):
    return (255, int(lerp(236, 178, warm)), int(lerp(214, 110, warm)))


def lerp(a, b, u):
    return a + (b - a) * u


def draw_moon(c, x, y, d, warm=0.5, gain=1.0, blur=0.0, glow=0.7, a=1.0, streak_k=0.0, halo_r=1.9):
    if d < 2 or a <= 0:
        return
    size = next((s for s in SIZES if s >= d), 2048)
    bq = int(round(blur * size / d * 2)) if blur > 0.3 else 0
    spr = _moon(size, int(round(warm * 20)) * 5, int(round(gain * 20)) * 5, min(bq, 120))
    col = moon_color(warm)
    if glow > 0:
        r = max(8, int(d * halo_r / 2 / 16) * 16)
        add_blit(c, halo(r, col), x, y, 1.0, glow * a * min(1.0, gain))
    blit(c, spr, x, y, d / size, a)
    if streak_k > 0:
        add_blit(c, streak(1600, (255, 214, 160)), x, y, 1.0, streak_k * a)


# ------------------------------------------------------------------------------------------------- titles ---
@lru_cache(maxsize=None)
def title_sprite(s, size, color=(255, 255, 255), track=0.08, font="InterDisplay-Black.otf", glow=(255, 196, 110),
                 glow_a=0.45):
    f = g.font(font, size)
    widths = [f.getlength(ch) for ch in s]
    total = sum(widths) + track * size * max(0, len(s) - 1)
    pad = int(size * 0.7)
    im = Image.new("RGBA", (int(total + 2 * pad), int(size * 1.45 + 2 * pad)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = pad
    for ch, wd in zip(s, widths):
        d.text((x, pad), ch, font=f, fill=tuple(color) + (255,))
        x += wd + track * size
    al = im.split()[3]
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.putalpha(al.filter(ImageFilter.GaussianBlur(size * 0.12)).point(lambda v: int(v * 0.75)))
    out = sh
    if glow:
        gl = Image.new("RGBA", im.size, tuple(glow) + (0,))
        gl.putalpha(al.filter(ImageFilter.GaussianBlur(size * 0.35)).point(lambda v: int(min(255, v * glow_a * 1.6))))
        out = Image.alpha_composite(out, gl)
    out = Image.alpha_composite(out, im)
    return g.pil_to_surface(out.crop(out.getbbox()))


def draw_title(c, s, x, y, t, t0, t1=None, size=90, color=(255, 255, 255), track=0.08, glow=(255, 196, 110),
               font="InterDisplay-Black.otf", slam=False, a=1.0):
    if t < t0 or (t1 is not None and t >= t1):
        return
    u = t - t0
    al = min(1.0, u / (0.12 if slam else 0.45))
    if t1 is not None:
        al *= min(1.0, (t1 - t) / 0.3)
    if slam:
        k = 1.0 + 0.35 * (1 - g.ease_out(min(1.0, u / 0.22)))
    else:
        k = 1.06 - 0.06 * g.ease_out(min(1.0, u / 0.9))
    k *= 1.0 + 0.012 * u
    spr = title_sprite(s, size, tuple(color), track, font, tuple(glow) if glow else None)
    sc_ = min(k, 1000.0 / spr.get_width() * k) if spr.get_width() > 1000 else k
    blit(c, spr, x, y + (0 if slam else 14 * (1 - min(1.0, u / 0.6))), sc_, al * a)


@lru_cache(maxsize=None)
def step_chip(n, label):
    b = g.surface_to_pil(g.num_badge(n, 78, (255, 206, 110)))
    tx = g.surface_to_pil(title_sprite(label, 46, (255, 255, 255), 0.06, "Inter-ExtraBold.otf", None))
    im = Image.new("RGBA", (b.width + 18 + tx.width, max(b.height, tx.height)), (0, 0, 0, 0))
    im.alpha_composite(b, (0, (im.height - b.height) // 2))
    im.alpha_composite(tx, (b.width + 18, (im.height - tx.height) // 2))
    return g.pil_to_surface(im)


def draw_chip(c, n, label, x, y, t, t0, t1=None):
    st = g.pop(t, t0, 0.4, t1)
    if st:
        spr = step_chip(n, label)
        k = min(1.0, 1000 / spr.get_width())
        blit(c, spr, x, y, st[0] * k, st[1])


# ------------------------------------------------------------------------------------------------ sprites ---
def sprite(w, h, fn):
    s, c = g.new_surface(w, h)
    fn(c)
    return s


def leaf(c, x, y, ang, length, width, droop):
    pts_l, pts_r = [], []
    for i in range(13):
        s_ = i / 12
        px = x + math.cos(ang) * length * s_
        py = y + math.sin(ang) * length * s_ + droop * length * s_ * s_
        nx, ny = -math.sin(ang), math.cos(ang)
        wd = width * math.sin(math.pi * min(1.0, s_ * 1.15)) * (1 - 0.55 * s_)
        pts_l.append((px + nx * wd, py + ny * wd))
        pts_r.append((px - nx * wd, py - ny * wd))
    c.move_to(*pts_l[0])
    for p in pts_l[1:] + pts_r[::-1]:
        c.line_to(*p)
    c.close_path()
    c.fill()


@lru_cache(maxsize=None)
def palm_sprite(h, lean=0.06, seed=1, col=INK):
    w = int(h * 1.1)
    r = rng(seed)

    def fn(c):
        g.set_rgb(c, col)
        bx, by = w / 2 - lean * h / 2, h * 1.0
        tx, ty = bx + lean * h, h * 0.22
        w0, w1 = h * 0.03, h * 0.018
        c.move_to(bx - w0, by)
        c.curve_to(bx - w0, by - h * 0.35, tx - w1 - lean * h * 0.35, ty + h * 0.3, tx - w1, ty)
        c.line_to(tx + w1, ty)
        c.curve_to(tx + w1 - lean * h * 0.35, ty + h * 0.3, bx + w0, by - h * 0.35, bx + w0, by)
        c.close_path()
        c.fill()
        for k in range(15):
            ang = -math.pi / 2 + (k - 7) * 0.40 + r.uniform(-0.08, 0.08)
            ln = h * r.uniform(0.25, 0.34)
            droop = 0.25 + 0.6 * abs(math.cos(ang))
            # a frond: thin spine + leaflets
            sx, sy = tx, ty
            c.set_line_width(h * 0.006)
            pts = []
            for i in range(16):
                s_ = i / 15
                pts.append((sx + math.cos(ang) * ln * s_, sy + math.sin(ang) * ln * s_ + droop * ln * s_ * s_))
            c.move_to(*pts[0])
            for p in pts[1:]:
                c.line_to(*p)
            c.stroke()
            for i in range(2, 15):
                px, py = pts[i]
                qx, qy = pts[i - 1]
                da = math.atan2(py - qy, px - qx)
                L = h * 0.07 * (1 - abs(i - 7) / 10)
                for sgn in (-1, 1):
                    la = da + sgn * 0.9 + 0.35
                    leaf(c, px, py, la, L, h * 0.006, 0.5)
        c.arc(tx, ty + h * 0.02, h * 0.025, 0, 2 * math.pi)
        c.fill()
    return sprite(w, int(h * 1.02), fn)


@lru_cache(maxsize=None)
def gopuram_sprite(h, col=INK2):
    w = int(h * 0.62)

    def fn(c):
        g.set_rgb(c, col)
        cx = w / 2
        base = h
        bw, bh = h * 0.56, h * 0.17
        c.rectangle(cx - bw / 2, base - bh, bw, bh)
        c.fill()
        y = base - bh
        tiers = 7
        for k in range(tiers):
            tw = bw * (0.92 - k * 0.085)
            th = h * 0.085
            c.move_to(cx - tw / 2, y)
            c.line_to(cx - tw / 2 + h * 0.012, y - th)
            c.line_to(cx + tw / 2 - h * 0.012, y - th)
            c.line_to(cx + tw / 2, y)
            c.close_path()
            c.fill()
            for sx in (-1, 1):            # small corner pavilions (kudu)
                px = cx + sx * (tw / 2 - h * 0.02)
                c.arc(px, y - th - h * 0.008, h * 0.014, 0, 2 * math.pi)
                c.fill()
            for j in range(-2, 3):        # little pillar niches
                c.rectangle(cx + j * tw * 0.18 - h * 0.006, y - th * 0.9, h * 0.012, th * 0.8)
            y -= th
        vw, vh = bw * 0.36, h * 0.07     # barrel vault on top
        c.move_to(cx - vw / 2, y)
        c.curve_to(cx - vw / 2, y - vh * 1.4, cx + vw / 2, y - vh * 1.4, cx + vw / 2, y)
        c.close_path()
        c.fill()
        for j in range(-2, 3):           # kalasams
            kx = cx + j * vw * 0.2
            ky = y - vh * (1.0 - 0.1 * abs(j))
            c.move_to(kx - h * 0.008, ky)
            c.line_to(kx, ky - h * 0.05)
            c.line_to(kx + h * 0.008, ky)
            c.close_path()
            c.fill()
            c.arc(kx, ky - h * 0.012, h * 0.01, 0, 2 * math.pi)
            c.fill()
        # gate opening glows faintly
        c.set_source_rgba(1.0, 0.62, 0.3, 0.55)
        c.rectangle(cx - bw * 0.09, base - bh * 0.85, bw * 0.18, bh * 0.85)
        c.fill()
    return sprite(w, int(h * 1.01), fn)


@lru_cache(maxsize=None)
def village_sprite(width, seed=3, col=INK2, lit=True):
    hgt = 260
    r = rng(seed)

    def fn(c):
        x = 0
        wins = []
        while x < width:
            hw, hh = r.uniform(120, 220), r.uniform(70, 120)
            base = hgt
            g.set_rgb(c, col)
            c.rectangle(x, base - hh, hw, hh)
            c.fill()
            ov = 16
            roof = r.uniform(40, 70)
            if r.random() < 0.65:   # tiled sloped roof
                c.move_to(x - ov, base - hh)
                c.line_to(x + hw * 0.25, base - hh - roof)
                c.line_to(x + hw * 0.75, base - hh - roof)
                c.line_to(x + hw + ov, base - hh)
            else:                   # flat roof with a parapet and a water tank
                c.rectangle(x - 4, base - hh - 14, hw + 8, 14)
                c.rectangle(x + hw * 0.6, base - hh - 44, 34, 30)
            c.close_path()
            c.fill()
            for _ in range(r.integers(1, 3)):
                if lit and r.random() < 0.8:
                    wx = x + r.uniform(0.15, 0.7) * hw
                    wins.append((wx, base - hh * r.uniform(0.45, 0.7), r.uniform(14, 22), r.uniform(18, 26)))
            x += hw + r.uniform(10, 70)
        for wx, wy, ww, wh in wins:
            c.set_source_rgba(1.0, 0.7, 0.36, 0.95)
            c.rectangle(wx, wy, ww, wh)
            c.fill()
            gr = cairo.RadialGradient(wx + ww / 2, wy + wh / 2, 0, wx + ww / 2, wy + wh / 2, 70)
            gr.add_color_stop_rgba(0, 1.0, 0.66, 0.3, 0.35)
            gr.add_color_stop_rgba(1, 1.0, 0.66, 0.3, 0)
            c.set_source(gr)
            c.arc(wx + ww / 2, wy + wh / 2, 70, 0, 2 * math.pi)
            c.fill()
    return sprite(width, hgt, fn)


@lru_cache(maxsize=None)
def charminar_sprite(h, col=INK):
    w = int(h * 0.78)

    def arch(c, cx, top, bw, bh):
        c.move_to(cx - bw / 2, top + bh)
        c.line_to(cx - bw / 2, top + bw * 0.45)
        c.curve_to(cx - bw / 2, top + bw * 0.05, cx - bw * 0.1, top, cx, top - bw * 0.12)
        c.curve_to(cx + bw * 0.1, top, cx + bw / 2, top + bw * 0.05, cx + bw / 2, top + bw * 0.45)
        c.line_to(cx + bw / 2, top + bh)
        c.close_path()

    def fn(c):
        g.set_rgb(c, col)
        cx, base = w / 2, h
        bodyw = h * 0.56
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        c.rectangle(cx - bodyw / 2, base - h * 0.47, bodyw, h * 0.47)
        arch(c, cx, base - h * 0.33, h * 0.25, h * 0.33)
        for k in range(-3, 4):          # first gallery of small arches
            arch(c, cx + k * bodyw * 0.125, base - h * 0.445, h * 0.045, h * 0.07)
        c.fill()
        c.rectangle(cx - bodyw / 2 - h * 0.01, base - h * 0.49, bodyw + h * 0.02, h * 0.02)  # cornice
        c.fill()
        c.rectangle(cx - bodyw * 0.44, base - h * 0.58, bodyw * 0.88, h * 0.09)
        for k in range(-5, 6):          # upper gallery
            arch(c, cx + k * bodyw * 0.08, base - h * 0.565, h * 0.028, h * 0.06)
        c.fill()
        c.set_fill_rule(cairo.FILL_RULE_WINDING)
        for sx in (-1, 1):              # the two front minarets
            mx = cx + sx * (bodyw / 2 + h * 0.005)
            mw = h * 0.075
            c.rectangle(mx - mw / 2, base - h * 0.86, mw, h * 0.86)
            c.fill()
            for fy in (0.47, 0.62, 0.74):   # balconies
                c.rectangle(mx - mw * 0.85, base - h * fy - h * 0.012, mw * 1.7, h * 0.024)
                c.fill()
            c.move_to(mx - mw * 0.62, base - h * 0.86)      # bulb dome + finial
            c.curve_to(mx - mw * 0.95, base - h * 0.90, mx - mw * 0.3, base - h * 0.95, mx, base - h * 0.965)
            c.curve_to(mx + mw * 0.3, base - h * 0.95, mx + mw * 0.95, base - h * 0.90, mx + mw * 0.62,
                       base - h * 0.86)
            c.close_path()
            c.fill()
            c.rectangle(mx - h * 0.004, base - h * 1.0, h * 0.008, h * 0.04)
            c.fill()
        for sx in (-1, 1):              # the back pair, a shade lighter, peeking in
            mx = cx + sx * (bodyw / 2 - h * 0.075)
            g.set_rgb(c, (col[0] + 6, col[1] + 6, col[2] + 12))
            c.rectangle(mx - h * 0.028, base - h * 0.80, h * 0.056, h * 0.22)
            c.fill()
    return sprite(w, int(h * 1.01), fn)


@lru_cache(maxsize=None)
def skyline_sprite(width, seed=5, col=INK2):
    hgt = 420
    r = rng(seed)

    def fn(c):
        x = 0
        wins = []
        while x < width:
            bw = r.uniform(60, 150)
            bh = r.uniform(120, 400)
            g.set_rgb(c, col)
            c.rectangle(x, hgt - bh, bw, bh)
            c.fill()
            if r.random() < 0.25:
                c.rectangle(x + bw / 2 - 2, hgt - bh - 40, 4, 40)
                c.fill()
            for yy in np.arange(hgt - bh + 14, hgt - 10, 22):
                for xx in np.arange(x + 8, x + bw - 12, 18):
                    if r.random() < 0.22:
                        wins.append((xx, yy))
            x += bw + r.uniform(-10, 20)
        for xx, yy in wins:
            c.set_source_rgba(1.0, 0.76, 0.42, float(r.uniform(0.35, 0.95)))
            c.rectangle(xx, yy, 7, 9)
            c.fill()
    return sprite(width, hgt, fn)


@lru_cache(maxsize=None)
def ridge_sprite(width, hgt, seed, col, rough=0.5):
    r = rng(seed)
    n = 64
    ys = np.zeros(n)
    amp = 1.0
    for o in range(5):
        k = 2 ** o
        pts = r.uniform(-1, 1, k + 2)
        xs = np.linspace(0, k + 1, n)
        ys += amp * np.interp(xs, np.arange(k + 2), pts)
        amp *= rough
    ys = (ys - ys.min()) / (ys.max() - ys.min() + 1e-9)

    def fn(c):
        g.set_rgb(c, col)
        c.move_to(0, hgt)
        for i in range(n):
            c.line_to(i / (n - 1) * width, hgt * 0.15 + (1 - ys[i]) * hgt * 0.6)
        c.line_to(width, hgt)
        c.close_path()
        c.fill()
    return sprite(width, hgt, fn)


# ------------------------------------------------------------------------------------------------ hand ---
@lru_cache(maxsize=None)
def hand_sprite(rp):
    """POV right hand held up at arm's length, back of the hand to the camera, pinching an object of radius rp
    between the thumb (left) and index fingertip (right); the other fingers curled, the forearm running down to the
    bottom-right. Returns (surface, ax, ay), the object's centre in the sprite.

    Backlit by the Moon: a near-black silhouette with a thin gold rim on its upper-left edges."""
    F = rp * 2.3                    # finger width
    ax, ay = F * 0.9, F * 1.4
    w, h = int(F * 7.0), int(F * 8.0)

    def P(x, y):
        return ax + x * F, ay + y * F

    def chain(c, pts, w0, w1):
        n = len(pts) - 1
        for i in range(n):
            (x0, y0), (x1, y1) = P(*pts[i]), P(*pts[i + 1])
            wa, wb = lerp(w0, w1, i / n) * F, lerp(w0, w1, (i + 1) / n) * F
            ang = math.atan2(y1 - y0, x1 - x0)
            nx, ny = -math.sin(ang), math.cos(ang)
            c.move_to(x0 + nx * wa / 2, y0 + ny * wa / 2)
            c.line_to(x1 + nx * wb / 2, y1 + ny * wb / 2)
            c.line_to(x1 - nx * wb / 2, y1 - ny * wb / 2)
            c.line_to(x0 - nx * wa / 2, y0 - ny * wa / 2)
            c.close_path()
            c.fill()
            c.arc(x0, y0, wa / 2, 0, 2 * math.pi)
            c.fill()
            c.arc(x1, y1, wb / 2, 0, 2 * math.pi)
            c.fill()

    def poly(c, pts):
        c.move_to(*P(*pts[0]))
        for p in pts[1:]:
            c.line_to(*P(*p))
        c.close_path()
        c.fill()

    r = rp / F

    def at(ang, d):
        return (math.cos(math.radians(ang)) * d, math.sin(math.radians(ang)) * d)

    def add(p, q):
        return (p[0] + q[0], p[1] + q[1])

    def fn(c):
        c.set_source_rgb(1, 1, 1)
        # index finger curled over the top; its pad on the pea's upper right
        i0 = at(-62, r + 0.40)
        i1 = add(i0, (0.62, -0.30))
        i2 = add(i1, (0.85, 0.02))
        i3 = add(i2, (0.80, 0.62))
        chain(c, [i0, i1, i2, i3], 0.80, 1.02)
        # thumb underneath; its pad on the pea's lower right
        t0_ = at(48, r + 0.44)
        t1_ = add(t0_, (0.70, 0.36))
        t2_ = add(t1_, (0.80, 0.62))
        t3_ = add(t2_, (0.62, 0.85))
        chain(c, [t0_, t1_, t2_, t3_], 0.88, 1.25)
        # the curled middle, ring and little fingers: a rounded mass under the index finger
        for (x, y), rr in (((i2[0] + 0.15, i2[1] + 0.75), 0.62), ((i2[0] + 0.55, i2[1] + 1.25), 0.66),
                           ((i2[0] + 0.95, i2[1] + 1.70), 0.62)):
            c.arc(*P(x, y), rr * F, 0, 2 * math.pi)
            c.fill()
        # back of the hand, wrist
        poly(c, [i2, i3, add(i3, (0.95, 1.05)), add(i3, (1.15, 2.35)), add(t3_, (0.35, 0.55)), t3_, t2_,
                 (t1_[0] + 0.45, t1_[1] - 0.05), (i2[0] - 0.05, i2[1] + 1.2), (i2[0] - 0.2, i2[1] + 0.9)])
        # forearm, out of the frame at the bottom right
        wa, wb = add(i3, (1.0, 1.2)), add(t3_, (0.1, 0.45))
        poly(c, [wa, add(wa, (0.78 * 7, 0.9 * 7)), add(wb, (0.62 * 7, 1.0 * 7)), wb])

    s = sprite(w, h, fn)
    a = np.asarray(g.surface_to_pil(s))[..., 3].astype(np.float32) / 255
    from scipy import ndimage
    a = ndimage.gaussian_filter(a, max(1.0, F * 0.012))
    a = np.clip((a - 0.5) * 2.2 + 0.5, 0, 1)
    off = max(2, int(F * 0.035))
    sh = np.roll(np.roll(a, off, 0), off, 1)
    rim = np.clip(a - sh, 0, 1)
    rim = ndimage.gaussian_filter(rim, 1.2) * 1.5
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    base = np.array([22, 16, 20], np.float32) / 255 * (1.0 - 0.6 * yy)[..., None] * np.ones((1, w, 1), np.float32)
    rimc = np.array([1.0, 0.80, 0.52], np.float32)
    k = np.clip(rim, 0, 1)[..., None]
    rgb = base * (1 - k) + rimc[None, None, :] * k
    out = np.dstack([rgb, a])
    return arr_to_surface((np.clip(out, 0, 1) * 255).astype(np.uint8)), ax, ay


# ------------------------------------------------------------------------------------------------- eye ---
@lru_cache(maxsize=None)
def skin_texture():
    """Fine pores and soft blotches, for an OVERLAY pass on the eye close-up."""
    from scipy import ndimage
    r = rng(21)
    fine = ndimage.gaussian_filter(r.normal(0, 1, (H, W)), 1.1) * 26
    soft = (sc.fbm((H // 4, W // 4), 22, 5, 6) - 0.5) * 60
    soft = np.asarray(Image.fromarray(((soft + 128).clip(0, 255)).astype(np.uint8)).resize((W, H), Image.BILINEAR),
                      np.float32) - 128
    v = np.clip(128 + fine + soft, 0, 255).astype(np.uint8)
    return g.pil_to_surface(Image.fromarray(v, "L").convert("RGBA"))


def _rgb(c, col, a=1.0):
    c.set_source_rgba(col[0] / 255, col[1] / 255, col[2] / 255, a)


def draw_eye(c, cx, cy, wid, close, t, moon=True):
    """A human eye close up, lit by moonlight from the upper right; close = 0 open .. 1 shut."""
    hw, hh = wid / 2, wid * 0.22
    gr = cairo.RadialGradient(cx + 90, cy - 220, 40, cx, cy, 1150)          # skin
    for pos, col in ((0, (122, 86, 68)), (0.35, (92, 63, 50)), (0.7, (48, 32, 27)), (1, (16, 11, 10))):
        gr.add_color_stop_rgb(pos, *[v / 255 for v in col])
    c.set_source(gr)
    c.paint()
    c.save()                                                                  # eye socket shading
    c.translate(cx, cy - hh * 0.5)
    c.scale(1.0, 0.62)
    sg = cairo.RadialGradient(0, 0, hw * 0.55, 0, 0, hw * 1.55)
    sg.add_color_stop_rgba(0, 0.10, 0.05, 0.04, 0.45)
    sg.add_color_stop_rgba(1, 0.10, 0.05, 0.04, 0)
    c.set_source(sg)
    c.paint()
    c.restore()
    bg = cairo.RadialGradient(cx + hw * 0.25, cy - hh * 3.3, 10, cx + hw * 0.25, cy - hh * 3.3, hw * 1.1)
    bg.add_color_stop_rgba(0, 1.0, 0.86, 0.72, 0.16)                         # brow bone catches the light
    bg.add_color_stop_rgba(1, 1.0, 0.86, 0.72, 0)
    c.set_source(bg)
    c.paint()
    r = rng(5)                                                                # eyebrow
    for i in range(420):
        s_ = r.uniform(0, 1)
        bx = cx - hw * 1.08 + s_ * hw * 2.25
        by = cy - hh * 3.0 - math.sin(min(1.0, s_ * 1.25) * math.pi * 0.85) * hh * 0.95 + s_ * hh * 0.25
        thick = hh * (0.62 - 0.42 * s_)
        by += r.uniform(-0.5, 0.5) * thick
        ang = -0.55 + s_ * 1.0 + r.uniform(-0.15, 0.15)
        ln = r.uniform(26, 46)
        c.move_to(bx, by)
        c.line_to(bx + math.cos(ang) * ln, by + math.sin(ang) * ln * 0.6)
        _rgb(c, (24, 15, 13), float(r.uniform(0.35, 0.8)))
        c.set_line_width(float(r.uniform(2.2, 3.6)))
        c.stroke()

    def upper(c_, ctrl):
        c_.move_to(cx - hw, cy)
        c_.curve_to(cx - hw * 0.5, ctrl, cx + hw * 0.45, ctrl, cx + hw, cy - hh * 0.05)

    def almond(c_):
        upper(c_, cy - hh * 1.35)
        c_.curve_to(cx + hw * 0.5, cy + hh * 1.05, cx - hw * 0.5, cy + hh * 1.05, cx - hw, cy)
        c_.close_path()

    for wd, al in ((60, 0.05), (36, 0.07), (18, 0.10), (7, 0.16)):           # soft lid crease
        c.move_to(cx - hw * 0.92, cy - hh * 0.35)
        c.curve_to(cx - hw * 0.45, cy - hh * 1.95, cx + hw * 0.5, cy - hh * 1.95, cx + hw * 0.98, cy - hh * 0.45)
        _rgb(c, (30, 16, 12), al)
        c.set_line_width(wd)
        c.stroke()
    c.save()
    almond(c)
    c.clip()
    gs = cairo.RadialGradient(cx + hw * 0.1, cy, 10, cx, cy, hw * 1.05)       # sclera
    gs.add_color_stop_rgb(0, 0.90, 0.88, 0.84)
    gs.add_color_stop_rgb(0.65, 0.70, 0.64, 0.60)
    gs.add_color_stop_rgb(1, 0.36, 0.27, 0.25)
    c.set_source(gs)
    c.paint()
    cg = cairo.RadialGradient(cx - hw * 0.95, cy, 4, cx - hw * 0.95, cy, hw * 0.16)  # inner corner
    cg.add_color_stop_rgba(0, 0.62, 0.38, 0.34, 0.6)
    cg.add_color_stop_rgba(1, 0.62, 0.38, 0.34, 0)
    c.set_source(cg)
    c.paint()
    ir = hh * 0.98
    ix, iy = cx + hw * 0.03, cy - hh * 0.08
    gi = cairo.RadialGradient(ix, iy, ir * 0.3, ix, iy, ir)
    gi.add_color_stop_rgb(0, 0.58, 0.38, 0.19)
    gi.add_color_stop_rgb(0.65, 0.32, 0.19, 0.09)
    gi.add_color_stop_rgb(0.92, 0.12, 0.07, 0.04)
    gi.add_color_stop_rgb(1, 0.05, 0.03, 0.02)
    c.arc(ix, iy, ir, 0, 2 * math.pi)
    c.set_source(gi)
    c.fill()
    r = rng(4)
    for k in range(110):                                                      # iris fibres
        a_ = k / 110 * 2 * math.pi + r.uniform(-0.03, 0.03)
        r0, r1 = ir * 0.42, ir * r.uniform(0.7, 0.97)
        c.move_to(ix + math.cos(a_) * r0, iy + math.sin(a_) * r0)
        c.line_to(ix + math.cos(a_) * r1, iy + math.sin(a_) * r1)
        c.set_source_rgba(0.88, 0.62, 0.32, float(r.uniform(0.06, 0.2)))
        c.set_line_width(2)
        c.stroke()
    c.arc(ix, iy, ir * 0.40, 0, 2 * math.pi)
    c.set_source_rgb(0.02, 0.015, 0.015)
    c.fill()
    if moon:                                                                  # the Moon reflected in the eye
        blit(c, halo(60, (255, 230, 190)), ix + ir * 0.33, iy - ir * 0.38, 1.0, 0.9)
        c.arc(ix + ir * 0.33, iy - ir * 0.38, ir * 0.1, 0, 2 * math.pi)
        c.set_source_rgba(1, 0.97, 0.9, 0.95)
        c.fill()
    k = g.ease(close)
    ctrl = lerp(cy - hh * 1.35, cy + hh * 1.05, k)
    edge_y = lerp(cy - hh * 1.0, cy + hh * 0.79, k)                          # lid edge height at the centre
    ls = cairo.LinearGradient(0, edge_y - 4, 0, edge_y + hh * 0.55)          # the lid's shadow on the eye
    ls.add_color_stop_rgba(0, 0, 0, 0, 0.6)
    ls.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.set_source(ls)
    c.paint()
    if k > 0.001:                                                             # the upper lid
        upper(c, ctrl)
        c.line_to(cx + hw + 50, cy - hh * 3)
        c.line_to(cx - hw - 50, cy - hh * 3)
        c.close_path()
        lg = cairo.LinearGradient(0, cy - hh * 1.4, 0, edge_y)
        lg.add_color_stop_rgb(0, *[v / 255 for v in (66, 45, 36)])
        lg.add_color_stop_rgb(1, *[v / 255 for v in (80, 55, 44)])
        c.set_source(lg)
        c.fill()
    c.restore()
    upper(c, ctrl)                                                            # lid margin
    _rgb(c, (40, 24, 20), 0.9)
    c.set_line_width(7)
    c.stroke()
    for i in range(40):                                                       # lashes
        s_ = 0.05 + 0.9 * i / 39
        bx = (1 - s_) ** 3 * (cx - hw) + 3 * (1 - s_) ** 2 * s_ * (cx - hw * 0.5) + 3 * (1 - s_) * s_ ** 2 * (
            cx + hw * 0.45) + s_ ** 3 * (cx + hw)
        by = (1 - s_) ** 3 * cy + 3 * (1 - s_) ** 2 * s_ * ctrl + 3 * (1 - s_) * s_ ** 2 * ctrl + s_ ** 3 * (
            cy - hh * 0.05)
        ln = 30 + 26 * math.sin(math.pi * s_)
        ang = -math.pi / 2 - 0.55 + s_ * 1.0 + k * 1.3
        c.move_to(bx, by)
        c.curve_to(bx + math.cos(ang) * ln * 0.4, by + math.sin(ang) * ln * 0.4,
                   bx + math.cos(ang + 0.3) * ln * 0.8, by + math.sin(ang + 0.3) * ln * 0.8,
                   bx + math.cos(ang + 0.5) * ln, by + math.sin(ang + 0.5) * ln)
        c.set_source_rgba(0.03, 0.02, 0.02, 0.9)
        c.set_line_width(3.0)
        c.stroke()
    c.move_to(cx - hw, cy)                                                    # lower lid
    c.curve_to(cx - hw * 0.5, cy + hh * 1.05, cx + hw * 0.5, cy + hh * 1.05, cx + hw, cy - hh * 0.05)
    _rgb(c, (150, 104, 88), 0.35)
    c.set_line_width(6)
    c.stroke()
    c.save()                                                                  # skin texture
    c.set_operator(cairo.OPERATOR_OVERLAY)
    c.set_source_surface(skin_texture(), 0, 0)
    c.paint_with_alpha(0.35)
    c.restore()


# ------------------------------------------------------------------------------------------- grain etc. ---
@lru_cache(maxsize=None)
def grain_frames(n=8):
    out = []
    for k in range(n):
        r = rng(100 + k)
        v = np.clip(128 + r.normal(0, 26, (H // 2, W // 2)), 0, 255).astype(np.uint8)
        im = Image.fromarray(v, "L").convert("RGBA").resize((W, H), Image.BILINEAR)
        out.append(g.pil_to_surface(im))
    return out


def draw_grain(c, t, a=0.10):
    fr = grain_frames()[int(t * 24) % 8]
    c.save()
    c.set_operator(cairo.OPERATOR_OVERLAY)
    c.set_source_surface(fr, 0, 0)
    c.paint_with_alpha(a)
    c.restore()


@lru_cache(maxsize=None)
def vignette(k=0.6):
    s, c = g.new_surface(W, H)
    gr = cairo.RadialGradient(W / 2, H * 0.46, H * 0.28, W / 2, H * 0.46, H * 0.78)
    gr.add_color_stop_rgba(0, 0, 0, 0, 0)
    gr.add_color_stop_rgba(0.6, 0, 0, 0, k * 0.45)
    gr.add_color_stop_rgba(1, 0, 0, 0, k)
    c.set_source(gr)
    c.paint()
    return s


@lru_cache(maxsize=None)
def icon(name, size):
    import cairosvg
    import io
    p = g.HERE / "assets" / "icons" / f"{name}.svg"
    im = Image.open(io.BytesIO(cairosvg.svg2png(url=str(p), output_width=size, output_height=size))).convert("RGBA")
    return g.pil_to_surface(im)


@lru_cache(maxsize=None)
def glow_icon(name, size, color=(255, 210, 140)):
    import cairosvg
    import io
    p = g.HERE / "assets" / "icons" / f"{name}.svg"
    im = Image.open(io.BytesIO(cairosvg.svg2png(url=str(p), output_width=size, output_height=size))).convert("RGBA")
    pad = size // 3
    big = Image.new("RGBA", (size + 2 * pad, size + 2 * pad), (0, 0, 0, 0))
    gl = Image.new("RGBA", big.size, tuple(color) + (0,))
    al = Image.new("L", big.size, 0)
    al.paste(im.split()[3], (pad, pad))
    gl.putalpha(al.filter(ImageFilter.GaussianBlur(size * 0.12)).point(lambda v: int(v * 0.8)))
    big.alpha_composite(gl)
    big.alpha_composite(im, (pad, pad))
    return g.pil_to_surface(big)
