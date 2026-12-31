#!/usr/bin/env python3
"""Render the Dec 31 "రెండు గ్యాంగ్‌లు" reel ("డిసెంబర్ 31 రాత్రి, మనుషులు రెండే రకాలు! మీరు ఏ రకం?").

  python3 videos/dec31-gangs/render.py                  # -> out/dec31-gangs/final_youtube.mp4 + final_instagram.mp4 + srt
  python3 videos/dec31-gangs/render.py --shots          # shot timings
  python3 videos/dec31-gangs/render.py --still 3,12     # a sheet of test frames (output seconds)
  python3 videos/dec31-gangs/render.py --reuse          # keep the rendered picture; redo captions, audio and mix

HeyGen's voice (pauses trimmed, sped up 1.2x) and its avatar: full screen on the on-camera parts (01 hook, 08 CTA),
a round face cut-out in the corner everywhere else. The rest is a real 3D colony lane on 31 December night rendered
in three.js (scenes/colony.js, three shots: both houses, the party terrace, the quiet house's TV window; the channel's
eleven-point cinematic look) and a public-domain photo of a Roman Janus coin from Wikimedia Commons. 2D on top:
Telugu captions (Ramabhadra), emoji stickers and chips, the midnight wall clock, the January calendar, corner badge,
the Follow / Subscribe pill and the logo end card with the New Year line. Original score (score.py) ducked under the
voice; earshot sound design.

Render the 3D shots first (notes.md lists the commands) and fetch the coin photo into tmp/dec31/photos/janus.jpg.
"""
import importlib.util
import io
import json
import math
import re
import subprocess
import sys
import time
import wave
from functools import lru_cache
from pathlib import Path

import cairocffi as cairo
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "videos" / "supermoon"))
sys.path.insert(0, str(REPO / "videos" / "hangover"))
import build_reel as br  # noqa: E402
import gfx as g  # noqa: E402
import cine as cn  # noqa: E402
import hkit as h  # noqa: E402
from gfx import W, H, NAVY, clamp, ease, ease_out, lerp, blit  # noqa: E402
from hkit import WHITE, GOLD, AMBER, CORAL, RED, TEAL, CYAN, LIME, CREAM  # noqa: E402

SRC = HERE / "sources"
OUT = REPO / "out" / "dec31-gangs"
TMP = REPO / "tmp" / "dec31"
AVATAR_RAW = SRC / "heygen.mp4"
AVATAR = TMP / "avatar_edit.mov"
SFX_DIR = TMP / "sfx"
CLIPS = TMP / "3d"
PHOTOS = TMP / "photos"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.2, 0.22, 0.14, 0.05, 2.2
PAUSE_KEEP = {}
FACE = (460.0, 480.0)            # face centre in the 1080x1920 avatar frame
CIRCLE = (895.0, 300.0, 130.0)   # the face cut-out: centre and radius
CAP_MARGIN_V = 420
SAFFRON = (255, 153, 51)
LED = (255, 176, 46)
GREEN = (70, 220, 120)


def run(cmd):
    return br.run([str(c) for c in cmd])


# --------------------------------------------------------------------------------------------- voice edit ---
def _local(name):
    spec = importlib.util.spec_from_file_location(f"dec31_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_cues = _local("cues")
CUES_SRC, LINES, KEEP = _cues.CUES_SRC, _cues.LINES, _cues.KEEP
PAUSE_KEEP.update(KEEP)


@lru_cache(maxsize=None)
def edit_plan():
    total = br.duration(AVATAR_RAW)
    sil = br.detect_silences(AVATAR_RAW, "-38dB", 0.18)
    s0 = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    e0 = sil[-1][0] if sil and sil[-1][1] > total - 0.1 else total
    a, keep = max(0.0, s0 - LEAD), []
    for ps, pe in sil:
        if ps <= s0 + 0.05 or pe >= e0 - 0.05:
            continue
        kp = next((v for key, v in PAUSE_KEEP.items() if abs(key - ps) < 0.12), KEEP_PAUSE)
        if pe - ps > max(LONG_PAUSE, kp + 0.05):
            keep.append((round(a, 3), round(ps + kp / 2, 3)))
            a = pe - kp / 2
    keep.append((round(a, 3), round(total, 3)))
    return tuple(keep), s0, e0, total


def s2o(src):
    """HeyGen-file seconds -> output seconds (pauses cut, then sped up)."""
    acc = 0.0
    for a, b in edit_plan()[0]:
        if src <= a:
            return acc / SPEED
        if src <= b:
            return (acc + src - a) / SPEED
        acc += b - a
    return acc / SPEED


def prepare_avatar(total_out):
    keep = edit_plan()[0]
    stamp = TMP / "avatar_edit.json"
    want = json.dumps(dict(keep=keep, speed=SPEED, total=round(total_out, 3)))
    if AVATAR.exists() and stamp.exists() and stamp.read_text() == want:
        return
    sel = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in keep)
    gr = (f"[0:v]select='{sel}',setpts=N/(25*TB),setpts=PTS/{SPEED},fps={FPS},scale={W}:{H}:flags=lanczos,"
          f"unsharp=5:5:0.5,format=yuv420p,tpad=stop_mode=clone:stop_duration=4[v];"
          f"[0:a]aselect='{sel}',asetpts=N/SR/TB,atempo={SPEED},apad=pad_dur=4[a]")
    run(["ffmpeg", "-y", "-v", "error", "-i", AVATAR_RAW, "-filter_complex", gr, "-map", "[v]", "-map", "[a]",
         "-t", f"{total_out:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
         "-c:a", "pcm_s16le", "-ar", "48000", AVATAR])
    stamp.write_text(want)


# ------------------------------------------------------------------------------------------------ timeline ---
class _T(dict):
    __getattr__ = dict.__getitem__


T = _T({key: s2o(v) for key, v in CUES_SRC.items()})
OUT_TOTAL = T.speech_end + TAIL_HOLD
EC_START = T.speech_end - 0.25
B = 0.10  # pictures land this much before the voice cue

SHOTS = [  # (name, start, transition in)
    ("hook", 0.0, "cut"),
    ("wide", T.l2 - B, "flash"),
    ("party", T.l3 - B, "whip"),
    ("keys", T.bandi - B, "whip"),
    ("quiet", T.l4 - B, "whip"),
    ("clock", T.guraka - B, "whip"),
    ("morning", T.poddunne - B, "dissolve"),
    ("twist", T.l6 - B, "flash"),
    ("janus", T.l7 - B, "dissolve"),
    ("split", T.arichi - B, "whip"),
    ("cta", T.l8 - B, "flash"),
]
XF = {"dissolve": 0.40}
CIRCLE_ON = (T.l2 - B, T.l8 - B)      # the face cut-out between the two on-camera parts
PINK = (255, 90, 180)
SKY = (110, 170, 255)


def shot_index(t):
    i = 0
    for j, s in enumerate(SHOTS):
        if t >= s[1]:
            i = j
    return i


def shot_end(i):
    return SHOTS[i + 1][1] if i + 1 < len(SHOTS) else OUT_TOTAL


def shot_start(name):
    return next(s for n, s, _ in SHOTS if n == name)


# ----------------------------------------------------------------------------------------------- helpers ---
def u_of(t, a, b):
    return clamp((t - a) / max(1e-3, b - a))


def popb(c, spr, x, y, t, t0, dur=0.35, t1=None, sc=1.0, a=1.0, rot=0.0):
    st = g.pop(t, t0, dur, t1)
    if st:
        blit(c, spr, x, y, st[0] * sc, st[1] * a, rot)


def scrim(c, x, y, w, hh, a):
    if a <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(w / 2, hh / 2)
    gr = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    gr.add_color_stop_rgba(0, 0.02, 0.01, 0.0, 0.62 * a)
    gr.add_color_stop_rgba(0.6, 0.02, 0.01, 0.0, 0.40 * a)
    gr.add_color_stop_rgba(1, 0.02, 0.01, 0.0, 0.0)
    c.set_source(gr)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.fill()
    c.restore()


def te(c, s, x, y, t, t0, t1=None, size=100, col=WHITE, glow=SAFFRON, slam=False, a=1.0):
    """Title that lands B before the voice cue t0 (and leaves B before t1)."""
    ta, tb = t0 - B, None if t1 is None else t1 - B
    if t >= ta and (tb is None or t < tb):
        al = min(1.0, (t - ta) / 0.2) * (1.0 if tb is None else min(1.0, (tb - t) / 0.2)) * a
        wdt = min(980, h.te_title(s, size, tuple(col), tuple(glow) if glow else None).get_width())
        scrim(c, x, y, wdt * 1.3 + 120, size * 2.2, al)
    h.draw_te(c, s, x, y, t, ta, tb, size, col, glow, slam, a)


@lru_cache(maxsize=None)
def icon(name, size):
    p = HERE / "assets" / "icons" / f"{name}.svg"
    if not p.exists():
        return h.icon(name, size)
    png = cairosvg.svg2png(url=str(p), output_width=int(size), output_height=int(size))
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    return g.pil_to_surface(g.soft_shadow(im, max(4, int(size * 0.06)), 0.5, int(size * 0.04)))


def chip(c, s, x, y, t, t0, col=GOLD, size=46, t1=None, sc=1.0):
    popb(c, h.chip(s, size, col), x, y, t, t0 - B, 0.35, None if t1 is None else t1 - B, sc)


@lru_cache(maxsize=None)
def corner_badge():
    im = Image.open(BRAND / "corner-badge.png").convert("RGBA")
    im = im.resize((int(im.width * 0.66), int(im.height * 0.66)), Image.LANCZOS)
    return g.pil_to_surface(im)


def surface_array(s):
    s.flush()
    return np.ndarray((H, s.get_stride() // 4, 4), np.uint8, buffer=s.get_data())[:, :W]


def whip_blur(s, amt):
    if amt <= 0.02:
        return
    a = surface_array(s)
    f = a.astype(np.float32)
    acc = f.copy()
    n = int(2 + 8 * amt)
    for j in range(1, n + 1):
        acc += np.roll(f, j * int(10 * amt + 2), axis=1)
    a[:] = (acc / (n + 1)).astype(np.uint8)
    s.mark_dirty()


def rgb_to_surface(im):
    """Opaque PIL RGB image -> cairo surface (fast path, no premultiply needed)."""
    a = np.asarray(im.convert("RGB"))
    hh, ww = a.shape[:2]
    buf = np.empty((hh, ww, 4), np.uint8)
    buf[..., 0], buf[..., 1], buf[..., 2], buf[..., 3] = a[..., 2], a[..., 1], a[..., 0], 255
    data = bytearray(buf.tobytes())
    return cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, ww, hh, ww * 4)


def warm_bg(c, t, seed=1, a=1.0):
    """Dark temple-night gradient with drifting diya bokeh (no photo pixels: used behind the Puri print)."""
    gr = cairo.RadialGradient(540, 820, 60, 540, 900, 1200)
    gr.add_color_stop_rgba(0, 0.32, 0.12, 0.05, a)
    gr.add_color_stop_rgba(0.55, 0.12, 0.04, 0.02, a)
    gr.add_color_stop_rgba(1, 0.02, 0.01, 0.01, a)
    c.set_source(gr)
    c.paint()
    rng = np.random.default_rng(seed)
    for _ in range(26):
        x0, y0, r = rng.uniform(0, W), rng.uniform(200, H), rng.uniform(18, 70)
        sp, ph = rng.uniform(10, 30), rng.uniform(0, 6)
        y = (y0 - sp * t) % (H + 200) - 100
        al = (0.10 + 0.12 * rng.random()) * (0.7 + 0.3 * math.sin(t * 1.3 + ph)) * a
        cn.add_blit(c, cn.halo(int(r), (255, 170, 80)), x0 + 20 * math.sin(t * 0.4 + ph), y, 1.0, al)


# ------------------------------------------------------------------------------------------- media access ---
def clip_count(name):
    return len(list((CLIPS / name).glob("f_*.png")))


@lru_cache(maxsize=8)
def _png(path):
    return cairo.ImageSurface.create_from_png(str(path))


def clip_frame(name, local_t):
    n = max(1, clip_count_cached(name))
    i = int(min(n - 1, max(0, round(local_t * FPS))))
    return _png(CLIPS / name / f"f_{i:05d}.png")


@lru_cache(maxsize=None)
def clip_count_cached(name):
    return clip_count(name)


def draw_clip(c, name, t, t0, z0=1.0, z1=1.0):
    s = clip_frame(name, t - t0)
    k = lerp(z0, z1, ease(u_of(t, t0, t0 + 6)))
    c.save()
    c.translate(W / 2, H / 2)
    c.scale(k * W / s.get_width(), k * H / s.get_height())
    c.translate(-s.get_width() / 2, -s.get_height() / 2)
    c.set_source_surface(s, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()


@lru_cache(maxsize=None)
def photo_raw(name):
    return Image.open(PHOTOS / f"{name}.jpg").convert("RGB")


@lru_cache(maxsize=None)
def blurred_frame(name, frame=-1, blur=20, bright=0.55, warm=False):
    """A frame of a 3D shot, blurred and darkened: the back of the sticker and clock shots."""
    n = clip_count_cached(name)
    i = n - 1 if frame < 0 else min(n - 1, frame)
    im = Image.open(CLIPS / name / f"f_{max(0, i):05d}.png").convert("RGB").resize((W, H))
    im = im.filter(ImageFilter.GaussianBlur(blur))
    im = ImageEnhance.Brightness(im).enhance(bright)
    if warm:
        r, g_, b = im.split()
        im = Image.merge("RGB", (r.point(lambda v: min(255, int(v * 1.35 + 30))), g_.point(lambda v: min(255, int(v * 1.1 + 12))),
                                 b.point(lambda v: int(v * 0.7))))
    return rgb_to_surface(im)


def draw_surface(c, s, t, t0, z0=1.04, z1=1.08, dur=4.0):
    k = lerp(z0, z1, ease(u_of(t, t0, t0 + dur)))
    c.save()
    c.translate(W / 2, H / 2)
    c.scale(k, k)
    c.translate(-W / 2, -H / 2)
    c.set_source_surface(s, 0, 0)
    c.paint()
    c.restore()


def draw_clip_sp(c, name, t, t0, speed=1.0, z0=1.0, z1=1.0, hold_zoom=0.0):
    """A 3D shot played at `speed`; once it runs out the last frame holds with a slow push."""
    n = clip_count_cached(name)
    lt = (t - t0) * speed
    s = clip_frame(name, lt)
    k = lerp(z0, z1, ease(u_of(t, t0, t0 + 6)))
    over = max(0.0, lt - (n - 1) / FPS)
    k *= 1.0 + hold_zoom * ease(clamp(over / 4.0))
    c.save()
    c.translate(W / 2, H / 2)
    c.scale(k * W / s.get_width(), k * H / s.get_height())
    c.translate(-s.get_width() / 2, -s.get_height() / 2)
    c.set_source_surface(s, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()


def shade(c, a, y0=0, y1=H):
    if a <= 0:
        return
    c.rectangle(0, y0, W, y1 - y0)
    c.set_source_rgba(0.02, 0.02, 0.05, a)
    c.fill()


def calendar_card(c, cx, cy, w, month, day, a=1.0, sc=1.0, top=(200, 40, 40)):
    hh = w * 1.12
    c.save()
    c.translate(cx, cy)
    c.scale(sc, sc)
    c.translate(0, -hh / 2)
    h.rr(c, -w / 2 + 6, 10, w, hh, 24)
    c.set_source_rgba(0, 0, 0, 0.35 * a)
    c.fill()
    h.rr(c, -w / 2, 0, w, hh, 24)
    h.set_c(c, (250, 246, 236), a)
    c.fill()
    h.rr(c, -w / 2, 0, w, hh * 0.3, 24)
    h.set_c(c, top, a)
    c.fill()
    c.rectangle(-w / 2, hh * 0.15, w, hh * 0.15)
    c.fill()
    blit(c, h.te_title(month, int(w * 0.17), WHITE, None, 0, "NotoSansTelugu-Bold.ttf"), 0, hh * 0.15, 1.0, a)
    blit(c, h.te_title(day, int(w * 0.46), (30, 26, 30), None, 0, "InterDisplay-Black.otf"), 0, hh * 0.64, 1.0, a)
    c.restore()


def wall_clock(c, cx, cy, r, minutes, a=1.0):
    """A round wall clock; `minutes` past 11:00 (60 = twelve)."""
    c.save()
    c.translate(cx, cy)
    cn.add_blit(c, cn.halo(int(r * 1.5), (255, 200, 120)), 0, 0, 1.0, 0.25 * a)
    c.arc(8, 14, r + 18, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.4 * a)
    c.fill()
    gr = cairo.LinearGradient(-r, -r, r, r)
    gr.add_color_stop_rgba(0, 0.55, 0.32, 0.14, a)
    gr.add_color_stop_rgba(1, 0.28, 0.14, 0.05, a)
    c.arc(0, 0, r + 18, 0, 2 * math.pi)
    c.set_source(gr)
    c.fill()
    c.arc(0, 0, r, 0, 2 * math.pi)
    h.set_c(c, (250, 244, 228), a)
    c.fill()
    for k in range(60):
        ang = k / 60 * 2 * math.pi
        l0 = r * (0.82 if k % 5 == 0 else 0.9)
        c.move_to(math.sin(ang) * l0, -math.cos(ang) * l0)
        c.line_to(math.sin(ang) * r * 0.95, -math.cos(ang) * r * 0.95)
        c.set_line_width(7 if k % 5 == 0 else 2.5)
        h.set_c(c, (40, 34, 30), a)
        c.stroke()
    blit(c, h.te_title("12", int(r * 0.3), (40, 34, 30), None, 0, "InterDisplay-Black.otf"), 0, -r * 0.62, 1.0, a)
    hr = (11 + minutes / 60.0) / 12 * 2 * math.pi
    mn = minutes / 60.0 * 2 * math.pi
    for ang, ln, wd in ((hr, r * 0.5, 16), (mn, r * 0.76, 10)):
        c.move_to(0, 0)
        c.line_to(math.sin(ang) * ln, -math.cos(ang) * ln)
        c.set_line_width(wd)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        h.set_c(c, (30, 26, 24), a)
        c.stroke()
    c.arc(0, 0, 14, 0, 2 * math.pi)
    h.set_c(c, (200, 40, 40), a)
    c.fill()
    c.restore()


@lru_cache(maxsize=None)
def coin_sprite(d=640):
    """The Roman Janus coin (public domain photo), cut out round with a gold rim."""
    im = photo_raw("janus")
    side = min(im.width, im.height)
    im = im.crop(((im.width - side) // 2, (im.height - side) // 2, (im.width + side) // 2, (im.height + side) // 2))
    im = im.resize((d, d), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    im = ImageEnhance.Contrast(im).enhance(1.1)
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((4, 4, d - 4, d - 4), fill=255)
    out = Image.new("RGBA", (d + 60, d + 60), (0, 0, 0, 0))
    out.paste(im, (30, 30), mask)
    dr = ImageDraw.Draw(out)
    dr.ellipse((30, 30, 30 + d, 30 + d), outline=(255, 205, 110), width=10)
    return g.pil_to_surface(g.soft_shadow(out, 24, 0.75, 14))


@lru_cache(maxsize=None)
def credit_sprite(text):
    return g.pil_to_surface(g.text_pil(((text, (235, 230, 220)),), 24, "x", 0, True))


def sticker_row(c, items, y, t, t1=None):
    """[(icon, label, x, cue)] pop in one by one."""
    for ic, label, x, cue in items:
        popb(c, icon(ic, 130), x, y, t, cue - B, 0.35, t1, rot=0.06 * math.sin(t * 5 + x))
        popb(c, h.chip(label, 46, GOLD), x, y + 120, t, cue - B + 0.06, 0.35, t1)


def avatar_circle(c, av, t):
    if av is None or not (CIRCLE_ON[0] <= t < CIRCLE_ON[1]):
        return
    st = g.pop(t, CIRCLE_ON[0] + 0.05, 0.4, CIRCLE_ON[1], 0.15)
    if not st:
        return
    cx, cy, r = CIRCLE
    k = st[0] * (1.0 + 0.012 * math.sin(t * 2.4))
    c.save()
    c.translate(cx, cy)
    c.scale(k, k)
    cn.add_blit(c, cn.halo(int(r * 1.25), SAFFRON), 0, 0, 1.0, 0.28 * st[1])
    c.arc(0, 6, r + 6, 0, 2 * math.pi)
    c.set_source_rgba(0, 0, 0, 0.45 * st[1])
    c.fill()
    c.save()
    c.arc(0, 0, r, 0, 2 * math.pi)
    c.clip()
    z = 0.56
    c.scale(z, z)
    c.translate(-FACE[0], -FACE[1] - 40)
    c.set_source_surface(av, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint_with_alpha(st[1])
    c.restore()
    gr = cairo.LinearGradient(-r, -r, r, r)
    gr.add_color_stop_rgba(0, 1.0, 0.86, 0.5, st[1])
    gr.add_color_stop_rgba(0.5, 0.75, 0.5, 0.16, st[1])
    gr.add_color_stop_rgba(1, 1.0, 0.8, 0.4, st[1])
    c.arc(0, 0, r, 0, 2 * math.pi)
    c.set_source(gr)
    c.set_line_width(8)
    c.stroke()
    c.restore()


# --------------------------------------------------------------------------------------------- the shots ---
def draw_avatar(c, av, z, dx=0.0, dy=0.0):
    if av is None:
        return
    c.save()
    c.translate(FACE[0] + dx, FACE[1] + dy)
    c.scale(z, z)
    c.translate(-FACE[0], -FACE[1])
    c.set_source_surface(av, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    gr = cairo.LinearGradient(0, 1000, 0, H)
    gr.add_color_stop_rgba(0, 0.02, 0.01, 0.0, 0.0)
    gr.add_color_stop_rgba(1, 0.02, 0.01, 0.0, 0.55)
    c.set_source(gr)
    c.rectangle(0, 1000, W, H - 1000)
    c.fill()


def sh_hook(c, t, t0, t1, av):
    """Avatar full screen: 'డిసెంబర్ 31' slams in, then the two kinds of people face off."""
    u = u_of(t, t0, t1)
    draw_avatar(c, av, 1.0 + 0.06 * ease(u))
    te(c, "డిసెంబర్ 31", 540, 1120, t, T.l1, T.rakalu, size=130, col=(255, 222, 140), glow=PINK, slam=True)
    if t >= T.rakalu - B:
        popb(c, icon("party-popper", 170), 270, 1120, t, T.rakalu - B, 0.35, rot=0.1 * math.sin(t * 6))
        popb(c, h.chip("VS", 54, GOLD), 540, 1120, t, T.rakalu - B + 0.15, 0.3)
        popb(c, icon("sleeping-face", 170), 810, 1120, t, T.rakalu - B + 0.3, 0.35)
    if t >= T.meeru - B:
        chip(c, "మీరు ఏ రకం?", 540, 1290, t, T.meeru, CYAN, 56)
        popb(c, icon("red-question-mark", 90), 780, 1250, t, T.meeru, 0.3, rot=0.15 * math.sin(t * 4))


def sh_wide(c, t, t0, t1, av):
    draw_clip(c, "wide", t, t0)
    popb(c, icon("party-popper", 110), 270, 1000, t, T.l2 - B, 0.35, rot=0.1 * math.sin(t * 6))
    chip(c, "పార్టీ గ్యాంగ్", 270, 1120, t, T.l2, PINK, 50)
    popb(c, icon("sleeping-face", 110), 810, 1000, t, T.inko - B, 0.35)
    chip(c, "దుప్పటి గ్యాంగ్", 810, 1120, t, T.inko, SKY, 50)
    te(c, "ఎవరు కరెక్ట్?", 540, 760, t, T.evaru, None, size=100, col=WHITE, glow=GOLD)
    if t >= T.last - B:
        chip(c, "జవాబు లాస్ట్ ల", 540, 900, t, T.last, GOLD, 48)
        popb(c, icon("locked", 80), 790, 900, t, T.last, 0.3, rot=0.2 * math.sin(t * 6))


def sh_party(c, t, t0, t1, av):
    draw_clip_sp(c, "party", t, t0, speed=0.8)
    if t >= T.okadu - B:
        shade(c, 0.3 * min(1.0, (t - T.okadu + B) / 0.3), 700, 1500)
    if t < T.dj - B:
        popb(c, icon("spiral-calendar", 120), 540, 990, t, T.l3 - B + 0.2, 0.35, T.dj - B)
        chip(c, "3 రోజుల ముందే ప్లాన్", 540, 1130, t, T.l3 + 0.3, GOLD, 50, T.dj)
    elif t < T.okadu - B:
        beat = 1.0 + 0.06 * max(0.0, math.sin(t * math.pi * 2 * 124 / 60))
        for j, (ic, label, x) in enumerate((("loudspeaker", "డీజే", 220), ("musical-notes", "పాటలు", 540),
                                            ("man-dancing", "స్టెప్పులు", 860))):
            cue = T.dj + 0.45 * j
            popb(c, icon(ic, 140), x, 1000, t, cue - B, 0.35, T.okadu - B, sc=beat)
            popb(c, h.chip(label, 48, PINK), x, 1130, t, cue - B + 0.05, 0.35, T.okadu - B)
    else:
        sway = 0.25 * math.sin(t * 3.2)
        popb(c, icon("woozy-face", 190), 540, 880, t, T.okadu - B, 0.4, T.hug - B, rot=sway)
        chip(c, "12 కాకముందే టైట్!", 540, 1060, t, T.okadu + 0.6, CORAL, 52, T.hug)
        if t >= T.hug - B:
            popb(c, icon("people-hugging", 200), 540, 880, t, T.hug - B, 0.4, rot=0.05 * math.sin(t * 4))
            chip(c, "అందరికీ హగ్", 540, 1060, t, T.hug, PINK, 50, T.pranam)
        if t >= T.pranam - B:
            st = g.pop(t, T.pranam - B, 0.4)
            if st:
                blit(c, h.card((("\"నువ్వే నా ప్రాణం రా\"", WHITE),), 760, PINK, (40, 12, 30), 60), 540, 1090,
                     st[0], st[1])
                blit(c, icon("face-holding-back-tears", 110), 870, 990, st[0], st[1], 0.1 * math.sin(t * 5))


def sh_keys(c, t, t0, t1, av):
    draw_surface(c, blurred_frame("party", -1, 18, 0.5), t, t0)
    popb(c, icon("key", 200), 380, 950, t, t0 + 0.02, 0.35, rot=0.15 * math.sin(t * 5))
    popb(c, icon("motor-scooter", 200), 700, 950, t, t0 + 0.1, 0.35)
    popb(c, icon("prohibited", 320), 540, 950, t, T.bandi + 0.45, 0.3, a=0.92)
    if t >= T.bandi + 0.55 - B:
        h.stamp_in(c, h.stamp("కీస్ ఇయ్యకండి!", (255, 80, 80), 84, -0.08), 540, 1190, t, T.bandi + 0.55 - B)


def sh_quiet(c, t, t0, t1, av):
    draw_clip_sp(c, "quiet", t, t0, 1.0, hold_zoom=0.08)
    if t < T.l5 - B:
        te(c, "మరి రెండో గ్యాంగ్?", 540, 760, t, T.l4, T.l5, size=96, col=WHITE, glow=SKY)
        popb(c, icon("red-question-mark", 110), 540, 920, t, T.l4 + 0.3, 0.35, T.l5 - B, rot=0.15 * math.sin(t * 4))
        return
    shade(c, 0.25, 820, 1480)
    chip(c, "మామూలు రాత్రే", 540, 720, t, T.mamulu, SKY, 52, T.annam)
    popb(c, icon("slightly-smiling-face", 90), 790, 720, t, T.mamulu, 0.35, T.annam - B)
    rows = (("curry-rice", "అమ్మ చేసిన అన్నం", T.annam, 900), ("television", "టీవీల పాత సినిమా", T.tv, 1040),
            ("bed", "9 కే నిద్ర", T.nidra, 1180))
    for ic, label, cue, y in rows:
        popb(c, icon(ic, 110), 230, y, t, cue - B, 0.35)
        popb(c, h.chip(label, 50, SKY, border=True), 560, y, t, cue - B + 0.06, 0.35)


def sh_clock(c, t, t0, t1, av):
    draw_surface(c, blurred_frame("quiet", -1, 16, 0.42), t, t0)
    st = g.pop(t, t0, 0.35)
    a = st[1] if st else 0.0
    m = 58 + 2 * ease(clamp((t - t0 - 0.25) / 0.6))
    if m >= 59.99:                                   # midnight: fireworks flash in the window behind
        for k, col in enumerate(((255, 90, 180), (255, 210, 80), (90, 200, 255))):
            age = t - (t0 + 0.85 + 0.35 * k)
            if age > 0:
                cn.add_blit(c, cn.halo(260, col), 250 + 290 * k, 420 + 60 * k, 1.0, 0.45 * math.exp(-age * 2.5))
    wall_clock(c, 540, 800, 250, m, a)
    popb(c, icon("sleeping-face", 150), 420, 1210, t, t0 + 0.7, 0.35)
    popb(c, h.chip("గురకలు!", 56, SKY), 640, 1210, t, t0 + 0.8, 0.35)
    for k in range(3):
        age = (t - t0 - 0.9 - 0.4 * k) % 1.6
        if t > t0 + 0.9 + 0.4 * k:
            blit(c, icon("zzz", 70), 500 + 40 * k + 30 * age, 1110 - 120 * age, 0.8 + 0.3 * age,
                 math.sin(math.pi * age / 1.6))


def sh_morning(c, t, t0, t1, av):
    draw_surface(c, blurred_frame("wide", 0, 14, 1.05, True), t, t0, 1.06, 1.1)
    cn.add_blit(c, cn.halo(420, (255, 190, 90)), 540, 760, 1.0, 0.45 * ease(u_of(t, t0, t0 + 0.8)))
    popb(c, icon("sunrise", 230), 540, 760, t, t0 + 0.05, 0.4)
    chip(c, "పొద్దున్నే లేచి", 540, 940, t, T.poddunne + 0.1, GOLD, 52)
    for ic, label, x, d in (("hindu-temple", "గుడికో", 320, 0.7), ("briefcase", "పనికో", 760, 1.1)):
        popb(c, icon(ic, 130), x, 1100, t, T.poddunne + d - B, 0.35)
        popb(c, h.chip(label, 48, GOLD), x, 1230, t, T.poddunne + d - B + 0.05, 0.35)


def sh_twist(c, t, t0, t1, av):
    draw_surface(c, blurred_frame("wide", -1, 10, 0.45), t, t0, 1.0, 1.06)
    te(c, "ఇక్కడే ట్విస్ట్…", 540, 700, t, T.l6, None, size=104, col=WHITE, glow=GOLD, slam=True)
    if t >= T.january6 - B:
        st = g.pop(t, T.january6 - B, 0.4)
        calendar_card(c, 540, 1020, 260, "జనవరి", "1", st[1] if st else 0, st[0] if st else 1)
        chip(c, "జవాబు ఈ పేరులనే!", 540, 1250, t, T.january6 + 0.3, GOLD, 50)


def sh_janus(c, t, t0, t1, av):
    warm_bg(c, t, 4)
    u = ease(u_of(t, t0, t1))
    cn.add_blit(c, cn.halo(420, (255, 200, 110)), 540, 760, 1.0, 0.35)
    st = g.pop(t, t0 + 0.05, 0.45)
    if st:
        blit(c, coin_sprite(), 540, 760, st[0] * (0.98 + 0.06 * u), st[1], 0.03 * math.sin(t * 0.8))
    chip(c, "జానస్ · రోమన్ దేవుడు", 540, 1150, t, T.janus, GOLD, 52, T.mukhalu)
    chip(c, "రెండు ముఖాలు", 540, 1150, t, T.mukhalu, GOLD, 56, T.paata)
    if t >= T.paata - B:
        popb(c, icon("left-arrow", 100), 120, 760, t, T.paata - B, 0.35)
        popb(c, h.chip("2026 · పాత", 50, (200, 200, 210)), 290, 1150, t, T.paata - B + 0.05, 0.35)
    if t >= T.kotta - B:
        popb(c, icon("right-arrow", 100), 960, 760, t, T.kotta - B, 0.35)
        popb(c, h.chip("కొత్త · 2027", 50, LIME), 790, 1150, t, T.kotta - B + 0.05, 0.35)
    blit(c, credit_sprite("ఫోటో: రోమన్ నాణెం (Janus), public domain · Wikimedia Commons"), W / 2, 1548, 1.0, 0.75)


def sh_split(c, t, t0, t1, av):
    for side, name, sp in ((0, "party", 0.8), (1, "quiet", 1.0)):
        c.save()
        c.rectangle(side * W / 2, 0, W / 2, H)
        c.clip()
        c.translate((-W / 4) if side == 0 else (W / 4), 0)
        lt = t - t0 + (2.0 if side == 0 else 6.0)
        draw_clip_sp(c, name, t0 + lt, t0, sp, 1.08, 1.08)
        c.restore()
    c.rectangle(W / 2 - 4, 0, 8, H)
    c.set_source_rgba(1.0, 0.82, 0.4, 0.9)
    c.fill()
    shade(c, 0.25, 900, 1480)
    popb(c, icon("party-popper", 110), 270, 1000, t, T.arichi - B, 0.35, rot=0.1 * math.sin(t * 6))
    chip(c, "అరిచి సెలబ్రేట్", 270, 1120, t, T.arichi, PINK, 46)
    popb(c, icon("sleeping-face", 110), 810, 1000, t, T.silent - B, 0.35)
    chip(c, "సైలెంట్‌గా నిద్ర", 810, 1120, t, T.silent, SKY, 46)
    if t >= T.iddaru - B:
        h.stamp_in(c, h.stamp("ఇద్దరూ కరెక్టే!", (90, 230, 130), 96, -0.06), 540, 760, t, T.iddaru - B)
        popb(c, icon("check-mark-button", 100), 270, 880, t, T.iddaru, 0.3)
        popb(c, icon("check-mark-button", 100), 810, 880, t, T.iddaru + 0.1, 0.3)


def sh_cta(c, t, t0, t1, av):
    u = u_of(t, t0, t1)
    draw_avatar(c, av, 1.02 + 0.04 * u)
    out1 = T.pampandi - B
    te(c, "మీరు ఏ గ్యాంగ్?", 540, 1000, t, T.l8, T.pampandi, size=96, col=WHITE, glow=GOLD)
    if T.party8 - B <= t < out1:
        popb(c, icon("party-popper", 100), 230, 1150, t, T.party8 - B, 0.35, out1)
        popb(c, h.chip("పార్టీ", 54, PINK), 370, 1150, t, T.party8 - B + 0.05, 0.35, out1)
        popb(c, h.chip("దుప్పటి", 54, SKY), 690, 1150, t, T.party8 - B + 0.4, 0.35, out1)
        popb(c, icon("sleeping-face", 100), 850, 1150, t, T.party8 - B + 0.4, 0.35, out1)
    if T.comment - B <= t < out1:
        popb(c, icon("speech-balloon", 100), 880, 1000, t, T.comment - B, 0.35, out1)
        chip(c, "కామెంట్ చేయండి", 540, 1270, t, T.comment, GOLD, 48, T.pampandi)
    out2 = T.follow - B
    if out1 <= t < out2:
        popb(c, h.chip("పార్టీ దోస్తుకు", 50, PINK), 290, 1100, t, out1, 0.35, out2)
        popb(c, h.chip("దుప్పటి దోస్తుకు", 50, SKY), 790, 1100, t, out1 + 0.5, 0.35, out2)
        popb(c, icon("mobile-phone-with-arrow", 120), 540, 1240, t, out1 + 1.0, 0.35, out2)


SCENES = {n[3:]: f for n, f in list(globals().items()) if n.startswith("sh_")}


# ----------------------------------------------------------------------------------------------- composer ---
def draw_shot(c, i, t, av):
    name, t0, _ = SHOTS[i]
    SCENES[name](c, t, t0, shot_end(i), av)


def compose(t, av, surf=None):
    s, c = surf if surf else g.new_surface(W, H)
    i = shot_index(t)
    name, t0, tr = SHOTS[i]
    if tr == "whip" and t < t0 + 0.18 and i > 0:
        u = (t - t0) / 0.18
        c.save()
        c.translate(-W * 0.25 * (1 - ease_out(u)), 0)
        draw_shot(c, i, t, av)
        c.restore()
    else:
        draw_shot(c, i, t, av)
    if tr == "dissolve" and t < t0 + XF["dissolve"] and i > 0:
        kk = clamp((t - t0) / XF["dissolve"])
        s2, c2 = g.new_surface(W, H)
        draw_shot(c2, i - 1, t, av)
        c.set_source_surface(s2, 0, 0)
        c.paint_with_alpha(1 - ease(kk))
    if tr == "whip" and t < t0 + 0.18:
        whip_blur(s, 1 - (t - t0) / 0.18)
    if i + 1 < len(SHOTS) and SHOTS[i + 1][2] == "whip" and t > shot_end(i) - 0.12:
        whip_blur(s, (t - (shot_end(i) - 0.12)) / 0.12)
    if tr == "flash" and t < t0 + 0.22:
        c.set_source_rgba(1.0, 0.92, 0.78, 0.6 * (1 - (t - t0) / 0.22))
        c.paint()
    c.set_source_surface(cn.vignette(0.42), 0, 0)
    c.paint()
    cn.draw_grain(c, t, 0.05)
    avatar_circle(c, av, t)
    if t < EC_START + 0.5:
        cb = corner_badge()
        blit(c, cb, 26 + cb.get_width() / 2, 150 + cb.get_height() / 2, 1.0, 0.95)
    return s


# --------------------------------------------------------------------------------------------- rendering ---
class AvatarFrames:
    def __init__(self, start_frame=0):
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start_frame / FPS:.4f}", "-i", str(AVATAR),
                                   "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL)
        self.n, self.last, self.buf = W * H * 4, None, None

    def next(self):
        data = self.p.stdout.read(self.n)
        if len(data) == self.n:
            self.buf = bytearray(data)
            self.last = cairo.ImageSurface.create_for_data(self.buf, cairo.FORMAT_ARGB32, W, H, W * 4)
        return self.last

    def close(self):
        self.p.stdout.close()
        self.p.wait()


def render_picture(path, t0, t1):
    f0, f1 = int(round(t0 * FPS)), int(round(t1 * FPS))
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15",
                            "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    av = AvatarFrames(f0)
    surf = g.new_surface(W, H)
    t_start = time.time()
    for fi in range(f0, f1):
        t = fi / FPS
        frame = av.next()
        surf[1].set_operator(cairo.OPERATOR_SOURCE)
        surf[1].set_source_rgb(0, 0, 0)
        surf[1].paint()
        surf[1].set_operator(cairo.OPERATOR_OVER)
        compose(t, frame, surf)
        enc.stdin.write(g.surface_bytes(surf[0]))
        if (fi - f0) % 150 == 0:
            print(f"  frame {fi - f0}/{f1 - f0}  t={t:6.2f}  {time.time() - t_start:5.0f}s", flush=True)
    enc.stdin.close()
    av.close()
    if enc.wait() != 0:
        raise SystemExit("encoding failed")


# ------------------------------------------------------------------------------------- follow / subscribe ---
def cta_windows():
    """(start, end) output seconds of the platform pill: on the closing "ఫాలో అవ్వండి" (no mid-video follow line)."""
    wins = ((T.follow - B, EC_START + 0.05),)
    return tuple(w for w in wins if w[1] - w[0] > 1.0)


def cta_frame(platform, t, a, b):
    s, c = g.new_surface(W, H)
    tap = a + 0.75
    done = t >= tap + 0.08
    spr = h.cta_pill(platform, done)
    st = g.pop(t, a, 0.4, b, 0.2)
    if st:
        press = 1 - 0.08 * math.sin(math.pi * clamp((t - tap) / 0.16)) if tap <= t < tap + 0.16 else 1.0
        y = 1240
        blit(c, spr, 540, y, st[0] * press, st[1])
        hand = g.pop(t, tap - 0.35, 0.3, tap + 0.45, 0.2)
        if hand:
            dy = 30 * (1 - ease_out(clamp((t - tap + 0.35) / 0.35)))
            blit(c, h.icon("backhand-index-pointing-up", 120), 760, y + 110 + dy, hand[0], hand[1])
        if platform == "youtube" and done:
            blit(c, h.icon("bell", 90), 540 + spr.get_width() / 2 - 10, y - 70, 1.0, st[1],
                 0.35 * math.sin((t - tap) * 22) * math.exp(-(t - tap) * 2.5))
        if done and t < tap + 0.7:
            cn.add_blit(c, h.icon("sparkles", 120), 540 - spr.get_width() / 2 + 40, y - 80, 1.0,
                        1 - clamp((t - tap - 0.2) / 0.5))
    return s


def cta_overlay(platform):
    clips = []
    for j, (a, b) in enumerate(cta_windows()):
        p = TMP / f"cta_{platform}_{j}.mov"
        f0, f1 = int(math.floor(a * FPS)), int(math.ceil(b * FPS))
        enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
                                "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", str(p)],
                               stdin=subprocess.PIPE)
        for fi in range(f0, f1):
            enc.stdin.write(g.surface_bytes(cta_frame(platform, fi / FPS, a, b)))
        enc.stdin.close()
        enc.wait()
        clips.append((f0 / FPS, p))
    return clips


# ----------------------------------------------------------------------------------------------- captions ---
def caption_events():
    """Chunks within each phrase are timed by syllable share (phrases come from the pause map)."""
    ev = []
    for a, b, chunks in LINES:
        syl = [max(1, br.syllables(ch)) for ch in chunks]
        tot = sum(syl)
        acc = 0
        for j, ch in enumerate(chunks):
            s_ = a + (b - a) * acc / tot
            acc += syl[j]
            e_ = a + (b - a) * acc / tot if j + 1 < len(chunks) else b + 0.25
            ev.append((s2o(s_) - 0.05, s2o(e_) - 0.05, ch.rstrip(",.")))
    out = []
    for j, (a, b, ch) in enumerate(ev):
        nb = ev[j + 1][0] if j + 1 < len(ev) else b
        out.append((max(0.0, a), min(b, nb, EC_START), ch))
    return [e for e in out if e[1] - e[0] > 0.1]


CAP_EM = 68


def ass_caption_size():
    from fontTools.ttLib import TTFont
    f = TTFont(str(FONTS / "Ramabhadra-Regular.ttf"))
    return round(CAP_EM * (f["hhea"].ascent - f["hhea"].descent) / f["head"].unitsPerEm)


def ass_text(cap, fs_scale, fs):
    out = []
    for tok in cap.split(" "):
        if any(ch.isascii() and ch.isalnum() for ch in tok):
            out.append(r"{\c&H78D2FF&}" + tok + r"{\c&HFFFFFF&}")
        else:
            out.append(tok)
    pre = r"{\fad(50,0)\fscx94\fscy94\t(0,100,\fscx100\fscy100)}"
    if fs_scale < 1:
        pre = rf"{{\fs{int(fs * fs_scale)}}}" + pre
    return pre + " ".join(out)


def write_captions(events, t0, ass_path, srt_path=None):
    f = g.font("Ramabhadra-Regular.ttf", CAP_EM)
    fs = ass_caption_size()
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Ramabhadra,{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,5,3,2,60,60,{CAP_MARGIN_V},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows = []
    for a, b, cap in events:
        if b <= t0:
            continue
        rows.append(f"Dialogue: 0,{br.Builder.ts_ass(max(0, a - t0))},{br.Builder.ts_ass(b - t0)},Cap,,0,0,0,,"
                    + ass_text(cap, min(1.0, 940 / f.getlength(cap)), fs))
    ass_path.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
    if srt_path:
        srt_path.write_text("\n".join(f"{i}\n{br.Builder.ts_srt(a)} --> {br.Builder.ts_srt(b)}\n{tx}\n"
                                      for i, (a, b, tx) in enumerate(events, 1)), encoding="utf-8")


# -------------------------------------------------------------------------------------------------- audio ---
SR = 48000

SFX_IDS = ["whoosh/airy", "whoosh/low", "whoosh_fast/whip", "swoosh/out", "whoosh_big/thump_airy", "pop/soft",
           "pop/pluck", "like/pop", "sparkle/burst", "slam/title", "stamp/press", "notify/single", "success/rise",
           "lock/key", "coin/bright", "coins/floor", "chain/rattle", "train/horn", "train/pass", "subway/arrive",
           "camera/shutter", "fire/whoosh", "checkpoint/chime", "tick/switch", "like/twinkle", "bubblewrap/pop",
           "dash/air", "receive/drop", "hit/crit", "gem/sparkle", "page/turn", "typewriter/key", "heal/chime",
           "cash_register/open", "swell/cymbal", "boom/heavy", "warning/pulse", "error/fall", "tick/metal"]


def make_sfx():
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    for sid in SFX_IDS:
        p = SFX_DIR / (sid.replace("/", "_") + ".wav")
        if not p.exists():
            try:
                run(["earshot", "make", "--sound", sid, "-o", p])
            except Exception as e:  # noqa: BLE001
                print(f"  (no earshot sound {sid}: {e})")


@lru_cache(maxsize=None)
def sfx(name):
    import soundfile as sf
    p = SFX_DIR / (name.replace("/", "_") + ".wav")
    if not p.exists():
        return np.zeros((10, 2), np.float32)
    x, sr = sf.read(str(p), dtype="float32", always_2d=True)
    if x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    if sr != SR:
        import soxr
        x = soxr.resample(x, sr, SR)
    return x


def place(buf, clip, t, gain=1.0, fade_out=None, max_len=None):
    i = int(max(0.0, t) * SR)
    if i >= len(buf):
        return
    x = clip if max_len is None else clip[: int(max_len * SR)]
    if fade_out:
        n = min(len(x), int(fade_out * SR))
        x = x.copy()
        x[-n:] *= np.linspace(1, 0, n)[:, None]
    n = min(len(x), len(buf) - i)
    buf[i:i + n] += x[:n] * gain


def sound_design(total):
    make_sfx()
    buf = np.zeros((int((total + 1) * SR), 2), np.float32)
    db = lambda v: 10 ** (v / 20)   # noqa: E731
    sh = {n: s for n, s, _ in SHOTS}
    for name, t0, tr in SHOTS[1:]:                    # a whoosh on every scene change
        if tr == "whip":
            place(buf, sfx("whoosh_fast/whip"), t0 - 0.3, db(-13))
        elif tr == "flash":
            place(buf, sfx("swoosh/out"), t0 - 0.12, db(-12))
            place(buf, sfx("whoosh_big/thump_airy"), t0 - 0.2, db(-17))
        elif tr == "dissolve":
            place(buf, sfx("whoosh/low"), t0 - 0.25, db(-15))
        else:
            place(buf, sfx("whoosh/airy"), t0 - 0.2, db(-13))
    # hook
    place(buf, sfx("slam/title"), T.l1 - B, db(-16))
    place(buf, sfx("pop/soft"), T.rakalu - B, db(-14))
    place(buf, sfx("pop/pluck"), T.rakalu - B + 0.3, db(-15))
    place(buf, sfx("like/pop"), T.meeru - B, db(-15))
    # the lane: fireworks
    place(buf, sfx("sparkle/burst"), sh["wide"] + 0.3, db(-20))
    place(buf, sfx("boom/heavy"), sh["wide"] + 1.1, db(-27), max_len=1.5, fade_out=0.6)
    place(buf, sfx("pop/soft"), T.l2 - B, db(-15))
    place(buf, sfx("pop/soft"), T.inko - B, db(-15))
    place(buf, sfx("notify/single"), T.evaru - B, db(-20))
    place(buf, sfx("lock/key"), T.last - B, db(-16), max_len=0.6)
    # party
    place(buf, sfx("page/turn"), T.l3 - B + 0.2, db(-16), max_len=0.7, fade_out=0.3)
    for j in range(3):
        place(buf, sfx("pop/pluck"), T.dj - B + 0.45 * j, db(-15))
    place(buf, sfx("error/fall"), T.okadu - B + 0.2, db(-22))
    place(buf, sfx("bubblewrap/pop"), T.hug - B, db(-17))
    place(buf, sfx("like/twinkle"), T.pranam - B, db(-17))
    place(buf, sfx("sparkle/burst"), sh["party"] + 0.8, db(-24))
    # keys
    place(buf, sfx("lock/key"), sh["keys"] + 0.05, db(-14), max_len=0.6)
    place(buf, sfx("warning/pulse"), T.bandi + 0.4, db(-22), max_len=0.6, fade_out=0.2)
    place(buf, sfx("stamp/press"), T.bandi + 0.55 - B, db(-10))
    # quiet
    for key in ("mamulu", "annam", "tv", "nidra"):
        place(buf, sfx("pop/soft"), T[key] - B, db(-15))
        place(buf, sfx("tick/switch"), T[key] - B + 0.08, db(-19))
    # midnight clock
    for j in range(4):
        place(buf, sfx("tick/metal"), sh["clock"] + 0.1 + 0.2 * j, db(-20))
    place(buf, sfx("boom/heavy"), sh["clock"] + 0.85, db(-26), max_len=1.5, fade_out=0.6)
    place(buf, sfx("sparkle/burst"), sh["clock"] + 0.9, db(-24))
    place(buf, sfx("pop/soft"), sh["clock"] + 0.8, db(-16))
    # morning
    place(buf, sfx("success/rise"), sh["morning"] + 0.05, db(-19))
    place(buf, sfx("pop/pluck"), T.poddunne + 0.7 - B, db(-16))
    place(buf, sfx("pop/pluck"), T.poddunne + 1.1 - B, db(-16))
    # twist
    place(buf, sfx("slam/title"), T.l6 - B, db(-14))
    place(buf, sfx("page/turn"), T.january6 - B, db(-14), max_len=0.7, fade_out=0.3)
    # Janus
    place(buf, sfx("gem/sparkle"), sh["janus"] + 0.1, db(-18))
    place(buf, sfx("coin/bright"), T.janus - B, db(-19))
    place(buf, sfx("pop/soft"), T.mukhalu - B, db(-15))
    place(buf, sfx("dash/air"), T.paata - B, db(-18))
    place(buf, sfx("dash/air"), T.kotta - B, db(-18))
    # both gangs
    place(buf, sfx("pop/soft"), T.arichi - B, db(-15))
    place(buf, sfx("pop/soft"), T.silent - B, db(-15))
    place(buf, sfx("stamp/press"), T.iddaru - B, db(-10))
    place(buf, sfx("success/rise"), T.iddaru - B + 0.1, db(-18))
    # close
    place(buf, sfx("pop/pluck"), T.party8 - B, db(-16))
    place(buf, sfx("pop/pluck"), T.party8 - B + 0.4, db(-16))
    for j in range(3):
        place(buf, sfx("bubblewrap/pop"), T.comment - B + 0.07 * j, db(-20))
    place(buf, sfx("dash/air"), T.pampandi - B, db(-17))
    place(buf, sfx("receive/drop"), T.pampandi - B + 1.0, db(-19))
    for a2, _ in cta_windows():
        place(buf, sfx("pop/soft"), a2, db(-11))
        place(buf, sfx("tick/switch"), a2 + 0.75, db(-11))
    place(buf, sfx("checkpoint/chime"), EC_START + 0.05, db(-6))
    return buf[: int(total * SR)]


def write_wav(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


def music_and_sfx(total):
    score = _local("score")
    cues = dict(T)
    cues.update(ec=EC_START, total=total, shots={n: s for n, s, _ in SHOTS})
    music = write_wav(TMP / "music.wav", score.score(cues, total))
    fx = write_wav(TMP / "sfx.wav", sound_design(total))
    return music, fx


def read_wav(path):
    with wave.open(str(path)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        return x.reshape(-1, w.getnchannels()).mean(axis=1), w.getframerate()


def loudness(path):
    log = run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    i = float(re.findall(r"I:\s+(-?[0-9.]+) LUFS", log)[-1])
    p = float(re.findall(r"Peak:\s+(-?[0-9.]+) dBFS", log)[-1])
    return i, p


def speech_spans():
    return [(s2o(a), s2o(b)) for a, b, _ in LINES]


MUSIC_DB = -15.0


def mix_audio(t0, t1, music, fx, voice=None):
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    D = f"{t1 - t0:.3f}"
    afc = (f"[0:a]{fmt},volume=3dB,apad=whole_dur={D},atrim=0:{D},asplit=3[vmix][vkey][vout];"
           f"[1:a]{fmt},atrim=0:{D},volume={MUSIC_DB}dB,afade=t=out:st={t1 - t0 - 1.2:.3f}:d=1.2[mu];"
           f"[mu][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350,asplit=2[mud][mout];"
           f"[2:a]{fmt},atrim=0:{D},volume=-3dB[fx];"
           f"[vmix][mud][fx]amix=inputs=3:duration=first:dropout_transition=0:normalize=0[mix]")
    mix, vo, mo = TMP / "mix.wav", TMP / "voice_only.wav", TMP / "music_ducked.wav"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.3f}", "-i", voice or AVATAR, "-ss", f"{t0:.3f}", "-i", music,
         "-ss", f"{t0:.3f}", "-i", fx, "-filter_complex", afc,
         "-map", "[mix]", "-c:a", "pcm_s16le", mix, "-map", "[vout]", "-c:a", "pcm_s16le", vo,
         "-map", "[mout]", "-c:a", "pcm_s16le", mo])
    li, _ = loudness(mix)
    v, sr = read_wav(vo)
    m, _ = read_wav(mo)
    n = min(len(v), len(m))
    mask = np.zeros(n, bool)
    for a, b in speech_spans():
        if b > t0 and a < t1:
            mask[int(max(0, a - t0) * sr):int(min(t1 - t0, b - t0) * sr)] = True
    rms = lambda x: 20 * math.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)   # noqa: E731
    gap = rms(v[:n][mask]) - rms(m[:n][mask])
    return mix, -14.0 - li, gap


# ------------------------------------------------------------------------------------------------ end card ---
def end_card(platform):
    p = TMP / f"end_card_{platform}.png"
    ec = Image.open(BRAND / "end-card-1080x1920.png").convert("RGBA").resize((W, H))
    s = g.pil_to_surface(ec)
    c = cairo.Context(s)
    if platform == "youtube":
        spr = g.pill((("Subscribe 🔔  Ramu Swift Facts", WHITE),), 50, fill=(230, 40, 40), border=None, padx=40,
                     pady=22)
    else:
        spr = g.pill((("Follow  Ramu Swift Facts", NAVY),), 50, fill=(46, 222, 140), border=None, padx=40, pady=22)
    blit(c, spr, 540, 1240)
    cn.add_blit(c, cn.halo(300, (255, 190, 90)), 540, 470, 1.0, 0.35)
    blit(c, h.te_title("హ్యాపీ న్యూ ఇయర్", 88, (255, 222, 140), GOLD, 0.6), 540, 390)
    blit(c, h.te_title("2027", 140, WHITE, GOLD, 0.7, "InterDisplay-Black.otf"), 540, 530)
    g.surface_to_pil(s).save(p)
    return p


def mix_final(picture, t0, t1, ass, mix, gain, final, platform, fade_out=0.0):
    ec = EC_START - t0
    sub = f"ass=filename='{ass}':fontsdir='{FONTS}':shaping=complex"
    clips = [(a - t0, p) for a, p in cta_overlay(platform) if a < t1]
    inputs = ["-i", picture, "-loop", "1", "-i", end_card(platform), "-i", mix]
    vfc = "[0:v]setpts=PTS-STARTPTS[v0];"
    cur = "v0"
    for j, (a, p) in enumerate(clips):
        inputs += ["-i", p]
        vfc += (f"[{3 + j}:v]format=rgba,setpts=PTS-STARTPTS+{max(0.0, a):.3f}/TB[o{j}];"
                f"[{cur}][o{j}]overlay=0:0:eof_action=pass[c{j}];")
        cur = f"c{j}"
    vfc += (f"[1:v]scale={W}:{H},format=rgba,fade=in:st={max(0, ec):.3f}:d=0.4:alpha=1[ec];"
            f"[{cur}][ec]overlay=0:0:shortest=1[v1];[v1]{sub}[v]")
    afc = f"[2:a]volume={gain:.2f}dB,alimiter=limit=0.76:attack=3:release=60:level=disabled[a]"
    if fade_out:
        st = t1 - t0 - fade_out
        vfc = vfc[:-3] + f",fade=t=out:st={st:.3f}:d={fade_out:.3f}[v]"
        afc = afc[:-3] + f",afade=t=out:st={st:.3f}:d={fade_out:.3f}[a]"
    run(["ffmpeg", "-y", "-v", "error", *inputs,
         "-filter_complex", vfc + ";" + afc, "-map", "[v]", "-map", "[a]", "-t", f"{t1 - t0:.3f}",
         "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final])


def contact_sheet(video, times, path):
    tiles = []
    for t in times:
        p = TMP / f"cs_{t:.1f}.png"
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
             "-vf", "scale=360:640", p])
        tiles.append((t, Image.open(p)))
    cols = 6
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 370 + 10, rows * 690 + 10), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    f = g.font("Inter-SemiBold.otf", 26)
    for i, (t, im) in enumerate(tiles):
        x, y = 10 + (i % cols) * 370, 10 + (i // cols) * 690
        sheet.paste(im, (x, y))
        d.text((x, y + 648), f"{int(t // 60)}:{t % 60:05.2f}", font=f, fill=(255, 210, 63))
    sheet.save(path, quality=90)


def still(t, path):
    av = AvatarFrames(int(round(t * FPS)))
    fr = av.next()
    s = compose(t, fr)
    av.close()
    im = g.surface_to_pil(s).convert("RGBA")
    for a, b in cta_windows():
        if a <= t < b:
            im.alpha_composite(g.surface_to_pil(cta_frame("instagram", t, a, b)))
    im.convert("RGB").save(path)


# ------------------------------------------------------------------------------------------------- main ---
def main():
    if not AVATAR_RAW.exists():
        raise SystemExit(f"missing {AVATAR_RAW}")
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    prepare_avatar(OUT_TOTAL)
    keep, s0, e0, total = edit_plan()
    print(f"voice: {len(keep)} kept pieces, HeyGen {total:.2f}s -> reel {OUT_TOTAL:.2f}s "
          f"(speech ends {T.speech_end:.2f}s, end card {EC_START:.2f}s)")
    if "--shots" in sys.argv:
        for i, (n, a, tr) in enumerate(SHOTS):
            print(f"  {n:16s} {a:6.2f} - {shot_end(i):6.2f}  ({shot_end(i) - a:4.2f}s)  {tr}")
        return
    if "--still" in sys.argv:
        ts = [float(v) for v in sys.argv[sys.argv.index("--still") + 1].split(",")]
        tiles = []
        for t in ts:
            p = TMP / f"still_{t:06.2f}.png"
            still(t, p)
            tiles.append((t, p))
        cols = min(5, len(tiles))
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 400, rows * 730), (30, 30, 30))
        d = ImageDraw.Draw(sheet)
        for i, (t, p) in enumerate(tiles):
            im = Image.open(p).resize((390, 693))
            sheet.paste(im, ((i % cols) * 400 + 5, (i // cols) * 730 + 5))
            d.text(((i % cols) * 400 + 10, (i // cols) * 730 + 700), f"{t:.2f}s", fill=(255, 220, 60),
                   font=g.font("Inter-SemiBold.otf", 24))
        out = TMP / "stills_sheet.jpg"
        sheet.save(out, quality=88)
        print(out)
        return
    if "--window" in sys.argv:
        i = sys.argv.index("--window")
        t0, t1 = float(sys.argv[i + 1]), float(sys.argv[i + 2])
        picture = TMP / "picture_window.mp4"
        render_picture(picture, t0, t1)
        ass = TMP / "captions_window.ass"
        write_captions(caption_events(), t0, ass)
        music, fx = music_and_sfx(OUT_TOTAL)
        mix, gain, gap = mix_audio(t0, t1, music, fx)
        final = OUT / "preview_window.mp4"
        mix_final(picture, t0, t1, ass, mix, gain, final, "instagram")
        print(f"wrote {final}  (voice {gap:.1f} dB above music)")
        return
    picture = TMP / "picture_full.mp4"
    if not ("--reuse" in sys.argv and picture.exists()):
        render_picture(picture, 0.0, OUT_TOTAL)
    events = caption_events()
    for a, b, cpt in events:
        print(f"  {a:6.2f} {b:6.2f}  {cpt}")
    ass = TMP / "captions.ass"
    write_captions(events, 0.0, ass, OUT / "final.srt")
    music, fx = music_and_sfx(OUT_TOTAL)
    mix, gain, gap = mix_audio(0.0, OUT_TOTAL, music, fx)
    print(f"  mix gain to -14 LUFS: {gain:+.1f} dB; voice is {gap:.1f} dB above the music while speaking")
    for platform in ("youtube", "instagram"):
        final = OUT / f"final_{platform}.mp4"
        mix_final(picture, 0.0, OUT_TOTAL, ass, mix, gain, final, platform)
        li, pk = loudness(final)
        print(f"wrote {final} ({br.duration(final):.2f}s, {li:.1f} LUFS, peak {pk:.1f} dBFS)")
    times = [SHOTS[i][1] + min(1.2, (shot_end(i) - SHOTS[i][1]) * 0.6) for i in range(len(SHOTS))]
    times += [EC_START + 1.0]
    contact_sheet(OUT / "final_instagram.mp4", times, OUT / "contact_sheet.jpg")
    print(f"wrote {OUT / 'contact_sheet.jpg'}")


if __name__ == "__main__":
    main()
