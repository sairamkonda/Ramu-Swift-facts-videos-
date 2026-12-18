#!/usr/bin/env python3
"""Render the Gemini Live reel ("ChatGPT Skydive viral! మన Android లో Gemini కూడా మాటతో పనులు చేస్తుంది").

  python3 videos/gemini-live/render.py                  # -> out/gemini-live/final_youtube.mp4 + final_instagram.mp4
  python3 videos/gemini-live/render.py --still 12,45    # a sheet of layout test frames (output time)
  python3 videos/gemini-live/render.py --window 40 55   # picture + mix for a window only (preview_window.mp4)
  python3 videos/gemini-live/render.py --reuse          # keep the rendered picture; redo captions, audio, mix

Nipah house style (the creator's most viral reel): every line has its own drawn scene, the HeyGen avatar sits in a
ring at the bottom-left and goes full screen only where the voice talks straight to the viewer (the price
question, the warning, the closing question). The creator's own screen recordings (cut by cut_clips.py, private
details blurred) play inside a phone frame on the right, with the voice command and Gemini's reply as chat
bubbles on the left. Numbered header chips for the four demos, the creator's English cards, footers for sources,
corner badge, Telugu captions (Ramabhadra), original music (upbeat, a steady "awareness" bed under the warning)
ducked under the voice, whoosh on scene changes, pops / clicks / ticks on the animations, chime on the end card.
Two exports differ only in the end card: Subscribe (YouTube) and Follow (Instagram).

The voice is the HeyGen render with every pause longer than LONG_PAUSE cut to KEEP_PAUSE, then sped up by SPEED
(pitch kept). Cue times in cues.py are HeyGen-file seconds (Whisper word timings, transcript_heygen.json), mapped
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
from gfx import (W, H, GOLD, AMBER, WHITE, TEAL, CORAL, NAVY, clamp, ease, ease_out, lerp, blit, blit_st,  # noqa: E402
                 icon, text, pill, card)

SRC = HERE / "sources"
AVATAR_RAW = SRC / "heygen.mp4"
CLIPS = REPO / "out" / "gemini-live" / "clips"
OUT = REPO / "out" / "gemini-live"
TMP = REPO / "tmp" / "gemini-live"
AVATAR = TMP / "avatar_edit.mov"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.12, 0.40, 0.30, 0.25, 1.8

FACE = (490.0, 470.0)          # face centre in the 1080x1920 avatar frame
R_SRC = 330.0                  # face circle radius in the avatar frame
R_FULL = 1600.0
CIRC = (161.0, 1248.0, 118.0)  # avatar ring during scenes: centre x, y, radius (bottom-left, above the captions)
HEADER_Y = 270
CARD_Y = 440
CARD_TOP = 340
TITLE_Y = 636                  # one-line titles and pills under the cards
FOOT_Y = 1356
CAP_MARGIN_V = 390             # captions end at y 1530, above the bottom 20 % UI zone

# phone frame for the screen recordings (right side), chat column on the left
SCR_W, SCR_H = 430, 954
PH_X, PH_Y = 800.0, 846.0      # screen centre
LCOL = 292.0                   # left column centre x
LCOL_W = 500.0

# palette: night tech look, Gemini-like blue -> violet -> pink accents
BG_TOP, BG_BOT = (14, 16, 44), (4, 5, 16)
BLUE, VIOLET, PINK = (78, 140, 255), (150, 112, 255), (255, 118, 178)
SOFT = (196, 208, 230)
SCREEN = (22, 32, 62)
SCREEN_L = (40, 58, 102)
YOU_FILL, YOU_EDGE = (12, 48, 44), TEAL
AI_FILL, AI_EDGE = (34, 26, 76), VIOLET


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


@lru_cache(maxsize=None)
def big_title(s, size=92, color=WHITE):
    return g.caption_font_text(((s, color),), size)


def title_fit(c, s, x, y, st, size=92, color=WHITE, maxw=980):
    spr = big_title(s, size, color)
    k = min(1.0, maxw / spr.get_width())
    blit(c, spr, x, y, st[0] * k, st[1])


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


def stamp(c, s, x, y, t, t0, color=CORAL, size=78, rot=-0.12, t1=None):
    if t < t0 or (t1 is not None and t >= t1):
        return
    u = clamp((t - t0) / 0.22)
    a = clamp(u * 1.5) * (clamp((t1 - t) / 0.25) if t1 is not None else 1.0)
    blit(c, stamp_sprite(s, color, size), x, y, lerp(2.2, 1.0, ease_out(u)), a, rot)


@lru_cache(maxsize=None)
def stamp_sprite(s, color, size):
    t = g.text_pil(((s, color),), size, "k", 0, False, "Ramabhadra-Regular.ttf")
    pad = 26
    w, h = t.width + 2 * pad, t.height + 2 * pad

    def draw(c):
        g.rounded_rect(c, 10, 10, w, h, 18)
        g.set_rgb(c, (10, 12, 30), 0.8)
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


def tpill(s, size=40, color=WHITE, fill=(20, 24, 56), border=GOLD, padx=30, pady=14):
    return pill(((s, color),), size, fill=fill, border=border, padx=padx, pady=pady)


def fit_blit(c, spr, x, y, st, maxw):
    k = min(1.0, maxw / spr.get_width())
    blit(c, spr, x, y, st[0] * k, st[1])


def icon_at(c, name, x, y, size, st, rot=0.0):
    if st:
        blit(c, g.icon_shadow(name, size, 8, 0.45), x, y, st[0], st[1], rot)


# ----------------------------------------------------------------------------------------- background ---
@lru_cache(maxsize=None)
def tech_bg(mode="main"):
    s, c = g.new_surface(W, H)
    top, bot = (BG_TOP, BG_BOT) if mode == "main" else ((30, 22, 18), (8, 6, 6))
    gr = cairo.LinearGradient(0, 0, 0, H)
    gr.add_color_stop_rgb(0, *g.rgb(top)[:3])
    gr.add_color_stop_rgb(1, *g.rgb(bot)[:3])
    c.set_source(gr)
    c.paint()
    for (x, y, r, col, a) in (((300, 700, 760, (60, 80, 200), 0.45), (820, 1150, 700, (130, 70, 200), 0.35))
                              if mode == "main" else ((540, 860, 900, (150, 90, 30), 0.35),)):
        rg = cairo.RadialGradient(x, y, 30, x, y, r)
        rg.add_color_stop_rgba(0, *g.rgb(col, a))
        rg.add_color_stop_rgba(1, *g.rgb(col, 0.0))
        c.set_source(rg)
        c.paint()
    for yy in range(30, H, 54):            # faint dot grid
        for xx in range(27, W, 54):
            c.new_sub_path()
            c.arc(xx, yy, 1.6, 0, 2 * math.pi)
    g.set_rgb(c, WHITE, 0.07)
    c.fill()
    vg = cairo.RadialGradient(W / 2, H / 2, 500, W / 2, H / 2, 1250)
    vg.add_color_stop_rgba(0, 0, 0, 0, 0)
    vg.add_color_stop_rgba(1, 0, 0, 0, 0.6)
    c.set_source(vg)
    c.paint()
    return s


def draw_bg(c, t, mode="main"):
    c.set_source_surface(tech_bg(mode), 0, 0)
    c.paint()
    tint = (140, 160, 255) if mode == "main" else (255, 200, 140)
    for x, y, v, r, p in g.PARTICLES:
        yy = (y - v * t) % (H + 80) - 40
        xx = x + 14 * math.sin(t * 0.4 + p)
        a = 0.10 + 0.08 * math.sin(t * 0.9 + p)
        blit(c, g.soft_dot(int(r), tint), xx, yy, 1.0, a)


# ---------------------------------------------------------------------------------------- drawn objects ---
def sparkle_path(c, x, y, r):
    k = 0.1
    c.move_to(x, y - r)
    c.curve_to(x + r * k, y - r * k, x + r * k, y - r * k, x + r, y)
    c.curve_to(x + r * k, y + r * k, x + r * k, y + r * k, x, y + r)
    c.curve_to(x - r * k, y + r * k, x - r * k, y + r * k, x - r, y)
    c.curve_to(x - r * k, y - r * k, x - r * k, y - r * k, x, y - r)
    c.close_path()


def gem_gradient(x, y, r, a=1.0):
    gr = cairo.LinearGradient(x - r, y - r, x + r, y + r)
    gr.add_color_stop_rgba(0, *g.rgb(BLUE, a))
    gr.add_color_stop_rgba(0.55, *g.rgb(VIOLET, a))
    gr.add_color_stop_rgba(1, *g.rgb(PINK, a))
    return gr


def sparkle(c, x, y, r, a=1.0, rot=0.0, halo=True):
    if a <= 0:
        return
    if halo:
        glow(c, x, y, r * 1.6, VIOLET, 0.5 * a)
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    sparkle_path(c, 0, 0, r)
    c.set_source(gem_gradient(0, 0, r, a))
    c.fill()
    c.restore()


def draw_laptop(c, cx, cy, w, a=1.0, screen=None):
    """Laptop: lid centred on (cx, cy), w wide; screen(c, x, y, w, h) draws the display."""
    sw, sh = w, w * 0.62
    x0, y0 = cx - sw / 2, cy - sh / 2
    g.rounded_rect(c, x0, y0, sw, sh, 22)
    g.set_rgb(c, (26, 28, 38), a)
    c.fill_preserve()
    g.set_rgb(c, (110, 118, 146), a)
    c.set_line_width(3)
    c.stroke()
    ix, iy, iw, ih = x0 + 16, y0 + 16, sw - 32, sh - 34
    g.rounded_rect(c, ix, iy, iw, ih, 10)
    gr = cairo.LinearGradient(0, iy, 0, iy + ih)
    gr.add_color_stop_rgba(0, *g.rgb((30, 44, 84), a))
    gr.add_color_stop_rgba(1, *g.rgb((16, 22, 46), a))
    c.set_source(gr)
    c.fill()
    if screen:
        c.save()
        g.rounded_rect(c, ix, iy, iw, ih, 10)
        c.clip()
        screen(c, ix, iy, iw, ih)
        c.restore()
    by = y0 + sh                       # base
    c.move_to(x0 - 40, by + 4)
    c.line_to(x0 + sw + 40, by + 4)
    c.line_to(x0 + sw + 10, by + 30)
    c.line_to(x0 - 10, by + 30)
    c.close_path()
    gr = cairo.LinearGradient(0, by, 0, by + 30)
    gr.add_color_stop_rgba(0, *g.rgb((150, 156, 178), a))
    gr.add_color_stop_rgba(1, *g.rgb((70, 74, 92), a))
    c.set_source(gr)
    c.fill()
    g.rounded_rect(c, cx - 60, by + 4, 120, 8, 4)
    g.set_rgb(c, (60, 64, 80), a)
    c.fill()
    return ix, iy, iw, ih


def draw_phone(c, cx, cy, h, a=1.0, screen=None):
    w = h * 0.48
    x0, y0 = cx - w / 2, cy - h / 2
    g.rounded_rect(c, x0, y0, w, h, w * 0.14)
    g.set_rgb(c, (16, 18, 26), a)
    c.fill_preserve()
    g.set_rgb(c, (120, 128, 156), a)
    c.set_line_width(4)
    c.stroke()
    ix, iy, iw, ih = x0 + 11, y0 + 11, w - 22, h - 22
    g.rounded_rect(c, ix, iy, iw, ih, w * 0.11)
    gr = cairo.LinearGradient(0, iy, 0, iy + ih)
    gr.add_color_stop_rgba(0, *g.rgb((28, 34, 74), a))
    gr.add_color_stop_rgba(1, *g.rgb((12, 14, 34), a))
    c.set_source(gr)
    c.fill()
    if screen:
        c.save()
        g.rounded_rect(c, ix, iy, iw, ih, w * 0.11)
        c.clip()
        screen(c, ix, iy, iw, ih)
        c.restore()
    c.arc(cx, y0 + 26, 6, 0, 2 * math.pi)
    g.set_rgb(c, (60, 64, 84), a)
    c.fill()


def sound_waves(c, x, y, t, t0, ang=0.0, n=3, color=TEAL, a=1.0, r0=24, step=22):
    if t < t0:
        return
    c.save()
    c.translate(x, y)
    c.rotate(ang)
    for k in range(n):
        ph = ((t - t0) * 1.6 - k / n) % 1.0
        r = r0 + step * k + ph * step
        al = a * (1 - ph) * clamp((t - t0) / 0.3)
        c.arc(0, 0, r, -0.6, 0.6)
        g.set_rgb(c, color, al)
        c.set_line_width(7)
        c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.stroke()
    c.restore()


def cursor(c, x, y, sc=1.0, a=1.0):
    c.save()
    c.translate(x, y)
    c.scale(sc, sc)
    pts = [(0, 0), (0, 44), (11, 34), (19, 52), (27, 48), (19, 31), (34, 31)]
    c.move_to(*pts[0])
    for p in pts[1:]:
        c.line_to(*p)
    c.close_path()
    g.set_rgb(c, WHITE, a)
    c.fill_preserve()
    g.set_rgb(c, (10, 10, 20), a)
    c.set_line_width(3)
    c.stroke()
    c.restore()


def ripple(c, x, y, t, t0, color=GOLD):
    u = (t - t0) / 0.45
    if 0 <= u <= 1:
        c.arc(x, y, 10 + 46 * ease_out(u), 0, 2 * math.pi)
        g.set_rgb(c, color, 0.9 * (1 - u))
        c.set_line_width(5)
        c.stroke()


def price_tag(c, cx, top, w, h, amount, a=1.0, rot=0.0):
    c.save()
    c.translate(cx, top)
    c.rotate(rot)
    c.move_to(0, -150)                 # string
    c.line_to(0, 16)
    g.set_rgb(c, (220, 220, 230), a)
    c.set_line_width(4)
    c.stroke()
    n = 46
    c.move_to(-w / 2 + n, 0)
    c.line_to(w / 2 - n, 0)
    c.line_to(w / 2, n)
    c.line_to(w / 2, h - 18)
    c.arc(w / 2 - 18, h - 18, 18, 0, math.pi / 2)
    c.line_to(-w / 2 + 18, h)
    c.arc(-w / 2 + 18, h - 18, 18, math.pi / 2, math.pi)
    c.line_to(-w / 2, n)
    c.close_path()
    gr = cairo.LinearGradient(0, 0, 0, h)
    gr.add_color_stop_rgba(0, *g.rgb((255, 214, 90), a))
    gr.add_color_stop_rgba(1, *g.rgb((232, 160, 40), a))
    c.set_source(gr)
    c.fill_preserve()
    g.set_rgb(c, (120, 70, 10), a)
    c.set_line_width(4)
    c.stroke()
    c.arc(0, 26, 11, 0, 2 * math.pi)
    g.set_rgb(c, (40, 24, 6), a)
    c.fill()
    spr = text(((amount, NAVY),), 96, "k", 0, False)
    k = min(1.0, (w - 60) / spr.get_width())
    blit(c, spr, 0, h * 0.5 + 10, k, a)
    spr = text((("/ నెలకు", (90, 50, 10)),), 44, "x", 0, False)
    blit(c, spr, 0, h * 0.5 + 92, 1.0, a)
    c.restore()


def qs_tile(c, x, y, w, h, kind, on, a=1.0, pulse=0.0):
    g.rounded_rect(c, x - w / 2, y - h / 2, w, h, 28)
    if on:
        c.set_source(gem_gradient(x, y, w / 2, a))
    else:
        g.set_rgb(c, (40, 46, 70), a)
    c.fill()
    if pulse > 0:
        g.rounded_rect(c, x - w / 2 - 6 * pulse, y - h / 2 - 6 * pulse, w + 12 * pulse, h + 12 * pulse, 32)
        g.set_rgb(c, WHITE, 0.6 * (1 - pulse) * a)
        c.set_line_width(4)
        c.stroke()
    ix, iy = x - w / 2 + 46, y
    col = WHITE if on else (150, 160, 190)
    g.set_rgb(c, col, a)
    c.set_line_width(5)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    if kind == "wifi":
        for r in (8, 18, 28):
            c.arc(ix, iy + 14, r, -math.pi * 0.78, -math.pi * 0.22)
            c.stroke()
        c.arc(ix, iy + 14, 3.5, 0, 2 * math.pi)
        c.fill()
    elif kind == "bt":
        s = 15
        c.move_to(ix - s * 0.7, iy - s * 0.6)
        c.line_to(ix + s * 0.7, iy + s * 0.6)
        c.line_to(ix, iy + s * 1.3)
        c.line_to(ix, iy - s * 1.3)
        c.line_to(ix + s * 0.7, iy - s * 0.6)
        c.line_to(ix - s * 0.7, iy + s * 0.6)
        c.stroke()
    elif kind == "dnd":
        c.arc(ix, iy, 20, 0, 2 * math.pi)
        c.stroke()
        c.move_to(ix - 10, iy)
        c.line_to(ix + 10, iy)
        c.stroke()
    elif kind == "flash":
        blit(c, icon("flashlight", 46), ix, iy, 1.0, a)
    elif kind == "plane":
        blit(c, icon("airplane", 44), ix, iy, 1.0, a)
    lab = {"wifi": "Wi-Fi", "bt": "Bluetooth", "dnd": "DND", "flash": "Flashlight", "plane": "Airplane"}[kind]
    spr = text(((lab, col),), 28, "b", 0, False)
    k = min(1.0, (w - 96) / spr.get_width())
    blit(c, spr, x - w / 2 + 84 + spr.get_width() * k / 2, y, k, a)


def allow_dialog(c, cx, cy, a=1.0, press=0.0):
    w, h = 660, 360
    x0, y0 = cx - w / 2, cy - h / 2
    g.rounded_rect(c, x0, y0, w, h, 36)
    g.set_rgb(c, (244, 246, 252), a)
    c.fill()
    blit(c, icon("robot", 66), cx, y0 + 70, 1.0, a)
    spr = text((("AI కి access ఇవ్వాలా?", (20, 24, 40)),), 40, "x", 0, False)
    blit(c, spr, cx, y0 + 150, 1.0, a)
    spr = text((("Messages · Files · Apps", (90, 96, 120)),), 28, "s", 0, False)
    blit(c, spr, cx, y0 + 200, 1.0, a)
    for k, (lab, fill, fg) in enumerate((("Don't allow", (226, 230, 240), (40, 46, 70)),
                                         ("Allow", (60, 120, 240), WHITE))):
        bx = x0 + 40 + k * 300
        g.rounded_rect(c, bx, y0 + 250, 280, 76, 38)
        g.set_rgb(c, fill, a)
        c.fill()
        spr = text(((lab, fg),), 34, "x", 0, False)
        blit(c, spr, bx + 140, y0 + 288, 1.0, a)
    return (x0 + 40 + 300 + 140, y0 + 288)


# ----------------------------------------------------------------------------------------- chat bubbles ---
@lru_cache(maxsize=None)
def bubble(kind, lines, size=34):
    fill, edge = (YOU_FILL, YOU_EDGE) if kind == "you" else (AI_FILL, AI_EDGE) if kind == "ai" else \
        ((14, 44, 36), TEAL) if kind == "ok" else ((58, 30, 10), AMBER)
    ln = tuple(((s, WHITE),) for s in lines)
    return card(ln, size=size, fill=fill, border=edge, bw=4, pad=22, gap=4, align="l")


def draw_bubble(c, kind, lines, t, t0, t1, y, size=34, x=LCOL, maxw=LCOL_W):
    st = ap(t, t0, 0.35, t1)
    if st:
        spr = bubble(kind, tuple(lines), size)
        k = min(1.0, maxw / spr.get_width())
        dx = -30 * (1 - st[0]) if kind == "you" else 30 * (1 - st[0])
        blit(c, spr, x + dx, y, st[0] * k, st[1])


# -------------------------------------------------------------------------------------- screen recordings ---
CLIP_FILES = dict(wa="clip1_telugu_message_sent", sendask="clip3_you_tap_send", maps="clip4_maps_navigation",
                  docs="clip5_docs_found", drive="clip6_drive_asks_before_delete", settings="clip7_settings_by_voice")


@lru_cache(maxsize=None)
def clip_frames(name):
    return int(round(br.duration(CLIPS / f"{CLIP_FILES[name]}.mp4") * FPS))


class ClipReader:
    """Frames of one cut clip, scaled to the phone screen, read forward through an ffmpeg pipe."""

    def __init__(self, name):
        self.name, self.p, self.idx, self.surf, self.buf = name, None, -1, None, None
        self.n = SCR_W * SCR_H * 4

    def _open(self, k):
        self.close()
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{k / FPS:.4f}",
                                   "-i", str(CLIPS / f"{CLIP_FILES[self.name]}.mp4"),
                                   "-vf", f"fps={FPS},scale={SCR_W}:{SCR_H}:flags=lanczos",
                                   "-f", "rawvideo", "-pix_fmt", "bgra", "-"], stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL)
        self.idx = k - 1

    def frame(self, k):
        k = max(0, min(int(k), clip_frames(self.name) - 1))
        if k == self.idx and self.surf is not None:
            return self.surf
        if self.p is None or k < self.idx or k > self.idx + 45:
            self._open(k)
        while self.idx < k:
            data = self.p.stdout.read(self.n)
            if len(data) < self.n:
                break
            self.idx += 1
            if self.idx == k or True:
                self.buf = bytearray(data)
        if self.buf is not None:
            self.surf = cairo.ImageSurface.create_for_data(self.buf, cairo.FORMAT_ARGB32, SCR_W, SCR_H, SCR_W * 4)
        self.idx = k
        return self.surf

    def close(self):
        if self.p:
            self.p.stdout.close()
            self.p.wait()
            self.p = None


READERS = {}


def clip_surface(name, ct):
    if name not in READERS:
        READERS[name] = ClipReader(name)
    return READERS[name].frame(round(ct * FPS))


def clip_time(t, keys, name):
    """Piecewise-linear map from output time to clip time through keys [(out_t, clip_t)]; 1x after the last key."""
    if t <= keys[0][0]:
        ct = keys[0][1]
    else:
        ct = None
        for (a, ca), (b, cb) in zip(keys, keys[1:]):
            if a <= t < b:
                ct = ca + (cb - ca) * (t - a) / max(1e-6, b - a)
                break
        if ct is None:
            ct = keys[-1][1] + (t - keys[-1][0])
    return min(ct, clip_frames(name) / FPS - 1 / FPS)


def draw_rec_phone(c, t, name, ct, a=1.0, x=PH_X, y=PH_Y, flash=0.0, dim=0.0):
    bz = 15
    w, h = SCR_W + 2 * bz, SCR_H + 2 * bz
    x0, y0 = x - w / 2, y - h / 2
    blit(c, g.glow_disc(380, (90, 110, 255), 0.4), x, y, 1.0, 0.35 * a)
    g.rounded_rect(c, x0, y0, w, h, 54)
    g.set_rgb(c, (14, 16, 22), a)
    c.fill_preserve()
    gr = cairo.LinearGradient(x0, y0, x0 + w, y0 + h)
    gr.add_color_stop_rgba(0, *g.rgb((150, 160, 200), a))
    gr.add_color_stop_rgba(1, *g.rgb((70, 76, 100), a))
    c.set_source(gr)
    c.set_line_width(4)
    c.stroke()
    surf = clip_surface(name, ct)
    sx, sy = x - SCR_W / 2, y - SCR_H / 2
    c.save()
    g.rounded_rect(c, sx, sy, SCR_W, SCR_H, 40)
    c.clip()
    if surf is not None:
        c.set_source_surface(surf, sx, sy)
        c.paint_with_alpha(a)
    if flash > 0:
        g.set_rgb(c, WHITE, flash * a)
        c.paint()
    if dim > 0:
        g.set_rgb(c, (6, 8, 20), dim * a)
        c.paint()
    c.restore()


def highlight_box(c, x, y, w, h, t, t0, t1, color=GOLD):
    a = g.fade(t, t0, 0.25, t1, 0.25)
    if a <= 0:
        return
    pul = 1 + 0.03 * math.sin(t * 7)
    g.rounded_rect(c, x - w / 2 * pul, y - h / 2 * pul, w * pul, h * pul, 18)
    g.set_rgb(c, color, a)
    c.set_line_width(6)
    c.stroke()


def scr(px, py):
    """Point in the clip's own pixels (fraction of the screen) -> canvas coordinates."""
    return PH_X - SCR_W / 2 + px * SCR_W, PH_Y - SCR_H / 2 + py * SCR_H


# --------------------------------------------------------------------------------------------- scenes ---
FEED = [("fire", "#ChatGPTSkydive", "🔥 Trending"), ("laptop", "Voice తో computer!", "▶ 2.4K"),
        ("star-struck", "AI నడిపిస్తుంది", "❤️ 9.8K"), ("rocket", "ఈ వారం viral", "🔥 Hot")]


@lru_cache(maxsize=None)
def feed_post(k):
    ic, title, tag = FEED[k % len(FEED)]
    w, h = 700, 150

    def draw(c):
        g.rounded_rect(c, 0, 0, w, h, 30)
        g.set_rgb(c, (26, 30, 66), 0.95)
        c.fill_preserve()
        g.set_rgb(c, (80, 96, 170), 0.9)
        c.set_line_width(3)
        c.stroke()
        c.arc(75, h / 2, 46, 0, 2 * math.pi)
        c.set_source(gem_gradient(75, h / 2, 46))
        c.fill()
    im = g.surface_to_pil(g.from_cairo_drawing(w, h, draw))
    ii = g.surface_to_pil(icon(ic, 60))
    im.alpha_composite(ii, (75 - ii.width // 2, h // 2 - ii.height // 2))
    tt = g.text_pil(((title, WHITE),), 40, "x", 0, False)
    im.alpha_composite(tt, (150, 22))
    tg = g.text_pil(((tag, GOLD),), 30, "b", 0, False)
    im.alpha_composite(tg, (150, 84))
    return g.pil_to_surface(g.soft_shadow(im, 10, 0.5, 6))


def sc_viral(c, t):
    a0 = 0.0
    sky = T.skydive - B
    # trending feed scrolling up
    fa = 1 - g.fade(t, sky, 0.3)
    for k in range(6):
        y = 1260 - ((t - a0) * 170 + k * 190) % 1140 + 0 * k
        if 700 < y < 1330:
            edge = min(1.0, (y - 700) / 120, (1330 - y) / 120)
            st = ap(t, a0 + 0.08 * k, 0.4)
            if st:
                blit(c, feed_post(k), 540, y, st[0], st[1] * edge * fa)
    for k in range(7):               # hearts floating up
        ph = ((t * 0.55 + k * 0.143) % 1.0)
        x = 880 + 70 * math.sin(k * 2.1 + t * 1.5)
        y = 1250 - ph * 620
        blit(c, g.icon_shadow("red-heart", 54, 6, 0.4), x, y, 0.7 + 0.3 * ph, (1 - ph) * fa * 0.9)
    st = ap(t, T.viral - B + 0.05, 0.4)
    if st:
        title_fit(c, "ఈ వారం", 540, 420, (st[0], st[1] * fa), 76, WHITE)
    st = ap(t, T.masthu, 0.45)
    if st:
        blit(c, g.icon_shadow("fire", 120, 8, 0.4), 250, 560 + bob(t, 6, 5), st[0], st[1] * fa)
        blit(c, g.icon_shadow("fire", 120, 8, 0.4), 830, 560 + bob(t, 6, 5, 1.5), st[0], st[1] * fa)
        title_fit(c, "VIRAL!", 540, 560, (st[0], st[1] * fa), 130, GOLD)
    # ChatGPT Skydive: parachute drops, rays, title slam
    if t >= sky:
        u = clamp((t - sky) / 0.7)
        y = lerp(-120, 760, ease_out(u))
        rays(c, 540, 860, 640, t, GOLD, 0.28 * g.fade(t, sky + 0.3, 0.3))
        blit(c, g.icon_shadow("parachute", 300, 10, 0.5), 540 + 40 * math.sin(t * 2.5), y,
             1.0, 1.0, 0.12 * math.sin(t * 2.5))
        st = ap(t, T.skydive + 0.05, 0.45)
        if st:
            title_fit(c, "ChatGPT Skydive!", 540, 1070, st, 104, WHITE)
        st = ap(t, T.skydive + 0.35, 0.4)
        if st:
            blit_st(c, tpill("🔥 ఈ వారం internet లో viral", 38, WHITE, border=CORAL), 540, 1200, st)


LAP = (540.0, 960.0, 720.0)
TILES = ["clapper-board", "envelope-with-arrow", "shopping-cart", "page-facing-up", "artist-palette", "video-game"]


def lap_tiles(ix, iy, iw, ih):
    out = []
    tw, th = iw / 3.6, ih / 3.0
    for k in range(6):
        col, row = k % 3, k // 3
        x = ix + iw * (0.2 + 0.3 * col)
        y = iy + 60 + ih * (0.26 + 0.38 * row)
        out.append((x, y, tw, th))
    return out


def click_times():
    a, b = T.drives + 0.2, T.mouse + 0.9
    return [a + (b - a) * k / 5 for k in range(6)]


def lap_screen(t, mode):
    clicks = click_times()

    def scr_fn(c, ix, iy, iw, ih):
        g.rounded_rect(c, ix + 10, iy + 10, iw - 20, 36, 10)        # window bar
        g.set_rgb(c, SCREEN_L)
        c.fill()
        for k, col in enumerate(((255, 96, 90), (255, 190, 60), (60, 200, 90))):
            c.arc(ix + 32 + 22 * k, iy + 28, 7, 0, 2 * math.pi)
            g.set_rgb(c, col)
            c.fill()
        tiles = lap_tiles(ix, iy, iw, ih)
        for k, (x, y, tw, th) in enumerate(tiles):
            done = mode == "auto" and t >= clicks[k] + 0.1
            g.rounded_rect(c, x - tw / 2, y - th / 2, tw, th, 16)
            g.set_rgb(c, (54, 78, 140) if not done else (30, 110, 90))
            c.fill()
            blit(c, icon(TILES[k], int(th * 0.55)), x, y - 6)
            if done:
                c.arc(x + tw / 2 - 18, y - th / 2 + 18, 16, 0, 2 * math.pi)
                g.set_rgb(c, TEAL)
                c.fill()
                g.draw_check(c, x + tw / 2 - 18, y - th / 2 + 18, 18, NAVY, clamp((t - clicks[k] - 0.1) / 0.25), 4)
        if mode == "auto" and t >= T.drives - B:
            pts = [(ix + iw * 0.5, iy + ih * 0.95)] + [(x + 6, y + 4) for x, y, _, _ in tiles]
            ts = [T.drives - B] + clicks
            if t >= ts[-1]:
                px, py = pts[-1]
            else:
                for k in range(len(ts) - 1):
                    if ts[k] <= t < ts[k + 1]:
                        u = ease(clamp((t - ts[k]) / max(0.2, (ts[k + 1] - ts[k]) * 0.8)))
                        px = lerp(pts[k][0], pts[k + 1][0], u)
                        py = lerp(pts[k][1], pts[k + 1][1], u) - 40 * math.sin(math.pi * u)
                        break
            for k, tc in enumerate(clicks):
                ripple(c, pts[k + 1][0], pts[k + 1][1], t, tc)
            press = any(0 <= t - tc < 0.12 for tc in clicks)
            cursor(c, px, py, 1.4 * (0.85 if press else 1.0))
        if mode == "locked":
            g.set_rgb(c, (6, 8, 20), 0.55 * g.fade(t, T.pro - B, 0.3))
            c.paint()
    return scr_fn


def sc_laptop(c, t):
    cx, cy, lw = LAP
    st = ap(t, T.mouth - B, 0.45)
    if not st:
        return
    c.save()
    c.translate(cx, cy)
    c.scale(st[0], st[0])
    c.translate(-cx, -cy)
    draw_laptop(c, cx, cy, lw, st[1], lap_screen(t, "auto"))
    c.restore()
    # voice -> laptop
    st = ap(t, T.mouth, 0.4, T.drives - 0.05)
    if st:
        blit_st(c, tpill("🗣️ నోటితో చెప్తే చాలు", 44, WHITE, border=TEAL), 540, TITLE_Y, st)
        sound_waves(c, 540, TITLE_Y + 58, t, T.mouth, math.pi / 2, 3, TEAL)
    st = ap(t, T.drives, 0.4, T.done - 0.05)
    if st:
        blit_st(c, tpill("🤖 computer ని అదే నడిపిస్తుంది", 42, WHITE, border=VIOLET), 540, TITLE_Y, st)
    st = ap(t, T.mouse, 0.4)
    if st:
        mx, my = 860.0, 1245.0
        icon_at(c, "computer-mouse", mx, my, 130, st)
        if t > T.mouse + 0.2:
            g.draw_cross(c, mx, my, 120, CORAL, clamp((t - T.mouse - 0.2) / 0.3), 14)
        blit_st(c, tpill("Mouse ముట్టకుండానే", 40, WHITE, border=CORAL), 560, 1245, st)
    st = ap(t, T.done, 0.4)
    if st:
        title_fit(c, "పనులన్నీ అయిపోతాయి! ✅", 540, TITLE_Y, st, 78, GOLD)


def sc_catch(c, t):
    cx, cy, lw = LAP
    dim = g.fade(t, T.but - B, 0.4)
    draw_laptop(c, cx, cy, lw, 1.0, lap_screen(t, "locked"))
    g.set_rgb(c, (4, 6, 16), 0.35 * dim)
    c.rectangle(0, 500, W, 900)
    c.fill()
    st = ap(t, T.but, 0.4, T.pro - 0.05)
    if st:
        title_fit(c, "కానీ... ✋", 540, TITLE_Y, st, 96, WHITE)
    stamp(c, "ఒక CATCH ఉంది!", 540, 900, t, T.catch, CORAL, 84, -0.1, T.pro - 0.05)
    if t >= T.pro - B:
        u = clamp((t - (T.pro - B)) / 0.35)
        y = lerp(560, 880, ease(u) ** 2)
        blit(c, g.icon_shadow("locked", 230, 10, 0.5), cx, y, 1.0 + 0.15 * clamp(1 - (t - T.pro - 0.2) / 0.2), 1.0)
        st = ap(t, T.pro, 0.4)
        if st:
            blit_st(c, tpill("ChatGPT Pro plan ఉంటేనే 🔒", 46, WHITE, border=GOLD), 540, TITLE_Y, st)
        st = ap(t, T.pro + 0.5, 0.4)
        if st:
            blit_st(c, tpill("💻 Mac లో మాత్రమే", 36, WHITE, fill=(30, 26, 50), border=SOFT), 560, 1250, st)


def sc_price(c, t):
    a = T.price - B
    sw = 0.08 * math.exp(-(t - a) * 1.4) * math.sin((t - a) * 6.0)
    u = ease_out(clamp((t - T.ten - 0.1) / 0.8))
    val = int(round(10000 * u / 100.0)) * 100
    amt = f"₹{val:,}" + ("+" if u >= 1 else "")
    drop = ease_out(clamp((t - a) / 0.45))
    rays(c, 540, 900, 620, t, GOLD, 0.22 * g.fade(t, T.ten + 0.9, 0.3))
    price_tag(c, 540, lerp(420, 690, drop), 620, 360, amt, 1.0, sw)
    st = ap(t, T.ten + 0.9, 0.4)
    if st:
        icon_at(c, "face-screaming-in-fear", 880, 690 + bob(t, 6, 4), 150, st, 0.1)
        for k in range(4):
            ph = ((t - T.ten - 0.9) * 0.6 + k * 0.25) % 1.0
            blit(c, g.icon_shadow("money-with-wings", 90, 6, 0.4), 180 + 230 * k, 1240 - ph * 560, 1.0,
                 st[1] * (1 - ph) * 0.9, 0.2 * math.sin(k + t))
    st = ap(t, T.ten + 1.1, 0.4)
    if st:
        blit_st(c, tpill("నెలకు 10 వేల పైనే! 😱", 46, WHITE, border=CORAL), 600, 1215, st)
    footer(c, "ChatGPT Pro, India: ₹10,699 or ₹19,900 a month (incl. GST)", t, T.ten + 0.6, T.tension - B)


def phone_screen_gemini(t, glow_k=1.0, listen=False):
    def fn(c, ix, iy, iw, ih):
        cx, cy = ix + iw / 2, iy + ih * 0.42
        r = iw * 0.26 * (1 + 0.05 * math.sin(t * 3))
        if listen:
            for k in range(3):
                ph = (t * 0.8 + k / 3) % 1.0
                c.arc(cx, cy, r * (1.2 + 1.4 * ph), 0, 2 * math.pi)
                g.set_rgb(c, VIOLET, 0.5 * (1 - ph))
                c.set_line_width(4)
                c.stroke()
        sparkle(c, cx, cy, r, 1.0, 0.0, True)
        spr = text((("Gemini Live", WHITE),), 34, "x", 0, False)
        blit(c, spr, cx, iy + ih * 0.7, min(1.0, iw * 0.86 / spr.get_width()))
        for k in range(14):                # listening bar
            hh = 8 + (30 * abs(math.sin(t * 6 + k * 0.7)) if listen else 4)
            g.rounded_rect(c, ix + iw * 0.18 + k * iw * 0.047, iy + ih * 0.85 - hh / 2, 8, hh, 4)
            c.set_source(gem_gradient(cx, iy + ih * 0.85, iw * 0.4))
            c.fill()
    return fn


TASKS4 = [("speech-balloon", 235, 790), ("world-map", 845, 790), ("gear", 235, 1110), ("open-file-folder", 845, 1110)]


def sc_android(c, t):
    cx, cy, ph = 540.0, 965.0, 540.0
    st = ap(t, T.tension - B, 0.45)
    if not st:
        return
    c.save()
    c.translate(cx, cy)
    c.scale(st[0], st[0])
    c.translate(-cx, -cy)
    blit(c, g.glow_disc(330, VIOLET, 0.45), cx, cy, 1.0, 0.6)
    draw_phone(c, cx, cy, ph, st[1], phone_screen_gemini(t, 1.0, t >= T.listen - B))
    c.restore()
    st = ap(t, T.tension, 0.4, T.android - 0.05)
    if st:
        title_fit(c, "Tension వద్దు! 😎", 540, TITLE_Y, st, 96, GOLD)
    st = ap(t, T.android, 0.4, T.tried - 0.05)
    if st:
        blit_st(c, tpill("📱 మన Android phone లో Gemini Live", 44, WHITE, border=VIOLET), 540, TITLE_Y, st)
    if t >= T.listen - B:
        icon_at(c, "speaking-head", 175, 950, 130, ap(t, T.listen - B, 0.4, T.does))
        sound_waves(c, 275, 950, t, T.listen - B, 0.0, 3, TEAL, g.fade(t, T.listen - B, 0.3, T.does, 0.25))
        st = ap(t, T.listen, 0.4, T.does)
        if st:
            blit_st(c, tpill("🗣️ మాట వింటే చాలు", 42, WHITE, border=TEAL), 600, 1290, st)
    for k, (ic, x, y) in enumerate(TASKS4):
        t0 = T.does + 0.12 * k
        if t >= t0:
            u = ease_out(clamp((t - t0) / 0.45))
            px, py = lerp(cx, x, u), lerp(cy, y, u)
            c.arc(px, py, 82 * u, 0, 2 * math.pi)
            g.set_rgb(c, (24, 30, 70), 0.95)
            c.fill_preserve()
            c.set_source(gem_gradient(px, py, 82))
            c.set_line_width(5)
            c.stroke()
            blit(c, icon(ic, 92), px, py + bob(t, 4, 3, k), u)
            if t > t0 + 0.5:
                c.arc(px + 60, py - 56, 24, 0, 2 * math.pi)
                g.set_rgb(c, TEAL)
                c.fill()
                g.draw_check(c, px + 60, py - 56, 26, NAVY, clamp((t - t0 - 0.5) / 0.25), 6)
    st = ap(t, T.does, 0.4, T.tried - 0.05)
    if st:
        blit_st(c, tpill("పనులు చేసి పెడ్తుంది ✅", 42, WHITE, border=TEAL), 600, 1290, st)
    stamp(c, "నేను TRY చేసా!", 540, 965, t, T.tried, TEAL, 80, -0.08)
    st = ap(t, T.see, 0.4)
    if st:
        blit_st(c, tpill("మీరే చూడండి! 👇", 46, NAVY, fill=GOLD, border=None), 600, 1290, st)


# ---- screen-recording scenes (phone right, chat left) ----
WA_KEYS = lambda: [(T.wa - B, 0.0), (T.ready, 1.75), (T.ask, 3.15), (T.send_cmd + 0.1, 3.85), (T.gone, 4.5)]  # noqa
MAPS_KEYS = lambda: [(T.maps - B, 0.0), (T.maps_open, 1.62), (T.nav, 3.4)]  # noqa
SET_KEYS = lambda: [(T.settings - B, 0.0), (T.bt, 0.85), (T.dnd, 1.85), (T.takkuna - 0.1, 2.95)]  # noqa


def phone_in(t, a):
    """Phone slides in from the right at a scene start."""
    u = ease_out(clamp((t - a) / 0.45))
    return PH_X + (1 - u) * 420, clamp((t - a) / 0.2)


def sc_wa(c, t):
    a = T.wa - B
    x, al = phone_in(t, a)
    draw_rec_phone(c, t, "wa", clip_time(t, WA_KEYS(), "wa"), al, x)
    highlight_box(c, *scr(0.5, 0.52), SCR_W * 0.94, SCR_H * 0.30, t, T.ready + 0.1, T.ask + 0.8, GOLD)
    draw_bubble(c, "you", ("🗣️ \"తిన్నావా ఏం", "చేస్తున్నవ్\" అని", "message పెట్టు"), t, T.wa_msg - B, None, 650)
    draw_bubble(c, "ok", ("✅ తెలుగులోనే", "message రెడీ!"), t, T.ready, None, 818)
    draw_bubble(c, "ai", ("✨ పంపమంటారా?",), t, T.ask, None, 946, 38)
    st = ap(t, T.send_cmd, 0.35, T.gone)
    if st:
        draw_bubble(c, "you", ("🗣️ పంపించేసెయ్!",), t, T.send_cmd, T.gone, 1046, 38)
    if t >= T.gone:
        st = ap(t, T.gone, 0.4)
        blit_st(c, pill((("✅ వెళ్లిపోయింది!", NAVY),), 46, fill=TEAL, border=None, padx=30), LCOL + 20, 1046, st)
        u = clamp((t - T.gone) / 1.0)
        if u < 1:
            blit(c, g.icon_shadow("envelope-with-arrow", 120, 8, 0.4), lerp(PH_X, 1150, ease(u)),
                 lerp(900, 330, ease(u)), 1.0, 1 - u * u, -0.4)
    footer(c, "నా phone లో నా test · names, numbers blur చేశా", t, a + 0.6, T.maps - B)


def sc_maps(c, t):
    a = T.maps - B
    x, al = phone_in(t, a)
    draw_rec_phone(c, t, "maps", clip_time(t, MAPS_KEYS(), "maps"), al, x)
    draw_bubble(c, "you", ("🗣️ Maps లో", "route పెట్టు"), t, T.maps, None, 700, 38)
    draw_bubble(c, "ok", ("✅ Maps open",), t, T.maps_open, None, 870, 38)
    draw_bubble(c, "ok", ("✅ Navigation start",), t, T.nav, None, 990, 36)
    st = ap(t, T.nav + 0.6, 0.4)
    if st:
        icon_at(c, "oncoming-automobile", LCOL, 1110 + bob(t, 5, 4), 110, st)
    highlight_box(c, *scr(0.5, 0.09), SCR_W * 0.95, SCR_H * 0.12, t, T.nav + 0.4, T.settings - B, TEAL)
    footer(c, "నా test · location blur చేశా", t, a + 0.6, T.settings - B)


SET_TILES = [("wifi", "wifi"), ("bt", "bt"), ("flash", "flash"), ("dnd", "dnd"), ("plane", "airplane")]


def sc_settings(c, t):
    a = T.settings - B
    x, al = phone_in(t, a)
    ct = clip_time(t, SET_KEYS(), "settings")
    draw_rec_phone(c, t, "settings", ct, al, x, flash=0.5 * clamp(1 - abs(t - T.takkuna - 0.05) / 0.12))
    st = ap(t, T.settings, 0.4)
    if st:
        blit_st(c, tpill("⚙️ Settings, మాటతోనే!", 40, WHITE, border=VIOLET), LCOL, 590, st)
    tw, th = 236, 104
    pos = [(LCOL - 124, 706), (LCOL + 124, 706), (LCOL - 124, 822), (LCOL + 124, 822), (LCOL, 938)]
    for k, (kind, cue) in enumerate(SET_TILES):
        st = ap(t, a + 0.3 + 0.06 * k, 0.4)
        if not st:
            continue
        on = t >= T[cue]
        pulse = clamp((t - T[cue]) / 0.4) if on and t - T[cue] < 0.4 else 0.0
        c.save()
        px, py = pos[k]
        c.translate(px, py)
        c.scale(st[0], st[0])
        c.translate(-px, -py)
        qs_tile(c, px, py, tw, th, kind, on, st[1], pulse)
        c.restore()
    draw_bubble(c, "you", ("🗣️ \"Flashlight on చెయ్\"",), t, T.flash_cmd, None, 1050, 34)
    if t >= T.takkuna - B:
        st = ap(t, T.takkuna - 0.05, 0.4)
        rays(c, *scr(0.5, 0.42), 360, t, GOLD, 0.3 * g.fade(t, T.takkuna, 0.2, T.fav - B, 0.3))
        blit_st(c, big_title("టక్కున ON! ⚡", 84, GOLD), x, 560, st)
    footer(c, "Wi-Fi, airplane mode కూడా: Google help page ప్రకారం", t, T.airplane, T.fav - B)


ASK_SEGS = lambda: [  # noqa: E731  (clip, from, to, keys)
    ("docs", T.fav - B, T.not_now - 0.45, [(T.fav - B, 0.0), (T.drive + 0.6, 1.9)]),
    ("drive", T.not_now - 0.45, T.msg_ask - B, [(T.not_now - 0.45, 0.25), (T.not_now + 0.05, 0.75), (T.sure, 3.65)]),
    ("sendask", T.msg_ask - B, 1e9, [(T.msg_ask - B, 0.3), (T.decision, 4.3)]),
]


def sc_asks(c, t):
    a = T.fav - B
    x, al = phone_in(t, a)
    for name, s0, s1, keys in ASK_SEGS():
        if s0 <= t < s1:
            fl = clamp(1 - (t - s0) / 0.18) if s0 > a + 0.1 else 0.0
            dim = 0.55 * g.fade(t, T.decision, 0.3)
            draw_rec_phone(c, t, name, clip_time(t, keys, name), al, x, flash=0.7 * fl, dim=dim)
            if name == "drive":
                highlight_box(c, *scr(0.5, 0.52), SCR_W * 0.94, SCR_H * 0.34, t, T.sure - 0.1, T.msg_ask - B)
            if name == "sendask":
                highlight_box(c, *scr(0.5, 0.36), SCR_W * 0.94, SCR_H * 0.10, t, T.msg_ask + 0.2, T.decision)
    st = ap(t, T.fav, 0.4, T.drive - 0.05)
    if st:
        icon_at(c, "red-heart", LCOL, 720 + bob(t, 5, 4), 130, st)
        blit_st(c, tpill("నాకు బాగా నచ్చింది!", 44, WHITE, border=PINK), LCOL, 860, st)
    draw_bubble(c, "you", ("🗣️ Drive లో file", "వెతికి delete చెయ్"), t, T.drive, T.msg_ask - B, 700)
    st = ap(t, T.not_now, 0.4, T.msg_ask - B)
    if st:
        blit_st(c, tpill("🛑 వెంటనే delete చేయలే", 36, WHITE, fill=(50, 20, 24), border=CORAL), LCOL, 860, st)
    if t >= T.sure - B:
        st = ap(t, T.sure, 0.45, T.msg_ask - B)
        if st:
            blit_st(c, bubble("ai", ("✨ \"పక్కా నా?\" 🤔",), 50), LCOL, 1020, st)
    draw_bubble(c, "ai", ("✨ Message పంపే", "ముందు కూడా అడుగుతుంది"), t, T.msg_ask, T.decision - 0.05, 760)
    st = ap(t, T.msg_ask + 0.4, 0.4, T.decision - 0.05)
    if st:
        icon_at(c, "raised-hand", LCOL, 960 + bob(t, 5, 4), 120, st)
    if t >= T.decision - B:
        st = ap(t, T.decision, 0.45)
        rays(c, LCOL, 900, 420, t, GOLD, 0.25 * st[1] if st else 0)
        if st:
            icon_at(c, "thumbs-up", LCOL, 760 + bob(t, 6, 4), 160, st)
            blit_st(c, big_title("Final decision", 70, WHITE), LCOL, 930, st)
            blit_st(c, big_title("మనదే! 👍", 92, GOLD), LCOL, 1040, st)
    footer(c, "నా test · file పేర్లు blur చేశా", t, a + 0.6, T.cmp - B)


def sc_compare(c, t):
    a = T.cmp - B
    # left: Skydive (Mac + price)
    st = ap(t, a + 0.05, 0.45)
    if st:
        c.save()
        c.translate(290, 850)
        c.scale(st[0], st[0])
        c.translate(-290, -850)
        g.rounded_rect(c, 40, 590, 500, 520, 36)
        g.set_rgb(c, (40, 22, 30), 0.8 * st[1])
        c.fill_preserve()
        g.set_rgb(c, CORAL, 0.8 * st[1])
        c.set_line_width(4)
        c.stroke()
        blit(c, text((("ChatGPT Skydive", WHITE),), 40, "x"), 290, 642, 1.0, st[1])
        draw_laptop(c, 290, 820, 370, st[1], lap_screen(t, "locked"))
        blit(c, g.icon_shadow("locked", 110, 6, 0.4), 290, 812, 1.0, st[1])
        blit(c, tpill("💻 Mac + ₹10,000/నెల", 34, WHITE, fill=(60, 24, 30), border=CORAL), 290, 1046, 1.0, st[1])
        c.restore()
    # VS
    st = ap(t, T.pocket - 0.3, 0.4)
    if st:
        c.arc(540, 850, 58 * st[0], 0, 2 * math.pi)
        g.set_rgb(c, GOLD, st[1])
        c.fill()
        blit(c, text((("VS", NAVY),), 52, "k", 0, False), 540, 852, st[0], st[1])
    # right: Gemini on the Android phone in your pocket
    st = ap(t, T.pocket, 0.45)
    if st:
        win = g.fade(t, T.telugu, 0.4)
        c.save()
        c.translate(800, 850)
        c.scale(st[0], st[0])
        c.translate(-800, -850)
        glow(c, 800, 850, 330, TEAL, 0.6 * win)
        g.rounded_rect(c, 560, 590, 480, 520, 36)
        g.set_rgb(c, (14, 40, 40), 0.85 * st[1])
        c.fill_preserve()
        g.set_rgb(c, TEAL, st[1])
        c.set_line_width(4 + 3 * win)
        c.stroke()
        blit(c, text((("Gemini Live ✨", WHITE),), 40, "x"), 800, 642, 1.0, st[1])
        draw_phone(c, 800, 830, 290, st[1], phone_screen_gemini(t, 1.0, True))
        blit(c, tpill("📱 మన జేబులోనే", 34, WHITE, fill=(16, 50, 44), border=TEAL), 800, 1046, 1.0, st[1])
        c.restore()
    st = ap(t, T.telugu, 0.45)
    if st:
        blit_st(c, pill((("మన తెలుగులోనే! ✅", NAVY),), 52, fill=TEAL, border=None, padx=40), 650, 1272, st)
        if t - T.telugu < 1.2:
            for k in range(10):
                ang = 2 * math.pi * k / 10
                r = 60 + 260 * ease_out(clamp((t - T.telugu) / 0.9))
                blit(c, g.soft_dot(6, GOLD), 800 + r * math.cos(ang), 850 + r * math.sin(ang), 1.0,
                     1 - clamp((t - T.telugu) / 1.2))


# ---- warning ----
ACCESS = [("speech-balloon", "Messages"), ("file-folder", "Files"), ("gear", "Apps")]


def access_t(k):
    return (T.access, T.files, T.apps)[k]


def sc_access(c, t):
    a = T.handover - B
    ph = (300.0, 930.0)
    rb = (800.0, 930.0)
    st = ap(t, a + 0.05, 0.45)
    if not st:
        return

    def apps(c, ix, iy, iw, ih):
        for k, (ic, lab) in enumerate(ACCESS):
            t0 = access_t(k)
            if t >= t0 + 0.2:
                continue
            y = iy + ih * (0.22 + 0.26 * k)
            g.rounded_rect(c, ix + 18, y - 44, iw - 36, 88, 20)
            g.set_rgb(c, SCREEN_L)
            c.fill()
            blit(c, icon(ic, 56), ix + 64, y)
            spr = text(((lab, WHITE),), 28, "b", 0, False)
            blit(c, spr, ix + 104 + spr.get_width() / 2, y)
    draw_phone(c, ph[0], ph[1], 500, st[1], apps)
    blit(c, g.glow_disc(200, VIOLET, 0.45), rb[0], rb[1], 1.0, 0.6 * st[1])
    icon_at(c, "robot", rb[0], rb[1] + bob(t, 6, 2.5), 230, st)
    sparkle(c, rb[0] + 110, rb[1] - 120, 38, st[1], t * 0.6, False)
    st2 = ap(t, T.handover, 0.4, T.hand - 0.05)
    if st2:
        blit_st(c, tpill("🤖 AI కి పనులు అప్పజెప్తే...", 44, WHITE, border=AMBER), 540, TITLE_Y, st2)
    for k, (ic, lab) in enumerate(ACCESS):
        t0 = access_t(k)
        if t >= t0:
            u = clamp((t - t0) / 0.7)
            x = lerp(ph[0] + 20, rb[0] - 60 + 60 * k, ease(u))
            y = lerp(ph[1] - 140 + 140 * k, rb[1] + 150, ease(u)) - 180 * math.sin(math.pi * u)
            blit(c, g.icon_shadow(ic, 96, 6, 0.4), x, y, 1.0, 1.0)
    st2 = ap(t, T.hand, 0.4)
    if st2:
        blit_st(c, tpill("🔑 దాని చేతికి ఇచ్చినట్టే!", 46, WHITE, border=AMBER), 540, TITLE_Y, st2)
    st2 = ap(t, T.access + 0.1, 0.4)
    if st2:
        blit_st(c, tpill("Messages · Files · Apps", 36, (255, 236, 200), fill=(54, 34, 8), border=AMBER), 600, 1270,
                st2)


def sc_allow(c, t):
    a = T.unfamiliar - B
    st = ap(t, a + 0.05, 0.45)
    if not st:
        return
    cx, cy = 540.0, 920.0
    c.save()
    c.translate(cx, cy)
    c.scale(st[0], st[0])
    c.translate(-cx, -cy)
    bx, by = allow_dialog(c, cx, cy, st[1])
    c.restore()
    st2 = ap(t, T.unfamiliar, 0.4, T.unsure - 0.05)
    if st2:
        blit_st(c, tpill("ఇవి అంత అలవాటు లేదా? 🤔", 44, WHITE, border=AMBER), 540, TITLE_Y, st2)
    st2 = ap(t, T.unsure, 0.4, T.allow - 0.05)
    if st2:
        blit_st(c, tpill("ఏం చేస్తుందో అర్థం కాలేదా? 🤔", 42, WHITE, border=AMBER), 540, TITLE_Y, st2)
    # the finger hovers over Allow, unsure, and never taps
    if t < T.allow + 0.2:
        hx = bx + 30 + 20 * math.sin(t * 2.2)
        hy = by + 120 + 14 * math.sin(t * 3.1)
        icon_at(c, "index-pointing-up", hx, hy, 130, ap(t, a + 0.4, 0.4, T.allow + 0.2), -0.15)
    if t >= T.allow - B:
        u = clamp((t - (T.allow - B)) / 0.3)
        g.draw_cross(c, bx, by, 150, CORAL, u, 18)
        st2 = ap(t, T.allow, 0.4)
        if st2:
            st2 = ap(t, T.allow, 0.4, T.no_ai - 0.05)
            if st2:
                blit_st(c, pill((("✋ \"Allow\" నొక్కకండి!", WHITE),), 52, fill=(150, 36, 36), border=None, padx=36),
                        600, 1185, st2)
    st2 = ap(t, T.no_ai, 0.4)
    if st2:
        blit_st(c, pill((("AI ని వాడకండి! 🙅", WHITE),), 52, fill=(150, 36, 36), border=None, padx=36), 600, 1185,
                st2)


NEVER = [("bank", "Bank apps", "bank"), ("input-numbers", "OTP", "otp"), ("credit-card", "Payments", "pay")]


def sc_never(c, t):
    a = T.bank - B
    for k, (ic, lab, cue) in enumerate(NEVER):
        x = 200 + 340 * k
        y = 860.0
        st = ap(t, a + 0.08 * k, 0.4)
        if not st:
            continue
        c.save()
        c.translate(x, y)
        c.scale(st[0], st[0])
        c.translate(-x, -y)
        g.rounded_rect(c, x - 150, y - 170, 300, 340, 34)
        g.set_rgb(c, (40, 26, 22), 0.9 * st[1])
        c.fill_preserve()
        g.set_rgb(c, (150, 110, 80), st[1])
        c.set_line_width(3)
        c.stroke()
        blit(c, g.icon_shadow(ic, 140, 8, 0.4), x, y - 40, 1.0, st[1])
        blit(c, text(((lab, WHITE),), 38, "x"), x, y + 100, 1.0, st[1])
        c.restore()
        if t >= T[cue]:
            u = clamp((t - T[cue]) / 0.22)
            blit(c, g.icon_shadow("no-entry", 120, 8, 0.5), x + 95, y - 130, lerp(2.0, 1.0, ease_out(u)),
                 clamp(u * 1.6))
    stamp(c, "అస్సలు వద్దు! 🚫", 610, 1170, t, T.never, CORAL, 86, -0.06)
    st = ap(t, T.bank - B + 0.1, 0.4)
    if st:
        blit_st(c, tpill("ఈ చోట్ల AI కి పని ఇవ్వకండి", 42, WHITE, border=CORAL), 540, TITLE_Y, st)


SCENES = dict(viral=sc_viral, laptop=sc_laptop, catch=sc_catch, price=sc_price, android=sc_android, wa=sc_wa,
              maps=sc_maps, settings=sc_settings, asks=sc_asks, compare=sc_compare, access=sc_access,
              allow=sc_allow, never=sc_never)
WARN_SCENES = {"access", "allow", "never"}


# ---------------------------------------------------------------------------------- avatar shots: overlays ---
def ov_price(c, t):
    st = ap(t, T.price_q, 0.4)
    if st:
        title_fit(c, "ఆ plan ధర ఎంతో తెలుసా? 🤔", 540, 1180, st, 84, GOLD)


def ov_warn(c, t):
    st = ap(t, T.warn, 0.4)
    if st:
        blit_st(c, pill((("⚠️ ఒక్క మాట", NAVY),), 60, fill=AMBER, border=None, padx=40), 540, 1120, st)
    st = ap(t, T.listen2, 0.4)
    if st:
        title_fit(c, "జాగ్రత్తగా వినండి 👂", 540, 1250, st, 84, WHITE)


CLOSE_PILLS = [("💬 WhatsApp message", 0, 760), ("🗺️ Maps route", 1, 730), ("🔦 Flashlight", 0, 850),
               ("📶 Bluetooth", 1, 820), ("📁 Drive file", 0, 940), ("🌙 Do Not Disturb", 1, 910)]


@lru_cache(maxsize=None)
def close_pill(s):
    return pill(((s, NAVY),), 30, fill=(250, 250, 255), border=None, padx=18, pady=9)


def ov_close(c, t):
    for k, (s, side, y) in enumerate(CLOSE_PILLS):
        st = ap(t, T.which + 0.1 + 0.2 * k, 0.4, EC_START)
        if st:
            spr = close_pill(s)
            x = 12 + spr.get_width() / 2 if side == 0 else W - 12 - spr.get_width() / 2
            blit(c, spr, x, y + bob(t, 4, 2, k), st[0], st[1])
    st = ap(t, T.which, 0.4, T.first - 0.05)
    if st:
        title_fit(c, "ఏ పని నచ్చింది? 🤔", 540, 1190, st, 92, GOLD)
    st = ap(t, T.first, 0.4, T.comments - 0.05)
    if st:
        title_fit(c, "Gemini Live కి ఫస్ట్ task? ✨", 540, 1190, st, 84, GOLD)
    st = ap(t, T.comments, 0.4, EC_START)
    if st:
        blit_st(c, pill((("💬 Comments లో రాయండి! 👇", NAVY),), 48, fill=GOLD, border=None, padx=36), 540, 1190, st)
    st = ap(t, T.follow, 0.4, EC_START)
    if st:
        blit_st(c, tpill("🔔 ఇలాంటి tech updates కోసం", 36, WHITE, border=VIOLET), 540, 1300, st)


SHOTS = [
    ("scene", 0.0, T.mouth - B, "viral"),
    ("scene", T.mouth - B, T.but - B, "laptop"),
    ("scene", T.but - B, T.price_q - B, "catch"),
    ("avatar", T.price_q - B, T.price - B, dict(z=(1.0, 1.06), ov=ov_price)),
    ("scene", T.price - B, T.tension - B, "price"),
    ("scene", T.tension - B, T.wa - B, "android"),
    ("scene", T.wa - B, T.maps - B, "wa"),
    ("scene", T.maps - B, T.settings - B, "maps"),
    ("scene", T.settings - B, T.fav - B, "settings"),
    ("scene", T.fav - B, T.cmp - B, "asks"),
    ("scene", T.cmp - B, T.warn - B, "compare"),
    ("avatar", T.warn - B, T.handover - B, dict(z=(1.0, 1.08), ov=ov_warn)),
    ("scene", T.handover - B, T.unfamiliar - B, "access"),
    ("scene", T.unfamiliar - B, T.bank - B, "allow"),
    ("scene", T.bank - B, T.which - B, "never"),
    ("avatar", T.which - B, OUT_TOTAL, dict(z=(1.0, 1.08), ov=ov_close)),
]

# section header chips (badge: a number or an icon name, title, from, to)
HEADERS = [
    ("fire", "ఈ వారం viral", 0.25, T.mouth - B - 0.05),
    ("laptop", "ChatGPT Skydive", T.mouth, T.but - B - 0.05),
    ("warning", "ఒక catch ఉంది", T.catch, T.price_q - B - 0.05),
    ("money-with-wings", "Pro plan ధర", T.price, T.tension - B - 0.05),
    ("sparkles", "Android లో Gemini Live", T.android, T.wa - B - 0.05),
    (1, "WhatsApp message", T.wa, T.maps - B - 0.05),
    (2, "Maps navigation", T.maps, T.settings - B - 0.05),
    (3, "Settings", T.settings, T.fav - B - 0.05),
    (4, "అడిగాకే చేస్తుంది", T.drive, T.cmp - B - 0.05),
    ("high-voltage", "Skydive vs Gemini Live", T.cmp, T.warn - B - 0.05),
    ("warning", "జాగ్రత్త", T.handover - B + 0.1, T.which - B - 0.05),
]


def _ln(*parts):
    return tuple(parts)


# the creator's English cards (doc "Gemini Live reel: HeyGen script"); "col" cards sit in the chat column
CARDS = [
    ((_ln(("ChatGPT Skydive:", GOLD)), _ln(("you talk, it uses your computer", WHITE))), T.drives, T.but - B, "top"),
    ((_ln(("Mac only · ChatGPT Pro · ", WHITE), ("₹10,000+ a month", GOLD)),), T.ten + 0.4, T.tension - B, "top"),
    ((_ln(("Gemini Live on Android:", GOLD)), _ln(("you say it, it does it", WHITE))), T.does, T.wa - B, "top"),
    ((_ln(("WhatsApp message,", WHITE)), _ln(("asked in Telugu", GOLD))), T.wa + 0.3, T.maps - B, "col"),
    ((_ln(("Maps navigation,", WHITE)), _ln(("started by voice", GOLD))), T.maps + 0.3, T.settings - B, "col"),
    ((_ln(("Wi-Fi · Bluetooth · Flashlight", WHITE)), _ln(("DND by voice", GOLD))), T.settings + 0.3, T.fav - B,
     "col"),
    ((_ln(("It asks before it", WHITE)), _ln(("deletes or sends", GOLD))), T.sure + 0.3, T.cmp - B, "col"),
    ((_ln(("Skydive: Mac + ₹10,000 a month", WHITE)), _ln(("Gemini Live: your Android phone", TEAL))), T.pocket + 0.4,
     T.warn - B, "top"),
    ((_ln(("Not sure what it will do?", WHITE)), _ln(("Don't tap Allow", AMBER))), T.allow + 0.3, T.bank - B, "top"),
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
def header_sprite(n, title, warn=False):
    b = g.surface_to_pil(g.num_badge(n, 70, GOLD)) if isinstance(n, int) else icon_badge(n, 74)
    p = g.surface_to_pil(pill(((title, WHITE),), 42, fill=(40, 26, 8) if warn else (20, 24, 56),
                              border=AMBER if warn else GOLD, bw=3, padx=34, pady=12))
    off = b.width // 2 - 40
    im = Image.new("RGBA", (off + p.width, max(b.height, p.height)), (0, 0, 0, 0))
    im.alpha_composite(p, (off, (im.height - p.height) // 2))
    im.alpha_composite(b, (0, (im.height - b.height) // 2))
    return g.pil_to_surface(im)


def draw_header(c, t):
    for n, title, a, b in HEADERS:
        st = ap(t, a, 0.4, b)
        if st:
            spr = header_sprite(n, title, title == "జాగ్రత్త")
            blit(c, spr, 560, HEADER_Y, st[0], st[1])


def draw_cards(c, t):
    for lines, a, b, where in CARDS:
        st = ap(t, a, 0.4, b)
        if not st:
            continue
        if where == "top":
            spr = card(lines, size=40, pad=24, gap=6)
            cy = max(CARD_Y, CARD_TOP + spr.get_height() / 2)
            blit(c, spr, 560, cy + 40 * (1 - st[0]), 1.0, st[1])
        else:
            spr = card(lines, size=34, pad=20, gap=4)
            k = min(1.0, (LCOL_W + 40) / spr.get_width())
            blit(c, spr, LCOL, 445 + 40 * (1 - st[0]), k, st[1])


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
        c.set_source(gem_gradient(px, py, rad + 5, (ue - 0.4) / 0.6))
        c.set_line_width(10)
        c.stroke()


MORPH = 0.4


def compose(t, av, surf=None):
    s, c = surf if surf else g.new_surface(W, H)
    i, shot = shot_at(t)
    kind, a, b, spec = shot
    prev = SHOTS[i - 1] if i > 0 else None
    if kind == "scene":
        mode = "warn" if spec in WARN_SCENES else "main"
        draw_bg(c, t, mode)
        env = g.fade(t, a, 0.22) * (1 - clamp((t - (b - 0.18)) / 0.18) if i + 1 < len(SHOTS) else 1)
        if i == 0:
            env = 1 - clamp((t - (b - 0.18)) / 0.18)
        c.push_group()
        SCENES[spec](c, t)
        c.pop_group_to_source()
        c.paint_with_alpha(max(0.0, env))
        draw_header(c, t)
        draw_cards(c, t)
        u = clamp((t - a) / MORPH) if prev and prev[0] == "avatar" else 1.0
        draw_avatar(c, av, u, prev[3]["z"][1] if prev and prev[0] == "avatar" else 1.0)
    else:
        z0, z1 = spec["z"]
        z = lerp(z0, z1, ease((t - a) / max(0.1, b - a)))
        if prev and prev[0] == "scene" and t < a + MORPH:
            draw_bg(c, t, "warn" if prev[3] in WARN_SCENES else "main")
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
    for r in READERS.values():
        r.close()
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


def click():
    return mm.pop(dur=0.06, low=900.0, high=2400.0)


def zap(dur=0.35):
    n = int(dur * mm.SR)
    t = np.arange(n) / mm.SR
    f = 2400 * np.exp(-t * 9) + 300
    x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / mm.SR)) * np.exp(-t * 10) * 0.3
    x += mm.RNG.standard_normal(n) * np.exp(-t * 30) * 0.3
    x = x - mm.smooth(x, 6)
    return x / (np.max(np.abs(x)) + 1e-9) * 0.4


def music_bed(total):
    """Upbeat for the hook and the demos, a steady 'awareness' bed under the warning (crossfaded)."""
    n = int((total + 0.5) * mm.SR)
    up, aw = mm.music("upbeat", total + 0.5)[:n], mm.music("awareness", total + 0.5)[:n]
    up = np.pad(up, (0, n - len(up)))
    aw = np.pad(aw, (0, n - len(aw)))
    ts = np.arange(n) / mm.SR
    w = np.clip((ts - (T.warn - B - 0.6)) / 0.6, 0, 1) * np.clip(1 - (ts - (T.which - B - 0.3)) / 0.8, 0, 1)
    return up * (1 - w) + aw * w * 0.95


def music_and_sfx(total):
    music = mm.write_wav(TMP / "music.wav", music_bed(total))
    track = np.zeros(int((total + 0.5) * mm.SR))
    whoosh, riser, boom, chime, shimmer = mm.whoosh(), mm.riser(), mm.boom(), mm.chime(), mm.shimmer()
    pop1, pop2 = mm.pop(), mm.pop(dur=0.12, low=420.0, high=1300.0)
    ding = mm.pop(dur=0.3, low=900.0, high=2200.0)
    thud = mm.boom(0.45)
    soft = mm.pop(dur=0.14, low=200.0, high=500.0)

    def at(clip, t, gain):
        mm.place(track, clip, max(0.0, t), gain)
    for kind, a, _, _ in SHOTS[1:]:
        at(whoosh, a - 0.25, 0.8)
    for _, _, a, _ in HEADERS:
        at(pop1, a, 0.4)
    for _, a, b, _ in CARDS:
        at(pop2, a, 0.4)
    # hook
    for k in range(6):
        at(pop2, 0.08 * k, 0.15)
    at(pop1, T.viral, 0.4)
    at(boom, T.masthu - 0.05, 0.45)
    at(mm.whoosh(0.8), T.skydive - B - 0.2, 0.5)
    at(boom, T.skydive, 0.7)
    at(shimmer, T.skydive + 0.3, 0.4)
    # Skydive demo
    at(pop1, T.mouth, 0.4)
    at(pop1, T.drives, 0.4)
    for tc in click_times():
        at(click(), tc, 0.45)
        at(ding, tc + 0.12, 0.18)
    at(thud, T.mouse + 0.2, 0.4)
    at(shimmer, T.done, 0.35)
    # catch + price
    at(pop1, T.but, 0.4)
    at(thud, T.catch, 0.6)
    at(mm.boom(0.5), T.pro - B + 0.35, 0.55)
    at(riser, T.price - B - len(riser) / mm.SR, 0.45)
    at(boom, T.price - B + 0.4, 0.6)
    for k in range(12):
        at(tick(), T.ten + 0.1 + 0.07 * k, 0.2)
    at(ding, T.ten + 0.9, 0.45)
    at(pop2, T.ten + 1.1, 0.35)
    # Android
    at(pop1, T.tension, 0.45)
    at(shimmer, T.android, 0.35)
    for k in range(4):
        at(pop2, T.does + 0.12 * k, 0.35)
        at(ding, T.does + 0.12 * k + 0.5, 0.2)
    at(thud, T.tried, 0.45)
    at(pop1, T.see, 0.4)
    # WhatsApp
    for ts_ in (T.wa_msg - B, T.ready, T.ask, T.send_cmd):
        at(pop2, ts_, 0.4)
    at(ding, T.gone, 0.5)
    at(mm.whoosh(0.6), T.gone + 0.1, 0.35)
    # Maps
    for ts_ in (T.maps, T.maps_open, T.nav):
        at(pop2, ts_, 0.4)
    at(ding, T.nav + 0.6, 0.35)
    # Settings
    for _, cue in SET_TILES:
        at(click(), T[cue], 0.45)
    at(pop2, T.flash_cmd, 0.4)
    at(zap(), T.takkuna - 0.05, 0.55)
    at(shimmer, T.takkuna, 0.3)
    # asks before acting
    at(pop1, T.fav, 0.4)
    at(pop2, T.drive, 0.4)
    at(soft, T.not_now, 0.5)
    at(pop1, T.sure, 0.45)
    at(pop2, T.msg_ask, 0.4)
    at(boom, T.decision, 0.5)
    at(shimmer, T.decision + 0.2, 0.35)
    # compare
    at(pop1, T.cmp, 0.4)
    at(thud, T.pocket - 0.3, 0.4)
    at(pop1, T.pocket, 0.4)
    at(shimmer, T.telugu, 0.5)
    at(ding, T.telugu + 0.1, 0.4)
    # warning: calmer sounds
    at(soft, T.warn, 0.5)
    at(soft, T.listen2, 0.4)
    at(soft, T.handover, 0.4)
    for k in range(3):
        at(mm.whoosh(0.5), access_t(k), 0.25)
    at(soft, T.hand, 0.4)
    at(soft, T.unfamiliar, 0.4)
    at(soft, T.unsure, 0.4)
    at(thud, T.allow - B + 0.1, 0.55)
    at(soft, T.no_ai, 0.45)
    for _, _, cue in NEVER:
        at(thud, T[cue], 0.45)
    at(mm.boom(0.5), T.never, 0.55)
    # close
    for k in range(len(CLOSE_PILLS)):
        at(pop2, T.which + 0.1 + 0.2 * k, 0.25)
    at(pop1, T.which, 0.4)
    at(pop1, T.first, 0.4)
    at(pop1, T.comments, 0.4)
    at(pop2, T.follow, 0.35)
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
           f"[1:a]{fmt},atrim=0:{D},volume=-9.5dB,afade=t=in:d=1.0,afade=t=out:st={t1 - t0 - 1.5:.3f}:d=1.5[mu];"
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
    afc = f"[2:a]volume={gain:.2f}dB,alimiter=limit=0.85:level=disabled[a]"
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
        for r in READERS.values():
            r.close()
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
