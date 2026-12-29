#!/usr/bin/env python3
"""Render the Bharat Gaurav Kashi-Ayodhya train reel ("మీ అమ్మ ఎప్పుడైనా అన్నదా… పోయేలోపు ఒక్కసారి కాశీ చూడాలిరా?").

  python3 videos/kashi-train/render.py                  # -> out/kashi-train/final_youtube.mp4 + final_instagram.mp4 + srt
  python3 videos/kashi-train/render.py --shots          # shot timings
  python3 videos/kashi-train/render.py --still 3,12     # a sheet of test frames (output seconds)
  python3 videos/kashi-train/render.py --window 10 20   # picture + mix for a window only (preview_window.mp4)
  python3 videos/kashi-train/render.py --reuse          # keep the rendered picture; redo captions, audio and mix

HeyGen's voice (pauses trimmed, sped up 1.2x) and its avatar: full screen on the on-camera parts (01 hook, 08 CTA),
a round face cut-out in the corner everywhere else. The rest of the picture is four real 3D shots rendered in
three.js (scenes/*.js: the Secunderabad platform at night with the train arriving, the temple bell, the gallery of
the six kshetrams, gold on red velvet; all with the channel's eleven-point cinematic look) and freely licensed
photos of the six kshetrams from Wikimedia Commons (credits in notes.md and upload.txt; the Puri photo is CC BY-SA,
so it is shown whole, as a framed print, never cropped). 2D on top: Telugu captions (Ramabhadra), day chips with a
six-kshetram progress row, the station and seat boards, the gold comparison and the fare, corner badge, the
Follow / Subscribe pill and the logo end card. Original score (score.py) ducked under the voice; earshot sound design.

Render the 3D shots first (node tools/render3d.js videos/kashi-train/scenes/<name>.js tmp/kashi-train/3d/<name>
--dur <s>; durations in notes.md) and fetch the photos into tmp/kashi-train/photos/ (notes.md lists them).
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
OUT = REPO / "out" / "kashi-train"
TMP = REPO / "tmp" / "kashi-train"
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
FACE = (476.0, 440.0)            # face centre in the 1080x1920 avatar frame
CIRCLE = (895.0, 300.0, 130.0)   # the face cut-out: centre and radius
CAP_MARGIN_V = 420
SAFFRON = (255, 153, 51)
LED = (255, 176, 46)
GREEN = (70, 220, 120)


def run(cmd):
    return br.run([str(c) for c in cmd])


# --------------------------------------------------------------------------------------------- voice edit ---
def _local(name):
    spec = importlib.util.spec_from_file_location(f"kashi_{name}", HERE / f"{name}.py")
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
    ("platform", T.l2 - B, "flash"),
    ("stations", T.secbad - B, "dissolve"),
    ("puri", T.marnade - B, "whip"),
    ("konark", T.konark - B, "whip"),
    ("aarti", T.aido - B, "whip"),
    ("bell", T.l4 - B, "flash"),
    ("ayodhya", T.l5 - B, "whip"),
    ("sangam", T.edo - B, "whip"),
    ("deoghar", T.enimido - B, "whip"),
    ("gallery", T.padi - B, "dissolve"),
    ("gold", T.l6 - B, "flash"),
    ("seats", T.sleeper - B, "whip"),
    ("link", T.comment_link - B, "whip"),
    ("cta", T.l8 - B, "flash"),
]
XF = {"dissolve": 0.40}
CIRCLE_ON = (T.l2 - B, T.l8 - B)      # the face cut-out between the two on-camera parts

# the six kshetrams: photo, day, name, Ken Burns focus (0..1) and drift, credit
KSHETRAS = {
    "puri": ("2వ రోజు", "పూరీ జగన్నాథ్", None, "Kalyanpuranand, CC BY-SA 4.0"),
    "konark": ("2వ రోజు", "కోణార్క్", ((0.5, 0.46), (0.5, 0.40)), "Anandbora2024, CC0"),
    "aarti": ("5వ రోజు", "కాశీ గంగా హారతి", ((0.62, 0.50), (0.68, 0.46)), "Rituraj Suryawanshi, CC0"),
    "ayodhya": ("6వ రోజు", "అయోధ్య రామ మందిరం", ((0.46, 0.50), (0.52, 0.45)), "Prime Minister's Office, GODL-India"),
    "sangam": ("7వ రోజు", "ప్రయాగ్‌రాజ్", ((0.48, 0.52), (0.54, 0.50)), "ptwo, CC BY 2.0"),
    "deoghar": ("8వ రోజు", "బైద్యనాథ్ జ్యోతిర్లింగం", ((0.46, 0.55), (0.46, 0.45)), "Pinakpani, CC BY 4.0"),
}
ORDER = ["puri", "konark", "aarti", "ayodhya", "sangam", "deoghar"]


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
def photo(name):
    im = Image.open(PHOTOS / f"{name}.jpg").convert("RGB")
    im = ImageEnhance.Contrast(im).enhance(1.06)
    return ImageEnhance.Color(im).enhance(1.08)


def draw_cover(c, name, t, t0, t1, z0=1.02, z1=1.10):
    """Ken Burns: the photo covers the frame, a slow push from focus A to focus B (CC0 / CC BY / GODL photos)."""
    im = photo(name)
    (fa, fb) = KSHETRAS[name][2]
    u = ease(u_of(t, t0, t1 + 0.3))
    z = lerp(z0, z1, u)
    s = max(W / im.width, H / im.height) * z
    cw, ch = W / s, H / s
    fx, fy = lerp(fa[0], fb[0], u) * im.width, lerp(fa[1], fb[1], u) * im.height
    x0 = clamp((fx - cw / 2) / max(1, im.width - cw)) * (im.width - cw)
    y0 = clamp((fy - ch / 2) / max(1, im.height - ch)) * (im.height - ch)
    fr = im.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
    fr = fr.filter(ImageFilter.UnsharpMask(radius=2, percent=55, threshold=2))
    c.set_source_surface(rgb_to_surface(fr), 0, 0)
    c.paint()
    gr = cairo.LinearGradient(0, 1150, 0, H)               # keep the captions readable
    gr.add_color_stop_rgba(0, 0.02, 0.01, 0.0, 0.0)
    gr.add_color_stop_rgba(1, 0.02, 0.01, 0.0, 0.62)
    c.set_source(gr)
    c.rectangle(0, 1150, W, H - 1150)
    c.fill()
    gr = cairo.LinearGradient(0, 0, 0, 520)
    gr.add_color_stop_rgba(0, 0.02, 0.01, 0.0, 0.45)
    gr.add_color_stop_rgba(1, 0.02, 0.01, 0.0, 0.0)
    c.set_source(gr)
    c.rectangle(0, 0, W, 520)
    c.fill()


@lru_cache(maxsize=None)
def framed_print(name, width=940):
    """The whole photo, unmodified apart from scaling, in a carved gold frame (used for the CC BY-SA Puri photo)."""
    im = photo_raw(name)
    hh = round(width * im.height / im.width)
    ph = im.resize((width, hh), Image.LANCZOS)
    b = 30
    s, c = g.new_surface(width + 2 * b + 60, hh + 2 * b + 60)
    ox, oy = 30, 30
    gr = cairo.LinearGradient(ox, oy, ox + width + 2 * b, oy + hh + 2 * b)
    for k, col in enumerate(((0.95, 0.78, 0.40), (0.62, 0.42, 0.14), (1.0, 0.86, 0.50), (0.55, 0.36, 0.12),
                             (0.92, 0.74, 0.36))):
        gr.add_color_stop_rgb(k / 4, *col)
    c.rectangle(ox, oy, width + 2 * b, hh + 2 * b)
    c.set_source(gr)
    c.fill()
    for k, (inset, lw, al) in enumerate(((6, 3, 0.5), (14, 2, 0.35), (b - 4, 3, 0.6))):
        c.rectangle(ox + inset, oy + inset, width + 2 * b - 2 * inset, hh + 2 * b - 2 * inset)
        c.set_source_rgba(0.25, 0.14, 0.03, al)
        c.set_line_width(lw)
        c.stroke()
    out = g.surface_to_pil(s)
    out.paste(ph, (ox + b, oy + b))
    return g.pil_to_surface(g.soft_shadow(out, 22, 0.75, 14))


@lru_cache(maxsize=None)
def photo_raw(name):
    return Image.open(PHOTOS / f"{name}.jpg").convert("RGB")


@lru_cache(maxsize=None)
def blurred_platform():
    """The train at the platform, blurred and darkened: the back of the station and seat boards."""
    n = clip_count_cached("platform")
    im = Image.open(CLIPS / "platform" / f"f_{max(0, n - 1):05d}.png").convert("RGB").resize((W, H))
    im = im.filter(ImageFilter.GaussianBlur(22))
    im = ImageEnhance.Brightness(im).enhance(0.55)
    return rgb_to_surface(im)


def draw_blurred_platform(c, t, t0):
    s = blurred_platform()
    k = 1.04 + 0.03 * u_of(t, t0, t0 + 4)
    c.save()
    c.translate(W / 2, H / 2)
    c.scale(k, k)
    c.translate(-W / 2, -H / 2)
    c.set_source_surface(s, 0, 0)
    c.paint()
    c.restore()


# ------------------------------------------------------------------------------------------- 2D elements ---
def calendar_card(c, cx, cy, w, a=1.0, sc=1.0):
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
    h.set_c(c, (200, 40, 40), a)
    c.fill()
    c.rectangle(-w / 2, hh * 0.15, w, hh * 0.15)
    c.fill()
    blit(c, h.te_title("జనవరి", int(w * 0.17), WHITE, None, 0, "NotoSansTelugu-Bold.ttf"), 0, hh * 0.15, 1.0, a)
    blit(c, h.te_title("20", int(w * 0.46), (30, 26, 30), None, 0, "InterDisplay-Black.otf"), 0, hh * 0.64, 1.0, a)
    c.restore()


def led_panel(c, x, y, w, hh, a=1.0, title=None):
    h.rr(c, x - w / 2, y, w, hh, 22)
    c.set_source_rgba(0.03, 0.03, 0.04, 0.9 * a)
    c.fill_preserve()
    c.set_source_rgba(0.35, 0.33, 0.30, a)
    c.set_line_width(6)
    c.stroke()
    if title:
        h.rr(c, x - w / 2 + 14, y + 14, w - 28, 96, 14)
        h.set_c(c, (150, 30, 30), 0.95 * a)
        c.fill()
        blit(c, h.te_title(title, 52, WHITE, None, 0, "NotoSansTelugu-Bold.ttf"), x, y + 62, 1.0, a)


def led_text(s, size, col):
    return h.te_title(s, size, tuple(col), tuple(col), 0.55, "NotoSansTelugu-Bold.ttf")


def scanlines(c, x, y, w, hh, a=1.0):
    c.set_source_rgba(0, 0, 0, 0.22 * a)
    for yy in range(int(y), int(y + hh), 5):
        c.rectangle(x - w / 2, yy, w, 2)
    c.fill()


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


def day_chip(c, name, t, t0, t1):
    """'2వ రోజు · పూరీ' at the top left, and the six-kshetram progress row under it."""
    day, place, _, _ = KSHETRAS[name]
    st = g.pop(t, t0 + 0.08, 0.35, t1 + 0.1)
    if st:
        blit(c, h.chip(f"{day} · {place}", 44, SAFFRON), 40, 330, st[0], st[1], anchor=(0, 0.5))
    idx = ORDER.index(name)
    for j in range(6):
        x, y = 80 + j * 62, 425
        lit = j <= idx
        if lit:
            al = 1.0 if j < idx else min(1.0, (t - t0) / 0.3)
            pulse = 1.0 + (0.15 * math.sin(t * 7) if j == idx else 0)
            cn.add_blit(c, cn.halo(34, SAFFRON), x, y, pulse, 0.55 * al)
            c.arc(x, y, 14, 0, 2 * math.pi)
            h.set_c(c, (255, 196, 90), al)
            c.fill()
        c.arc(x, y, 14, 0, 2 * math.pi)
        c.set_source_rgba(1, 1, 1, 0.55)
        c.set_line_width(3)
        c.stroke()


def credit(c, name, a=0.75):
    spr = credit_sprite(name)
    blit(c, spr, W / 2, 1548, 1.0, a)


@lru_cache(maxsize=None)
def credit_sprite(name):
    who = KSHETRAS[name][3]
    return g.pil_to_surface(g.text_pil(((f"ఫోటో: {who} · Wikimedia Commons", (235, 230, 220)),), 24, "x", 0, True))


def embers(c, t, t0, n=40, seed=5, a=1.0):
    rng = np.random.default_rng(seed)
    for _ in range(n):
        x0, sp, ph, life = rng.uniform(150, 1000), rng.uniform(70, 190), rng.uniform(0, 1), rng.uniform(1.6, 3.0)
        age = ((t - t0) / life + ph) % 1.0
        x = x0 + 40 * math.sin(age * 6 + ph * 9)
        y = 1350 - age * sp * life * 1.6
        al = math.sin(age * math.pi) * a * 0.8
        cn.add_blit(c, cn.halo(10, (255, 150, 60)), x, y, 1.0, al)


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
    """Avatar full screen; 'కాశీ' rises in gold on the word."""
    u = u_of(t, t0, t1)
    draw_avatar(c, av, 1.0 + 0.06 * ease(u))
    if t >= T.kashi1 - B:
        cn.add_blit(c, cn.halo(260, SAFFRON), 540, 1190, 1.0, 0.35 * min(1.0, (t - T.kashi1 + B) / 0.3))
    te(c, "కాశీ", 540, 1190, t, T.kashi1, size=150, col=(255, 222, 140), glow=SAFFRON, slam=True)


def sh_platform(c, t, t0, t1, av):
    draw_clip(c, "platform", t, t0)
    chip(c, "జనవరి 2027", 540, 1150, t, T.january, SAFFRON, 52, T.kharchu)
    out = T.l3
    if T.kharchu - B <= t < out - B:
        st = g.pop(t, T.kharchu - B, 0.35, out - B)
        if st:
            pulse = 1.0 + 0.03 * math.sin(t * 9)
            blit(c, h.card((("ఖర్చెంత?", GOLD), ("లాస్ట్ ల చెప్త", WHITE)), 520, GOLD, (20, 12, 6), 60), 540, 1150,
                 st[0] * pulse, st[1])
            blit(c, icon("locked", 110), 800, 1060, st[0], st[1], 0.2 * math.sin(t * 6))
    if t >= T.l3 - B:
        st = g.pop(t, T.l3 - B, 0.4)
        calendar_card(c, 300, 1150, 230, st[1] if st else 0, st[0] if st else 1)
        chip(c, "అమ్మ ప్రయాణం", 680, 1110, t, T.amma3, SAFFRON, 46)
        popb(c, icon("folded-hands", 100), 680, 1220, t, T.amma3 + 0.1, 0.35)


def sh_stations(c, t, t0, t1, av):
    draw_blurred_platform(c, t, t0)
    st = g.pop(t, t0 + 0.1, 0.4, t1 + 0.2)
    a = st[1] if st else 0.0
    sc = st[0] if st else 1.0
    c.save()
    c.translate(540, 820)
    c.scale(sc, sc)
    c.translate(-540, -820)
    led_panel(c, 540, 560, 900, 520, a, "ఎక్కే స్టేషన్లు")
    blit(c, icon("high-speed-train", 96), 180, 740, 1.0, a)
    blit(c, led_text("సికింద్రాబాద్", 78, LED), 560, 740, 1.0, a)
    if t >= T.secbad - B + 0.6:
        al = a * min(1.0, (t - T.secbad + B - 0.6) / 0.3)
        blit(c, led_text("+ ఇంకా చాలా స్టేషన్లు", 58, (255, 220, 150)), 540, 880, 1.0, al)
        dots = int((t - T.secbad) * 4) % 4
        blit(c, led_text("• " * dots, 40, LED), 540, 960, 1.0, al)
    scanlines(c, 540, 560, 900, 520, a)
    c.restore()
    if t >= T.list - B:
        chip(c, "లిస్ట్ కామెంట్స్ ల", 500, 1190, t, T.list, GOLD, 54)
        popb(c, icon("backhand-index-pointing-down", 100), 830, 1190 + 10 * math.sin(t * 8), t, T.list, 0.35)


def sh_puri(c, t, t0, t1, av):
    warm_bg(c, t, 3)
    u = ease(u_of(t, t0, t1 + 0.4))
    spr = framed_print("puri")
    st = g.pop(t, t0, 0.35)
    k = (0.98 + 0.05 * u) * (st[0] if st else 1.0)
    blit(c, spr, 540, 860, k * 1.0, st[1] if st else 1.0)
    day_chip(c, "puri", t, t0, t1)
    credit(c, "puri")


def photo_shot(name):
    def fn(c, t, t0, t1, av):
        draw_cover(c, name, t, t0, t1)
        day_chip(c, name, t, t0, t1)
        credit(c, name)
        if name == "aarti":
            embers(c, t, t0, 46, 5, 1.0)
            if t >= T.harathi - B:          # "హారతి వెలుగు": the light swells
                k = math.sin(math.pi * clamp((t - T.harathi + B) / 0.9))
                cn.add_blit(c, cn.halo(420, (255, 170, 80)), 760, 520, 1.2, 0.35 * k)
        if name == "sangam":
            chip(c, "త్రివేణి సంగమం · పుణ్యస్నానం", 540, 1180, t, T.sangam, CYAN, 46)
        if name == "deoghar":
            chip(c, "జ్యోతిర్లింగం", 540, 1180, t, T.baidyanath + 0.3, GOLD, 50)
        if name == "ayodhya":
            popb(c, icon("folded-hands", 110), 540, 1180, t, T.ayodhya5 + 0.2, 0.35)
    return fn


sh_konark, sh_aarti, sh_ayodhya, sh_sangam, sh_deoghar = (photo_shot(n) for n in ORDER[1:])


def sh_bell(c, t, t0, t1, av):
    draw_clip(c, "bell", t, t0)
    if t >= T.ayodhya4 - B:
        cn.add_blit(c, cn.halo(200, SAFFRON), 540, 1180, 1.0, 0.3 * min(1.0, (t - T.ayodhya4 + B) / 0.3))
    popb(c, h.icon("red-question-mark", 190), 540, 1180, t, T.ayodhya4 - B, 0.4, rot=0.12 * math.sin(t * 3))


def sh_gallery(c, t, t0, t1, av):
    draw_clip(c, "gallery", t, t0)
    te(c, "10 రోజులు · 6 క్షేత్రాలు", 540, 960, t, T.padi, T.hotel, size=86, col=(255, 230, 170), glow=SAFFRON)
    if t >= T.hotel - B:
        scrim(c, 540, 960, 900, 460, min(1.0, (t - T.hotel + B) / 0.2))
    for j, (key, ic, txt, y) in enumerate((("hotel", "hotel", "హోటల్", 880), ("bhojanam", "curry-rice", "భోజనం", 1020))):
        popb(c, icon(ic, 100), 330, y, t, T[key] - B, 0.35)
        popb(c, h.chip(txt, 52, GOLD), 560, y, t, T[key] - B + 0.05, 0.35)
        popb(c, h.icon("check-mark-button", 80), 780, y, t, T[key] - B + 0.15, 0.3)
    if t >= T.kalipi - B:
        h.stamp_in(c, h.stamp("అన్నీ కలిపి!", (255, 196, 90), 76, -0.08), 540, 1190, t, T.kalipi - B)


def sh_gold(c, t, t0, t1, av):
    draw_clip(c, "gold", t, t0)
    te(c, "ఇక్కడే అసలు ట్విస్ట్…", 540, 640, t, T.twist - 0.4, T.inthaku, size=88, col=WHITE, glow=GOLD, slam=True)
    te(c, "యాత్ర ఖర్చెంత?", 540, 640, t, T.inthaku, T.l7, size=96, col=(255, 222, 140), glow=GOLD)
    out = T.threeac
    if T.l7 - B <= t < out - B:
        st = g.pop(t, T.l7 - B, 0.35, out - B)
        if st:
            blit(c, h.card((("పావు తులం బంగారం", GOLD), ("(2.5 గ్రాములు)", WHITE)), 620, GOLD, (24, 14, 4), 64),
                 540, 640, st[0], st[1])
        if t >= T.takkuva - B:
            chip(c, "కన్నా తక్కువ!", 540, 820, t, T.takkuva, LIME, 58, out)
            popb(c, icon("backhand-index-pointing-down", 90), 800, 820, t, T.takkuva, 0.3, out - B)
    if t >= T.threeac - B:
        chip(c, "3AC · ఒక్కరికి", 540, 520, t, T.threeac, CYAN, 50)
        u = ease_out(u_of(t, T.price - B, T.price - B + 0.7))
        if t >= T.price - B - 0.3:
            v = int(round(26400 * u / 100.0)) * 100
            st = g.pop(t, T.price - B - 0.3, 0.35)
            spr = h.te_title(f"₹{v:,}", 150, (255, 226, 150), GOLD, 0.7, "InterDisplay-Black.otf")
            scrim(c, 540, 700, 760, 300, st[1] if st else 0)
            blit(c, spr, 540, 700, st[0] if st else 1, st[1] if st else 0)
            if u >= 1.0:
                popb(c, h.chip("పావు తులం కన్నా తక్కువ", 42, GOLD), 540, 870, t, T.price - B + 0.75, 0.35)


def seat_row(c, y, left, right, col, t, t0, a=1.0, pulse=False):
    if t < t0:
        return
    al = a * min(1.0, (t - t0) / 0.25)
    blit(c, led_text(left, 64, LED), 300, y, 1.0, al)
    k = (1.0 + 0.06 * math.sin(t * 8)) if pulse else lerp(1.5, 1.0, ease_out(clamp((t - t0) / 0.18)))
    blit(c, led_text(right, 64, col), 720, y, k, al)


def sh_seats(c, t, t0, t1, av):
    draw_blurred_platform(c, t, t0)
    st = g.pop(t, t0 + 0.05, 0.4, t1 + 0.2)
    a = st[1] if st else 0.0
    c.save()
    c.translate(540, 840)
    sc = st[0] if st else 1.0
    c.scale(sc, sc)
    c.translate(-540, -840)
    led_panel(c, 540, 520, 900, 640, a, "సీట్ల పరిస్థితి")
    seat_row(c, 700, "స్లీపర్", "ఫుల్", (255, 80, 70), t, T.sleeper - B, a)
    seat_row(c, 830, "2AC", "ఫుల్", (255, 80, 70), t, T.twoac - B, a)
    seat_row(c, 960, "3AC", "సీట్లు ఉన్నయ్", GREEN, t, T.threeac2 - B, a, pulse=True)
    blit(c, h.te_title("డిసెంబర్ 28 నాటికి", 34, (200, 190, 170), None, 0, "NotoSansTelugu-Bold.ttf"), 540, 1090,
         1.0, 0.85 * a)
    scanlines(c, 540, 520, 900, 640, a)
    c.restore()
    if t >= T.migilinay - B:
        h.stamp_in(c, h.stamp("3AC మాత్రమే!", GREEN, 70, -0.06), 540, 1240, t, T.migilinay - B)


def sh_link(c, t, t0, t1, av):
    draw_blurred_platform(c, t, t0)
    st = g.pop(t, t0 + 0.05, 0.4)
    if st:
        blit(c, h.card((("బుకింగ్ లింక్", GOLD), ("కామెంట్స్ ల", WHITE)), 640, GOLD, (20, 12, 6), 72), 540, 820,
             st[0], st[1])
        blit(c, icon("link", 120), 240, 700, st[0], st[1], 0.15 * math.sin(t * 4))
        blit(c, icon("speech-balloon", 110), 860, 700, st[0], st[1])
    popb(c, icon("backhand-index-pointing-down", 130), 540, 1050 + 14 * math.sin(t * 8), t, T.link - B, 0.35)
    chip(c, "బుక్ చేస్కోండి!", 540, 1200, t, T.book, LIME, 60)
    if t >= t0 + 0.3:
        blit(c, note_sprite(), 540, 1310, 1.0, min(1.0, (t - t0 - 0.3) / 0.3) * 0.9)


@lru_cache(maxsize=None)
def note_sprite():
    return h.te_title("ఎంట్రీ టికెట్లు, గైడ్ ఖర్చు ఎక్స్‌ట్రా", 34, (225, 215, 200), None, 0, "NotoSansTelugu-Bold.ttf")


@lru_cache(maxsize=None)
def thumb(name, w=290, hh=190):
    im = photo_raw(name).copy()
    im.thumbnail((w, hh), Image.LANCZOS)          # the whole photo, letterboxed (never cropped)
    s, c = g.new_surface(w + 30, hh + 30)
    out = g.surface_to_pil(s)
    out.paste(im, (15 + (w - im.width) // 2, 15 + (hh - im.height) // 2))
    d = ImageDraw.Draw(out)
    d.rectangle((15 + (w - im.width) // 2 - 4, 15 + (hh - im.height) // 2 - 4,
                 15 + (w + im.width) // 2 + 3, 15 + (hh + im.height) // 2 + 3), outline=(255, 200, 90), width=4)
    return g.pil_to_surface(g.soft_shadow(out, 10, 0.6, 6))


def sh_cta(c, t, t0, t1, av):
    u = u_of(t, t0, t1)
    draw_avatar(c, av, 1.02 + 0.04 * u)
    out1 = T.comments - B
    for j, name in enumerate(ORDER):
        x, y = (200, 540, 880)[j % 3], (1060, 1250)[j // 3]
        popb(c, thumb(name), x, y, t, T.l8 - B + 0.1 + 0.08 * j, 0.35, out1)
        if t >= T.poyinru - B + 0.1 * j and t < out1:
            cn.add_blit(c, cn.halo(120, SAFFRON), x, y, 1.0, 0.25 * math.sin(math.pi * clamp((t - T.poyinru + B -
                                                                                              0.1 * j) / 0.6)))
    out2 = T.friends - B
    if out1 <= t < out2 + 0.2:
        st = g.pop(t, out1, 0.35, out2 + 0.2)
        if st:
            blit(c, h.card((("మీరు ఏ యాత్రలు చేసిన్రు?", GOLD), ("కాశీ ✅  తిరుపతి ✅  …", WHITE)), 700, GOLD,
                           (20, 12, 6), 56), 540, 1140, st[0], st[1])
            blit(c, icon("speech-balloon", 110), 880, 1030, st[0], st[1])
    if t >= out2:
        popb(c, icon("people-hugging", 110), 200, 1060, t, out2, 0.35)
        popb(c, h.chip("ఫ్రెండ్స్ కి · ఫ్యామిలీకి షేర్", 48, GOLD), 600, 1060, t, out2 + 0.05, 0.35)
        popb(c, icon("mobile-phone-with-arrow", 90), 960, 1060, t, T.share - B, 0.35)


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
    """(start, end) output seconds of the platform pill: during the closing CTA (no spoken follow in this reel)."""
    wins = ((T.friends - B, EC_START + 0.05),)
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
@lru_cache(maxsize=None)
def whisper_words():
    data = json.loads((HERE / "transcript_heygen.json").read_text(encoding="utf-8"))
    return [w["s"] + 0.12 for ch in data for w in ch["words"]]


def caption_events():
    words = whisper_words()
    ev = []
    for a, b, chunks in LINES:
        syl = [br.syllables(ch) for ch in chunks]
        tot = sum(syl)
        starts, acc = [], 0
        for j in range(len(chunks)):
            est = a + (b - a) * acc / tot
            if j > 0:
                lo = starts[-1] + 0.22
                near = [w for w in words if max(a + 0.15, lo) < w < b - 0.15 and abs(w - est) < 0.5]
                est = min(near, key=lambda w: abs(w - est)) if near else max(est, lo)
            starts.append(est)
            acc += syl[j]
        starts[0] = a
        for j, ch in enumerate(chunks):
            s_ = starts[j]
            e_ = starts[j + 1] if j + 1 < len(chunks) else b + 0.25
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
    place(buf, sfx("slam/title"), T.kashi1 - B, db(-17))
    place(buf, sfx("gem/sparkle"), T.kashi1 - B + 0.05, db(-20))
    # the platform: the train comes in
    place(buf, sfx("subway/arrive"), sh["platform"] + 0.1, db(-21), max_len=5.6, fade_out=1.2)
    place(buf, sfx("train/horn"), sh["platform"] + 0.5, db(-22), max_len=2.4, fade_out=0.9)
    place(buf, sfx("pop/soft"), T.january - B, db(-15))
    place(buf, sfx("lock/key"), T.kharchu - B, db(-15), max_len=0.6)
    place(buf, sfx("page/turn"), T.l3 - B, db(-15), max_len=0.7, fade_out=0.3)
    place(buf, sfx("pop/pluck"), T.amma3, db(-17))
    # stations board
    for j in range(5):
        place(buf, sfx("typewriter/key"), sh["stations"] + 0.15 + 0.07 * j, db(-24))
    place(buf, sfx("notify/single"), T.secbad - B + 0.1, db(-20))
    place(buf, sfx("pop/soft"), T.list - B, db(-14))
    # photos: a soft shutter and a sparkle as each kshetram lands
    for n in ORDER:
        place(buf, sfx("camera/shutter"), sh[n] + 0.02, db(-23))
        place(buf, sfx("like/twinkle"), sh[n] + 0.12, db(-24))
    place(buf, sfx("fire/whoosh"), T.harathi - B, db(-24), max_len=1.6, fade_out=0.6)
    # bell: the score rings the temple bell
    place(buf, sfx("pop/pluck"), T.eppudu - B, db(-18))
    place(buf, sfx("sparkle/burst"), T.sangam - B, db(-22))
    # gallery
    for j, key in enumerate(("hotel", "bhojanam")):
        place(buf, sfx("pop/soft"), T[key] - B, db(-14))
        place(buf, sfx("tick/switch"), T[key] - B + 0.15, db(-16))
    place(buf, sfx("stamp/press"), T.kalipi - B, db(-10))
    # gold: the twist
    place(buf, sfx("chain/rattle"), sh["gold"] + 0.1, db(-26), max_len=1.2, fade_out=0.5)
    place(buf, sfx("slam/title"), T.twist - 0.4 - B, db(-15))
    place(buf, sfx("coins/floor"), T.bangaram - B, db(-24), max_len=0.8, fade_out=0.3)
    place(buf, sfx("coin/bright"), T.takkuva - B, db(-17))
    place(buf, sfx("pop/soft"), T.threeac - B, db(-15))
    for j in range(8):
        place(buf, sfx("tick/metal"), T.price - B + 0.08 * j, db(-26))
    place(buf, sfx("coin/bright"), T.price - B + 0.7, db(-15))
    place(buf, sfx("gem/sparkle"), T.price - B + 0.75, db(-21))
    # seats
    place(buf, sfx("stamp/press"), T.sleeper - B, db(-14))
    place(buf, sfx("stamp/press"), T.twoac - B, db(-14))
    place(buf, sfx("error/fall"), T.full - B, db(-19))
    place(buf, sfx("success/rise"), T.threeac2 - B, db(-15))
    place(buf, sfx("stamp/press"), T.migilinay - B, db(-9))
    # link
    place(buf, sfx("pop/soft"), sh["link"] + 0.05, db(-13))
    place(buf, sfx("receive/drop"), T.link - B, db(-17))
    place(buf, sfx("success/rise"), T.book - B, db(-17))
    # close
    for j in range(6):
        place(buf, sfx("pop/pluck"), T.l8 - B + 0.1 + 0.08 * j, db(-19))
    for j in range(3):
        place(buf, sfx("bubblewrap/pop"), T.comments - B + 0.07 * j, db(-20))
    place(buf, sfx("dash/air"), T.friends - B, db(-17))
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
