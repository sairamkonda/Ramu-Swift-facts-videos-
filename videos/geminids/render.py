#!/usr/bin/env python3
"""Render the Geminids reel ("Dec 14 రాత్రి ఆకాశం నుంచి వందల రాళ్లు!").

  python3 videos/geminids/render.py                  # -> out/geminids/final_youtube.mp4 + final_instagram.mp4
  python3 videos/geminids/render.py --still 12,45    # a sheet of layout test frames (output time)
  python3 videos/geminids/render.py --window 40 55   # picture + mix for a window only (preview_window.mp4)
  python3 videos/geminids/render.py --reuse          # keep the rendered picture; redo captions, audio, mix

Same house style as the Nipah reel: every line has its own drawn scene (gfx.py: cairo vector drawing, Noto emoji
icons, the Telangana district map) on a night sky with twinkling stars and meteors, the HeyGen avatar in a gold ring
at the bottom-left, and full screen for the opening hook and the closing question. Section header chips, the
creator's English fact cards, a checklist strip for the "how to watch" part, a small safety notice while the voice
tells people to go out at night, corner badge, Telugu captions (Ramabhadra), original upbeat music ducked under the
voice, whoosh on scene changes, pops / ticks / shimmers on the animations, chime on the logo end card. Two exports
differ only in the end card: Subscribe (YouTube) and Follow (Instagram).

The voice is the HeyGen render with every pause longer than 0.45 s cut down to 0.35 s, then 1.10x (pitch kept).
Cue times below are in the HeyGen file's own seconds (Whisper word timings, transcript_heygen.json) and are mapped
to output time with s2o().
"""
import json
import math
import re
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

import cairocffi as cairo
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(HERE))
import build_reel as br  # noqa: E402
import make_music as mm  # noqa: E402
import gfx as g  # noqa: E402
from gfx import (W, H, GOLD, AMBER, WHITE, TEAL, CORAL, NAVY, clamp, ease, ease_out, ease_out_back,  # noqa: E402
                 lerp, blit, blit_st, icon, text, pill, card)

SRC = HERE / "sources"
AVATAR_RAW = SRC / "avatar.mp4"
OUT = REPO / "out" / "geminids"
TMP = REPO / "tmp" / "geminids"
AVATAR = TMP / "avatar_edit.mov"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.10, 0.45, 0.35, 0.25, 1.8

FACE = (505.0, 470.0)          # face centre in the 1080x1920 avatar frame
R_SRC = 340.0                  # face circle radius in the avatar frame
R_FULL = 1600.0
CIRC = (161.0, 1248.0, 118.0)  # avatar ring during scenes: centre x, y, radius (bottom-left, above the captions)
HEADER_Y = 300
CARD_Y = 452
CARD_TOP = 372
FOOT_Y = 1352
NOTE_Y = 1262                  # safety notice, right of the avatar ring
CAP_MARGIN_V = 390             # captions end at y 1530, above the bottom 20 % UI zone

# night palette
SKY_TOP, SKY_MID, SKY_BOT = (3, 6, 20), (9, 16, 44), (22, 22, 50)
STAR = (222, 232, 255)
TAIL = (140, 196, 255)
ICE = (110, 210, 255)
SUN_C = (255, 196, 70)
HOT = (255, 96, 40)
ROCK, ROCK_D, ROCK_L = (130, 118, 108), (58, 52, 48), (184, 170, 156)
SAND, SAND_D, SAND_L = (214, 176, 116), (146, 108, 62), (244, 218, 166)
LAND, LAND_L = (6, 12, 20), (14, 26, 36)
SOFT = (196, 208, 224)


def run(cmd):
    return br.run([str(c) for c in cmd])


# --------------------------------------------------------------------------------------------- voice edit ---
@lru_cache(maxsize=None)
def edit_plan():
    total = br.duration(AVATAR_RAW)
    sil = br.detect_silences(AVATAR_RAW, "-35dB", 0.2)
    s0 = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    e0 = sil[-1][0] if sil and sil[-1][1] > total - 0.1 else total
    a, keep = max(0.0, s0 - LEAD), []
    for ps, pe in sil:
        if ps <= s0 + 0.05 or pe >= e0 - 0.05:
            continue
        if pe - ps > LONG_PAUSE:
            keep.append((round(a, 3), round(ps + KEEP_PAUSE / 2, 3)))
            a = pe - KEEP_PAUSE / 2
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
          f"unsharp=5:5:0.55,format=yuv420p,tpad=stop_mode=clone:stop_duration=4[v];"
          f"[0:a]aselect='{sel}',asetpts=N/SR/TB,atempo={SPEED},apad=pad_dur=4[a]")
    run(["ffmpeg", "-y", "-v", "error", "-i", AVATAR_RAW, "-filter_complex", gr, "-map", "[v]", "-map", "[a]",
         "-t", f"{total_out:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
         "-c:a", "pcm_s16le", "-ar", "48000", AVATAR])
    stamp.write_text(want)


# ------------------------------------------------------------------------------------------------ timeline ---
from cues import CUES_SRC, LINES  # noqa: E402  (HeyGen-file seconds and caption chunks, from the transcript)


class _T(dict):
    __getattr__ = dict.__getitem__


T = _T({k: s2o(v) for k, v in CUES_SRC.items()})
OUT_TOTAL = T.speech_end + TAIL_HOLD
EC_START = T.rsf - 0.05
B = 0.15  # visuals land this much before the voice cue


# ----------------------------------------------------------------------------------------------- helpers ---
def ap(t, t0, dur=0.38, t1=None):
    return g.pop(t, t0, dur, t1)


def bob(t, amp=8.0, speed=2.2, phase=0.0):
    return amp * math.sin(t * speed + phase)


def label(c, s, x, y, size=40, color=WHITE, st=None, weight="x"):
    spr = text(((s, color),), size, weight)
    if st is None:
        blit(c, spr, x, y)
    else:
        blit_st(c, spr, x, y, st)


@lru_cache(maxsize=None)
def big_title(s, size=92, color=WHITE):
    return g.caption_font_text(((s, color),), size)


def glow(c, x, y, r, color, a):
    blit(c, g.glow_disc(int(r), color, 0.55), x, y, 1.0, a)


def rays(c, x, y, r, t, color=GOLD, a=0.35, n=14):
    c.save()
    c.translate(x, y)
    c.rotate(t * 0.4)
    for k in range(n):
        ang = 2 * math.pi * k / n
        c.move_to(0, 0)
        c.arc(0, 0, r, ang - 0.07, ang + 0.07)
        c.close_path()
    gr = cairo.RadialGradient(0, 0, r * 0.15, 0, 0, r)
    gr.add_color_stop_rgba(0, *g.rgb(color, a))
    gr.add_color_stop_rgba(1, *g.rgb(color, 0))
    c.set_source(gr)
    c.fill()
    c.restore()


def stamp(c, s, x, y, t, t0, color=CORAL, size=78, rot=-0.12):
    if t < t0:
        return
    u = clamp((t - t0) / 0.22)
    blit(c, stamp_sprite(s, color, size), x, y, lerp(2.2, 1.0, ease_out(u)), clamp(u * 1.5), rot)


@lru_cache(maxsize=None)
def stamp_sprite(s, color, size):
    t = g.text_pil(((s, color),), size, "k", 0, False, "Ramabhadra-Regular.ttf")
    pad = 26
    w, h = t.width + 2 * pad, t.height + 2 * pad

    def draw(c):
        g.rounded_rect(c, 10, 10, w, h, 18)
        g.set_rgb(c, (10, 16, 30), 0.75)
        c.fill_preserve()
        g.set_rgb(c, color)
        c.set_line_width(9)
        c.stroke()
        g.rounded_rect(c, 22, 22, w - 24, h - 24, 12)
        g.set_rgb(c, color, 0.6)
        c.set_line_width(3)
        c.stroke()
    s_ = g.from_cairo_drawing(w + 20, h + 20, draw)
    im = g.surface_to_pil(s_)
    im.alpha_composite(t, (10 + pad, 10 + pad))
    return g.pil_to_surface(g.soft_shadow(im, 10, 0.6, 6))


def footer(c, s, t, t0, t1):
    a = g.fade(t, t0, 0.4, t1, 0.25)
    if a > 0:
        spr = text(((s, SOFT),), 25, "s")
        k = min(1.0, 720 / spr.get_width())
        blit(c, spr, 1050 - spr.get_width() * k / 2, FOOT_Y, k, a * 0.9)


def scene_box(c, x, y, w, h, a=1.0, fill=(10, 18, 36), border=(60, 96, 150)):
    g.rounded_rect(c, x, y, w, h, 30)
    g.set_rgb(c, fill, 0.6 * a)
    c.fill_preserve()
    g.set_rgb(c, border, 0.6 * a)
    c.set_line_width(3)
    c.stroke()


def tpill(s, size=40, color=WHITE, fill=(18, 30, 50), border=GOLD, padx=30, pady=14):
    return pill(((s, color),), size, fill=fill, border=border, padx=padx, pady=pady)


# ------------------------------------------------------------------------------------------- night sky ---
@lru_cache(maxsize=None)
def sky_bg():
    s, c = g.new_surface(W, H)
    gr = cairo.LinearGradient(0, 0, 0, H)
    gr.add_color_stop_rgb(0, *g.rgb(SKY_TOP)[:3])
    gr.add_color_stop_rgb(0.6, *g.rgb(SKY_MID)[:3])
    gr.add_color_stop_rgb(1, *g.rgb(SKY_BOT)[:3])
    c.set_source(gr)
    c.paint()
    c.save()                      # a faint milky band across the sky
    c.translate(W * 0.55, 760)
    c.rotate(-0.55)
    c.scale(1.0, 0.2)
    rg = cairo.RadialGradient(0, 0, 0, 0, 0, 1000)
    rg.add_color_stop_rgba(0, *g.rgb((96, 84, 180), 0.26))
    rg.add_color_stop_rgba(1, *g.rgb((96, 84, 180), 0))
    c.set_source(rg)
    c.paint()
    c.restore()
    vg = cairo.RadialGradient(W / 2, H / 2, 520, W / 2, H / 2, 1250)
    vg.add_color_stop_rgba(0, 0, 0, 0, 0)
    vg.add_color_stop_rgba(1, 0, 0, 0, 0.5)
    c.set_source(vg)
    c.paint()
    return s


_R = np.random.default_rng(14)
_NST = 190
STARS = [tuple(float(v) for v in row) for row in zip(
    _R.uniform(0, W, _NST), _R.uniform(0, 1640, _NST), _R.choice([1, 1, 2, 2, 2, 3], _NST),
    _R.uniform(0, 6.28, _NST), _R.uniform(0.8, 3.2, _NST), _R.uniform(0.3, 1.0, _NST))]


def draw_stars(c, t, k=1.0, ymax=1700.0, frac=1.0):
    for x, y, r, p, sp, a0 in STARS[:int(len(STARS) * frac)]:
        if y > ymax:
            continue
        a = k * a0 * (0.62 + 0.38 * math.sin(t * sp + p))
        if a > 0.02:
            blit(c, g.soft_dot(int(r) + 1, STAR), x, y, 1.0, a)


def draw_sky(c, t, k=1.0, ymax=1700.0, frac=1.0):
    c.set_source_surface(sky_bg(), 0, 0)
    c.paint()
    draw_stars(c, t, k, ymax, frac)


def meteor(c, x, y, ang, length, width, a, head=(255, 255, 255), tail=TAIL):
    """A streak whose bright head is at (x, y), travelling along ang; the tail fades behind it."""
    if a <= 0.01 or length < 2:
        return
    dx, dy = math.cos(ang), math.sin(ang)
    tx, ty = x - dx * length, y - dy * length
    nx, ny = -dy, dx
    gr = cairo.LinearGradient(x, y, tx, ty)
    gr.add_color_stop_rgba(0, *g.rgb(head, a))
    gr.add_color_stop_rgba(0.18, *g.rgb(tail, 0.75 * a))
    gr.add_color_stop_rgba(1, *g.rgb(tail, 0))
    c.move_to(x + nx * width / 2, y + ny * width / 2)
    c.line_to(tx, ty)
    c.line_to(x - nx * width / 2, y - ny * width / 2)
    c.close_path()
    c.set_source(gr)
    c.fill()
    blit(c, g.glow_disc(int(width * 3.2), (210, 230, 255), 0.75), x, y, 1.0, a)


RADIANT = (-120.0, -260.0)     # Gemini, off the top-left: every streak points away from it


@lru_cache(maxsize=None)
def meteor_events(seed, t0, t1, rate, box, radiant=RADIANT, lmin=150.0, lmax=340.0):
    rng = np.random.default_rng(seed)
    ev, t = [], t0
    while True:
        t += float(rng.exponential(1.0 / rate))
        if t >= t1:
            break
        x, y = float(rng.uniform(box[0], box[2])), float(rng.uniform(box[1], box[3]))
        ang = math.atan2(y - radiant[1], x - radiant[0])
        ev.append((t, x, y, ang, float(rng.uniform(lmin, lmax)), float(rng.uniform(0.45, 0.8)),
                   float(rng.uniform(3.0, 6.5))))
    return tuple(ev)


def draw_meteors(c, t, ev, k=1.0):
    for ts, x, y, ang, L, dur, w in ev:
        u = (t - ts) / dur
        if 0.0 <= u <= 1.0:
            d = L * 1.3 * u
            meteor(c, x + math.cos(ang) * d, y + math.sin(ang) * d, ang, L * min(1.0, u * 3.0), w,
                   k * min(1.0, u * 6.0) * (1.0 - u) ** 0.8)


def sky_meteors(c, t, seed, t0, t1, rate, box=(60.0, 560.0, 1020.0, 1050.0), k=1.0):
    draw_meteors(c, t, meteor_events(seed, round(t0, 3), round(t1, 3), rate, box), k)


# ------------------------------------------------------------------------------------------- illustrations ---
@lru_cache(maxsize=None)
def land_sprite(w, h, seed=3, huts=True):
    """Dark horizon: low hills, a row of trees and a few huts."""
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 6.28, 4)

    def ridge(x):
        return h * 0.42 + 18 * math.sin(x / 170 + ph[0]) + 10 * math.sin(x / 63 + ph[1]) + 6 * math.sin(x / 23 + ph[2])

    def draw(c):
        c.move_to(0, h)
        for x in range(0, w + 1, 6):
            c.line_to(x, ridge(x))
        c.line_to(w, h)
        c.close_path()
        gr = cairo.LinearGradient(0, h * 0.3, 0, h)
        gr.add_color_stop_rgb(0, *g.rgb(LAND_L)[:3])
        gr.add_color_stop_rgb(1, *g.rgb(LAND)[:3])
        c.set_source(gr)
        c.fill()
        g.set_rgb(c, LAND)
        for x in rng.uniform(10, w - 10, 26):
            y = ridge(x) + 4
            hh = rng.uniform(34, 80)
            if rng.random() < 0.5:     # round tree
                c.arc(x, y - hh * 0.62, hh * 0.36, 0, 2 * math.pi)
                c.fill()
                c.rectangle(x - 3, y - hh * 0.4, 6, hh * 0.42)
                c.fill()
            else:                      # palm-ish
                c.rectangle(x - 2.5, y - hh, 5, hh)
                c.fill()
                for k in range(6):
                    a = -math.pi / 2 + (k - 2.5) * 0.55
                    c.move_to(x, y - hh)
                    c.curve_to(x + math.cos(a) * hh * 0.25, y - hh + math.sin(a) * hh * 0.25 - 6,
                               x + math.cos(a) * hh * 0.45, y - hh + math.sin(a) * hh * 0.3,
                               x + math.cos(a) * hh * 0.55, y - hh + math.sin(a) * hh * 0.25 + 12)
                    c.set_line_width(5)
                    c.stroke()
        if huts:
            for x in rng.uniform(80, w - 80, 4):
                y = ridge(x) + 10
                c.move_to(x - 34, y)
                c.line_to(x - 34, y - 30)
                c.line_to(x, y - 58)
                c.line_to(x + 34, y - 30)
                c.line_to(x + 34, y)
                c.close_path()
                c.fill()
    return g.from_cairo_drawing(w, h, draw)


def draw_land(c, y_top, h=200):
    spr = land_sprite(W, h)
    c.set_source_surface(spr, 0, y_top)
    c.paint()


@lru_cache(maxsize=None)
def rock_sprite(size, seed=5, col=ROCK, col_d=ROCK_D, col_l=ROCK_L, craters=True):
    rng = np.random.default_rng(seed)
    n = 14
    R = size * 0.42
    rad = [R * (0.80 + 0.22 * rng.random()) for _ in range(n)]
    cr = [(rng.uniform(-0.5, 0.5), rng.uniform(-0.45, 0.45), rng.uniform(0.07, 0.16)) for _ in range(6)]

    def draw(c):
        cx = cy = size / 2
        pts = [(cx + rad[i] * math.cos(2 * math.pi * i / n), cy + rad[i] * 0.86 * math.sin(2 * math.pi * i / n))
               for i in range(n)]
        mids = [((pts[i][0] + pts[(i + 1) % n][0]) / 2, (pts[i][1] + pts[(i + 1) % n][1]) / 2) for i in range(n)]
        c.move_to(*mids[-1])
        for i in range(n):
            m0, p, m1 = mids[i - 1], pts[i], mids[i]
            c.curve_to(m0[0] + 2 / 3 * (p[0] - m0[0]), m0[1] + 2 / 3 * (p[1] - m0[1]),
                       m1[0] + 2 / 3 * (p[0] - m1[0]), m1[1] + 2 / 3 * (p[1] - m1[1]), *m1)
        c.close_path()
        gr = cairo.RadialGradient(cx - R * 0.35, cy - R * 0.4, R * 0.1, cx, cy, R * 1.15)
        gr.add_color_stop_rgb(0, *g.rgb(col_l)[:3])
        gr.add_color_stop_rgb(0.5, *g.rgb(col)[:3])
        gr.add_color_stop_rgb(1, *g.rgb(col_d)[:3])
        c.set_source(gr)
        c.fill_preserve()
        g.set_rgb(c, tuple(int(v * 0.6) for v in col_d))
        c.set_line_width(max(1.0, size / 90))
        c.stroke()
        if craters:
            for ox, oy, rr in cr:
                x, y, r = cx + ox * R, cy + oy * R, rr * R
                c.arc(x, y, r, 0, 2 * math.pi)
                g.set_rgb(c, col_d, 0.55)
                c.fill()
                c.arc(x + r * 0.2, y + r * 0.25, r * 0.85, math.pi * 0.1, math.pi * 0.9)
                g.set_rgb(c, col_l, 0.45)
                c.set_line_width(max(1.0, r * 0.25))
                c.stroke()
    return g.from_cairo_drawing(size, size, draw)


def sand_sprite(size):
    return rock_sprite(size, 9, SAND, SAND_D, SAND_L, False)


def draw_earth(c, x, y, r, atm=1.0, atm_col=ICE):
    blit(c, g.glow_disc(int(r * 1.5), atm_col, 0.4), x, y, 1.0, atm)
    blit(c, icon("globe-showing-asia-australia", int(2 * r)), x, y)
    c.arc(x, y, r * 1.1, 0, 2 * math.pi)
    g.set_rgb(c, atm_col, 0.35 * atm)
    c.set_line_width(max(2.0, r * 0.05))
    c.stroke()


def draw_sun(c, x, y, r, t):
    rays(c, x, y, r * 3.4, t, SUN_C, 0.22, 16)
    blit(c, g.glow_disc(int(r * 3.2), (255, 140, 40), 0.45), x, y)
    blit(c, g.glow_disc(int(r * 1.9), (255, 220, 120), 0.8), x, y)
    gr = cairo.RadialGradient(x - r * 0.3, y - r * 0.3, r * 0.1, x, y, r)
    gr.add_color_stop_rgb(0, 1.0, 0.99, 0.85)
    gr.add_color_stop_rgb(0.6, 1.0, 0.8, 0.3)
    gr.add_color_stop_rgb(1, 0.95, 0.5, 0.15)
    c.arc(x, y, r, 0, 2 * math.pi)
    c.set_source(gr)
    c.fill()


def ellipse_path(c, cx, cy, rx, ry, a0=0.0, a1=2 * math.pi):
    c.save()
    c.translate(cx, cy)
    c.scale(rx, ry)
    c.new_sub_path()
    c.arc(0, 0, 1, a0, a1)
    c.restore()


def orbit(c, cx, cy, rx, ry, col, a, lw=3.0, dash=(10, 10), u=1.0, a0=-math.pi / 2):
    if u <= 0 or a <= 0:
        return
    ellipse_path(c, cx, cy, rx, ry, a0, a0 + 2 * math.pi * clamp(u))
    g.set_rgb(c, col, a)
    c.set_line_width(lw)
    c.set_dash(list(dash))
    c.stroke()
    c.set_dash([])


def kepler(sx, sy, rp, ra, M, w=math.pi):
    """Position on an orbit with the Sun at a focus: perihelion rp, aphelion ra, mean anomaly M (0 = perihelion),
    perihelion direction w (screen radians). Returns x, y, r."""
    a, e = (rp + ra) / 2, (ra - rp) / (ra + rp)
    E = M
    for _ in range(14):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    nu = 2 * math.atan2(math.sqrt(1 + e) * math.sin(E / 2), math.sqrt(1 - e) * math.cos(E / 2))
    r = a * (1 - e * math.cos(E))
    return sx + r * math.cos(nu + w), sy + r * math.sin(nu + w), r


def kepler_ellipse(c, sx, sy, rp, ra, w, col, a, lw=3.0, dash=(12, 10), u=1.0):
    aa = (rp + ra) / 2
    b = math.sqrt(rp * ra)
    cx, cy = sx + (aa - rp) * math.cos(w + math.pi), sy + (aa - rp) * math.sin(w + math.pi)
    c.save()
    c.translate(cx, cy)
    c.rotate(w + math.pi)
    orbit(c, 0, 0, aa, b, col, a, lw, dash, u, 0.0)
    c.restore()


@lru_cache(maxsize=None)
def calendar_sprite(w, month="DEC", day="14"):
    h = int(w * 1.12)

    def draw(c):
        g.rounded_rect(c, 10, 10, w, h, w * 0.12)
        g.set_rgb(c, (250, 250, 255))
        c.fill()
        c.save()
        g.rounded_rect(c, 10, 10, w, h, w * 0.12)
        c.clip()
        c.rectangle(10, 10, w, h * 0.3)
        g.set_rgb(c, (222, 58, 58))
        c.fill()
        c.restore()
        for k in (0.3, 0.7):
            c.arc(10 + w * k, 14, w * 0.05, 0, 2 * math.pi)
            g.set_rgb(c, (60, 60, 70))
            c.fill()
    im = g.surface_to_pil(g.from_cairo_drawing(w + 20, h + 20, draw))
    m = g.text_pil(((month, WHITE),), int(w * 0.2), "k", 0, False)
    m = m.crop(m.getbbox())
    im.alpha_composite(m, (int(10 + w / 2 - m.width / 2), int(10 + h * 0.15 - m.height / 2)))
    d = g.text_pil(((day, NAVY),), int(w * 0.52), "k", 0, False)
    d = d.crop(d.getbbox())
    im.alpha_composite(d, (int(10 + w / 2 - d.width / 2), int(10 + h * 0.64 - d.height / 2)))
    return g.pil_to_surface(g.soft_shadow(im, 10, 0.5, 6))


def clock(c, x, y, r, hours, a=1.0, rim=GOLD):
    """Analogue clock; hours is a float (22.5 = 10:30)."""
    c.arc(x, y, r, 0, 2 * math.pi)
    g.set_rgb(c, (238, 242, 252), 0.95 * a)
    c.fill_preserve()
    g.set_rgb(c, rim, a)
    c.set_line_width(r * 0.09)
    c.stroke()
    for k in range(12):
        ang = 2 * math.pi * k / 12
        r0 = r * (0.74 if k % 3 == 0 else 0.8)
        c.move_to(x + math.cos(ang) * r0, y + math.sin(ang) * r0)
        c.line_to(x + math.cos(ang) * r * 0.88, y + math.sin(ang) * r * 0.88)
        g.set_rgb(c, NAVY, a)
        c.set_line_width(r * (0.05 if k % 3 == 0 else 0.025))
        c.stroke()
    hh = (hours % 12) / 12 * 2 * math.pi - math.pi / 2
    mn = (hours % 1) * 2 * math.pi - math.pi / 2
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    for ang, ln, lw in ((hh, 0.48, 0.09), (mn, 0.7, 0.06)):
        c.move_to(x, y)
        c.line_to(x + math.cos(ang) * r * ln, y + math.sin(ang) * r * ln)
        g.set_rgb(c, NAVY, a)
        c.set_line_width(r * lw)
        c.stroke()
    c.arc(x, y, r * 0.07, 0, 2 * math.pi)
    g.set_rgb(c, CORAL, a)
    c.fill()


def gauge(c, cx, cy, R, v, vmax=40.0):
    a0, a1 = math.pi * 0.75, math.pi * 2.25
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.arc(cx, cy, R, a0, a1)
    g.set_rgb(c, WHITE, 0.12)
    c.set_line_width(30)
    c.stroke()
    n = 60
    for k in range(int(n * clamp(v / vmax))):
        u0, u1 = k / n, (k + 1) / n
        col = tuple(int(lerp(p, q, u0)) for p, q in zip(TEAL, CORAL))
        c.arc(cx, cy, R, lerp(a0, a1, u0), lerp(a0, a1, u1) + 0.01)
        g.set_rgb(c, col)
        c.set_line_width(30)
        c.set_line_cap(cairo.LINE_CAP_BUTT)
        c.stroke()
    for k in range(9):
        ang = lerp(a0, a1, k / 8)
        c.move_to(cx + math.cos(ang) * (R - 44), cy + math.sin(ang) * (R - 44))
        c.line_to(cx + math.cos(ang) * (R - 24), cy + math.sin(ang) * (R - 24))
        g.set_rgb(c, WHITE, 0.8)
        c.set_line_width(5 if k % 2 == 0 else 3)
        c.stroke()
        if k % 2 == 0:
            label(c, str(k * 5), cx + math.cos(ang) * (R - 82), cy + math.sin(ang) * (R - 82), 30, SOFT, None, "b")
    ang = lerp(a0, a1, clamp(v / vmax))
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(cx - math.cos(ang) * 24, cy - math.sin(ang) * 24)
    c.line_to(cx + math.cos(ang) * (R - 36), cy + math.sin(ang) * (R - 36))
    g.set_rgb(c, CORAL)
    c.set_line_width(12)
    c.stroke()
    c.arc(cx, cy, 22, 0, 2 * math.pi)
    g.set_rgb(c, WHITE)
    c.fill()


def thermometer(c, x, y_top, y_bot, u, a=1.0):
    w, br_ = 36, 40
    g.rounded_rect(c, x - w / 2, y_top, w, y_bot - y_top, w / 2)
    g.set_rgb(c, WHITE, 0.16 * a)
    c.fill_preserve()
    g.set_rgb(c, WHITE, 0.7 * a)
    c.set_line_width(4)
    c.stroke()
    c.arc(x, y_bot + br_ * 0.6, br_, 0, 2 * math.pi)
    g.set_rgb(c, HOT, a)
    c.fill()
    lvl = lerp(y_bot, y_top + 10, clamp(u))
    gr = cairo.LinearGradient(0, y_bot, 0, y_top)
    gr.add_color_stop_rgba(0, *g.rgb(HOT, a))
    gr.add_color_stop_rgba(1, *g.rgb((255, 220, 90), a))
    g.rounded_rect(c, x - w / 2 + 8, lvl, w - 16, y_bot - lvl + br_ * 0.6, (w - 16) / 2)
    c.set_source(gr)
    c.fill()
    for k in range(6):
        y = lerp(y_bot, y_top + 10, k / 5)
        c.move_to(x + w / 2 + 4, y)
        c.line_to(x + w / 2 + 18, y)
        g.set_rgb(c, WHITE, 0.6 * a)
        c.set_line_width(3)
        c.stroke()


def draw_anvil(c, cx, top, w):
    h = w * 0.55
    gr = cairo.LinearGradient(0, top, 0, top + h)
    gr.add_color_stop_rgb(0, 0.42, 0.44, 0.48)
    gr.add_color_stop_rgb(1, 0.16, 0.17, 0.2)
    c.move_to(cx - w * 0.62, top + h * 0.02)               # horn tip
    c.curve_to(cx - w * 0.5, top, cx - w * 0.4, top, cx - w * 0.32, top)
    c.line_to(cx + w * 0.5, top)
    c.line_to(cx + w * 0.5, top + h * 0.26)
    c.line_to(cx + w * 0.22, top + h * 0.3)
    c.line_to(cx + w * 0.16, top + h * 0.72)
    c.line_to(cx + w * 0.34, top + h * 0.82)
    c.line_to(cx + w * 0.34, top + h)
    c.line_to(cx - w * 0.34, top + h)
    c.line_to(cx - w * 0.34, top + h * 0.82)
    c.line_to(cx - w * 0.16, top + h * 0.72)
    c.line_to(cx - w * 0.22, top + h * 0.3)
    c.curve_to(cx - w * 0.4, top + h * 0.26, cx - w * 0.52, top + h * 0.16, cx - w * 0.62, top + h * 0.02)
    c.close_path()
    c.set_source(gr)
    c.fill()
    c.rectangle(cx - w * 0.32, top, w * 0.82, 6)
    g.set_rgb(c, (170, 176, 190), 0.6)
    c.fill()


def hot_bar(c, cx, cy, w, h, heat):
    blit(c, g.glow_disc(int(w * 0.8), (255, 110, 30), 0.6), cx, cy, 1.0, heat)
    g.rounded_rect(c, cx - w / 2, cy - h / 2, w, h, h * 0.35)
    gr = cairo.LinearGradient(0, cy - h / 2, 0, cy + h / 2)
    cold, warm = (70, 70, 78), (255, 120, 40)
    top = tuple(int(lerp(p, q, heat)) for p, q in zip((110, 110, 120), (255, 236, 160)))
    mid = tuple(int(lerp(p, q, heat)) for p, q in zip(cold, warm))
    gr.add_color_stop_rgb(0, *g.rgb(top)[:3])
    gr.add_color_stop_rgb(0.5, *g.rgb(mid)[:3])
    gr.add_color_stop_rgb(1, *g.rgb(tuple(int(v * 0.6) for v in mid))[:3])
    c.set_source(gr)
    c.fill()


@lru_cache(maxsize=None)
def japan_flag(w):
    h = int(w * 2 / 3)

    def draw(c):
        c.rectangle(10, 10, w, h)
        g.set_rgb(c, (250, 250, 252))
        c.fill_preserve()
        g.set_rgb(c, (200, 200, 210))
        c.set_line_width(2)
        c.stroke()
        c.arc(10 + w / 2, 10 + h / 2, h * 0.3, 0, 2 * math.pi)
        g.set_rgb(c, (188, 0, 45))
        c.fill()
    return g.from_cairo_drawing(w + 20, h + 20, draw, shadow=None)


@lru_cache(maxsize=None)
def blanket_sprite(w):
    h = int(w * 0.62)

    def draw(c):
        g.rounded_rect(c, 10, 10, w, h, 26)
        g.set_rgb(c, (150, 52, 78))
        c.fill()
        c.save()
        g.rounded_rect(c, 10, 10, w, h, 26)
        c.clip()
        for k in range(-6, 14):
            x = 10 + k * w / 10
            c.move_to(x, 10)
            c.line_to(x + h * 0.6, 10 + h)
            g.set_rgb(c, (236, 182, 92) if k % 2 else (96, 36, 64), 0.85)
            c.set_line_width(w * 0.035)
            c.stroke()
        c.rectangle(10, 10 + h * 0.55, w, 8)
        g.set_rgb(c, (0, 0, 0), 0.25)
        c.fill()
        c.restore()
        g.rounded_rect(c, 10, 10, w, h, 26)
        g.set_rgb(c, (250, 230, 200), 0.8)
        c.set_line_width(5)
        c.set_dash([10, 8])
        c.stroke()
        c.set_dash([])
    return g.from_cairo_drawing(w + 20, h + 20, draw)


def draw_house(c, cx, base, w, h, lit):
    c.rectangle(cx - w / 2, base - h, w, h)
    g.set_rgb(c, (34, 40, 62))
    c.fill()
    c.rectangle(cx - w / 2 - 16, base - h - 34, w + 32, 34)      # terrace parapet
    g.set_rgb(c, (48, 56, 84))
    c.fill()
    c.rectangle(cx + w * 0.18, base - h - 110, 110, 76)             # stair room on the terrace
    g.set_rgb(c, (40, 46, 70))
    c.fill()
    for row in range(2):
        for col in range(3):
            x = cx - w / 2 + 50 + col * (w - 100) / 2 - 36
            y = base - h + 48 + row * 120
            c.rectangle(x, y, 72, 70)
            g.set_rgb(c, (255, 214, 120) if lit > 0.5 else (24, 30, 46), 0.9)
            c.fill()
    c.rectangle(cx - 40, base - 120, 80, 120)
    g.set_rgb(c, (20, 24, 38))
    c.fill()


# ------------------------------------------------------------------------------------------ Telangana map ---
def draw_telangana(c, cx, cy, width, t, hi=(), hi_t=None, base=(38, 62, 104), u=1.0):
    x0, y0, x1, y1 = g.tg_bounds()
    sc = width / (x1 - x0)
    ox, oy = cx - (x0 + x1) / 2 * sc, cy - (y0 + y1) / 2 * sc
    for code, d in g.telangana().items():
        g.svg_path(c, d, sc, sc, ox, oy)
        col = base
        if code in hi:
            k = clamp((t - hi_t[code]) / 0.35) if hi_t else 1.0
            col = tuple(int(lerp(b, a, k)) for a, b in zip(AMBER, base))
        g.set_rgb(c, col, u)
        c.fill_preserve()
        g.set_rgb(c, (8, 14, 30), u)
        c.set_line_width(2)
        c.stroke()
    return sc, ox, oy


def tg_point(code, sc, ox, oy):
    x, y = g.tg_centroid(code)
    return ox + x * sc, oy + y * sc


# ------------------------------------------------------------------------------------------------ scenes ---
def rocks_falling(c, t, t0, t1, ex, ey, er):
    """Space rocks fly in and burn up at the top of the atmosphere; none reach the ground."""
    rng = np.random.default_rng(21)
    k = 0
    ts = t0
    while ts < t1:
        ang_hit = float(rng.uniform(-2.55, -0.6))
        sx = float(rng.uniform(40, 1040))
        sy = float(rng.uniform(560, 640))
        dur = float(rng.uniform(0.55, 0.85))
        hx, hy = ex + math.cos(ang_hit) * er * 1.12, ey + math.sin(ang_hit) * er * 1.12
        u = (t - ts) / dur
        ang = math.atan2(hy - sy, hx - sx)
        if 0 <= u < 1:
            x, y = lerp(sx, hx, u), lerp(sy, hy, u)
            heat = clamp((u - 0.45) / 0.55)
            meteor(c, x, y, ang, 30 + 160 * heat, 4 + 4 * heat, 0.35 + 0.65 * heat, (255, 240, 210), (255, 170, 90))
            blit(c, rock_sprite(26, 30 + k % 5), x, y, 1.0, 1.0 - heat)
        elif 1 <= u < 1.45:                 # burn-up flash at the edge of the atmosphere
            v = (u - 1) / 0.45
            blit(c, g.glow_disc(46, (255, 190, 110), 0.9), hx, hy, lerp(0.6, 1.4, v), (1 - v))
        ts += float(rng.uniform(0.16, 0.3))
        k += 1


def sc_hook(c, t):
    draw_sky(c, t)
    ex, ey, er = 600.0, 1120.0, 205.0
    safe = g.fade(t, T.none_fall - 0.1, 0.3)
    draw_earth(c, ex, ey, er, 0.6 + 0.6 * safe, tuple(int(lerp(a, b, safe)) for a, b in zip(ICE, TEAL)))
    rocks_falling(c, t, T.tension - B - 0.6, T.when, ex, ey, er)
    st = ap(t, T.tension, 0.4, T.none_fall - 0.05)
    if st:
        blit_st(c, big_title("Tension వద్దు 😎", 86), 540, 650, st)
    st = ap(t, T.none_fall, 0.4)
    if st:
        blit_st(c, tpill("నేల మీద పడినవి: 0 ✅", 46, WHITE, border=TEAL), 540, 700, st)


def sc_tease(c, t):
    draw_sky(c, t)
    sky_meteors(c, t, 1, T.when - 1.0, T.grains, 2.0)
    sky_meteors(c, t, 2, T.rain - 0.2, T.grains, 11.0, (40.0, 560.0, 1040.0, 1000.0))
    draw_land(c, 1030, 220)
    st = ap(t, T.when - B + 0.15)
    if st:
        blit_st(c, tpill("🌠 shooting stars = ఈ రాళ్లే!", 40, WHITE, border=ICE), 540, CARD_Y, st)
    st = ap(t, T.when, 0.4, T.rain - 0.05)
    if st:
        blit_st(c, big_title("ఎప్పుడు చూడాలి? ⏰", 88), 540, 700, st)
    st = ap(t, T.rain, 0.4, T.end_tell - 0.05)
    if st:
        blit_st(c, big_title("వర్షంలా! 🌠", 104, GOLD), 540, 700, st)
    st = ap(t, T.end_tell, 0.4)
    if st:
        blit_st(c, big_title("చివర్లో చెప్తా!", 88), 540, 680, st)
        blit(c, icon("backhand-index-pointing-down", 110), 540, 830 + bob(t, 14, 6), st[0], st[1])


def sc_sand(c, t):
    draw_sky(c, t, 0.7)
    lx, ly, R = 540.0, 900.0, 225.0
    st = ap(t, T.grains - B, 0.45)
    if not st:
        return
    sc_, al = st
    c.save()
    c.translate(lx, ly)
    c.scale(sc_, sc_)
    c.translate(-lx, -ly)
    c.move_to(lx + R * 0.68, ly + R * 0.68)            # handle
    c.line_to(lx + R * 1.25, ly + R * 1.25)
    g.set_rgb(c, (120, 84, 50), al)
    c.set_line_width(44)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.stroke()
    c.arc(lx, ly, R, 0, 2 * math.pi)
    gr = cairo.RadialGradient(lx - R * 0.3, ly - R * 0.3, 10, lx, ly, R)
    gr.add_color_stop_rgba(0, 0.6, 0.8, 1.0, 0.22 * al)
    gr.add_color_stop_rgba(1, 0.2, 0.35, 0.6, 0.12 * al)
    c.set_source(gr)
    c.fill()
    grain = ap(t, T.sand - 0.1, 0.5)
    if grain:
        wob = 0.06 * math.sin(t * 9) if T.how_q < t < T.speed else 0.0
        blit(c, sand_sprite(300), lx, ly, grain[0], grain[1] * al, wob)
    c.arc(lx, ly, R, 0, 2 * math.pi)
    g.set_rgb(c, GOLD, al)
    c.set_line_width(18)
    c.stroke()
    c.arc(lx - R * 0.45, ly - R * 0.5, R * 0.22, math.pi * 1.05, math.pi * 1.45)
    g.set_rgb(c, WHITE, 0.6 * al)
    c.set_line_width(10)
    c.stroke()
    c.restore()
    st = ap(t, T.sand + 0.3, 0.4, T.how_q - 0.05)
    if st:
        blit_st(c, tpill("ఇసుక రేణువంత  ≈ 1 mm", 42), 520, 1205, st)
    st = ap(t, T.how_q, 0.4)
    if st:
        blit_st(c, big_title("మరి ఎలా కనిపిస్తాయి? 🤔", 76), 540, 610, st)


def sc_speed(c, t):
    draw_sky(c, t, 0.7)
    for k in range(9):            # speed lines
        y = 600 + k * 70
        x = (t * 2200 + k * 377) % 1500 - 200
        c.move_to(x, y)
        c.line_to(x + 160, y)
        g.set_rgb(c, ICE, 0.12)
        c.set_line_width(4)
        c.stroke()
    st = ap(t, T.speed, 0.4)
    if st:
        blit_st(c, big_title("స్పీడ్! ⚡", 110, GOLD), 540, 620, st)
    st = ap(t, T.speed - B + 0.1, 0.45)
    if not st:
        return
    v = 35.0 * ease_out((t - T.kms + 0.1) / 1.0) if t > T.kms - 0.1 else 2.0 + 1.5 * math.sin(t * 20)
    c.save()
    c.translate(540, 1000)
    c.scale(st[0], st[0])
    c.translate(-540, -1000)
    gauge(c, 540, 1000, 250, v)
    c.restore()
    blit(c, big_title(f"{v:.0f} km/s", 84, WHITE if v < 34.5 else GOLD), 560, 1232, st[0], st[1])


def sc_hydwgl(c, t):
    draw_sky(c, t, 0.6)
    u = ease_out((t - (T.hyd - B)) / 0.5)
    sc, ox, oy = draw_telangana(c, 560, 880, 660, t, hi=("HYD", "WUA"), hi_t={"HYD": T.hyd, "WUA": T.wgl}, u=u)
    p1, p2 = tg_point("HYD", sc, ox, oy), tg_point("WUA", sc, ox, oy)
    for (x, y), name, tt, dx, dy in ((p1, "Hyderabad", T.hyd, -40, 50), (p2, "Warangal", T.wgl, 60, -70)):
        st = ap(t, tt, 0.4)
        if st:
            blit(c, icon("round-pushpin", 76), x, y - 34, st[0], st[1])
            blit_st(c, text(((name, WHITE),), 36, "x"), x + dx, y + dy, st)
    t_go = T.hyd + 0.25
    dur = max(1.0, T.burn - B - 0.45 - t_go)   # the 4 s trip, sped up to fit the line
    k = clamp((t - t_go) / dur)
    if t >= t_go:
        ang = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
        x, y = lerp(p1[0], p2[0], k), lerp(p1[1], p2[1], k)
        c.move_to(*p1)
        c.line_to(x, y)
        g.set_rgb(c, GOLD, 0.8)
        c.set_line_width(5)
        c.set_dash([10, 9])
        c.stroke()
        c.set_dash([])
        if k < 1:
            meteor(c, x, y, ang, 150 * min(1.0, k * 4 + 0.2), 9, 1.0)
        blit(c, tpill(f"⏱ {4 * k:.1f} సెకన్లు", 40, WHITE, border=GOLD if k >= 1 else ICE), 740, 1215)
        st = ap(t, t_go + 0.3, 0.4)
        if st:
            mx, my = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2
            blit_st(c, text((("≈ 148 km", GOLD),), 34, "x"), mx + 40, my + 46, st)
    footer(c, "Hyderabad - Warangal ≈ 148 km by road · meteor speed ≈ 35 km/s (NASA)", t, T.four_sec, T.burn - B)


def sc_atmos(c, t):
    Y0, KM = 1110.0, 4.6

    def yk(km):
        return Y0 - km * KM
    draw_sky(c, t, 0.8, ymax=Y0)
    gr = cairo.LinearGradient(0, yk(110), 0, Y0)          # the air: thin at the top, thick near the ground
    gr.add_color_stop_rgba(0, 0.3, 0.6, 1.0, 0.0)
    gr.add_color_stop_rgba(1, 0.3, 0.6, 1.0, 0.28)
    c.rectangle(0, yk(110), W, Y0 - yk(110))
    c.set_source(gr)
    c.fill()
    draw_land(c, Y0 - 90, 220)
    x_r = 1010.0
    c.move_to(x_r, Y0)
    c.line_to(x_r, yk(120))
    g.set_rgb(c, WHITE, 0.6)
    c.set_line_width(3)
    c.stroke()
    for km in range(0, 121, 20):
        c.move_to(x_r - 14, yk(km))
        c.line_to(x_r, yk(km))
        c.stroke()
        if km:
            label(c, f"{km} km", x_r - 70, yk(km), 26, SOFT, None, "b")
    st = ap(t, T.burn - B + 0.2, 0.4)
    if st:
        blit(c, icon("airplane", 84), 420, yk(10), st[0], st[1], -0.3)
        blit_st(c, text((("10 km", SOFT),), 28, "b"), 520, yk(10) - 6, st)
    a80 = g.fade(t, T.km80 - 0.3, 0.4)
    if a80:
        c.move_to(60, yk(80))
        c.line_to(x_r - 20, yk(80))
        g.set_rgb(c, GOLD, 0.9 * a80)
        c.set_line_width(4)
        c.set_dash([16, 12])
        c.stroke()
        c.set_dash([])
        blit(c, tpill("80 km పైనే 🔥", 38, WHITE, border=GOLD), 230, yk(80) - 52, 1.0, a80)
    starts = [T.burn - B + 0.15, T.burn + 0.8, T.km80 + 0.1, T.streak - 0.2, T.streak + 0.7]
    for i, ts in enumerate(starts):
        x0 = 120 + i * 120
        ang = math.radians(62)
        sp = 640.0               # px per second
        u = t - ts
        if u < 0:
            continue
        d = sp * u
        x, y = x0 + math.cos(ang) * d, yk(135) + math.sin(ang) * d
        km = (Y0 - y) / KM
        heat = clamp((112 - km) / 22) * clamp((km - 66) / 8)
        done = km < 70
        if not done:
            meteor(c, x, y, ang, 20 + 260 * clamp((112 - km) / 30), 3 + 6 * heat, 0.25 + 0.75 * heat,
                   (255, 245, 225), (255, 190, 110))
        else:                    # burnt out: the trail lingers and fades
            fade_ = clamp(1 - (u - (yk(70) - yk(135)) / math.sin(ang) / sp) / 0.6)
            xe, ye = x0 + math.cos(ang) * (yk(70) - yk(135)) / math.sin(ang), yk(70)
            meteor(c, xe, ye, ang, 290, 5, 0.6 * fade_, (255, 230, 200), (255, 170, 90))


def sc_source(c, t):
    draw_sky(c, t, 0.8)
    st = ap(t, T.where_q, 0.4, T.normal + 0.1)
    if st:
        blit_st(c, big_title("ఎక్కడి నుంచి? 🤔", 92), 540, 640, st)
    dim = 1 - 0.6 * g.fade(t, T.but_rock, 0.4)
    st = ap(t, T.normal - 0.1, 0.45)
    if st:
        cx, cy = 290.0, 820.0
        for k in range(22):                      # dust shed by the comet
            ph = (t * 0.35 + k / 22) % 1
            x = cx + 60 + ph * 330 * math.cos(-0.6) + 10 * math.sin(k * 3.1)
            y = cy - 40 + ph * 330 * math.sin(-0.6) + 14 * math.cos(k * 2.3)
            blit(c, g.soft_dot(3, (210, 220, 255)), x, y, 1.0, 0.6 * (1 - ph) * dim * st[1])
        blit(c, icon("comet", 260), cx, cy, st[0], st[1] * dim)
        blit_st(c, text((("తోకచుక్క దుమ్ము", WHITE),), 40, "x"), cx, 1000, st, extra=dim)
        blit_st(c, text((("చాలా showers", SOFT),), 30, "b"), cx, 1054, st, extra=dim)
        if t > T.but_rock:
            g.draw_cross(c, cx + 110, cy - 110, 70, CORAL, clamp((t - T.but_rock) / 0.3))
    st = ap(t, T.but_rock, 0.5)
    if st:
        cx, cy = 790.0, 870.0
        glow(c, cx, cy, 230, AMBER, 0.45 * st[1])
        blit(c, rock_sprite(270, 5), cx, cy + bob(t, 6, 1.6), st[0], st[1], t * 0.08)
        st2 = ap(t, T.phaethon, 0.4)
        if st2:
            blit_st(c, big_title("Phaethon", 64, GOLD), cx, 1070, st2)
        st3 = ap(t, T.km6, 0.4)
        if st3:
            x0, x1, y = cx - 130, cx + 130, 1150.0
            c.move_to(x0, y)
            c.line_to(x1, y)
            for xx in (x0, x1):
                c.move_to(xx, y - 14)
                c.line_to(xx, y + 14)
            g.set_rgb(c, WHITE, st3[1])
            c.set_line_width(4)
            c.stroke()
            blit_st(c, tpill("≈ 6 km", 34, NAVY, fill=GOLD, border=None, padx=20, pady=8), cx, y, st3)
        st4 = ap(t, T.asteroid, 0.4)
        if st4:
            blit_st(c, tpill("asteroid 🪨", 38, WHITE, border=AMBER), cx, 650, st4)


def sc_orbit(c, t):
    draw_sky(c, t, 0.7)
    S = (330.0, 900.0)
    orbit(c, S[0], S[1], 125, 125, SOFT, 0.45 + 0.5 * g.fade(t, T.mercury, 0.3), 3, (8, 8))
    orbit(c, S[0], S[1], 262, 262, ICE, 0.5, 3, (8, 8))
    rp, ra, w = 70.0, 470.0, math.pi
    kepler_ellipse(c, S[0], S[1], rp, ra, w, AMBER, 0.8, 4, (14, 10), ease((t - (T.sun - B)) / 0.9))
    draw_sun(c, S[0], S[1], 46, t)
    am = 2.2 + t * 1.3
    mx, my = S[0] + math.cos(am) * 125, S[1] + math.sin(am) * 125
    blit(c, g.soft_dot(9, (190, 180, 170)), mx, my, 1.0, 1.0)
    c.arc(mx, my, 11, 0, 2 * math.pi)
    g.set_rgb(c, (170, 160, 150))
    c.fill()
    st = ap(t, T.mercury, 0.4)
    if st:
        blit_st(c, tpill("Mercury", 32, WHITE, border=SOFT, padx=18, pady=8), S[0], S[1] + 125 + 40, st)
    ae = 3.6 + t * 0.25
    blit(c, icon("globe-showing-asia-australia", 58), S[0] + math.cos(ae) * 262, S[1] + math.sin(ae) * 262)
    label(c, "భూమి", S[0] + math.cos(ae) * 262, S[1] + math.sin(ae) * 262 + 52, 28, ICE, None, "b")
    m0, m1 = T.sun - B, T.closer + 0.9
    M = math.pi + math.pi * ease((t - m0) / (m1 - m0)) + 0.25 * clamp((t - m1) / 3.0)
    px, py, r = kepler(S[0], S[1], rp, ra, M, w)
    hot = clamp((240 - r) / (240 - rp))
    blit(c, g.glow_disc(46, HOT, 0.85), px, py, 1.0 + hot, hot)
    blit(c, rock_sprite(52, 5), px, py, 1.0, 1.0)
    st = ap(t, T.sun - B + 0.4, 0.4, T.mercury)
    if st:
        blit_st(c, text((("Phaethon", AMBER),), 34, "x"), px + 10, py - 52, st)
    st = ap(t, T.heat - 0.2, 0.45)
    if st:
        u = ease((t - T.heat) / max(0.6, T.c750 + 0.6 - T.heat))
        thermometer(c, 960, 760, 1090, u, st[1])
        blit(c, big_title(f"{int(750 * u)}°C", 58, GOLD if u > 0.98 else WHITE), 950, 705, 1.0, st[1])
    footer(c, "NASA: Phaethon comes within 0.14 AU of the Sun (Mercury: 0.39 AU)", t, T.mercury, T.forge - B)


def sc_forge(c, t):
    draw_sky(c, t, 0.35)
    glow(c, 540, 1000, 520, (255, 90, 30), 0.35)
    heat = ease((t - (T.forge - B)) / 0.9)
    blit(c, icon("fire", 220), 540, 1150 + bob(t, 4, 9), 1.0, 0.9)
    draw_anvil(c, 540, 930, 540)
    hot_bar(c, 560, 905, 330, 46, heat)
    rng = np.random.default_rng(4)
    for k in range(26):                          # sparks
        ph = (t * rng.uniform(0.5, 1.1) + k / 26) % 1
        x = 560 + rng.uniform(-150, 150) + ph * rng.uniform(-120, 120)
        y = 890 - ph * rng.uniform(160, 380) + 200 * ph * ph
        blit(c, g.soft_dot(3, (255, 200, 90)), x, y, 1.0, heat * (1 - ph))
    st = ap(t, T.forge, 0.4)
    if st:
        blit_st(c, big_title("కొలిమిలో ఇనుము 🔥", 80), 540, 720, st)
    st = ap(t, T.red, 0.4)
    if st:
        blit_st(c, tpill("≈ 750°C", 46, NAVY, fill=GOLD, border=None), 850, 840, st)


def sc_mystery(c, t):
    draw_sky(c, t, 0.7)
    st = ap(t, T.twist, 0.4, T.pieces + 0.5)
    if st:
        rays(c, 540, 660, 360, t, GOLD, 0.3 * st[1])
        blit_st(c, big_title("అసలు twist! 😮", 100, GOLD), 540, 660, st)
    cx, cy = 540.0, 920.0
    shake = 6 * math.sin(t * 40) * clamp(1 - abs(t - T.pieces) / 0.4)
    st = ap(t, T.twist - B, 0.45)
    if st:
        blit(c, rock_sprite(330, 5), cx + shake, cy, st[0], st[1], t * 0.05)
    u = clamp((t - T.pieces) / 0.6)
    if u > 0:
        rng = np.random.default_rng(8)
        for k in range(7):                     # cracks
            ang = rng.uniform(0, 2 * math.pi)
            L = rng.uniform(60, 130) * u
            c.move_to(cx + math.cos(ang) * 20, cy + math.sin(ang) * 20)
            c.line_to(cx + math.cos(ang) * (20 + L) + rng.uniform(-10, 10), cy + math.sin(ang) * (20 + L))
            g.set_rgb(c, (255, 230, 200), 0.75)
            c.set_line_width(4)
            c.stroke()
        for k in range(16):                    # pieces drifting off along the trail
            ang = rng.uniform(-0.5, 0.5) + (0 if k % 2 else math.pi)
            sp = rng.uniform(40, 110)
            d = 150 + sp * (t - T.pieces)
            x, y = cx + math.cos(ang) * d, cy + math.sin(ang) * d * 0.55 + rng.uniform(-30, 30)
            blit(c, rock_sprite(int(rng.uniform(22, 48)), 40 + k), x, y, 1.0, clamp(u * 2), t * rng.uniform(-1, 1))
    for k, (qx, qy) in enumerate(((300, 760), (790, 740), (250, 1080), (830, 1060))):
        st = ap(t, T.pieces + 0.35 + 0.18 * k, 0.4)
        if st:
            blit(c, icon("red-question-mark", 96), qx, qy + bob(t, 8, 3, k), st[0], st[1], 0.2 * (k % 2 - 0.5))
    stamp(c, "ఇప్పటికీ మిస్టరీ!", 540, 1200, t, T.unknown, AMBER, 64)


def sc_japan(c, t):
    draw_sky(c, t, 0.8)
    rx, ry = 820.0, 900.0
    blit(c, rock_sprite(190, 5), rx, ry + bob(t, 5, 1.4), 1.0, 1.0, t * 0.06)
    label(c, "Phaethon", rx, ry + 130, 32, AMBER, None, "x")
    st = ap(t, T.japan, 0.45)
    if st:
        blit(c, japan_flag(230), 260, 740, st[0], st[1])
        blit_st(c, text((("Japan", WHITE),), 44, "x"), 260, 880, st)
    st = ap(t, T.y2028, 0.4)
    if st:
        blit_st(c, tpill("2028 🚀", 50, NAVY, fill=GOLD, border=None), 260, 980, st)
    t0, t1 = T.japan + 0.4, max(T.spacecraft + 1.0, T.japan + 2.4)
    u = ease((t - t0) / (t1 - t0))
    if t > t0:
        p0, p1, p2 = (330.0, 760.0), (560.0, 560.0), (720.0, 860.0)

        def bez(v):
            return ((1 - v) ** 2 * p0[0] + 2 * (1 - v) * v * p1[0] + v * v * p2[0],
                    (1 - v) ** 2 * p0[1] + 2 * (1 - v) * v * p1[1] + v * v * p2[1])
        for k in range(14):
            v = u * k / 14
            x, y = bez(v)
            blit(c, g.soft_dot(3, ICE), x, y, 1.0, 0.5)
        x, y = bez(u)
        blit(c, icon("satellite", 120), x, y, 1.0, 1.0, -0.3)
        st = ap(t, T.spacecraft, 0.4)
        if st:
            blit_st(c, tpill("DESTINY+", 32, WHITE, border=ICE, padx=18, pady=8), x, y - 96, st)
    footer(c, "JAXA DESTINY+: launch planned for 2028, flyby of Phaethon about 2030", t, T.y2028, T.every_dec - B)


def sc_crossing(c, t):
    draw_sky(c, t, 0.7)
    S, R = (560.0, 900.0), 255.0
    rp, ra, w = 58.0, 430.0, math.pi - 0.55
    a, e = (rp + ra) / 2, (ra - rp) / (ra + rp)
    nu = math.acos((a * (1 - e * e) / R - 1) / e)
    phi_p = nu + w                                     # where the stream crosses Earth's orbit
    for k in range(170):                               # the dust stream along Phaethon's orbit
        rng = (k * 7919) % 1000 / 1000.0
        M = (k / 170 * 2 * math.pi + t * 0.05) % (2 * math.pi)
        x, y, _ = kepler(S[0], S[1], rp, ra, M, w)
        off = (rng - 0.5) * 30
        blit(c, g.soft_dot(3, (230, 190, 140)), x + off * 0.6, y + off, 1.0, 0.55)
    kepler_ellipse(c, S[0], S[1], rp, ra, w, AMBER, 0.13, 26, (1, 0))
    orbit(c, S[0], S[1], R, R, ICE, 0.55, 3, (8, 8))
    draw_sun(c, S[0], S[1], 34, t)
    t_hit = T.path + 0.5
    phi = phi_p + 0.34 * (t - t_hit)
    ex, ey = S[0] + math.cos(phi) * R, S[1] + math.sin(phi) * R
    near = clamp(1 - abs(phi - phi_p) / 0.18)
    if near > 0:
        rng_ = np.random.default_rng(int(t * 12))
        for k in range(5):
            ang = rng_.uniform(0, 2 * math.pi)
            meteor(c, ex + math.cos(ang) * 60, ey + math.sin(ang) * 60, ang + math.pi, 46, 4, near)
    draw_earth(c, ex, ey, 42, 0.6 + near)
    if t < T.path:
        label(c, "భూమి", ex, ey + 70, 30, ICE, None, "x")
    xa, ya, _ = kepler(S[0], S[1], rp, ra, math.pi, w)
    st = ap(t, T.path, 0.4)
    if st:
        blit_st(c, tpill("Phaethon ముక్కల దారి", 32, WHITE, border=AMBER, padx=18, pady=8), 850, 1010, st)
    st = ap(t, T.peak, 0.45)
    if st:
        pulse = 1 + 0.05 * math.sin(t * 7) * (t > T.this_dec)
        blit(c, calendar_sprite(150), 190, 760, st[0] * pulse, st[1])
        blit_st(c, tpill("Peak!", 32, NAVY, fill=GOLD, border=None, padx=18, pady=6), 190, 880, st)


def sc_when(c, t):
    gone = clamp((t - T.moon_set - 0.4) / 0.8)
    draw_sky(c, t, lerp(0.55, 1.0, gone), ymax=1100)
    if t > T.best:
        sky_meteors(c, t, 3, T.best - 0.2, T.city, 3.0, (60.0, 600.0, 1020.0, 980.0))
    ms = ease((t - (T.t1030 - 0.3)) / (T.moon_set + 0.9 - T.t1030 + 0.3))
    mx, my = lerp(840, 900, ms), lerp(700, 1180, ms)
    blit(c, g.glow_disc(150, (200, 210, 255), 0.35), mx, my, 1.0, 1 - 0.5 * ms)
    blit(c, icon("crescent-moon", 150), mx, my, 1.0, 1.0, -0.3)
    draw_land(c, 1040, 220)
    hrs = 22.5 + 2.5 * ease((t - T.best) / 0.8) if t > T.best else 22.5
    st = ap(t, T.dec14b - 0.1, 0.45)
    if st:
        c.save()
        c.translate(250, 720)
        c.scale(st[0], st[0])
        clock(c, 0, 0, 92, hrs, st[1])
        c.restore()
        lab = "1 AM - 4 AM" if t > T.best + 0.3 else "10:30 PM"
        blit(c, tpill(lab, 34, NAVY, fill=GOLD if t > T.best + 0.3 else WHITE, border=None, padx=20, pady=8),
             250, 850, st[0], st[1])
    st = ap(t, T.dec14b, 0.4)
    if st:
        blit_st(c, calendar_sprite(120), 520, 690, st)
    st = ap(t, T.moon_set, 0.4)
    if st:
        blit_st(c, tpill("చంద్రుడు దిగాక 🌙⬇", 34, WHITE, border=ICE, padx=20, pady=8), 760, 640, st)
    st = ap(t, T.best - 0.1, 0.45)
    if st:                                        # the night as a bar, 10 PM to 6 AM, best window lit
        x0, x1, y = 380.0, 1000.0, 930.0
        hrs_ = [22, 23, 24, 25, 26, 27, 28, 29, 30]

        def hx(hv):
            return lerp(x0, x1, (hv - 22) / 8)
        g.rounded_rect(c, x0, y - 16, x1 - x0, 32, 16)
        g.set_rgb(c, WHITE, 0.14 * st[1])
        c.fill()
        u = ease((t - T.best) / 0.6)
        g.rounded_rect(c, hx(25), y - 16, (hx(28) - hx(25)) * u, 32, 16)
        g.set_rgb(c, GOLD, st[1])
        c.fill()
        c.rectangle(hx(22.5), y - 16, 4, 32)
        g.set_rgb(c, ICE, st[1])
        c.fill()
        for hv in hrs_[::2]:
            lab = f"{(hv - 1) % 12 + 1}"
            label(c, lab, hx(hv), y + 40, 26, SOFT, None, "b")
        blit_st(c, text((("BEST ✨", GOLD),), 34, "x"), (hx(25) + hx(28)) / 2, y - 48, st)


_RD = np.random.default_rng(14)
DARK_STARS = [tuple(float(v) for v in row) for row in zip(
    _RD.uniform(0.03, 0.97, 110), _RD.uniform(0.03, 1.0, 110), _RD.choice([2, 2, 3, 3, 4, 5], 110),
    _RD.uniform(0, 6.28, 110), _RD.uniform(0.8, 3.2, 110), _RD.uniform(0.45, 1.0, 110))]


def sc_city(c, t):
    draw_sky(c, t, 0.25)
    for (x0, x1), good in (((40.0, 530.0), False), ((550.0, 1040.0), True)):
        a = g.fade(t, (T.city if not good else T.fields) - 0.3, 0.4)
        if a <= 0:
            continue
        y0, y1 = 590.0, 1170.0
        c.save()
        g.rounded_rect(c, x0, y0, x1 - x0, y1 - y0, 30)
        c.clip()
        c.set_source_surface(sky_bg(), 0, 0)
        c.paint_with_alpha(a)
        cx = (x0 + x1) / 2
        if good:
            glow(c, cx + 60, y0 + 260, 330, (120, 140, 255), 0.55 * a)
            for x, y, r, p, sp, a0 in DARK_STARS:
                blit(c, g.soft_dot(int(r) + 1, STAR), x0 + x * (x1 - x0), y0 + y * (y1 - y0 - 150), 1.0,
                     a * a0 * (0.65 + 0.35 * math.sin(t * sp + p)))
            draw_meteors(c, t, meteor_events(4, round(T.fields - 0.6, 3), round(T.terrace + 1, 3), 3.0,
                                             (x0 + 40, y0 + 20, x1 - 40, y1 - 260)), a)
            blit(c, land_sprite(int(x1 - x0), 200, 7), cx, y1 - 100, 1.0, a)
        else:
            glow(c, cx, y1 - 60, 420, (255, 150, 60), 0.75 * a)
            for x, y, r, p, sp, a0 in STARS[:30]:
                if x0 < x < x1 and y0 < y < y1 - 300:
                    blit(c, g.soft_dot(int(r) + 1, STAR), x, y, 1.0, 0.35 * a * a0)
            blit(c, icon("cityscape", 300), cx, y1 - 140, 1.0, a)
        c.restore()
        scene_box(c, x0, y0, x1 - x0, y1 - y0, a, (0, 0, 0), GOLD if good else (120, 80, 60))
        st = ap(t, T.city if not good else T.fields, 0.4)
        if st:
            s = "City lights" if not good else "ఊరి బయట పొలాలు"
            blit_st(c, tpill(s, 34, WHITE, border=TEAL if good else CORAL, padx=20, pady=8), cx, y0 + 50, st)
            if good:
                g.draw_check(c, cx + 170, y0 + 140, 70, TEAL, clamp((t - T.fields) / 0.35))
            else:
                g.draw_cross(c, cx + 170, y0 + 140, 62, CORAL, clamp((t - T.city) / 0.35))


def sc_terrace(c, t):
    lit = 1 - clamp((t - T.lights_off) / 0.25)
    draw_sky(c, t, lerp(1.0, 0.3, lit))
    if lit < 0.5:
        sky_meteors(c, t, 5, T.lights_off, T.phone, 2.4, (60.0, 580.0, 1020.0, 820.0))
    draw_house(c, 540, 1230, 520, 270, lit)
    bx, by = 735.0, 820.0
    c.move_to(bx, by + 50)
    c.line_to(bx, 960)
    g.set_rgb(c, (90, 96, 110))
    c.set_line_width(6)
    c.stroke()
    blit(c, g.glow_disc(180, (255, 220, 120), 0.6), bx, by, 1.0, lit)
    blit(c, icon("light-bulb", 100), bx, by, 1.0, 0.35 + 0.65 * lit)
    st = ap(t, T.terrace, 0.4)
    if st:
        blit_st(c, tpill("Terrace", 34, WHITE, border=GOLD, padx=20, pady=8), 360, 900, st)
    if t > T.lights_off - 0.1:
        stamp(c, "OFF", bx + 120, by - 20, t, T.lights_off, CORAL, 40, 0.1)
    st = ap(t, T.whole_sky, 0.45, T.telescope - 0.05)
    if st:
        u = ease((t - T.whole_sky) / 0.8)
        c.arc(540, 980, 420, math.pi * 1.12, math.pi * (1.12 + 0.76 * u))
        g.set_rgb(c, GOLD, 0.8 * st[1])
        c.set_line_width(6)
        c.set_dash([14, 12])
        c.stroke()
        c.set_dash([])
        blit_st(c, tpill("ఆకాశం మొత్తం 👀", 40, WHITE, border=GOLD), 540, 640, st)
    st = ap(t, T.telescope, 0.4)
    if st:
        blit(c, icon("telescope", 170), 330, 680, st[0], st[1])
        g.draw_cross(c, 330, 680, 150, CORAL, clamp((t - T.telescope - 0.2) / 0.35))
        blit(c, icon("eyes", 150), 760, 680, st[0], st[1])
        g.draw_check(c, 860, 620, 80, TEAL, clamp((t - T.telescope - 0.4) / 0.35))


def sc_eyes(c, t):
    k = ease((t - T.eyes) / max(1.0, T.cold - B - T.eyes))
    draw_sky(c, t, lerp(0.12, 1.0, k), frac=lerp(0.25, 1.0, k))
    st = ap(t, T.phone - B, 0.4)
    if st:
        u = ease((t - T.phone - 0.5) / 0.6)
        blit(c, icon("mobile-phone", 200), lerp(540, 900, u), lerp(860, 650, u), st[0] * lerp(1, 0.5, u),
             st[1] * (1 - u))
        if u > 0:
            blit(c, icon("no-mobile-phones", 110), 900, 650, 1.0, u)
    st = ap(t, T.eyes, 0.45)
    if st:
        blit(c, icon("eye", 250), 540, 900, st[0], st[1])
        c.save()
        c.translate(540, 900)
        c.scale(st[0], st[0])
        g.draw_ring_progress(c, 0, 0, 185, k, GOLD, 16)
        c.restore()
        blit(c, tpill(f"{int(round(20 * k))} నిమిషాలు", 40, NAVY if k > 0.99 else WHITE,
                      fill=GOLD if k > 0.99 else (18, 30, 50), border=None if k > 0.99 else GOLD), 560, 1160,
             st[0], st[1])


def sc_cold(c, t):
    draw_sky(c, t, 0.9)
    for k in range(40):                           # snowflakes
        x = (k * 263 + 40 * math.sin(t + k)) % 1080
        y = (k * 151 + t * (60 + k % 5 * 20)) % 900 + 560
        blit(c, g.soft_dot(2 + k % 3, (235, 245, 255)), x, y, 1.0, 0.55)
    st = ap(t, T.cold, 0.45)
    if st:
        sh = 4 * math.sin(t * 50)
        blit(c, icon("cold-face", 230), 300 + sh, 850, st[0], st[1])
        blit(c, icon("snowflake", 80), 420, 700 + bob(t, 6, 3), st[0], st[1])
    st = ap(t, T.blanket, 0.45)
    if st:
        blit(c, blanket_sprite(300), 770, 880, st[0], st[1], -0.06)
        blit(c, icon("scarf", 110), 880, 760, st[0], st[1])
        blit_st(c, tpill("Blanket ✅", 36, WHITE, border=TEAL, padx=20, pady=8), 770, 1060, st)


def sc_rate(c, t):
    draw_sky(c, t, 1.0)
    t0 = T.per_min - B
    ev = tuple((t0 + 0.5 + 1.25 * k, 200.0 + (k * 311) % 680, 600.0 + (k * 97) % 160,
                math.atan2(600 + (k * 97) % 160 - RADIANT[1], 200 + (k * 311) % 680 - RADIANT[0]), 300.0, 0.7, 6.0)
               for k in range(12))
    draw_meteors(c, t, ev, 1.0)
    draw_land(c, 1040, 220)
    st = ap(t, t0 + 0.1, 0.45)
    if st:
        sw = ((t - t0 - 0.5) / 1.25) % 1
        c.save()
        c.translate(540, 900)
        c.scale(st[0] * 0.9, st[0] * 0.9)
        clock(c, 0, 0, 110, 0.0, st[1], ICE)
        ang = sw * 2 * math.pi - math.pi / 2
        c.move_to(0, 0)
        c.line_to(math.cos(ang) * 92, math.sin(ang) * 92)
        g.set_rgb(c, CORAL, st[1])
        c.set_line_width(7)
        c.stroke()
        c.restore()
        blit_st(c, text((("1 నిమిషం", WHITE),), 32, "x"), 540, 1030, st)
    st = ap(t, T.one_min, 0.45)
    if st:
        blit_st(c, tpill("≈ 1 / నిమిషం 🌠", 48, NAVY, fill=GOLD, border=None), 540, 660, st)


SCENES = dict(hook=sc_hook, tease=sc_tease, sand=sc_sand, speed=sc_speed, hydwgl=sc_hydwgl, atmos=sc_atmos,
              source=sc_source, orbit=sc_orbit, forge=sc_forge, mystery=sc_mystery, japan=sc_japan,
              crossing=sc_crossing, when=sc_when, city=sc_city, terrace=sc_terrace, eyes=sc_eyes, cold=sc_cold,
              rate=sc_rate)


# ---------------------------------------------------------------------------------- avatar shots: overlays ---
OPEN_RADIANT = (540.0, -420.0)


def ov_open(c, t):
    for seed, box in ((11, (10.0, 200.0, 250.0, 520.0)), (12, (820.0, 200.0, 1070.0, 560.0))):
        draw_meteors(c, t, meteor_events(seed, 0.0, round(T.tension, 3), 3.2, box, OPEN_RADIANT, 110.0, 220.0))
    st = ap(t, T.dec14 + 0.05, 0.4)
    if st:
        blit_st(c, big_title("Dec 14 రాత్రి 🌠", 96, GOLD), 540, 1120, st)
    st = ap(t, T.rocks, 0.4)
    if st:
        blit_st(c, big_title("వందల రాళ్లు! ☄️", 88), 540, 1250, st)


TOWNS = [("Warangal", 0, 880), ("Karimnagar", 1, 850), ("Nizamabad", 0, 945), ("Khammam", 1, 915),
         ("Siddipet", 0, 1010), ("Nalgonda", 1, 980), ("Adilabad", 0, 1075), ("Mahabubnagar", 1, 1045)]


@lru_cache(maxsize=None)
def town_sprite(name):
    return pill(((f"📍 {name}", NAVY),), 27, fill=(250, 250, 255), border=None, padx=16, pady=8)


def ov_close(c, t):
    for k, (name, side, y) in enumerate(TOWNS):
        st = ap(t, T.comments + 0.1 + 0.22 * k, 0.4, EC_START)
        if st:
            spr = town_sprite(name)
            x = 8 + spr.get_width() / 2 if side == 0 else W - 8 - spr.get_width() / 2
            blit(c, spr, x + (14 if side == 0 else -14), y + bob(t, 4, 2, k), st[0], st[1])
    st = ap(t, T.which_town + 0.05, 0.4, T.share - 0.1)
    if st:
        blit_st(c, big_title("మీ ఊరు ఏది? 📍", 96, GOLD), 540, 1200, st)
    st = ap(t, T.share, 0.4, EC_START)
    if st:
        blit_st(c, pill((("📲 Family groups లో share!", NAVY),), 48, fill=GOLD, border=None, padx=36), 540, 1210, st)
    st = ap(t, T.take_care, 0.4, EC_START)
    if st:
        blit_st(c, notice_sprite("Take care: జాగ్రత్తగా, family తో కలిసి చూడండి"), 540, 1318, st)


SHOTS = [
    ("avatar", 0.0, T.tension - B, dict(z=(1.0, 1.08), ov=ov_open)),
    ("scene", T.tension - B, T.when - B, "hook"),
    ("scene", T.when - B, T.grains - B, "tease"),
    ("scene", T.grains - B, T.speed - B, "sand"),
    ("scene", T.speed - B, T.hyd - B, "speed"),
    ("scene", T.hyd - B, T.burn - B, "hydwgl"),
    ("scene", T.burn - B, T.where_q - B, "atmos"),
    ("scene", T.where_q - B, T.sun - B, "source"),
    ("scene", T.sun - B, T.forge - B, "orbit"),
    ("scene", T.forge - B, T.twist - B, "forge"),
    ("scene", T.twist - B, T.japan - B, "mystery"),
    ("scene", T.japan - B, T.every_dec - B, "japan"),
    ("scene", T.every_dec - B, T.important - B, "crossing"),
    ("scene", T.important - B, T.city - B, "when"),
    ("scene", T.city - B, T.terrace - B, "city"),
    ("scene", T.terrace - B, T.phone - B, "terrace"),
    ("scene", T.phone - B, T.cold - B, "eyes"),
    ("scene", T.cold - B, T.per_min - B, "cold"),
    ("scene", T.per_min - B, T.which_town - B, "rate"),
    ("avatar", T.which_town - B, OUT_TOTAL, dict(z=(1.0, 1.08), ov=ov_close)),
]

# section header chips (icon, title, from, to)
HEADERS = [
    ("high-voltage", "చిన్న రాళ్లు, భలే స్పీడ్", T.sand + 0.4, T.where_q - B - 0.05),
    ("comet", "ఇవి ఎక్కడి నుంచి?", T.normal + 0.2, T.twist - B - 0.05),
    ("red-question-mark", "అసలు twist", T.pieces + 0.6, T.every_dec - B - 0.05),
    ("globe-showing-asia-australia", "ప్రతి December", T.every_dec + 0.3, T.important - B - 0.05),
    ("check-mark-button", "ఎప్పుడు? ఎక్కడ? ఎలా?", T.important + 0.2, T.which_town - B - 0.05),
]


def _ln(*parts):
    return tuple(parts)


# the creator's English cards (doc "Geminids reel: HeyGen script")
CARDS = [
    ((_ln(("Mon, Dec 14 night", GOLD)), _ln(("Not stars: space rocks!", WHITE))), T.none_fall + 0.6, T.when - B),
    ((_ln(("Most are sand-grain size", WHITE)),), T.sand + 0.2, T.speed - B),
    ((_ln(("35 km/s", GOLD), (" = Hyderabad to Warangal", WHITE)), _ln(("in about 4 seconds", WHITE))),
     T.four_sec, T.burn - B),
    ((_ln(("Burns up 65-90 km high", WHITE)),), T.km80, T.where_q - B),
    ((_ln(("Most showers: comet dust", WHITE)), _ln(("Geminids: an ASTEROID", GOLD)),
      _ln(("3200 Phaethon, about 5-6 km wide", WHITE))), T.phaethon, T.sun - B),
    ((_ln(("Closer to the Sun than Mercury", WHITE)), _ln(("Surface up to ~750°C: iron glows red", GOLD))),
     T.c750, T.twist - B),
    ((_ln(("How did it break up?", WHITE)), _ln(("Still a mystery", AMBER))), T.unknown + 0.3, T.japan - B),
    ((_ln(("Japan's DESTINY+", GOLD)), _ln(("launch planned 2028, flyby about 2030", WHITE))),
     T.y2028 + 0.3, T.every_dec - B),
    ((_ln(("Every December, Earth crosses the trail", WHITE)), _ln(("2026 peak: Dec 14", GOLD))),
     T.peak + 0.2, T.important - B),
]

# checklist strip for the "how to watch" part: (icon, label, done at)
CHECKS = [
    ("calendar", "Dec 14", "dec14b"), ("crescent-moon", "10:30 PM+", "moon_set"), ("alarm-clock", "1-4 AM", "best"),
    ("sheaf-of-rice", "Dark place", "fields"), ("eyes", "No telescope", "telescope"),
    ("no-mobile-phones", "20 min", "min20"), ("scarf", "Blanket", "blanket"),
]

# the small safety notice while the voice sends people out at night
NOTES = [
    ("జాగ్రత్త: ఒంటరిగా వెళ్లకండి, family తో వెళ్లండి", T.fields, T.terrace - B),
    ("జాగ్రత్త: చీకట్లో terrace అంచుకు దూరంగా ఉండండి", T.terrace, T.phone - B),
    ("జాగ్రత్త: torch దగ్గర ఉంచుకోండి, ఒంటరిగా వెళ్లకండి", T.phone, T.which_town - B),
]


def shot_at(t):
    for i, s in enumerate(SHOTS):
        if s[1] <= t < s[2]:
            return i, s
    return len(SHOTS) - 1, SHOTS[-1]


# ----------------------------------------------------------------------------------------------- composer ---
@lru_cache(maxsize=None)
def corner_badge():
    im = Image.open(BRAND / "corner-badge.png").convert("RGBA")
    im = im.resize((int(im.width * 0.72), int(im.height * 0.72)), Image.LANCZOS)
    return g.pil_to_surface(im)


@lru_cache(maxsize=None)
def icon_badge(name, size):
    import cairosvg
    import io
    b = Image.open(io.BytesIO(cairosvg.svg2png(url=str(g.ICONS / f"{name}.svg"), output_width=size,
                                               output_height=size))).convert("RGBA")
    return g.soft_shadow(b, 6, 0.4, 3)


@lru_cache(maxsize=None)
def header_sprite(n, title):
    b = icon_badge(n, 74)
    p = g.surface_to_pil(pill(((title, WHITE),), 44, border=GOLD, bw=3, padx=34, pady=12))
    off = b.width // 2 - 40
    im = Image.new("RGBA", (off + p.width, max(b.height, p.height)), (0, 0, 0, 0))
    im.alpha_composite(p, (off, (im.height - p.height) // 2))
    im.alpha_composite(b, (0, (im.height - b.height) // 2))
    return g.pil_to_surface(im)


def draw_header(c, t):
    for n, title, a, b in HEADERS:
        st = ap(t, a, 0.4, b)
        if st:
            blit(c, header_sprite(n, title), 560, HEADER_Y, st[0], st[1])


def draw_cards(c, t):
    for lines, a, b in CARDS:
        st = ap(t, a, 0.4, b)
        if st:
            spr = card(lines, size=40, pad=24, gap=6)
            cy = max(CARD_Y, CARD_TOP + spr.get_height() / 2)
            blit(c, spr, 560, cy + 40 * (1 - st[0]), 1.0, st[1])


@lru_cache(maxsize=None)
def check_slot(name, lab, done):
    def draw(c):
        c.arc(70, 64, 54, 0, 2 * math.pi)
        g.set_rgb(c, (16, 28, 50), 0.92)
        c.fill_preserve()
        g.set_rgb(c, TEAL if done else (70, 96, 140))
        c.set_line_width(5 if done else 3)
        c.stroke()
    im = g.surface_to_pil(g.from_cairo_drawing(140, 170, draw))
    if name == "calendar":
        ic = g.surface_to_pil(calendar_sprite(58))
    else:
        ic = g.surface_to_pil(icon(name, 66))
    im.alpha_composite(ic, (70 - ic.width // 2, 64 - ic.height // 2))
    tl = g.text_pil(((lab, WHITE if done else (170, 186, 210)),), 21, "b", 0, False)
    im.alpha_composite(tl, (70 - tl.width // 2, 130))
    return g.pil_to_surface(g.soft_shadow(im, 6, 0.5, 3))


def draw_checklist(c, t):
    a0, a1 = T.important + 0.3, T.which_town - B
    if not (a0 <= t < a1):
        return
    n = len(CHECKS)
    for k, (name, lab, cue) in enumerate(CHECKS):
        st = ap(t, a0 + 0.07 * k, 0.4, a1)
        if not st:
            continue
        done = t >= T[cue]
        x = 95 + k * (890 / (n - 1))
        pulse = 1 + 0.15 * clamp(1 - (t - T[cue]) / 0.35) if done else 1.0
        blit(c, check_slot(name, lab, done), x, 455, st[0] * pulse, st[1])
        if done:
            c.arc(x + 40, 410, 18, 0, 2 * math.pi)
            g.set_rgb(c, TEAL, st[1])
            c.fill()
            g.draw_check(c, x + 40, 410, 22, NAVY, clamp((t - T[cue]) / 0.3), 5)


@lru_cache(maxsize=None)
def notice_sprite(s):
    return pill((("⚠️ " + s, (255, 236, 200)),), 27, fill=(54, 34, 8), border=AMBER, bw=2, padx=20, pady=9,
                weight="b")


def draw_notice(c, t):
    for s, a, b in NOTES:
        al = g.fade(t, a, 0.35, b, 0.25)
        if al > 0:
            spr = notice_sprite(s)
            k = min(1.0, 760 / spr.get_width())
            blit(c, spr, 1050 - spr.get_width() * k / 2, NOTE_Y, k, al)


def draw_avatar(c, av, u, z=1.0):
    """u = 0: full screen zoomed z on the face; u = 1: the ring at CIRC. In between: an iris morph."""
    if av is None:
        return
    cx, cy, r = CIRC
    ue = ease(u)
    k = r / R_SRC
    s = math.exp(lerp(math.log(z), math.log(k), ue))
    px, py = lerp(FACE[0], cx, ue), lerp(FACE[1], cy, ue)
    rad = math.exp(lerp(math.log(R_FULL), math.log(r), ue))
    if ue > 0.6:
        blit(c, g.glow_disc(int(r * 1.5), (0, 0, 0), 0.7), px, py + 10, 1.0, (ue - 0.6) / 0.4)
    c.save()
    if ue > 0.001:
        c.arc(px, py, rad, 0, 2 * math.pi)
        c.clip()
    c.translate(px, py)
    c.scale(s, s)
    c.translate(-FACE[0], -FACE[1])
    c.set_source_surface(av, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    if ue > 0.4:
        c.arc(px, py, rad + 5, 0, 2 * math.pi)
        g.set_rgb(c, GOLD, (ue - 0.4) / 0.6)
        c.set_line_width(10)
        c.stroke()


MORPH = 0.4


def compose(t, av, surf=None):
    s, c = surf if surf else g.new_surface(W, H)
    i, shot = shot_at(t)
    kind, a, b, spec = shot
    prev = SHOTS[i - 1] if i > 0 else None
    if kind == "scene":
        draw_sky(c, t)
        env = g.fade(t, a, 0.22) * (1 - clamp((t - (b - 0.18)) / 0.18) if i + 1 < len(SHOTS) else 1)
        c.push_group()
        SCENES[spec](c, t)
        c.pop_group_to_source()
        c.paint_with_alpha(max(0.0, env))
        draw_header(c, t)
        draw_cards(c, t)
        draw_checklist(c, t)
        draw_notice(c, t)
        u = clamp((t - a) / MORPH) if prev and prev[0] == "avatar" else 1.0
        draw_avatar(c, av, u, prev[3]["z"][1] if prev and prev[0] == "avatar" else 1.0)
    else:
        z0, z1 = spec["z"]
        z = lerp(z0, z1, ease((t - a) / max(0.1, b - a)))
        if prev and prev[0] == "scene" and t < a + MORPH:
            draw_sky(c, t)
            draw_avatar(c, av, 1 - clamp((t - a) / MORPH), z)
        else:
            draw_avatar(c, av, 0.0, z)
        gr = cairo.LinearGradient(0, 1000, 0, 1920)     # soft bottom gradient so titles and captions read
        gr.add_color_stop_rgba(0, 0, 0, 0, 0)
        gr.add_color_stop_rgba(1, 0, 0, 0, 0.55)
        c.set_source(gr)
        c.rectangle(0, 1000, W, 920)
        c.fill()
        spec["ov"](c, t)
        draw_header(c, t)
    if t < EC_START:
        blit(c, corner_badge(), 28 + corner_badge().get_width() / 2, 150 + corner_badge().get_height() / 2)
    return s


# --------------------------------------------------------------------------------------------- rendering ---
class AvatarFrames:
    def __init__(self, start_frame=0):
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{start_frame / FPS:.4f}", "-i", str(AVATAR),
                                   "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE)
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
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                            "-pix_fmt", "yuv420p", str(path)], stdin=subprocess.PIPE)
    av = AvatarFrames(f0)
    surf = g.new_surface(W, H)
    import time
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


# ----------------------------------------------------------------------------------------------- captions ---
@lru_cache(maxsize=None)
def whisper_words():
    data = json.loads((HERE / "transcript_heygen.json").read_text(encoding="utf-8"))
    return [w["s"] + 0.08 for ch in data for w in ch["words"]]


def caption_events():
    """Chunks placed by syllables over each line, each start snapped to the nearest Whisper word start."""
    words = whisper_words()
    ev = []
    for a, b, chunks in LINES:
        syl = [br.syllables(ch) for ch in chunks]
        tot = sum(syl)
        starts, acc = [], 0
        for k in range(len(chunks)):
            est = a + (b - a) * acc / tot
            if k > 0:
                near = [w for w in words if a + 0.15 < w < b - 0.15 and abs(w - est) < 0.4]
                if near:
                    est = min(near, key=lambda w: abs(w - est))
            starts.append(max(a, est) if k == 0 else est)
            acc += syl[k]
        starts[0] = a
        for k, ch in enumerate(chunks):
            s = starts[k]
            e = starts[k + 1] if k + 1 < len(chunks) else b + 0.25
            ev.append((s2o(s) - 0.05, s2o(e) - 0.05, ch.rstrip(",.")))
    out = []
    for k, (a, b, ch) in enumerate(ev):
        nb = ev[k + 1][0] if k + 1 < len(ev) else b
        out.append((max(0.0, a), min(b, nb, EC_START), ch))
    return [e for e in out if e[1] - e[0] > 0.1]


CAP_EM = 72


def ass_caption_size():
    from fontTools.ttLib import TTFont
    f = TTFont(str(FONTS / "Ramabhadra-Regular.ttf"))
    return round(CAP_EM * (f["hhea"].ascent - f["hhea"].descent) / f["head"].unitsPerEm)


def ass_text(cap, fs_scale, fs):
    out = []
    for tok in cap.split(" "):
        if any(ch.isascii() and ch.isalnum() for ch in tok) and not tok.isdigit():
            out.append(r"{\c&H3FD2FF&}" + tok + r"{\c&HFFFFFF&}")
        else:
            out.append(tok)
    pre = r"{\fscx92\fscy92\t(0,110,\fscx100\fscy100)}"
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
Style: Cap,Ramabhadra,{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,6,2,2,60,60,{CAP_MARGIN_V},1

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
def tick():
    return mm.pop(dur=0.05, low=1800.0, high=3200.0)


def crackle(dur=1.6, density=60):
    n = int(dur * mm.SR)
    out = np.zeros(n)
    for _ in range(int(density * dur)):
        i = int(mm.RNG.uniform(0, n - 400))
        L = int(mm.RNG.uniform(40, 300))
        out[i:i + L] += mm.RNG.standard_normal(L) * np.exp(-np.arange(L) / (L / 4)) * mm.RNG.uniform(0.3, 1)
    out = out - mm.smooth(out, 30)
    out *= np.minimum(1, np.linspace(0, 4, n)) * np.minimum(1, np.linspace(4, 0, n))
    return out / (np.max(np.abs(out)) + 1e-9) * 0.35


def zip_(dur=0.35):
    return mm.whoosh(dur)


def music_and_sfx(total):
    music = mm.write_wav(TMP / "music.wav", mm.music("upbeat", total + 0.5))
    track = np.zeros(int((total + 0.5) * mm.SR))
    whoosh, riser, boom, chime, shimmer = mm.whoosh(), mm.riser(), mm.boom(), mm.chime(), mm.shimmer()
    pop1, pop2 = mm.pop(), mm.pop(dur=0.12, low=420.0, high=1300.0)
    ding = mm.pop(dur=0.3, low=900.0, high=2200.0)
    thud = mm.boom(0.45)
    zp = zip_(0.3)

    def at(clip, t, gain):
        mm.place(track, clip, max(0.0, t), gain)
    for kind, a, _, _ in SHOTS[1:]:
        at(whoosh, a - 0.25, 0.8)
    for _, _, a, _ in HEADERS:
        at(pop1, a, 0.45)
    for _, a, b in CARDS:
        if b > a:
            at(pop2, a, 0.4)
    for _, a, _ in NOTES:
        at(mm.pop(dur=0.1, low=700.0, high=1500.0), a, 0.25)
    # opening
    at(shimmer, T.dec14, 0.45)
    for k in range(4):
        at(zp, 0.6 + 0.7 * k, 0.18)
    at(boom, T.rocks - 0.05, 0.5)
    # hook
    at(pop1, T.tension, 0.4)
    for k in range(5):
        at(zp, T.tension + 0.3 + 0.35 * k, 0.14)
    at(ding, T.none_fall, 0.45)
    at(pop1, T.when, 0.4)
    at(shimmer, T.rain, 0.6)
    for k in range(8):
        at(zp, T.rain + 0.15 * k, 0.12)
    at(pop2, T.end_tell, 0.4)
    # sand + speed
    at(pop1, T.sand, 0.4)
    at(pop2, T.how_q, 0.35)
    at(boom, T.speed - 0.05, 0.55)
    for k in range(12):
        at(tick(), T.kms - 0.1 + 0.08 * k, 0.16)
    at(ding, T.kms + 0.9, 0.35)
    at(pop1, T.hyd, 0.35)
    at(pop1, T.wgl, 0.35)
    t_go = T.hyd + 0.25
    dur = max(1.0, T.burn - B - 0.45 - t_go)
    for k in range(4):
        at(tick(), t_go + dur * (k + 1) / 4, 0.3)
    at(mm.whoosh(1.2), t_go, 0.35)
    at(ding, t_go + dur, 0.3)
    # atmosphere
    at(pop2, T.km80 - 0.3, 0.35)
    for ts in (T.burn, T.burn + 0.95, T.km80 + 0.25, T.streak - 0.05):
        at(zp, ts, 0.3)
    # source + orbit + forge
    at(pop1, T.where_q, 0.35)
    at(shimmer, T.normal, 0.3)
    at(thud, T.but_rock, 0.5)
    at(ding, T.phaethon, 0.4)
    at(pop2, T.km6, 0.35)
    at(pop1, T.asteroid, 0.35)
    at(shimmer, T.sun - 0.1, 0.3)
    at(pop2, T.mercury, 0.35)
    at(mm.riser(0.9), T.closer - 0.2, 0.3)
    for k in range(14):
        at(tick(), T.heat + 0.12 * k, 0.14)
    at(ding, T.c750 + 0.6, 0.4)
    at(crackle(2.4), T.forge - 0.2, 0.5)
    at(mm.clink(0.6), T.forge + 0.2, 0.35)
    at(mm.clink(0.55), T.red, 0.35)
    # twist
    at(riser, T.twist - 0.05 - len(riser) / mm.SR, 0.45)
    at(boom, T.twist - 0.05, 0.8)
    at(mm.boom(0.5), T.pieces, 0.5)
    for k in range(4):
        at(pop2, T.pieces + 0.35 + 0.18 * k, 0.3)
    at(thud, T.unknown, 0.6)
    at(pop1, T.japan, 0.4)
    at(mm.whoosh(1.0), T.japan + 0.4, 0.4)
    at(ding, T.y2028, 0.4)
    # December crossing
    at(shimmer, T.path + 0.4, 0.45)
    at(pop1, T.peak, 0.45)
    at(ding, T.this_dec, 0.35)
    # checklist
    at(mm.riser(0.8), T.important - 0.8, 0.3)
    for _, _, cue in CHECKS:
        at(ding, T[cue], 0.3)
    at(mm.pop(dur=0.14, low=200.0, high=500.0), T.city + 0.1, 0.4)
    at(mm.pop(dur=0.2, low=250.0, high=700.0), T.lights_off, 0.5)
    at(shimmer, T.lights_off + 0.2, 0.35)
    at(mm.pop(dur=0.14, low=200.0, high=500.0), T.telescope + 0.2, 0.4)
    at(pop2, T.phone, 0.3)
    for k in range(10):
        at(tick(), T.eyes + 0.2 * k, 0.1)
    at(pop1, T.cold, 0.35)
    at(pop1, T.blanket, 0.35)
    for k in range(6):
        at(zp, T.per_min - B + 0.5 + 1.25 * k, 0.2)
    at(ding, T.one_min, 0.4)
    # close
    for k in range(len(TOWNS)):
        at(pop2, T.comments + 0.1 + 0.22 * k, 0.25)
    at(pop1, T.share, 0.4)
    at(pop1, T.take_care, 0.3)
    at(chime, EC_START, 1.0)
    sfx = mm.write_wav(TMP / "sfx.wav", track[: int(total * mm.SR)])
    return music, sfx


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


def mix_audio(t0, t1, music, sfx):
    """Voice + ducked music + SFX for [t0, t1]; returns (mix.wav, gain to -14 LUFS, voice-to-music gap)."""
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    D = f"{t1 - t0:.3f}"
    afc = (f"[0:a]{fmt},volume=3dB,apad=whole_dur={D},atrim=0:{D},asplit=3[vmix][vkey][vout];"
           f"[1:a]{fmt},atrim=0:{D},volume=-8dB,afade=t=in:d=1.0,afade=t=out:st={t1 - t0 - 1.5:.3f}:d=1.5[mu];"
           f"[mu][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350,asplit=2[mud][mout];"
           f"[2:a]{fmt},atrim=0:{D},volume=-4dB[fx];"
           f"[vmix][mud][fx]amix=inputs=3:duration=first:dropout_transition=0:normalize=0[mix]")
    mix, vo, mo = TMP / "mix.wav", TMP / "voice_only.wav", TMP / "music_ducked.wav"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.3f}", "-i", AVATAR, "-ss", f"{t0:.3f}", "-i", music,
         "-ss", f"{t0:.3f}", "-i", sfx, "-filter_complex", afc,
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
        spr = pill((("Subscribe 🔔  Ramu Swift Facts", WHITE),), 50, fill=(230, 40, 40), border=None, padx=40,
                   pady=22)
    else:
        spr = pill((("Follow  Ramu Swift Facts", NAVY),), 50, fill=(46, 222, 140), border=None, padx=40, pady=22)
    blit(c, spr, 540, 1240)
    g.surface_to_pil(s).save(p)
    return p


def mix_final(picture, t0, t1, ass, mix, gain, final, platform):
    ec = EC_START - t0
    sub = f"ass=filename='{ass}':fontsdir='{FONTS}':shaping=complex"
    vfc = (f"[0:v]setpts=PTS-STARTPTS[v0];"
           f"[1:v]scale={W}:{H},format=rgba,fade=in:st={max(0, ec):.3f}:d=0.4:alpha=1[ec];"
           f"[v0][ec]overlay=0:0:shortest=1[v1];[v1]{sub}[v]")
    afc = f"[2:a]volume={gain:.2f}dB,alimiter=limit=0.89:level=disabled[a]"
    run(["ffmpeg", "-y", "-v", "error", "-i", picture, "-loop", "1", "-i", end_card(platform), "-i", mix,
         "-filter_complex", vfc + ";" + afc, "-map", "[v]", "-map", "[a]", "-t", f"{t1 - t0:.3f}",
         "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final])


def contact_sheet(video, times, path):
    tiles = []
    for t in times:
        p = TMP / f"cs_{t:.1f}.png"
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
             "-vf", "scale=360:640", p])
        tiles.append((t, Image.open(p)))
    cols = 4
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 370 + 10, rows * 690 + 10), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    f = g.font("Inter-SemiBold.otf", 26)
    for i, (t, im) in enumerate(tiles):
        x, y = 10 + (i % cols) * 370, 10 + (i // cols) * 690
        sheet.paste(im, (x, y))
        d.text((x, y + 648), f"{int(t // 60)}:{t % 60:05.2f}", font=f, fill=(255, 210, 63))
    sheet.save(path, quality=90)


# ----------------------------------------------------------------------------------------------- still ---
def still(t, path):
    av = AvatarFrames(int(round(t * FPS)))
    s = compose(t, av.next())
    av.close()
    im = g.surface_to_pil(s).convert("RGB")
    d = ImageDraw.Draw(im)
    d.line([(0, 192), (W, 192)], fill=(255, 0, 0), width=2)
    d.line([(0, 1536), (W, 1536)], fill=(255, 0, 0), width=2)
    d.rectangle([60, 1393, 1020, 1530], outline=(0, 255, 0), width=2)
    im.save(path)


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
    if "--still" in sys.argv:
        ts = [float(v) for v in sys.argv[sys.argv.index("--still") + 1].split(",")]
        tiles = []
        for t in ts:
            p = TMP / f"still_{t:06.2f}.png"
            still(t, p)
            tiles.append((t, p))
        if len(tiles) == 1:
            print(tiles[0][1])
            return
        cols = 4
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
        music, sfx = music_and_sfx(OUT_TOTAL)
        mix, gain, gap = mix_audio(t0, t1, music, sfx)
        final = OUT / "preview_window.mp4"
        mix_final(picture, t0, t1, ass, mix, gain, final, "youtube")
        print(f"wrote {final}  (voice {gap:.1f} dB above music)")
        return
    picture = TMP / "picture_full.mp4"
    if not ("--reuse" in sys.argv and picture.exists()):
        render_picture(picture, 0.0, OUT_TOTAL)
    events = caption_events()
    for a, b, cpt in events:
        print(f"    {a:6.2f} {b:6.2f}  {cpt}")
    ass = TMP / "captions_full.ass"
    write_captions(events, 0.0, ass, OUT / "final.srt")
    music, sfx = music_and_sfx(OUT_TOTAL)
    mix, gain, gap = mix_audio(0.0, OUT_TOTAL, music, sfx)
    print(f"  mix gain to -14 LUFS: {gain:+.1f} dB; voice is {gap:.1f} dB above the music while speaking")
    for platform in ("youtube", "instagram"):
        final = OUT / f"final_{platform}.mp4"
        mix_final(picture, 0.0, OUT_TOTAL, ass, mix, gain, final, platform)
        li, pk = loudness(final)
        print(f"wrote {final} ({br.duration(final):.2f}s, {li:.1f} LUFS, peak {pk:.1f} dBFS)")
    times = [a + 0.75 * (b - a) for _, a, b, _ in SHOTS] + [OUT_TOTAL - 0.5]
    contact_sheet(OUT / "final_youtube.mp4", times, OUT / "contact_sheet.jpg")
    print(f"wrote {OUT / 'contact_sheet.jpg'}")


if __name__ == "__main__":
    main()
