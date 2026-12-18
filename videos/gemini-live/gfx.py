"""Drawing kit (copied from the Nipah reel): anti-aliased vector drawing (cairo), Telugu-shaped text (Pillow + raqm),
Noto emoji icons (Apache 2.0, assets/icons) and hand-drawn illustrations (కల్లు pot, toddy palm, bamboo cover,
maps). Every sprite is a cairo ImageSurface (premultiplied BGRA) so a frame is composed in cairo alone.
"""
import io
import json
import math
import re
from functools import lru_cache
from pathlib import Path

import cairocffi as cairo
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FONTS = REPO / "fonts"
ICONS = HERE / "assets" / "icons"
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
W, H = 1080, 1920

# palette: calm awareness look, warm clay + palm colours, teal for "safe"
BG_TOP, BG_BOT = (10, 27, 46), (4, 11, 22)
GOLD, AMBER, WHITE = (255, 200, 60), (255, 170, 60), (255, 255, 255)
TEAL, CORAL, MUTED = (46, 222, 160), (255, 118, 96), (168, 188, 210)
CLAY, CLAY_D, CLAY_L = (196, 98, 52), (128, 58, 30), (232, 140, 86)
BARK, BARK_D = (122, 84, 52), (86, 58, 36)
LEAF, LEAF_D = (64, 160, 90), (34, 110, 62)
BAMBOO, BAMBOO_D = (222, 186, 98), (170, 132, 58)
NAVY = (14, 22, 38)


# ------------------------------------------------------------------------------------------------- easing ---
def clamp(u):
    return max(0.0, min(1.0, u))


def ease(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def ease_out(u):
    return 1 - (1 - clamp(u)) ** 3


def ease_in(u):
    return clamp(u) ** 3


def ease_out_back(u, s=1.70158):
    u = clamp(u)
    return 1 + (s + 1) * (u - 1) ** 3 + s * (u - 1) ** 2


def ease_out_elastic(u):
    u = clamp(u)
    if u in (0.0, 1.0):
        return u
    return 2 ** (-10 * u) * math.sin((u * 10 - 0.75) * (2 * math.pi) / 3) + 1


def lerp(a, b, u):
    return a + (b - a) * u


def pop(t, t0, dur=0.35, t1=None, out=0.25):
    """(scale, alpha) for an element that pops in at t0 (and fades by t1); None while hidden."""
    if t < t0 or (t1 is not None and t >= t1):
        return None
    sc, al = 0.4 + 0.6 * ease_out_back((t - t0) / dur), clamp((t - t0) / 0.12)
    if t1 is not None and t1 - t < out:
        k = (t1 - t) / out
        al *= k
        sc *= 0.9 + 0.1 * k
    return sc, al


def fade(t, t0, dur=0.3, t1=None, out=0.25):
    if t < t0 or (t1 is not None and t >= t1):
        return 0.0
    a = clamp((t - t0) / dur)
    if t1 is not None and t1 - t < out:
        a *= (t1 - t) / out
    return a


# ----------------------------------------------------------------------------------------- cairo <-> PIL ---
def new_surface(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h))
    return s, cairo.Context(s)


def pil_to_surface(img):
    img = img.convert("RGBA")
    a = np.asarray(img, dtype=np.uint16)
    al = a[..., 3:4]
    rgb = (a[..., :3] * al + 127) // 255
    bgra = np.empty(a.shape, np.uint8)
    bgra[..., 0], bgra[..., 1], bgra[..., 2] = rgb[..., 2], rgb[..., 1], rgb[..., 0]
    bgra[..., 3] = a[..., 3]
    h, w = bgra.shape[:2]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    stride = s.get_stride()
    buf = np.ndarray((h, stride // 4, 4), np.uint8, buffer=s.get_data())
    buf[:, :w] = bgra
    s.mark_dirty()
    return s


def surface_to_pil(s):
    s.flush()
    w, h, stride = s.get_width(), s.get_height(), s.get_stride()
    a = np.ndarray((h, stride // 4, 4), np.uint8, buffer=s.get_data())[:, :w].astype(np.uint16)
    al = a[..., 3]
    out = np.zeros((h, w, 4), np.uint8)
    nz = al > 0
    for i, c in enumerate((2, 1, 0)):
        ch = np.zeros((h, w), np.uint16)
        ch[nz] = np.minimum(255, (a[..., c][nz] * 255 + al[nz] // 2) // al[nz])
        out[..., i] = ch
    out[..., 3] = al
    return Image.fromarray(out, "RGBA")


def surface_bytes(s):
    """Opaque frame as raw BGRA bytes (for ffmpeg -pix_fmt bgra)."""
    s.flush()
    w, h, stride = s.get_width(), s.get_height(), s.get_stride()
    a = np.ndarray((h, stride // 4, 4), np.uint8, buffer=s.get_data())[:, :w]
    return a.tobytes()


# --------------------------------------------------------------------------------------------- sprites ---
def blit(ctx, spr, cx, cy, sc=1.0, al=1.0, rot=0.0, anchor=(0.5, 0.5)):
    """Draw a sprite with its anchor point at (cx, cy), scaled, rotated (radians) and faded."""
    if spr is None or al <= 0.003 or sc <= 0.001:
        return
    w, h = spr.get_width(), spr.get_height()
    ctx.save()
    ctx.translate(cx, cy)
    if rot:
        ctx.rotate(rot)
    ctx.scale(sc, sc)
    ctx.set_source_surface(spr, -w * anchor[0], -h * anchor[1])
    ctx.get_source().set_filter(cairo.FILTER_GOOD)
    if al >= 0.999:
        ctx.paint()
    else:
        ctx.paint_with_alpha(al)
    ctx.restore()


def blit_st(ctx, spr, cx, cy, st, rot=0.0, extra=1.0, base=1.0):
    if st:
        blit(ctx, spr, cx, cy, st[0] * base, st[1] * extra, rot)


@lru_cache(maxsize=None)
def icon(name, size):
    png = cairosvg.svg2png(url=str(ICONS / f"{name}.svg"), output_width=int(size), output_height=int(size))
    return cairo.ImageSurface.create_from_png(io.BytesIO(png))


@lru_cache(maxsize=None)
def icon_shadow(name, size, blur=10, alpha=0.45, grow=1.0):
    """Icon with a soft drop shadow baked in (sprite grows by a margin of 3*blur)."""
    png = cairosvg.svg2png(url=str(ICONS / f"{name}.svg"), output_width=int(size), output_height=int(size))
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    return pil_to_surface(soft_shadow(im, blur, alpha, dy=int(size * 0.04)))


def soft_shadow(im, blur=10, alpha=0.5, dy=6):
    m = 3 * blur
    out = Image.new("RGBA", (im.width + 2 * m, im.height + 2 * m), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = Image.new("L", out.size, 0)
    a.paste(im.getchannel("A"), (m, m + dy))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha)))
    out.alpha_composite(sh)
    out.alpha_composite(im, (m, m))
    return out


def from_cairo_drawing(w, h, fn, shadow=None):
    """Run fn(ctx) on a w x h surface; optional soft shadow (blur, alpha, dy) baked in."""
    s, c = new_surface(w, h)
    fn(c)
    if shadow:
        return pil_to_surface(soft_shadow(surface_to_pil(s), *shadow))
    return s


# ------------------------------------------------------------------------------------------------- text ---
@lru_cache(maxsize=None)
def font(name, size):
    return ImageFont.truetype(str(FONTS / name), int(size), layout_engine=ImageFont.Layout.RAQM)


EMO = ImageFont.truetype(EMOJI_FONT, 109)
WEIGHTS = {"x": "Inter-ExtraBold.otf", "b": "Inter-Bold.otf", "s": "Inter-SemiBold.otf", "k": "InterDisplay-Black.otf"}


def is_emoji(ch):
    return ord(ch) >= 0x1F000 or 0x2600 <= ord(ch) <= 0x27BF or ch in "⬆⬇➡⏳⌛⏰⏱⭐"


@lru_cache(maxsize=None)
def emoji_img(ch, height):
    im = Image.new("RGBA", (300, 180), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20, 20), ch, font=EMO, embedded_color=True)
    im = im.crop(im.getbbox())
    s = height / im.height
    return im.resize((max(1, round(im.width * s)), int(height)), Image.LANCZOS)


def runs_of(text):
    text = text.replace("️", "")
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        if is_emoji(ch):
            out.append(["emoji", ch])
        else:
            kind = "te" if 0x0C00 <= ord(ch) <= 0x0C7F else "lat"
            if out and out[-1][0] != "emoji" and (ch in " ,.?!:%+-~|→‌‍" or out[-1][0] == kind):
                out[-1][1] += ch
            else:
                out.append([kind, ch])
        i += 1
    return out


def rich(text, size, color, weight="x", stroke=0, te_font="NotoSansTelugu-Bold.ttf"):
    lat, te = font(WEIGHTS[weight], size), font(te_font, int(size * 0.92))
    asc, desc = int(size * 1.1) + stroke, int(size * 0.5) + stroke
    items, x = [], stroke
    for kind, s in runs_of(text):
        if kind == "emoji":
            em = emoji_img(s, int(size * 1.0))
            items.append((em, x + 4))
            x += em.width + 8
        else:
            f = te if kind == "te" else lat
            items.append((s, f, x))
            x += f.getlength(s)
    im = Image.new("RGBA", (int(x) + 2 * stroke + 6, asc + desc), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for it in items:
        if isinstance(it[0], Image.Image):
            im.alpha_composite(it[0], (int(it[1]), int(asc - size * 0.36 - it[0].height / 2)))
        else:
            d.text((it[2], asc), it[0], font=it[1], anchor="ls", fill=tuple(color) + (255,),
                   stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return im, asc


def text_pil(parts, size, weight="x", stroke=0, shadow=True, te_font="NotoSansTelugu-Bold.ttf"):
    if isinstance(parts, str):
        parts = ((parts, WHITE),)
    imgs = [rich(t, size, c, weight, stroke, te_font) for t, c in parts]
    asc = max(a for _, a in imgs)
    hh = max(i.height - a for i, a in imgs) + asc
    wd = sum(i.width for i, _ in imgs)
    im = Image.new("RGBA", (wd, hh), (0, 0, 0, 0))
    x = 0
    for i, a in imgs:
        im.alpha_composite(i, (x, asc - a))
        x += i.width
    im = im.crop((0, 0, im.width, im.height)) if im.getbbox() is None else im
    if shadow:
        im = soft_shadow(im, blur=8, alpha=0.8, dy=4)
    return im


@lru_cache(maxsize=None)
def text(parts, size, weight="x", stroke=0, shadow=True, te_font="NotoSansTelugu-Bold.ttf"):
    """Text sprite; parts is a str or a tuple of (text, colour) pairs on one baseline."""
    return pil_to_surface(text_pil(parts, size, weight, stroke, shadow, te_font))


@lru_cache(maxsize=None)
def caption_font_text(parts, size):
    """Big display text in Ramabhadra (Telugu headline font) + Inter Black for Latin."""
    return text(parts, size, "k", 0, True, "Ramabhadra-Regular.ttf")


# ----------------------------------------------------------------------------------------------- shapes ---
def rounded_rect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


def rgb(c, a=1.0):
    return (c[0] / 255, c[1] / 255, c[2] / 255, a)


def set_rgb(ctx, c, a=1.0):
    ctx.set_source_rgba(*rgb(c, a))


@lru_cache(maxsize=None)
def pill(parts, size, fill=(18, 30, 50), border=GOLD, bw=4, padx=30, pady=16, radius=None, weight="x",
         fill_alpha=0.94, te_font="NotoSansTelugu-Bold.ttf"):
    """Rounded box with one line of text, drop shadow baked in."""
    t = text_pil(parts, size, weight, 0, False, te_font)
    w, h = t.width + 2 * padx, t.height + 2 * pady
    r = radius if radius is not None else h / 2
    m = 24

    def draw(c):
        rounded_rect(c, m, m, w, h, r)
        g = cairo.LinearGradient(0, m, 0, m + h)
        g.add_color_stop_rgba(0, *rgb(tuple(min(255, v + 14) for v in fill), fill_alpha))
        g.add_color_stop_rgba(1, *rgb(fill, fill_alpha))
        c.set_source(g)
        c.fill_preserve()
        if border:
            set_rgb(c, border)
            c.set_line_width(bw)
            c.stroke()
        else:
            c.new_path()
    s = from_cairo_drawing(w + 2 * m, h + 2 * m, draw)
    im = surface_to_pil(s)
    im.alpha_composite(t, (m + padx, m + pady))
    im = soft_shadow(im, 12, 0.55, 8)
    return pil_to_surface(im)


@lru_cache(maxsize=None)
def card(lines, width=None, size=46, fill=(16, 28, 48), border=GOLD, bw=4, pad=30, gap=10, align="c"):
    """Multi-line info card. lines: tuple of parts-tuples (each a line)."""
    ims = [text_pil(p, size if not isinstance(p, tuple) or not isinstance(p[0], int) else p[0], "x", 0, False)
           for p in lines]
    tw = max(i.width for i in ims)
    w = width or tw + 2 * pad
    h = sum(i.height for i in ims) + gap * (len(ims) - 1) + 2 * pad
    m = 26

    def draw(c):
        rounded_rect(c, m, m, w, h, 26)
        g = cairo.LinearGradient(0, m, 0, m + h)
        g.add_color_stop_rgba(0, *rgb(tuple(min(255, v + 16) for v in fill), 0.95))
        g.add_color_stop_rgba(1, *rgb(fill, 0.95))
        c.set_source(g)
        c.fill_preserve()
        set_rgb(c, border)
        c.set_line_width(bw)
        c.stroke()
    s = from_cairo_drawing(w + 2 * m, h + 2 * m, draw)
    im = surface_to_pil(s)
    y = m + pad
    for i in ims:
        x = m + (w - i.width) // 2 if align == "c" else m + pad
        im.alpha_composite(i, (x, y))
        y += i.height + gap
    return pil_to_surface(soft_shadow(im, 14, 0.6, 10))


# ------------------------------------------------------------------------------------------- background ---
@lru_cache(maxsize=None)
def background(top=BG_TOP, bot=BG_BOT, glow=(28, 74, 100)):
    s, c = new_surface(W, H)
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *rgb(top)[:3])
    g.add_color_stop_rgb(1, *rgb(bot)[:3])
    c.set_source(g)
    c.paint()
    rg = cairo.RadialGradient(W / 2, 860, 40, W / 2, 860, 900)
    rg.add_color_stop_rgba(0, *rgb(glow, 0.55))
    rg.add_color_stop_rgba(1, *rgb(glow, 0.0))
    c.set_source(rg)
    c.paint()
    vg = cairo.RadialGradient(W / 2, H / 2, 500, W / 2, H / 2, 1250)
    vg.add_color_stop_rgba(0, 0, 0, 0, 0)
    vg.add_color_stop_rgba(1, 0, 0, 0, 0.55)
    c.set_source(vg)
    c.paint()
    return s


@lru_cache(maxsize=None)
def soft_dot(r, color=(255, 255, 255)):
    s, c = new_surface(4 * r, 4 * r)
    g = cairo.RadialGradient(2 * r, 2 * r, 0, 2 * r, 2 * r, 2 * r)
    g.add_color_stop_rgba(0, *rgb(color, 0.9))
    g.add_color_stop_rgba(0.35, *rgb(color, 0.35))
    g.add_color_stop_rgba(1, *rgb(color, 0.0))
    c.set_source(g)
    c.paint()
    return s


_RNG = np.random.default_rng(11)
PARTICLES = [(float(x), float(y), float(v), float(r), float(p)) for x, y, v, r, p in
             zip(_RNG.uniform(0, W, 34), _RNG.uniform(0, H, 34), _RNG.uniform(8, 26, 34), _RNG.uniform(3, 7, 34),
                 _RNG.uniform(0, 6.28, 34))]


def draw_background(ctx, t, tint=None, glow=None):
    ctx.set_source_surface(background(glow=glow) if glow else background(), 0, 0)
    ctx.paint()
    for x, y, v, r, p in PARTICLES:   # slow drifting specks for depth
        yy = (y - v * t) % (H + 80) - 40
        xx = x + 14 * math.sin(t * 0.4 + p)
        a = 0.10 + 0.08 * math.sin(t * 0.9 + p)
        blit(ctx, soft_dot(int(r), tint or (150, 200, 230)), xx, yy, 1.0, a)


@lru_cache(maxsize=None)
def glow_disc(r, color, alpha=0.5):
    s, c = new_surface(2 * r, 2 * r)
    g = cairo.RadialGradient(r, r, 0, r, r, r)
    g.add_color_stop_rgba(0, *rgb(color, alpha))
    g.add_color_stop_rgba(1, *rgb(color, 0))
    c.set_source(g)
    c.paint()
    return s


# ------------------------------------------------------------------------------------- illustrations ---
def _pot_path(c, cx, top, w, h):
    """Earthen pot outline: rim at top, round belly, small base."""
    nw = w * 0.36          # neck width
    c.move_to(cx - nw / 2, top + h * 0.08)
    c.curve_to(cx - nw / 2, top + h * 0.2, cx - w / 2, top + h * 0.28, cx - w / 2, top + h * 0.58)
    c.curve_to(cx - w / 2, top + h * 0.86, cx - w * 0.22, top + h, cx, top + h)
    c.curve_to(cx + w * 0.22, top + h, cx + w / 2, top + h * 0.86, cx + w / 2, top + h * 0.58)
    c.curve_to(cx + w / 2, top + h * 0.28, cx + nw / 2, top + h * 0.2, cx + nw / 2, top + h * 0.08)
    c.close_path()


def draw_pot(c, cx, top, w, h, foam=0.0, cover=False):
    """కల్లు కుండ: terracotta pot with a lip, painted band and a rope round the neck."""
    _pot_path(c, cx, top, w, h)
    g = cairo.RadialGradient(cx - w * 0.18, top + h * 0.42, w * 0.05, cx, top + h * 0.55, w * 0.62)
    g.add_color_stop_rgb(0, *rgb(CLAY_L)[:3])
    g.add_color_stop_rgb(0.55, *rgb(CLAY)[:3])
    g.add_color_stop_rgb(1, *rgb(CLAY_D)[:3])
    c.set_source(g)
    c.fill_preserve()
    set_rgb(c, (90, 40, 20))
    c.set_line_width(max(2, w * 0.025))
    c.stroke()
    # band
    c.save()
    _pot_path(c, cx, top, w, h)
    c.clip()
    set_rgb(c, (110, 48, 24), 0.55)
    c.rectangle(cx - w, top + h * 0.44, 2 * w, h * 0.06)
    c.fill()
    for k in range(9):
        x = cx - w * 0.44 + k * w * 0.11
        c.move_to(x, top + h * 0.53)
        c.line_to(x + w * 0.05, top + h * 0.6)
        c.line_to(x + w * 0.1, top + h * 0.53)
    set_rgb(c, (250, 214, 160), 0.55)
    c.set_line_width(max(1.5, w * 0.014))
    c.stroke()
    # highlight
    hg = cairo.LinearGradient(cx - w * 0.4, 0, cx - w * 0.1, 0)
    hg.add_color_stop_rgba(0, 1, 1, 1, 0.0)
    hg.add_color_stop_rgba(0.5, 1, 1, 1, 0.22)
    hg.add_color_stop_rgba(1, 1, 1, 1, 0.0)
    c.set_source(hg)
    c.rectangle(cx - w * 0.42, top + h * 0.3, w * 0.34, h * 0.5)
    c.fill()
    c.restore()
    # lip
    nw = w * 0.36
    rounded_rect(c, cx - nw * 0.62, top, nw * 1.24, h * 0.1, h * 0.04)
    set_rgb(c, CLAY_D)
    c.fill_preserve()
    set_rgb(c, (90, 40, 20))
    c.set_line_width(max(2, w * 0.02))
    c.stroke()
    if foam > 0:       # white froth of fresh toddy at the mouth
        set_rgb(c, (250, 246, 232), foam)
        for k in range(5):
            c.arc(cx - nw * 0.36 + k * nw * 0.18, top + h * 0.01, nw * 0.13, 0, 2 * math.pi)
            c.fill()
    # rope
    set_rgb(c, (200, 170, 110))
    c.set_line_width(max(2, w * 0.03))
    c.move_to(cx - nw * 0.62, top + h * 0.16)
    c.curve_to(cx - nw * 0.2, top + h * 0.22, cx + nw * 0.2, top + h * 0.22, cx + nw * 0.62, top + h * 0.16)
    c.stroke()


@lru_cache(maxsize=None)
def pot_sprite(w, foam=0.0):
    h = int(w * 1.1)
    return from_cairo_drawing(w + 40, h + 40, lambda c: draw_pot(c, (w + 40) / 2, 20, w, h, foam), (10, 0.5, 8))


def draw_frond(c, x0, y0, ang, length, width, color, color_d):
    """A feather palm frond: a curved rib with leaflets."""
    ex = x0 + math.cos(ang) * length
    ey = y0 + math.sin(ang) * length + length * 0.28
    mx = x0 + math.cos(ang) * length * 0.55
    my = y0 + math.sin(ang) * length * 0.55 - length * 0.12
    n = 10
    for k in range(1, n):
        u = k / n
        px = (1 - u) ** 2 * x0 + 2 * (1 - u) * u * mx + u * u * ex
        py = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * my + u * u * ey
        tx = 2 * (1 - u) * (mx - x0) + 2 * u * (ex - mx)
        ty = 2 * (1 - u) * (my - y0) + 2 * u * (ey - my)
        tl = math.hypot(tx, ty) or 1
        nx, ny = -ty / tl, tx / tl
        L = width * (1.15 - u * 0.8)
        for sgn in (1, -1):         # a leaflet: a thin leaf shape hanging off the rib
            lx = px + (nx * sgn + tx / tl * 0.5) * L
            ly = py + (ny * sgn + ty / tl * 0.5) * L + L * 0.45
            dx, dy = lx - px, ly - py
            dl = math.hypot(dx, dy) or 1
            qx, qy = -dy / dl * L * 0.13, dx / dl * L * 0.13
            c.move_to(px, py)
            c.curve_to(px + dx * 0.35 + qx, py + dy * 0.35 + qy, px + dx * 0.75 + qx * 0.6,
                       py + dy * 0.75 + qy * 0.6, lx, ly)
            c.curve_to(px + dx * 0.75 - qx * 0.6, py + dy * 0.75 - qy * 0.6, px + dx * 0.35 - qx,
                       py + dy * 0.35 - qy, px, py)
    set_rgb(c, color)
    c.fill_preserve()
    c.set_line_width(max(1.5, width * 0.05))
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.stroke()
    c.move_to(x0, y0)
    c.curve_to(mx, my, mx, my, ex, ey)
    set_rgb(c, color_d)
    c.set_line_width(max(2.0, width * 0.12))
    c.stroke()


def draw_palm(c, base_x, base_y, height, lean=0.06, pot=True, cover=0.0, foam=0.6, pot_w=None):
    """A date/toddy palm: ringed trunk, feather crown, the tapped cut with a pot hanging under the crown.
    cover 0..1 draws the bamboo skirt around the cut and the pot. Returns (pot_cx, pot_top, pot_w)."""
    top_x, top_y = base_x + height * lean, base_y - height
    tw0, tw1 = height * 0.075, height * 0.05
    c.move_to(base_x - tw0, base_y)
    c.curve_to(base_x - tw0, base_y - height * 0.5, top_x - tw1 - height * 0.02, top_y + height * 0.3,
               top_x - tw1, top_y)
    c.line_to(top_x + tw1, top_y)
    c.curve_to(top_x + tw1 - height * 0.02, top_y + height * 0.3, base_x + tw0, base_y - height * 0.5,
               base_x + tw0, base_y)
    c.close_path()
    g = cairo.LinearGradient(base_x - tw0, 0, base_x + tw0, 0)
    g.add_color_stop_rgb(0, *rgb(BARK_D)[:3])
    g.add_color_stop_rgb(0.45, *rgb(BARK)[:3])
    g.add_color_stop_rgb(1, *rgb(BARK_D)[:3])
    c.set_source(g)
    c.fill()
    set_rgb(c, (70, 46, 28), 0.8)
    c.set_line_width(max(1.5, height * 0.006))
    for k in range(1, 24):
        u = k / 24
        y = base_y - height * u
        x = base_x + (top_x - base_x) * u ** 1.4
        hw = tw0 + (tw1 - tw0) * u
        c.move_to(x - hw * 0.95, y)
        c.curve_to(x - hw * 0.3, y + hw * 0.25, x + hw * 0.3, y + hw * 0.25, x + hw * 0.95, y)
    c.stroke()
    # crown
    fl = height * 0.42
    for ang, col in ((-2.75, LEAF_D), (-0.4, LEAF_D), (-2.2, LEAF), (-0.95, LEAF), (-1.6, LEAF_D),
                     (-2.95, LEAF), (-0.2, LEAF), (-1.25, LEAF), (-1.95, LEAF)):
        draw_frond(c, top_x, top_y, ang, fl, height * 0.07, col, LEAF_D)
    set_rgb(c, (96, 70, 40))
    c.arc(top_x, top_y + height * 0.01, height * 0.045, 0, 2 * math.pi)
    c.fill()
    pw = pot_w or height * 0.17
    pcx, ptop = top_x + tw1 * 0.2, top_y + height * 0.07
    if pot:
        # the shaved cut on the trunk where the sap drips
        set_rgb(c, (236, 214, 170))
        c.move_to(top_x - tw1 * 0.9, ptop - height * 0.012)
        c.line_to(top_x + tw1 * 0.9, ptop - height * 0.012)
        c.line_to(top_x + tw1 * 0.7, ptop + height * 0.012)
        c.line_to(top_x - tw1 * 0.7, ptop + height * 0.012)
        c.close_path()
        c.fill()
        draw_pot(c, pcx, ptop + height * 0.012, pw, pw * 1.1, foam)
    if cover > 0:
        draw_skirt(c, pcx, ptop - height * 0.04, pw * 1.75, pw * 1.6, cover)
    return pcx, ptop + height * 0.012, pw


def draw_skirt(c, cx, top, w, h, u=1.0):
    """Woven bamboo skirt (వెదురు తడికె) wrapped around the cut and the pot; u animates it growing down."""
    hh = h * ease_out(u)
    if hh < 2:
        return

    def outline():
        # a wrapped cylinder: flat top tied to the trunk, flared and curved hem at the bottom
        flare = w * 0.06 * hh / h
        c.move_to(cx - w / 2, top + w * 0.05)
        c.curve_to(cx - w / 4, top - w * 0.02, cx + w / 4, top - w * 0.02, cx + w / 2, top + w * 0.05)
        c.line_to(cx + w / 2 + flare, top + hh)
        c.curve_to(cx + w / 4, top + hh + w * 0.09, cx - w / 4, top + hh + w * 0.09, cx - w / 2 - flare, top + hh)
        c.close_path()
    c.save()
    outline()
    c.clip_preserve()
    g = cairo.LinearGradient(cx - w / 2, 0, cx + w / 2, 0)
    g.add_color_stop_rgb(0, *rgb(BAMBOO_D)[:3])
    g.add_color_stop_rgb(0.4, *rgb(BAMBOO)[:3])
    g.add_color_stop_rgb(0.6, *rgb(BAMBOO)[:3])
    g.add_color_stop_rgb(1, *rgb(BAMBOO_D)[:3])
    c.set_source(g)
    c.fill()
    n = 11
    for k in range(n + 1):                      # vertical slats
        x = cx - w / 2 + w * k / n
        set_rgb(c, (150, 112, 46), 0.7)
        c.set_line_width(max(1.5, w * 0.012))
        c.move_to(x, top)
        c.line_to(x, top + hh)
        c.stroke()
    rows = 7
    for r in range(rows):                       # woven bands
        y = top + h * (r + 0.5) / rows
        if y > top + hh:
            break
        for k in range(n):
            if (k + r) % 2:
                continue
            x = cx - w / 2 + w * k / n
            rounded_rect(c, x + 1, y - h * 0.035, w / n - 2, h * 0.07, 3)
            set_rgb(c, (240, 210, 130), 0.85)
            c.fill()
    shade = cairo.LinearGradient(cx - w / 2, 0, cx + w / 2, 0)   # roundness
    shade.add_color_stop_rgba(0, 0, 0, 0, 0.35)
    shade.add_color_stop_rgba(0.35, 0, 0, 0, 0.0)
    shade.add_color_stop_rgba(0.7, 0, 0, 0, 0.0)
    shade.add_color_stop_rgba(1, 0, 0, 0, 0.4)
    c.set_source(shade)
    c.paint()
    c.restore()
    outline()
    set_rgb(c, (120, 86, 30))
    c.set_line_width(max(2, w * 0.018))
    c.stroke()
    # ties
    for yy in (0.18, 0.82):
        if h * yy < hh:
            set_rgb(c, (110, 70, 30))
            c.set_line_width(max(2, w * 0.022))
            c.move_to(cx - w / 2, top + h * yy)
            c.line_to(cx + w / 2, top + h * yy)
            c.stroke()


@lru_cache(maxsize=None)
def palm_sprite(height, cover_steps=0, pot=True, foam=0.6):
    """Prerendered palm; cover_steps>0 gives a fully covered palm."""
    w, h = int(height * 1.15), int(height * 1.5)
    return from_cairo_drawing(w, h, lambda c: draw_palm(c, w * 0.44, h - 10, height, pot=pot,
                                                        cover=1.0 if cover_steps else 0.0, foam=foam),
                              (12, 0.45, 10))


def draw_person(c, cx, base, h, color, head=None):
    """Simple flat person glyph (head + rounded body)."""
    r = h * 0.17
    set_rgb(c, head or color)
    c.arc(cx, base - h + r, r, 0, 2 * math.pi)
    c.fill()
    bw, bh = h * 0.5, h * 0.55
    c.move_to(cx - bw / 2, base)
    c.line_to(cx - bw / 2, base - bh + bw * 0.4)
    c.curve_to(cx - bw / 2, base - bh, cx + bw / 2, base - bh, cx + bw / 2, base - bh + bw * 0.4)
    c.line_to(cx + bw / 2, base)
    c.close_path()
    set_rgb(c, color)
    c.fill()


@lru_cache(maxsize=None)
def person_sprite(h, color=(200, 216, 232)):
    return from_cairo_drawing(int(h * 0.7), int(h * 1.1), lambda c: draw_person(c, h * 0.35, h * 1.05, h, color))


def draw_arrow(c, x0, y0, x1, y1, width, color, head=None, u=1.0, dash=None):
    """Straight arrow drawn from (x0, y0) to (x1, y1), u in 0..1 animates it growing."""
    if u <= 0:
        return
    x1, y1 = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
    ang = math.atan2(y1 - y0, x1 - x0)
    hl = head or width * 2.6
    set_rgb(c, color)
    c.set_line_width(width)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    if dash:
        c.set_dash(dash)
    c.move_to(x0, y0)
    c.line_to(x1 - math.cos(ang) * hl * 0.6, y1 - math.sin(ang) * hl * 0.6)
    c.stroke()
    c.set_dash([])
    c.move_to(x1, y1)
    c.line_to(x1 - math.cos(ang - 0.5) * hl, y1 - math.sin(ang - 0.5) * hl)
    c.line_to(x1 - math.cos(ang + 0.5) * hl, y1 - math.sin(ang + 0.5) * hl)
    c.close_path()
    c.fill()


def draw_check(c, cx, cy, s, color=TEAL, u=1.0, lw=None):
    """Hand-drawn tick that draws itself (u 0..1)."""
    pts = [(cx - s * 0.5, cy), (cx - s * 0.12, cy + s * 0.38), (cx + s * 0.55, cy - s * 0.42)]
    L1 = math.dist(pts[0], pts[1])
    L2 = math.dist(pts[1], pts[2])
    d = (L1 + L2) * clamp(u)
    set_rgb(c, color)
    c.set_line_width(lw or s * 0.16)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.move_to(*pts[0])
    if d <= L1:
        k = d / L1
        c.line_to(pts[0][0] + (pts[1][0] - pts[0][0]) * k, pts[0][1] + (pts[1][1] - pts[0][1]) * k)
    else:
        k = (d - L1) / L2
        c.line_to(*pts[1])
        c.line_to(pts[1][0] + (pts[2][0] - pts[1][0]) * k, pts[1][1] + (pts[2][1] - pts[1][1]) * k)
    c.stroke()


def draw_cross(c, cx, cy, s, color=CORAL, u=1.0, lw=None):
    set_rgb(c, color)
    c.set_line_width(lw or s * 0.16)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for k, (a, b) in enumerate((((-1, -1), (1, 1)), ((1, -1), (-1, 1)))):
        uu = clamp(u * 2 - k)
        if uu <= 0:
            continue
        x0, y0 = cx + a[0] * s / 2, cy + a[1] * s / 2
        c.move_to(x0, y0)
        c.line_to(x0 + (b[0] - a[0]) * s / 2 * uu, y0 + (b[1] - a[1]) * s / 2 * uu)
        c.stroke()


@lru_cache(maxsize=None)
def num_badge(n, size=96, color=GOLD, fg=NAVY):
    """Round number badge (keycap emoji render badly)."""
    def draw(c):
        r = size / 2
        g = cairo.LinearGradient(0, 0, 0, size)
        g.add_color_stop_rgb(0, *rgb(tuple(min(255, v + 30) for v in color))[:3])
        g.add_color_stop_rgb(1, *rgb(color)[:3])
        c.arc(r + 14, r + 14, r, 0, 2 * math.pi)
        c.set_source(g)
        c.fill()
    s = from_cairo_drawing(size + 28, size + 28, draw)
    im = surface_to_pil(s)
    t = text_pil(((str(n), fg),), int(size * 0.62), "k", 0, False)
    bb = t.getbbox()
    t = t.crop(bb)
    im.alpha_composite(t, (int(size / 2 + 14 - t.width / 2), int(size / 2 + 14 - t.height / 2)))
    return pil_to_surface(soft_shadow(im, 10, 0.5, 6))


def draw_ring_progress(c, cx, cy, r, u, color, lw=10, back=(255, 255, 255), back_a=0.12):
    set_rgb(c, back, back_a)
    c.set_line_width(lw)
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.stroke()
    if u > 0:
        set_rgb(c, color)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.arc(cx, cy, r, -math.pi / 2, -math.pi / 2 + 2 * math.pi * clamp(u))
        c.stroke()


# ---------------------------------------------------------------------------------------------------- maps ---
@lru_cache(maxsize=None)
def asia():
    return json.loads((HERE / "assets" / "asia_countries.json").read_text())["countries"]


@lru_cache(maxsize=None)
def telangana():
    return json.loads((HERE / "assets" / "telangana_districts.json").read_text())["districts"]


def proj(lon, lat, box, out):
    """Equirectangular with cos(mid-lat) scaling: box=(lon0, lat0, lon1, lat1) -> out=(x, y, w, h)."""
    lon0, lat0, lon1, lat1 = box
    k = math.cos(math.radians((lat0 + lat1) / 2))
    sw, sh = (lon1 - lon0) * k, (lat1 - lat0)
    s = min(out[2] / sw, out[3] / sh)
    ox = out[0] + (out[2] - sw * s) / 2
    oy = out[1] + (out[3] - sh * s) / 2
    return ox + (lon - lon0) * k * s, oy + (lat1 - lat) * s


def country_path(c, name, box, out):
    for poly in asia()[name]:
        for ring in poly:
            for i, (lon, lat) in enumerate(ring):
                x, y = proj(lon, lat, box, out)
                (c.move_to if i == 0 else c.line_to)(x, y)
            c.close_path()


def svg_path(c, d, sx, sy, ox, oy):
    """Draw an SVG path made of M/L/Z commands (the Telangana map) scaled into place."""
    toks = re.findall(r"[MLZmlz]|-?[0-9.]+", d)
    i, cmd = 0, "M"
    while i < len(toks):
        tk = toks[i]
        if tk in "MLZmlz":
            cmd = tk.upper()
            i += 1
            if cmd == "Z":
                c.close_path()
            continue
        x, y = float(tk), float(toks[i + 1])
        i += 2
        (c.move_to if cmd == "M" else c.line_to)(ox + x * sx, oy + y * sy)
        if cmd == "M":
            cmd = "L"


def tg_bounds():
    xs, ys = [], []
    for d in telangana().values():
        nums = [float(v) for v in re.findall(r"-?[0-9.]+", d)]
        xs += nums[0::2]
        ys += nums[1::2]
    return min(xs), min(ys), max(xs), max(ys)


def tg_centroid(code):
    nums = [float(v) for v in re.findall(r"-?[0-9.]+", telangana()[code])]
    return sum(nums[0::2]) / len(nums[0::2]), sum(nums[1::2]) / len(nums[1::2])
