#!/usr/bin/env python3
"""Render the census / Sanskrit reel ("అన్నం, నిద్ర, సంతోషం, రాత్రి… రోజూ వాడే ఈ పదాలు, అసలు సంస్కృతం!").

  python3 videos/census-sanskrit/render.py                  # -> out/census-sanskrit/final_youtube.mp4 + final_instagram.mp4 + srt
  python3 videos/census-sanskrit/render.py --shots          # shot timings (and the 3D clip lengths to render)
  python3 videos/census-sanskrit/render.py --still 3,12     # a sheet of test frames (output seconds)
  python3 videos/census-sanskrit/render.py --reuse          # keep the rendered picture; redo captions, audio and mix

HeyGen's voice (pauses trimmed, sped up 1.2x) and its avatar, which stays on screen for the whole reel (the creator's
ask): full screen on the on-camera parts (01 hook, 04 and 06 open loops, 08 CTA), and everywhere else cut out of
its studio background (tools/matte.py, Robust Video Matting) and stood in the lower right of real 3D scenes like a
presenter, graded to each scene's light with a light wrap on the edges; it goes half see-through where a visual needs
the room (the census tablet, the 2011 number). The 3D is rendered in three.js with the channel's eleven-point
cinematic look: a Telangana house front on a census morning and the Q14 form on a tablet (scenes/verandah.js), and
an old study room with palm-leaf manuscripts and rows of diyas (scenes/shala.js). 2D on top: Telugu captions
(Ramabhadra), word cards in Telugu, Devanagari, Tamil, Urdu and English, chips, the pamphlet's cover (page 1 only:
the back page's phone numbers are never shown), corner badge, the Follow / Subscribe pill and the logo end card.
Original score (score.py) ducked under the voice; earshot sound design.

Render the matte and the 3D shots first (notes.md lists the commands).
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
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageFont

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
from hkit import WHITE, GOLD, CORAL, RED, CYAN  # noqa: E402

SRC = HERE / "sources"
OUT = REPO / "out" / "census-sanskrit"
TMP = REPO / "tmp" / "census"
AVATAR_RAW = SRC / "heygen.mp4"
AVATAR = TMP / "avatar_edit.mov"
MATTE_DIR = TMP / "matte"                  # tools/matte.py output: alpha.mkv + fgr.mkv at the HeyGen size
FGR = TMP / "fgr_edit.mp4"
ALPHA = TMP / "alpha_edit.mkv"
SFX_DIR = TMP / "sfx"
CLIPS = TMP / "3d"
PAMPHLET = SRC / "pamphlet_p1.jpg"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.2, 0.22, 0.14, 0.05, 2.2
PAUSE_KEEP = {}
FACE = (555.0, 600.0)            # face centre in the 1080x1920 avatar frame
PS = 0.62                        # presenter cut-out: scale of the avatar frame
PW, PH = int(W * PS) // 2 * 2, int(H * PS) // 2 * 2
PRES_X, PRES_BOTTOM = 800.0, 1930.0
CAP_MARGIN_V = 420
SAFFRON = (255, 153, 51)
GREEN = (70, 220, 120)
DEVA = "NotoSansDevanagari-Bold.ttf"
TAMIL = "NotoSansTamil-Bold.ttf"
URDU = "NotoNastaliqUrdu-Bold.ttf"
TELU = "Ramabhadra-Regular.ttf"
LATIN = "InterDisplay-Black.otf"


def run(cmd):
    return br.run([str(c) for c in cmd])


# --------------------------------------------------------------------------------------------- voice edit ---
def _local(name):
    spec = importlib.util.spec_from_file_location(f"census_{name}", HERE / f"{name}.py")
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


def prepare_matte(total_out):
    """The cut-out: RVM's foreground colour and alpha, edited exactly like the avatar, at the presenter size."""
    keep = edit_plan()[0]
    stamp = TMP / "matte_edit.json"
    want = json.dumps(dict(keep=keep, speed=SPEED, total=round(total_out, 3), size=[PW, PH]))
    if FGR.exists() and ALPHA.exists() and stamp.exists() and stamp.read_text() == want:
        return
    sel = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in keep)
    chain = (f"select='{sel}',setpts=N/(25*TB),setpts=PTS/{SPEED},fps={FPS},scale={PW}:{PH}:flags=lanczos,"
             f"tpad=stop_mode=clone:stop_duration=4")
    run(["ffmpeg", "-y", "-v", "error", "-i", MATTE_DIR / "fgr.mkv", "-vf", chain + ",format=yuv444p",
         "-t", f"{total_out:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10", FGR])
    run(["ffmpeg", "-y", "-v", "error", "-i", MATTE_DIR / "alpha.mkv", "-vf", chain + ",format=gray",
         "-t", f"{total_out:.3f}", "-c:v", "ffv1", ALPHA])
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
    ("door", T.l2 - B, "flash"),
    ("words", T.l3 - B, "whip"),
    ("loop", T.l4 - B, "whip"),
    ("tablet", T.l5 - B, "whip"),
    ("twist", T.l6 - B, "flash"),
    ("count", T.l7 - B, "dissolve"),
    ("cta", T.l8 - B, "flash"),
]
XF = {"dissolve": 0.40}
CLIP_OF = {"door": "door", "words": "words", "tablet": "tablet", "count": "diyas"}   # shot -> 3D clip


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


def shot_span(name):
    i = next(j for j, s in enumerate(SHOTS) if s[0] == name)
    return SHOTS[i][1], shot_end(i)


def render_commands():
    """The three.js renders this cut needs (durations from the voice; a little spare at the end)."""
    d = {n: shot_span(n)[1] - shot_span(n)[0] + 0.35 for n in CLIP_OF}
    t0 = shot_start("tablet")
    c0 = shot_start("count")
    p = {
        "door": ("verandah", dict(shot="door", dur=round(d["door"], 2))),
        "words": ("shala", dict(shot="words", dur=round(d["words"], 2))),
        "tablet": ("verandah", dict(shot="tablet", dur=round(d["tablet"], 2), t1=round(T.telugu - B - t0, 2),
                                    t2=round(T.sanskritam - 0.75 - t0, 2))),   # typed as it is spoken
        "count": ("shala", dict(shot="diyas", dur=round(d["count"], 2),
                                lit=[round(T.roju2 - c0, 2), round(T.balam - c0 + 0.6, 2)])),
    }
    out = []
    for n, (scene, prm) in p.items():
        out.append(f"node tools/render3d.js videos/census-sanskrit/scenes/{scene}.js tmp/census/3d/{CLIP_OF[n]} "
                   f"--w 720 --h 1280 --dur {prm['dur']} --params '{json.dumps(prm)}'")
    return out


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


# ----------------------------------------------------------------------------------------- script cards ---
@lru_cache(maxsize=None)
def script_pil(s, font, size, col=(255, 255, 255)):
    """One line in any script (Telugu, Devanagari, Tamil, Urdu, Latin), shaped by raqm, tightly cropped."""
    f = ImageFont.truetype(str(FONTS / font), int(size), layout_engine=ImageFont.Layout.RAQM)
    l, t_, r, b = f.getbbox(s)
    im = Image.new("RGBA", (r - l + 20, b - t_ + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - l, 10 - t_), s, font=f, fill=tuple(col) + (255,))
    return im


@lru_cache(maxsize=None)
def script_sprite(s, font, size, col=(255, 255, 255), glow=None):
    im = script_pil(s, font, size, col)
    pad = int(size * 0.35)
    big = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    big.alpha_composite(im, (pad, pad))
    al = big.split()[3]
    sh = Image.new("RGBA", big.size, (0, 0, 0, 0))
    sh.putalpha(al.filter(ImageFilter.GaussianBlur(size * 0.08)).point(lambda v: int(v * 0.85)))
    out = sh
    if glow:
        gl = Image.new("RGBA", big.size, tuple(glow) + (0,))
        gl.putalpha(al.filter(ImageFilter.GaussianBlur(size * 0.25)).point(lambda v: int(min(255, v * 0.8))))
        out = Image.alpha_composite(out, gl)
    return g.pil_to_surface(Image.alpha_composite(out, big))


def _rounded(im_w, im_h, fill, border, bw=5, r=34):
    s, c = g.new_surface(im_w + 40, im_h + 40)
    h.rr(c, 20, 20, im_w, im_h, r)
    h.set_c(c, fill, 0.86)
    c.fill_preserve()
    h.set_c(c, border)
    c.set_line_width(bw)
    c.stroke()
    return g.surface_to_pil(s)


@lru_cache(maxsize=None)
def word_card(top, top_font, top_size, bottom=None, bottom_font=DEVA, bottom_size=52, label=None, w=440,
              border=GOLD, bottom_col=(255, 205, 90), prefix=None):
    """A word in its own script, the Sanskrit original under it (after an optional Telugu prefix such as
    "సంస్కృతం:"), an optional small language label above."""
    rows = []
    if label:
        rows.append(script_pil(label, "NotoSansTelugu-Bold.ttf", 30, (190, 205, 230)))
    rows.append(script_pil(top, top_font, top_size, (255, 255, 255)))
    if bottom:
        b = script_pil(bottom, bottom_font, bottom_size, bottom_col)
        if prefix:
            pf = script_pil(prefix, "NotoSansTelugu-Bold.ttf", int(bottom_size * 0.62), (170, 185, 210))
            row = Image.new("RGBA", (pf.width + b.width, max(pf.height, b.height)), (0, 0, 0, 0))
            row.alpha_composite(pf, (0, (row.height - pf.height) // 2 + 2))
            row.alpha_composite(b, (pf.width, (row.height - b.height) // 2))
            b = row
        rows.append(b)
    gap, pad = 6, 22
    hh = sum(r.height for r in rows) + gap * (len(rows) - 1) + 2 * pad
    ww = max(w, max(r.width for r in rows) + 2 * pad)
    im = _rounded(ww, hh, (14, 12, 26), border)
    y = 20 + pad
    for r in rows:
        im.alpha_composite(r, (20 + (ww - r.width) // 2, y))
        y += r.height + gap
    return g.pil_to_surface(g.soft_shadow(im, 14, 0.6, 10))


@lru_cache(maxsize=None)
def pair_card(left, right, size=92, w=900):
    """English word <-> Sanskrit word on one row (the cognate pairs)."""
    a = script_pil(left, LATIN, size, (255, 255, 255))
    arrow = script_pil("↔", "InterDisplay-Black.otf", int(size * 0.8), (255, 190, 80))
    b = script_pil(right, DEVA, int(size * 1.02), (255, 205, 90))
    hh = max(a.height, b.height) + 40
    ww = max(w, a.width + arrow.width + b.width + 100)
    im = _rounded(ww, hh, (14, 12, 26), (120, 190, 255))
    x = 20 + (ww - (a.width + arrow.width + b.width + 40)) // 2
    for part in (a, arrow, b):
        im.alpha_composite(part, (x, 20 + (hh - part.height) // 2))
        x += part.width + 20
    return g.pil_to_surface(g.soft_shadow(im, 14, 0.6, 10))


@lru_cache(maxsize=None)
def big_number(text, size=200, col=(255, 205, 90)):
    return script_sprite(text, LATIN, size, col, (255, 140, 40))


def slide_in(c, spr, x, y, t, t0, t1=None, dx=-160, sc=1.0, a=1.0, rot=0.0):
    if t < t0 or (t1 is not None and t >= t1 + 0.25):
        return
    u = ease_out(clamp((t - t0) / 0.35))
    al = u * (1.0 if t1 is None else clamp((t1 + 0.25 - t) / 0.25)) * a
    blit(c, spr, x + dx * (1 - u), y, sc, al, rot)


@lru_cache(maxsize=None)
def pamphlet_sprite(w=470):
    """Page 1 of the pamphlet the creator sent (title side: no phone numbers on it), as a photo print."""
    im = Image.open(PAMPHLET).convert("RGB")
    im = im.resize((w, int(w * im.height / im.width)), Image.LANCZOS)
    frame = Image.new("RGBA", (im.width + 24, im.height + 24), (250, 248, 240, 255))
    frame.paste(im, (12, 12))
    return g.pil_to_surface(g.soft_shadow(frame, 18, 0.7, 14))


# ------------------------------------------------------------------------------------------ the presenter ---
PRES = {   # how the cut-out sits in each 3D shot: opacity, scale, colour grade to the scene's light
    "door": dict(a=1.0, sc=1.0, tint=(1.03, 1.0, 0.93), gain=1.0),
    "words": dict(a=1.0, sc=1.0, tint=(1.08, 0.95, 0.80), gain=0.9),
    "tablet": dict(a=0.5, sc=0.8, tint=(1.02, 1.0, 0.95), gain=1.0),
    "count": dict(a=0.5, sc=0.8, tint=(1.06, 0.88, 0.72), gain=0.8),
}
FULL = {"hook", "loop", "twist", "cta"}


def presenter(c, fr, t, t0, name, a_mul=1.0, gain_mul=1.0):
    """The avatar cut out of its studio (RVM matte), stood in the lower right of the scene like a presenter. It is
    graded to the scene's light and gets a light wrap: the blurred scene bleeds into its edges, as real light does."""
    if fr is None or fr.fgr is None:
        return
    p = PRES[name]
    i = next(j for j, s in enumerate(SHOTS) if s[0] == name)
    enter = i > 0 and SHOTS[i - 1][0] in FULL
    u = ease_out(clamp((t - t0) / 0.45)) if enter else 1.0
    a = p["a"] * a_mul * (0.35 + 0.65 * u)
    if a <= 0.01:
        return
    sc = p["sc"]
    pw, ph = PW * sc, PH * sc
    x0, y0 = PRES_X + 60 * (1 - sc) / 0.2 - pw / 2, PRES_BOTTOM - ph + 240 * (1 - u)
    s = c.get_target()
    s.flush()
    arr = np.ndarray((H, s.get_stride() // 4, 4), np.uint8, buffer=s.get_data())[:, :W]
    small = Image.fromarray(np.ascontiguousarray(arr[::8, ::8, 2::-1])).filter(ImageFilter.GaussianBlur(2))
    reg = small.crop((int(x0 / 8), int(y0 / 8), int(math.ceil((x0 + pw) / 8)), int(math.ceil((y0 + ph) / 8))))
    bg = np.asarray(reg.resize((PW, PH), Image.BILINEAR), np.float32) / 255
    al = fr.alpha.astype(np.float32) / 255
    ab = np.asarray(Image.fromarray(fr.alpha).resize((PW // 12, PH // 12), Image.BILINEAR)
                    .resize((PW, PH), Image.BILINEAR), np.float32) / 255
    wrap = (np.clip(al * (1 - ab) * 1.8, 0, 1) * 0.6)[..., None]
    fg = fr.fgr.astype(np.float32) * (np.array(p["tint"], np.float32) * p["gain"] * gain_mul / 255)
    col = fg * (1 - wrap) + bg * wrap
    A = al * a
    out = np.empty((PH, PW, 4), np.uint8)
    prem = np.clip(col * (A[..., None] * 255), 0, 255).astype(np.uint8)
    out[..., 0], out[..., 1], out[..., 2] = prem[..., 2], prem[..., 1], prem[..., 0]
    out[..., 3] = np.clip(A * 255, 0, 255).astype(np.uint8)
    buf = bytearray(out.tobytes())
    surf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, PW, PH, PW * 4)
    c.save()
    c.translate(x0, y0)
    c.scale(sc, sc)
    c.set_source_surface(surf, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()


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
    gr = cairo.LinearGradient(0, 950, 0, H)
    gr.add_color_stop_rgba(0, 0.02, 0.01, 0.0, 0.0)
    gr.add_color_stop_rgba(1, 0.02, 0.01, 0.0, 0.6)
    c.set_source(gr)
    c.rectangle(0, 950, W, H - 950)
    c.fill()


def top_shade(c, a=0.55, y1=1000):
    gr = cairo.LinearGradient(0, 0, 0, y1)
    gr.add_color_stop_rgba(0, 0.02, 0.01, 0.0, a)
    gr.add_color_stop_rgba(1, 0.02, 0.01, 0.0, 0.0)
    c.set_source(gr)
    c.rectangle(0, 0, W, y1)
    c.fill()


# --------------------------------------------------------------------------------------------- the shots ---
HOOK_WORDS = [("అన్నం", "अन्नम्", "annam"), ("నిద్ర", "निद्रा", "nidra"), ("సంతోషం", "सन्तोषः", "santosham"),
              ("రాత్రి", "रात्रिः", "ratri")]


def sh_hook(c, t, t0, t1, fr):
    """Avatar full screen: four everyday Telugu words land, then flip to show their Sanskrit originals."""
    u = u_of(t, t0, t1)
    draw_avatar(c, fr.av if fr else None, 1.0 + 0.05 * ease(u))
    for j, (te_w, skt, key) in enumerate(HOOK_WORDS):
        x, y = (300, 780)[j % 2], (1040, 1232)[j // 2]
        flip = T.skt0 - B + 0.08 * j
        if t < flip:
            popb(c, word_card(te_w, TELU, 80, w=400), x, y, t, T[key] - B, 0.3)
        else:
            k = clamp((t - flip) / 0.22)
            sy = abs(math.cos(math.pi * k)) if k < 1 else 1.0
            spr = word_card(te_w, TELU, 80, w=400) if k < 0.5 else word_card(te_w, TELU, 70, skt, DEVA, 50, w=400)
            c.save()
            c.translate(x, y)
            c.scale(1.0, max(0.05, sy))
            blit(c, spr, 0, 0, 1.0, 1.0)
            c.restore()
    if t >= T.skt0 - B:
        h.stamp_in(c, h.stamp("సంస్కృతం!", GOLD, 96, -0.08), 540, 268, t, T.skt0 - B + 0.25)
    if t >= T.telusa - B:
        popb(c, icon("red-question-mark", 110), 880, 820, t, T.telusa - B, 0.3, rot=0.15 * math.sin(t * 5))


def sh_door(c, t, t0, t1, fr):
    """A Telangana house front on a census morning (3D): January 10, census = జనాభా లెక్కలు, the pamphlet."""
    draw_clip(c, "door", t, t0)
    top_shade(c, 0.55)
    presenter(c, fr, t, t0, "door")
    te(c, "జనవరి 10 నుంచే", 540, 370, t, T.l2, T.akkada, size=100, col=(255, 222, 140), glow=SAFFRON)
    if t < T.akkada - B:
        popb(c, icon("spiral-calendar", 110), 120, 360, t, T.l2 - B + 0.1, 0.35, T.akkada - B)
    chip(c, "తెలంగాణల సెన్సస్ 2027", 540, 520, t, T.l2 + 0.7, CYAN, 50, T.akkada)
    chip(c, "సెన్సస్ = జనాభా లెక్కలు", 540, 650, t, T.ante, GOLD, 54, T.akkada)
    slide_in(c, pamphlet_sprite(), 300, 860, t, T.akkada - B, None, dx=-260, rot=-0.05)
    if t >= T.last - B:
        popb(c, big_number("??,???", 170, (255, 120, 90)), 560, 380, t, T.last - B, 0.35)
        popb(c, h.chip("లాస్ట్ ల చెప్త", 46, CORAL), 560, 520, t, T.last - B + 0.2, 0.35)


def sh_words(c, t, t0, t1, fr):
    """The old study room (3D): Sanskrit words in Telugu, then in Hindi, Tamil, Urdu, then English cognates."""
    draw_clip(c, "words", t, t0)
    top_shade(c, 0.5)
    presenter(c, fr, t, t0, "words")
    a_end = T.mana - B
    for key, te_w, skt, y in (("l3", "నమస్కారం", "नमस्कारः", 430), ("bhojanam", "భోజనం", "भोजनम्", 640),
                              ("vidya", "విద్య", "विद्या", 850)):
        slide_in(c, word_card(te_w, TELU, 76, skt, DEVA, 50, w=420), 300, y, t, T[key] - B, a_end)
    if T.mana - B <= t < T.hindi - B:
        te(c, "వేల పదాలు!", 450, 520, t, T.mana, T.hindi, size=130, col=(255, 222, 140), glow=SAFFRON, slam=True)
        chip(c, "తెలుగుల సంస్కృతం నుంచి", 450, 680, t, T.mana + 0.5, GOLD, 48, T.hindi)
        popb(c, icon("books", 130), 830, 480, t, T.mana - B + 0.2, 0.35, T.hindi - B)
    c_end = T.english - B
    for key, lab, word, font, size, skt, y in (
            ("hindi", "హిందీ", "धन्यवाद", DEVA, 70, "धन्यवादः", 410),
            ("tamil", "తమిళం", "சந்தோஷம்", TAMIL, 60, "सन्तोषः", 670),
            ("urdu", "ఉర్దూ", "رات", URDU, 64, "रात्रिः", 930)):
        slide_in(c, word_card(word, font, size, skt, DEVA, 42, label=lab, w=430, border=(120, 190, 255),
                              prefix="సంస్కృతం: "), 300, y, t, T[key] - B, c_end)
    if t >= T.english - B:
        if t < T.matru - B:
            popb(c, script_sprite("MOTHER", LATIN, 120, (255, 255, 255), (120, 190, 255)), 540, 440, t, T.english - B, 0.3)
        else:
            popb(c, pair_card("MOTHER", "मातृ", 96), 540, 440, t, T.matru - B, 0.3)
            popb(c, pair_card("FATHER", "पितृ", 70, 700), 540, 610, t, T.matru - B + 0.35, 0.3)
            popb(c, pair_card("NAME", "नाम", 70, 700), 540, 750, t, T.matru - B + 0.6, 0.3)
    if t >= T.anni - B:
        popb(c, h.chip("ఒకే మూలం!", 58, GOLD), 450, 900, t, T.anni - B, 0.35)
        popb(c, icon("sparkles", 100), 700, 870, t, T.anni - B + 0.15, 0.35)


def sh_loop(c, t, t0, t1, fr):
    """Avatar full screen: where do we write it?"""
    u = u_of(t, t0, t1)
    draw_avatar(c, fr.av if fr else None, 1.04 + 0.05 * ease(u))
    popb(c, h.chip("జనాభా లెక్కల్ల", 50, GOLD), 540, 1070, t, T.l4 + 0.2 - B, 0.35)
    te(c, "ఎక్కడ రాయాలి?", 540, 1200, t, T.l4 + 0.8, None, size=120, col=WHITE, glow=CYAN, slam=True)
    if t >= T.l4 + 0.8 - B:
        popb(c, icon("red-question-mark", 120), 930, 1120, t, T.l4 + 0.8, 0.3, rot=0.15 * math.sin(t * 5))


def sh_tablet(c, t, t0, t1, fr):
    """The census tablet on the arugu (3D): Q14 fills in, mother tongue తెలుగు, first known language సంస్కృతం."""
    draw_clip(c, "tablet", t, t0)
    top_shade(c, 0.45, 700)
    presenter(c, fr, t, t0, "tablet")
    chip(c, "ప్రశ్న 14 · భాష", 540, 290, t, T.l5, CYAN, 50, T.telugu)
    chip(c, "se.census.gov.in · జనవరి 10–24", 400, 1290, t, T.telugu, GOLD, 38, T.tarvata + 0.4)
    chip(c, "అర్థమైతే చాలు", 380, 1290, t, T.tarvata + 0.4, GREEN, 56)
    popb(c, icon("check-mark-button", 86), 640, 1290, t, T.tarvata + 0.5 - B, 0.35)


def sh_twist(c, t, t0, t1, fr):
    u = u_of(t, t0, t1)
    draw_avatar(c, fr.av if fr else None, 1.08 - 0.04 * ease(u))
    if t >= T.l6 - B:
        h.stamp_in(c, h.stamp("అసలు ట్విస్ట్!", RED, 100, -0.1), 540, 1040, t, T.l6 - B)
    chip(c, "ఎందుకు ఇంత ముఖ్యం?", 540, 1230, t, T.idi, CYAN, 52)


def sh_count(c, t, t0, t1, fr):
    """The study room at dusk (3D): the 2011 count, then rows of diyas light up as 'we' write Sanskrit."""
    draw_clip(c, "diyas", t, t0)
    top_shade(c, 0.5)
    lit = ease(clamp((t - T.roju2) / 1.5))
    presenter(c, fr, t, t0, "count", a_mul=1.0 - 0.1 * lit, gain_mul=1.0 + 0.2 * lit)   # the diyas need the room
    out = T.roju2 - B
    chip(c, "2011 జనగణన", 540, 300, t, T.l7, CYAN, 50, T.roju2)
    if T.desam - B <= t < out + 0.25:
        k = ease_out(clamp((t - T.desam + B) / 1.6))
        n = int(round(24821 * k))
        al = clamp((out + 0.25 - t) / 0.25)
        blit(c, big_number(f"{n:,}", 190), 540, 520, 1.0, al * clamp((t - T.desam + B) / 0.2))
        popb(c, h.chip("సంస్కృతం మాతృభాష · దేశం మొత్తం", 44, GOLD), 540, 680, t, T.desam - B + 0.3, 0.35, out)
    if T.lakh - B <= t < out + 0.25:
        h.stamp_in(c, h.stamp("25,000 మంది కూడా లేరు!", RED, 74, -0.08), 540, 850, t, T.lakh - B,
                   a=clamp((out + 0.25 - t) / 0.25))
    chip(c, "రోజూ వాడే సంస్కృత పదాలు", 540, 330, t, T.roju2, CYAN, 48)
    chip(c, "రెండో భాష = సంస్కృతం", 480, 460, t, T.roju2 + 1.3, GOLD, 54)
    popb(c, icon("writing-hand", 90), 880, 455, t, T.roju2 + 1.4 - B, 0.35)
    te(c, "అసలు బలం!", 480, 650, t, T.balam, None, size=130, col=(255, 222, 140), glow=SAFFRON, slam=True)
    if t >= T.balam - B:
        popb(c, icon("flexed-biceps", 130), 860, 630, t, T.balam - B + 0.1, 0.35, rot=0.1 * math.sin(t * 4))


def sh_cta(c, t, t0, t1, fr):
    u = u_of(t, t0, t1)
    draw_avatar(c, fr.av if fr else None, 1.02 + 0.04 * u)
    out1 = T.pampandi - B
    te(c, "మీరు సంస్కృతం రాస్తరా?", 540, 1000, t, T.l8, T.pampandi, size=88, col=WHITE, glow=GOLD)
    if T.rasta - B <= t < out1:
        popb(c, icon("speech-balloon", 120), 330, 1160, t, T.rasta - B, 0.35, out1)
        popb(c, h.chip("రాస్త సంస్కృతం", 56, GOLD), 590, 1160, t, T.rasta - B + 0.08, 0.35, out1)
        popb(c, icon("writing-hand", 80), 860, 1150, t, T.rasta - B + 0.2, 0.35, out1)
        popb(c, h.chip("కామెంట్ చేయండి", 44, CYAN), 580, 1290, t, T.comment - B, 0.35, out1)
    pill_in = cta_windows()[0][0]
    if out1 <= t < pill_in:
        chip(c, "సెన్సస్ నింపే లోపే", 540, 1000, t, T.pampandi, GOLD, 52, pill_in + B)
        popb(c, icon("family", 120), 250, 1150, t, out1 + 0.3, 0.35, pill_in)
        popb(c, h.chip("ఫ్యామిలీ గ్రూప్ కి పంపండి", 50, GREEN), 610, 1150, t, out1 + 0.4, 0.35, pill_in)


SCENES = {n[3:]: f for n, f in list(globals().items()) if n.startswith("sh_")}


# ----------------------------------------------------------------------------------------------- composer ---
def draw_shot(c, i, t, fr):
    name, t0, _ = SHOTS[i]
    SCENES[name](c, t, t0, shot_end(i), fr)


def compose(t, fr, surf=None):
    s, c = surf if surf else g.new_surface(W, H)
    i = shot_index(t)
    name, t0, tr = SHOTS[i]
    if tr == "whip" and t < t0 + 0.18 and i > 0:
        u = (t - t0) / 0.18
        c.save()
        c.translate(-W * 0.25 * (1 - ease_out(u)), 0)
        draw_shot(c, i, t, fr)
        c.restore()
    else:
        draw_shot(c, i, t, fr)
    if tr == "dissolve" and t < t0 + XF["dissolve"] and i > 0:
        kk = clamp((t - t0) / XF["dissolve"])
        s2, c2 = g.new_surface(W, H)
        draw_shot(c2, i - 1, t, fr)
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
    if t < EC_START + 0.5:
        cb = corner_badge()
        blit(c, cb, 26 + cb.get_width() / 2, 150 + cb.get_height() / 2, 1.0, 0.95)
    return s


# --------------------------------------------------------------------------------------------- rendering ---
class Frame:
    av = fgr = alpha = None


class AvatarFrames:
    """The full avatar (BGRA, 1080x1920) and its cut-out (foreground colour and alpha, presenter size), in step."""

    def __init__(self, start_frame=0):
        ss = f"{start_frame / FPS:.4f}"
        dn = subprocess.DEVNULL
        self.pa = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", ss, "-i", str(AVATAR), "-f", "rawvideo",
                                    "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE, stderr=dn)
        self.pf = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", ss, "-i", str(FGR), "-f", "rawvideo",
                                    "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE, stderr=dn)
        self.pm = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", ss, "-i", str(ALPHA), "-f", "rawvideo",
                                    "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stderr=dn)
        self.fr = Frame()

    def next(self):
        data = self.pa.stdout.read(W * H * 4)
        if len(data) == W * H * 4:
            self.buf = bytearray(data)
            self.fr.av = cairo.ImageSurface.create_for_data(self.buf, cairo.FORMAT_ARGB32, W, H, W * 4)
        d2 = self.pf.stdout.read(PW * PH * 3)
        if len(d2) == PW * PH * 3:
            self.fr.fgr = np.frombuffer(d2, np.uint8).reshape(PH, PW, 3)
        d3 = self.pm.stdout.read(PW * PH)
        if len(d3) == PW * PH:
            self.fr.alpha = np.frombuffer(d3, np.uint8).reshape(PH, PW)
        return self.fr

    def close(self):
        for p in (self.pa, self.pf, self.pm):
            p.stdout.close()
            p.wait()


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
    """(start, end) output seconds of the platform pill. The recorded CTA has no spoken follow (and no mid-video
    follow line, as the creator asked), so the pill pops as the share line ends and stays into the end card."""
    wins = ((T.pampandi + 1.7, EC_START + 0.05),)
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
            ev.append((s2o(s_) - 0.05, s2o(e_) - 0.05, ch.rstrip(",.:")))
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
    # hook: four word cards, then the flip to Sanskrit
    for key in ("annam", "nidra", "santosham", "ratri"):
        place(buf, sfx("pop/soft"), T[key] - B, db(-15))
    for j in range(4):
        place(buf, sfx("page/turn"), T.skt0 - B + 0.08 * j, db(-20), max_len=0.4, fade_out=0.2)
    place(buf, sfx("stamp/press"), T.skt0 - B + 0.25, db(-10))
    place(buf, sfx("gem/sparkle"), T.skt0 - B + 0.3, db(-19))
    place(buf, sfx("like/pop"), T.telusa - B, db(-15))
    # the house front
    place(buf, sfx("success/rise"), sh["door"] + 0.05, db(-22))
    place(buf, sfx("slam/title"), T.l2 - B, db(-17))
    place(buf, sfx("pop/soft"), T.l2 + 0.7 - B, db(-15))
    place(buf, sfx("tick/switch"), T.ante - B, db(-15))
    place(buf, sfx("page/turn"), T.akkada - B, db(-14), max_len=0.7, fade_out=0.3)
    place(buf, sfx("lock/key"), T.last - B, db(-16), max_len=0.6)
    # the study room
    for key in ("l3", "bhojanam", "vidya"):
        place(buf, sfx("page/turn"), T[key] - B, db(-17), max_len=0.5, fade_out=0.2)
    place(buf, sfx("slam/title"), T.mana - B, db(-16))
    for key in ("hindi", "tamil", "urdu"):
        place(buf, sfx("pop/pluck"), T[key] - B, db(-15))
    place(buf, sfx("pop/soft"), T.english - B, db(-14))
    for j in range(3):
        place(buf, sfx("tick/switch"), T.matru - B + 0.3 * j, db(-16))
    place(buf, sfx("sparkle/burst"), T.anni - B, db(-19))
    # where?
    place(buf, sfx("notify/single"), T.l4 + 0.8 - B, db(-18))
    # the tablet: taps and typing, then the gold tick
    place(buf, sfx("tick/switch"), T.l5 - B + 0.2, db(-16))
    for j in range(5):
        place(buf, sfx("typewriter/key"), T.telugu - B + 0.13 * j, db(-22))
    place(buf, sfx("pop/soft"), T.telugu - B + 0.8, db(-16))
    for j in range(6):
        place(buf, sfx("typewriter/key"), T.sanskritam - 0.75 + 0.12 * j, db(-22))
    place(buf, sfx("success/rise"), T.sanskritam, db(-17))
    place(buf, sfx("heal/chime"), T.sanskritam + 0.25, db(-20))
    # twist
    place(buf, sfx("slam/title"), T.l6 - B, db(-14))
    place(buf, sfx("like/pop"), T.idi - B, db(-16))
    # the count, then the diyas
    place(buf, sfx("pop/soft"), T.l7 - B, db(-16))
    for j in range(10):
        place(buf, sfx("tick/metal"), T.desam - B + 0.15 * j, db(-22))
    place(buf, sfx("stamp/press"), T.lakh - B, db(-10))
    place(buf, sfx("error/fall"), T.lakh - B + 0.1, db(-22))
    place(buf, sfx("fire/whoosh"), T.roju2 - B, db(-22), max_len=1.2, fade_out=0.5)
    place(buf, sfx("gem/sparkle"), T.roju2 + 0.6, db(-21))
    place(buf, sfx("swell/cymbal"), T.balam - 1.0, db(-22))
    place(buf, sfx("slam/title"), T.balam - B, db(-14))
    # close
    place(buf, sfx("like/pop"), T.rasta - B, db(-14))
    for j in range(3):
        place(buf, sfx("bubblewrap/pop"), T.comment - B + 0.07 * j, db(-20))
    place(buf, sfx("dash/air"), T.pampandi - B, db(-17))
    place(buf, sfx("receive/drop"), T.pampandi - B + 0.5, db(-19))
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
VOICE_DB = 10.0   # this HeyGen take is about 7 dB quieter than the Dec 31 one (mean -32 dB): bring it up to match


def mix_audio(t0, t1, music, fx, voice=None):
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    D = f"{t1 - t0:.3f}"
    afc = (f"[0:a]{fmt},volume={VOICE_DB}dB,apad=whole_dur={D},atrim=0:{D},asplit=3[vmix][vkey][vout];"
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
    cn.add_blit(c, cn.halo(300, (255, 190, 90)), 540, 470, 1.0, 0.3)
    blit(c, h.te_title("జనగణనలో సంస్కృతం ✍️", 76, (255, 222, 140), GOLD, 0.6), 540, 400)
    blit(c, h.chip("se.census.gov.in · జనవరి 10–24", 40, GOLD), 540, 520)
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
    prepare_matte(OUT_TOTAL)
    keep, s0, e0, total = edit_plan()
    print(f"voice: {len(keep)} kept pieces, HeyGen {total:.2f}s -> reel {OUT_TOTAL:.2f}s "
          f"(speech ends {T.speech_end:.2f}s, end card {EC_START:.2f}s)")
    if "--shots" in sys.argv:
        for i, (n, a, tr) in enumerate(SHOTS):
            print(f"  {n:16s} {a:6.2f} - {shot_end(i):6.2f}  ({shot_end(i) - a:4.2f}s)  {tr}")
        print("3D renders:")
        for cmd in render_commands():
            print("  " + cmd)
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
