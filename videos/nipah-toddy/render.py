#!/usr/bin/env python3
"""Render the Nipah + కల్లు reel ("కల్లు 2000 ఏళ్లు, గబ్బిలాలు 5 కోట్ల ఏళ్లు! Nipah ఇప్పుడే ఎందుకు?").

  python3 videos/nipah-toddy/render.py                  # -> out/nipah-toddy/final_youtube.mp4 + final_instagram.mp4
  python3 videos/nipah-toddy/render.py --still 21.5     # one layout test frame (output time), safe zones marked
  python3 videos/nipah-toddy/render.py --window 40 55   # picture + mix for a window only (preview_window.mp4)
  python3 videos/nipah-toddy/render.py --reuse          # keep the rendered picture; redo captions, audio, mix

A fully animated explainer: every line has its own drawn scene (gfx.py: cairo vector drawing, Noto emoji icons,
hand-drawn pot / palm / bamboo cover, Telangana and Southeast Asia maps) with the HeyGen avatar in a gold ring at the
bottom-left, full screen only for the questions to the viewer. Section header chips, the creator's English fact
cards, small source lines, corner badge, Telugu captions (Ramabhadra), original "awareness" music ducked under the
voice, whoosh on scene changes, pops / ticks / flutters / riser on the animations, chime on the logo end card.
Two exports differ only in the end card: Subscribe (YouTube) and Follow (Instagram).

The voice is the HeyGen render with every pause longer than 0.5 s cut down to 0.4 s, then 1.08x (pitch kept).
Cue times below are in the HeyGen file's own seconds (from Whisper word timings, transcript_heygen.json) and are
mapped to output time with s2o().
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
from gfx import (W, H, GOLD, AMBER, WHITE, TEAL, CORAL, MUTED, NAVY, clamp, ease, ease_out, ease_out_back,  # noqa: E402
                 lerp, blit, blit_st, icon, text, pill, card)

SRC = HERE / "sources"
AVATAR_RAW = SRC / "avatar.mp4"
OUT = REPO / "out" / "nipah-toddy"
TMP = REPO / "tmp" / "nipah-toddy"
AVATAR = TMP / "avatar_edit.mov"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.08, 0.5, 0.4, 0.25, 1.8

FACE = (470.0, 470.0)          # face centre in the 1080x1920 avatar frame
R_SRC = 330.0                  # face circle radius in the avatar frame
R_FULL = 1600.0
CIRC = (161.0, 1248.0, 118.0)  # avatar ring during scenes: centre x, y, radius (bottom-left, above the captions)
HEADER_Y = 300
CARD_Y = 452
CARD_TOP = 372   # cards never reach above this line (the header chip sits at HEADER_Y)
FOOT_Y = 1352
CAP_MARGIN_V = 390             # captions end at y 1530, above the bottom 20 % UI zone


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
# HeyGen-file seconds. Line starts are the pause ends; words inside a line are Whisper word starts + 0.08 s.
CUES_SRC = dict(
    kallu=0.88, k2000=1.53, bats=3.44, crore5=4.05, nipah_q=6.36, ippude=6.83, three=8.39, solution1=9.43,
    r1=12.08, r1_title=12.92, y1998=14.38, malaysia=16.03, hundreds=16.89, brain=17.63,
    student=19.30, student_said=20.41, nobody=21.77, correct=23.23,
    village=24.94, virus_named=25.91, nipah_word=26.51, india=27.53, deaths=28.64, fever=30.28, r1_end=31.18,
    r2=32.12, superpower=32.99, sp_word=33.84, deadly=35.31, no_sick=36.72,
    chain_bat=38.27, chain_pot=39.36, saliva=40.42, chain_drink=41.72, drink_word=42.97, rare=43.86, rare_word=44.71,
    r3=45.76, not_bats=46.55, we_destroyed=48.23, malaysia_fire=50.35, burned=51.36, to_farms=52.02,
    ban_q=53.76, no_ban=55.59, districts=57.56, karimnagar=58.25, temporary=59.61,
    link=61.21, kallu_link=62.25, not_confirmed=63.46,
    tappers=64.53, thousands=65.62, livelihood=67.24,
    solution=68.91, bangladesh=70.47, date_palm=71.30, bamboo=73.20, test=74.40,
    no_cover=75.62, ten_nights=76.65, eight=77.53, bats_came=78.45,
    cover=79.37, not_one=80.86, not_touch=82.30,
    cheap=84.04, lives_safe=84.85, work_safe=86.25,
    officials=88.51, listen=90.34, but=91.78, not_stop=92.48, stop_word=93.89, safe_tap=94.86, real=95.83,
    opinion=96.98, comment=98.60, info=99.54, more_facts=100.92, rsf=102.25, speech_end=104.24,
)


class _T(dict):
    __getattr__ = dict.__getitem__


T = _T({k: s2o(v) for k, v in CUES_SRC.items()})
OUT_TOTAL = T.speech_end + TAIL_HOLD
EC_START = T.rsf - 0.05

# Captions: (line start, line end) in HeyGen seconds, then the on-screen chunks. Telugu script; English only for
# names (Nipah, Malaysia, Telangana, Jagtial, Karimnagar, Bangladesh, Ramu Swift Facts). Numbers as digits.
LINES = [
    (0.88, 2.92, ["కల్లు మనం", "2000 ఏళ్లుగా", "తాగుతున్నాం."]),
    (3.44, 5.77, ["గబ్బిలాలు", "5 కోట్ల ఏళ్లుగా", "భూమి మీద ఉన్నాయి."]),
    (6.36, 7.50, ["మరి Nipah", "ఇప్పుడే ఎందుకు?"]),
    (8.39, 9.10, ["మూడు కారణాలు,"]),
    (9.43, 11.20, ["చివర్లో ఒక", "సింపుల్ సొల్యూషన్ కూడా!"]),
    (12.08, 12.41, ["ఒకటి,"]),
    (12.92, 13.78, ["Nipah కొత్తది కాదు."]),
    (14.38, 18.71, ["1998 లో Malaysia లో", "వందల మంది", "మెదడు జ్వరంతో", "పడిపోయారు."]),
    (19.30, 21.47, ["ఇది కొత్త వైరస్ అని", "ఒక చిన్న స్టూడెంట్", "చెప్పాడు,"]),
    (21.77, 22.53, ["ఎవరూ నమ్మలేదు!"]),
    (23.23, 24.54, ["చివరికి అతనే కరెక్ట్,"]),
    (24.94, 27.22, ["ఆ విలేజ్ పేరే", "ఈ వైరస్ కి", "Nipah అని పెట్టారు."]),
    (27.53, 31.18, ["మన దగ్గర కూడా", "ఇలాంటి మరణాలను", "ఒకప్పుడు మామూలు", "మెదడు జ్వరం", "అనుకునేవారు."]),
    (32.12, 32.43, ["రెండు,"]),
    (32.99, 34.75, ["గబ్బిలాలకు ఒక", "సూపర్ పవర్ ఉంది."]),
    (35.31, 37.60, ["ప్రాణాంతక వైరస్", "మోస్తున్నా", "వాటికి జబ్బు రాదు."]),
    (38.27, 41.38, ["వైరస్ ఉన్న గబ్బిలం", "కల్లు కుండలో", "లాలాజలం వదిలి,"]),
    (41.72, 43.34, ["ఆ ఫ్రెష్ కల్లు", "ఎవరైనా తాగాలి."]),
    (43.86, 44.93, ["ఈ చైన్ చాలా అరుదు."]),
    (45.76, 46.12, ["మూడోది,"]),
    (46.55, 47.87, ["గబ్బిలాలు మన", "దగ్గరికి రాలేదు,"]),
    (48.23, 49.85, ["మనమే వాటి అడవులను", "నాశనం చేశాం!"]),
    (50.35, 53.46, ["Malaysia లో", "అడవులు తగలబడ్డాకే", "గబ్బిలాలు ఫార్మ్స్", "దగ్గరికి వచ్చాయి."]),
    (53.76, 54.61, ["మరి కల్లు బంద్ చేయాలా?"]),
    (55.59, 56.91, ["Telangana మొత్తం", "బ్యాన్ లేదు."]),
    (57.56, 60.51, ["Jagtial, Karimnagar లో", "మాత్రమే", "తాత్కాలిక ఆంక్షలు."]),
    (61.21, 61.94, ["Nipah కి,"]),
    (62.25, 64.16, ["కల్లు కి లింక్", "ఇంకా కన్ఫర్మ్ కాలేదు."]),
    (64.53, 68.16, ["కానీ ఈ ఆంక్షల వల్ల", "వేల మంది", "గీత కార్మికుల", "బతుకుదెరువు", "ఆగిపోయింది."]),
    (68.91, 69.64, ["ఇప్పుడు ఆ సొల్యూషన్!"]),
    (70.47, 74.91, ["Bangladesh లో", "ఈత చెట్ల కల్లు కుండ", "చుట్టూ వెదురు తడికె", "కట్టి టెస్ట్ చేశారు."]),
    (75.62, 79.03, ["కవర్ లేని చెట్లకు", "10 రాత్రుల్లో", "8 రాత్రులు", "గబ్బిలాలు వచ్చాయి."]),
    (79.37, 83.05, ["వెదురు కవర్ ఉన్న", "చెట్ల దగ్గర", "ఒక్క గబ్బిలం కూడా", "కల్లును తాకలేదు!"]),
    (84.04, 85.63, ["తక్కువ ఖర్చుతో", "ప్రాణాలూ సేఫ్,"]),
    (86.25, 87.68, ["గీత కార్మికుల పనీ సేఫ్."]),
    (88.51, 91.23, ["ఆంక్షలు ఉన్న", "జిల్లాల్లో ఇప్పటికి", "అధికారుల మాట వినండి."]),
    (91.78, 94.43, ["కానీ లాంగ్ టర్మ్ లో", "పూర్తిగా ఆపేయడం కాదు,"]),
    (94.86, 96.53, ["సేఫ్ గా గీయడమే", "అసలు పరిష్కారం."]),
    (96.98, 98.29, ["దీని పైన", "మీ ఒపీనియన్ ఏంటి?"]),
    (98.60, 99.25, ["కామెంట్ లో చెప్పండి!"]),
    (99.54, 100.58, ["ఈ ఇన్ఫర్మేషన్ నచ్చితే,"]),
    (100.92, 104.24, ["ఇలాంటి మరిన్ని ఫ్యాక్ట్స్ కోసం", "Ramu Swift Facts ని", "సబ్‌స్క్రైబ్ చేయండి!"]),
]


# ----------------------------------------------------------------------------------------------- helpers ---
def u_(t, t0, dur=0.5):
    return ease_out((t - t0) / dur) if t >= t0 else 0.0


def ap(t, t0, dur=0.38, t1=None):
    return g.pop(t, t0, dur, t1)


def flap(t, speed=13.0, phase=0.0):
    return 1.0 - 0.22 * abs(math.sin(t * speed + phase))


def bob(t, amp=8.0, speed=2.2, phase=0.0):
    return amp * math.sin(t * speed + phase)


def label(c, s, x, y, size=40, color=WHITE, st=None, t=None, weight="x"):
    spr = text(((s, color),), size, weight)
    if st is None:
        blit(c, spr, x, y)
    else:
        blit_st(c, spr, x, y, st)


def counter_text(v, fmt):
    return fmt.format(v)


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


def speech_bubble(c, x, y, w, h, tail=(-1, 1), fill=(250, 250, 255), a=1.0):
    c.save()
    g.rounded_rect(c, x - w / 2, y - h / 2, w, h, 28)
    tx = x + tail[0] * w * 0.28
    c.move_to(tx - 22, y + h / 2 - 2)
    c.line_to(tx + tail[0] * 30, y + h / 2 + 44)
    c.line_to(tx + 26, y + h / 2 - 2)
    c.close_path()
    g.set_rgb(c, fill, 0.97 * a)
    c.fill()
    c.restore()


def stamp(c, s, x, y, t, t0, color=CORAL, size=78, rot=-0.12):
    if t < t0:
        return
    u = clamp((t - t0) / 0.22)
    sc = lerp(2.2, 1.0, ease_out(u))
    al = clamp(u * 1.5)
    spr = stamp_sprite(s, color, size)
    blit(c, spr, x, y, sc, al, rot)


@lru_cache(maxsize=None)
def stamp_sprite(s, color, size):
    t = g.text_pil(((s, color),), size, "k", 0, False, "Ramabhadra-Regular.ttf")
    pad = 26
    w, h = t.width + 2 * pad, t.height + 2 * pad

    def draw(c):
        g.rounded_rect(c, 10, 10, w, h, 18)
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
        spr = text(((s, (196, 208, 224)),), 25, "s")
        k = min(1.0, 720 / spr.get_width())
        blit(c, spr, 1050 - spr.get_width() * k / 2, FOOT_Y, k, a * 0.9)


def scene_box(c, x, y, w, h, a=1.0, fill=(14, 26, 44), border=(60, 96, 130)):
    g.rounded_rect(c, x, y, w, h, 30)
    g.set_rgb(c, fill, 0.72 * a)
    c.fill_preserve()
    g.set_rgb(c, border, 0.6 * a)
    c.set_line_width(3)
    c.stroke()


# ---------------------------------------------------------------------------------------- map drawing ---
SEA_BOX = (93.0, -9.0, 126.0, 21.0)


@lru_cache(maxsize=None)
def sea_map(w, h, highlight="Malaysia"):
    def draw(c):
        for n in ("China", "Myanmar", "Laos", "Vietnam", "Cambodia", "Thailand", "Philippines", "Indonesia",
                  "Brunei", "Singapore", "Timor-Leste", "Papua New Guinea", "Malaysia"):
            g.country_path(c, n, SEA_BOX, (0, 0, w, h))
            g.set_rgb(c, GOLD if n == highlight else (44, 74, 104))
            c.fill_preserve()
            g.set_rgb(c, (12, 22, 36))
            c.set_line_width(1.6)
            c.stroke()
    return g.from_cairo_drawing(w, h, draw)


IND_BOX = (68.0, 6.5, 97.5, 35.5)


@lru_cache(maxsize=None)
def india_map(w, h, highlight=None, base=(44, 74, 104)):
    def draw(c):
        for n in ("Nepal", "Bhutan", "Sri Lanka", "Myanmar", "China", "Bangladesh", "India"):
            if n in ("China", "Myanmar") and highlight != "Bangladesh":
                continue
            g.country_path(c, n, IND_BOX, (0, 0, w, h))
            col = GOLD if n == highlight else (base if n == "India" else (34, 58, 84))
            g.set_rgb(c, col)
            c.fill_preserve()
            g.set_rgb(c, (12, 22, 36))
            c.set_line_width(1.6)
            c.stroke()
    return g.from_cairo_drawing(w, h, draw)


def draw_telangana(c, cx, cy, width, t, hi=(), hi_t=None, base=(46, 98, 112), u=1.0):
    x0, y0, x1, y1 = g.tg_bounds()
    sc = width / (x1 - x0)
    ox, oy = cx - (x0 + x1) / 2 * sc, cy - (y0 + y1) / 2 * sc
    for code, d in g.telangana().items():
        g.svg_path(c, d, sc, sc, ox, oy)
        col = base
        if code in hi:
            k = clamp((t - hi_t[code]) / 0.35) if hi_t else 1.0
            pulse = 0.5 + 0.5 * math.sin(t * 6)
            col = tuple(int(lerp(b, a, k)) for a, b in zip(AMBER, base))
            col = tuple(min(255, int(v + 30 * k * pulse)) for v in col)
        g.set_rgb(c, col, u)
        c.fill_preserve()
        g.set_rgb(c, (10, 20, 34), u)
        c.set_line_width(2)
        c.stroke()
    return sc, ox, oy


def tg_point(code, sc, ox, oy):
    x, y = g.tg_centroid(code)
    return ox + x * sc, oy + y * sc


# ------------------------------------------------------------------------------------------------ scenes ---
def intro_badge(c, t, t0, t_title, t_out, n, title):
    """Big number badge + title in the middle, before the section header takes over."""
    if t >= t_out:
        return
    st = ap(t, t0, 0.45, t_out)
    if st:
        blit(c, g.num_badge(n, 210), 540, 760, st[0], st[1])
        glow(c, 540, 760, 260, GOLD, 0.35 * st[1])
    st2 = ap(t, t_title, 0.4, t_out)
    if st2:
        blit_st(c, big_title(title, 96), 540, 960, st2)


def sc_hook(c, t):
    # left: toddy palm + 2000 years; right: bat + 5 crore years; then the question and the 3 + 1 slots
    m = ease((t - T.nipah_q) / 0.5) if t >= T.nipah_q else 0.0
    k1 = lerp(1.0, 0.58, m)
    cols = ((lerp(290, 175, m), lerp(680, 600, m)), (lerp(790, 905, m), lerp(680, 600, m)))
    (lx, ly), (rx, ry) = cols
    dim = lerp(1, 0.6, m)
    st = ap(t, T.kallu - 0.2, 0.5)
    if st:
        blit(c, g.palm_sprite(380), lx, ly - 10 * k1 + 40 * (1 - st[0]), k1 * st[0], st[1] * dim)
        blit(c, text((("కల్లు", AMBER),), 58, "x"), lx, ly - 330 * k1, k1, st[1] * dim)
        if t >= T.k2000:
            n = int(2000 * ease_out((t - T.k2000) / 1.1))
            blit(c, text(((f"{n:,}+ ఏళ్లు", WHITE),), 70, "k"), lx, ly + 310 * k1, k1, dim)
            blit(c, text((("Sangam literature", MUTED),), 28, "s"), lx, ly + 375 * k1, k1, dim * (1 - m))
    st = ap(t, T.bats - 0.15, 0.5)
    if st:
        fly = ease_out((t - T.bats + 0.15) / 0.8)
        bx, by = lerp(1150, rx, fly), lerp(420, ry - 90 * k1, fly) + bob(t, 10, 3)
        c.save()
        c.translate(bx, by)
        c.scale(k1, k1 * flap(t))
        blit(c, icon("bat", 280), 0, 0, 1.0, st[1] * dim)
        c.restore()
        blit(c, text((("గబ్బిలాలు", AMBER),), 58, "x"), rx, ry - 330 * k1, k1, st[1] * dim)
        blit(c, icon("bone", 110), rx, ry + 150 * k1, k1, st[1] * dim * 0.9, -0.5)
        if t >= T.crore5:
            n = ease_out((t - T.crore5) / 0.9) * 5
            blit(c, text(((f"{n:.0f} కోట్ల ఏళ్లు", WHITE),), 70, "k"), rx, ry + 310 * k1, k1, dim)
            blit(c, text((("52 million+ years · fossils", MUTED),), 28, "s"), rx, ry + 375 * k1, k1, dim * (1 - m))
    # the question
    if t >= T.nipah_q - 0.1:
        st = ap(t, T.nipah_q - 0.1, 0.45)
        vy = 760
        glow(c, 540, vy, 250, (120, 230, 140), 0.45 * st[1])
        blit(c, icon("microbe", 260), 540, vy + bob(t, 6, 2.5), st[0] * (1 + 0.03 * math.sin(t * 5)),
             st[1], 0.15 * math.sin(t * 1.3))
        blit_st(c, text((("Nipah", (140, 240, 160)),), 66, "k"), 540, vy + 175, st)
        st2 = ap(t, T.ippude, 0.4)
        if st2:
            shake = 6 * math.sin((t - T.ippude) * 40) * max(0, 1 - (t - T.ippude) / 0.4)
            blit_st(c, big_title("ఇప్పుడే ఎందుకు? 🤔", 100), 540 + shake, 1050, st2)
    # three reasons + solution slots
    if t >= T.three:
        for i, x in enumerate((420, 560, 700, 860)):
            t0 = T.three + 0.22 * i if i < 3 else T.solution1 + 0.5
            st = ap(t, t0, 0.4)
            if not st:
                continue
            y = 1215
            if i < 3:
                blit_st(c, g.num_badge(i + 1, 104), x, y, st)
            else:
                glow(c, x, y, 110, GOLD, 0.5 * st[1])
                blit_st(c, icon("light-bulb", 116), x, y, st)
                blit_st(c, text((("సొల్యూషన్", GOLD),), 30, "x"), x, y + 82, st)
        st = ap(t, T.three, 0.4)
        blit_st(c, text((("3 కారణాలు", MUTED),), 30, "x"), 560, 1297, st)


def sc_r1_map(c, t):
    intro_badge(c, t, T.r1 - 0.05, T.r1_title, T.y1998, 1, "Nipah కొత్తది కాదు")
    if t < T.y1998 - 0.15:
        return
    st = ap(t, T.y1998 - 0.15, 0.5)
    mw, mh = 760, 600
    blit(c, sea_map(mw, mh, "Malaysia" if t >= T.malaysia else "none"), 540, 770, st[0] * 0.98 + 0.02, st[1])
    # 1998 tag
    blit_st(c, pill((("📅 1998", WHITE),), 46, border=GOLD), 250, 540, ap(t, T.y1998, 0.4))
    if t >= T.malaysia:
        x, y = g.proj(102.0, 4.0, SEA_BOX, (540 - mw / 2, 770 - mh / 2, mw, mh))
        pr = (t - T.malaysia) % 1.2 / 1.2
        c.arc(x, y, 30 + 90 * pr, 0, 2 * math.pi)
        g.set_rgb(c, GOLD, 0.8 * (1 - pr))
        c.set_line_width(5)
        c.stroke()
        blit_st(c, pill((("Malaysia", NAVY),), 40, fill=GOLD, border=None), x + 150, y - 70, ap(t, T.malaysia, 0.35))
    if t >= T.hundreds:
        # crowd of people turning coral (brain fever)
        n = 0
        for row in range(3):
            for col in range(10):
                x, y = 372 + col * 66, 1120 + row * 64
                t0 = T.hundreds + 0.018 * n
                st = ap(t, t0, 0.3)
                n += 1
                if not st:
                    continue
                sick = t >= T.brain + 0.025 * n
                spr = g.person_sprite(58, CORAL if sick else (200, 216, 232))
                blit(c, spr, x, y, st[0], st[1])
        st = ap(t, T.brain, 0.4)
        if st:
            blit_st(c, icon("brain", 100), 975, 1000, st)
            blit_st(c, pill((("మెదడు జ్వరం", WHITE),), 34, border=CORAL, bw=3), 820, 1010, st)
    footer(c, "1998–99 Malaysia: 265 cases (Malays J Pathol)", t, T.hundreds, T.student)


def sc_r1_student(c, t):
    sx, sy = 540, 820
    st = ap(t, T.student - 0.1, 0.45)
    glow(c, sx, sy, 250, GOLD if t >= T.correct else (90, 140, 200), 0.45 * st[1] if st else 0)
    if st:
        blit_st(c, icon("man-student", 260), sx, sy + bob(t, 4, 2), st)
        blit_st(c, icon("microscope", 150), sx + 200, sy + 70, ap(t, T.student + 0.15, 0.4))
    stb = ap(t, T.student + 0.25, 0.4)
    if stb:
        c.save()
        c.translate(sx - 120, sy - 250)
        c.scale(stb[0], stb[0])
        speech_bubble(c, 0, 0, 380, 110, (1, 1), a=stb[1])
        c.restore()
        blit(c, text((("కొత్త వైరస్!", NAVY),), 50, "x", shadow=False), sx - 120, sy - 252, stb[0], stb[1])
    # the people who did not believe
    for i, x in enumerate((380, 560, 740)):
        st = ap(t, T.nobody - 0.1 + 0.12 * i, 0.35)
        if not st:
            continue
        a = st[1] * (0.35 if t >= T.correct + 0.3 else 1.0)
        shake = 10 * math.sin((t - T.nobody) * 22 + i) if T.nobody <= t < T.correct else 0
        blit(c, g.person_sprite(120, (150, 166, 190)), x + shake, 1150, st[0], a)
        blit(c, icon("cross-mark", 60), x + 40, 1080, st[0], a)
    if t >= T.correct:
        stc = ap(t, T.correct, 0.4)
        c.save()
        c.translate(0, 0)
        g.draw_check(c, sx + 150, sy - 60, 120, TEAL, (t - T.correct) / 0.35)
        c.restore()
        stamp(c, "కరెక్ట్!", sx - 170, sy + 190, t, T.correct + 0.1, TEAL, 64, -0.1)
        _ = stc
    footer(c, "Kaw Bing Chua, student at University of Malaya (NPR 2017)", t, T.student + 0.5, T.village)


def signboard(c, x, y, w, h, a):
    for px in (x - w * 0.32, x + w * 0.32):
        c.rectangle(px - 10, y, 20, h * 1.3)
        g.set_rgb(c, (96, 64, 36), a)
        c.fill()
    g.rounded_rect(c, x - w / 2, y - h / 2, w, h, 18)
    gr = cairo.LinearGradient(0, y - h / 2, 0, y + h / 2)
    gr.add_color_stop_rgba(0, *g.rgb((176, 122, 70), a))
    gr.add_color_stop_rgba(1, *g.rgb((136, 90, 50), a))
    c.set_source(gr)
    c.fill_preserve()
    g.set_rgb(c, (84, 54, 30), a)
    c.set_line_width(6)
    c.stroke()


def sc_r1_village(c, t):
    st = ap(t, T.village - 0.1, 0.45)
    if not st:
        return
    a = st[1]
    for x, nm, s in ((330, "deciduous-tree", 200), (900, "palm-tree", 220), (760, "hut", 150), (420, "hut", 130)):
        blit(c, icon(nm, s), x, 1010 - s / 2 + 40, st[0], a * 0.85)
    sy = 760 + 30 * (1 - st[0])
    signboard(c, 540, sy, 640, 170, a)
    lift = ease_out((t - T.nipah_word) / 0.7) if t >= T.nipah_word else 0.0
    blit(c, text((("Kampung Sungai ", (255, 240, 220)),), 44, "x", shadow=False), 540 - 70, sy - 22, 1.0, a)
    nx, ny = lerp(540 + 180, 540, lift), lerp(sy - 22, 1180, lift)
    blit(c, text((("Nipah", GOLD if lift > 0 else (255, 240, 220)),), int(lerp(44, 80, lift)), "k",
                 shadow=lift > 0), nx, ny, 1.0, a)
    blit(c, text((("village, Malaysia", (240, 220, 196)),), 30, "s", shadow=False), 540, sy + 40, 1.0, a)
    if t >= T.virus_named:
        sv = ap(t, T.virus_named, 0.45)
        glow(c, 760, 1180, 150, (120, 230, 140), 0.5 * sv[1])
        blit_st(c, icon("microbe", 160), 800, 1180 + bob(t, 5, 3), sv)
        blit_st(c, text((("వైరస్ =", WHITE),), 44, "x"), 370, 1180, sv)


def sc_r1_india(c, t):
    st = ap(t, T.india - 0.1, 0.5)
    if not st:
        return
    blit(c, india_map(560, 620), 560, 860, st[0], st[1])
    blit_st(c, pill((("మన దగ్గర", WHITE),), 40, border=GOLD), 300, 600, ap(t, T.india + 0.2, 0.4))
    if t >= T.fever - 0.4:
        sf = ap(t, T.fever - 0.4, 0.4)
        blit_st(c, pill((("మామూలు మెదడు జ్వరం?", WHITE),), 40, border=CORAL, bw=3), 600, 1210, sf)
        # magnifier sweeping to reveal the virus underneath
        k = ease((t - T.fever) / 0.8)
        mx, my = lerp(820, 700, k), lerp(760, 880, k)
        if t >= T.fever:
            blit(c, icon("microbe", 90), mx - 10, my - 10, 1.0, clamp(k * 1.5))
        blit(c, icon("magnifying-glass-tilted-left", 220), mx + 10, my + 10, sf[0], sf[1])


def sc_r2_power(c, t):
    intro_badge(c, t, T.r2 - 0.05, T.r2 + 0.3, T.superpower + 0.55, 2, "గబ్బిలాల సూపర్ పవర్")
    if t < T.superpower + 0.35:
        return
    st = ap(t, T.superpower + 0.35, 0.5)
    bx, by = 560, 860
    rays(c, bx, by, 430, t, GOLD, 0.22 * st[1])
    glow(c, bx, by, 300, GOLD, 0.35 * st[1])
    c.save()
    c.translate(bx, by + bob(t, 10, 2.6))
    c.scale(st[0], st[0] * flap(t, 10))
    blit(c, icon("bat", 380), 0, 0, 1.0, st[1])
    c.restore()
    if t >= T.sp_word:
        for k, (dx, dy) in enumerate(((-230, -170), (240, -150), (-260, 120), (250, 150))):
            ss = ap(t, T.sp_word + 0.08 * k, 0.3)
            blit_st(c, icon("sparkles", 90), bx + dx, by + dy + bob(t, 6, 4, k), ss)
    if t >= T.deadly:
        sh = clamp((t - T.deadly) / 0.4)
        c.arc(bx, by, 270, 0, 2 * math.pi)
        g.set_rgb(c, TEAL, 0.10 * sh)
        c.fill_preserve()
        g.set_rgb(c, TEAL, 0.9 * sh)
        c.set_line_width(7)
        c.stroke()
        # viruses fly in and bounce off the bubble
        for k in range(6):
            ang = -2.4 + k * 0.95
            t0 = T.deadly + 0.15 + 0.18 * k
            if t < t0:
                continue
            p = (t - t0) / 0.55
            if p < 1:
                d = lerp(620, 300, ease_out(p))
            else:
                d = 300 + 160 * ease_out((p - 1) / 0.8)
            x, y = bx + math.cos(ang) * d, by + math.sin(ang) * d
            a = 1.0 if p < 1.6 else max(0, 1 - (p - 1.6) / 0.5)
            blit(c, icon("microbe", 84), x, y, 1.0, a, t * 2 + k)
    st2 = ap(t, T.no_sick, 0.4)
    if st2:
        blit_st(c, pill((("జబ్బు రాదు ✅", WHITE),), 50, border=TEAL), 600, 1230, st2)
    footer(c, "NPR (2020): why bats rarely get sick from these viruses", t, T.deadly, T.chain_bat)


def sc_r2_chain(c, t):
    xs, y = (215, 560, 900), 840
    nodes = [("bat", T.chain_bat - 0.05, "వైరస్ ఉన్న గబ్బిలం"), ("pot", T.chain_pot, "కల్లు కుండ"),
             ("person", T.chain_drink, "ఫ్రెష్ కల్లు తాగితే")]
    rare = clamp((t - T.rare) / 0.4) if t >= T.rare else 0.0
    dim = lerp(1.0, 0.45, rare)
    for i in range(2):
        t0 = nodes[i + 1][1] - 0.2
        if t >= t0:
            c.save()
            if rare > 0:
                c.set_dash([18, 14])
            g.draw_arrow(c, xs[i] + 110, y, xs[i + 1] - 110, y, 9, tuple(int(v * dim) for v in GOLD),
                         u=ease_out((t - t0) / 0.4))
            c.restore()
    for i, (kind, t0, lab) in enumerate(nodes):
        st = ap(t, t0, 0.4)
        if not st:
            continue
        x = xs[i]
        if kind == "bat":
            c.save()
            c.translate(x, y - 20 + bob(t, 6, 3))
            c.scale(st[0], st[0] * flap(t))
            blit(c, icon("bat", 250), 0, 0, 1.0, st[1] * dim)
            c.restore()
        elif kind == "pot":
            blit(c, g.pot_sprite(210, 0.9), x, y, st[0], st[1] * dim)
        else:
            blit(c, g.person_sprite(230, (214, 226, 240)), x, y - 10, st[0], st[1] * dim)
        blit(c, text(((lab, WHITE),), 38, "x"), x, y + 175, st[0], st[1] * dim)
    # saliva drop from the bat into the pot
    if T.saliva <= t < T.chain_drink + 0.6:
        p = clamp((t - T.saliva) / 0.9)
        x = lerp(xs[0] + 40, xs[1], p)
        yy = y - 40 - 160 * math.sin(math.pi * p) + 40 * p
        blit(c, icon("droplet", 60), x, yy, 1.0, 1.0 if p < 1 else max(0, 1 - (t - T.saliva - 0.9) / 0.3))
    if t >= T.rare_word - 0.25:
        stamp(c, "చాలా అరుదు", 560, 1160, t, T.rare_word - 0.25, CORAL, 88, -0.1)


def tree_row():
    return [(350, "evergreen-tree", 230), (465, "deciduous-tree", 250), (575, "evergreen-tree", 220),
            (680, "deciduous-tree", 240)]


@lru_cache(maxsize=None)
def haze_sprite(w, h):
    def draw(c):
        c.save()
        c.translate(w / 2, h / 2)
        c.scale(w / 2, h / 2)
        gr = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
        gr.add_color_stop_rgba(0, 0.66, 0.66, 0.7, 0.55)
        gr.add_color_stop_rgba(0.6, 0.62, 0.62, 0.66, 0.3)
        gr.add_color_stop_rgba(1, 0.6, 0.6, 0.64, 0.0)
        c.set_source(gr)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.fill()
        c.restore()
    return g.from_cairo_drawing(w, h, draw)


def sc_r3_forest(c, t):
    intro_badge(c, t, T.r3 - 0.05, T.r3 + 0.15, T.not_bats - 0.05, 3, "అడవుల నాశనం")
    if t < T.not_bats - 0.2:
        return
    st = ap(t, T.not_bats - 0.2, 0.45)
    base = 1110
    chop_t = [T.we_destroyed + 0.35 + 0.28 * i for i in range(4)]
    for i, (x, nm, s) in enumerate(tree_row()):
        if t >= chop_t[i] and i % 2 == 0:
            p = clamp((t - chop_t[i]) / 0.45)
            blit(c, icon("wood", 110), x, base - 50, 1.0, st[1] * clamp(p * 2))
            if p < 1:
                c.save()
                c.translate(x, base)
                c.rotate(ease(p) * 1.4)
                blit(c, icon(nm, s), 0, -s / 2, 1.0, st[1] * (1 - p), anchor=(0.5, 0.5))
                c.restore()
            continue
        blit(c, icon(nm, s), x, base - s / 2, st[0], st[1])
    if T.we_destroyed <= t < chop_t[-1] + 0.5:
        sw = math.sin((t - T.we_destroyed) * 9) * 0.6
        blit(c, icon("axe", 180), 300, 820, 1.0, 1.0, -0.3 + sw)
    # roosting bats above the forest
    bats = [(370, 780), (500, 740), (630, 790), (450, 830)]
    fly0 = T.to_farms
    for k, (x, y) in enumerate(bats):
        if t < T.not_bats + 0.1 * k:
            continue
        p = clamp((t - fly0 - 0.12 * k) / 1.1) if t >= fly0 else 0.0
        fx, fy = 880 + 60 * (k % 2) - 40, 830 + 34 * k
        bx = lerp(x, fx, ease(p))
        by = lerp(y, fy, ease(p)) - 160 * math.sin(math.pi * p) + bob(t, 6, 4, k)
        c.save()
        c.translate(bx, by)
        c.scale(1.0, flap(t, 14, k))
        blit(c, icon("bat", 115), 0, 0, 1.0, st[1])
        c.restore()
    if t >= T.malaysia_fire:
        fa = clamp((t - T.malaysia_fire) / 0.6)
        for k, x in enumerate((360, 470, 575, 670)):
            fl = 1 + 0.08 * math.sin(t * 12 + k)
            blit(c, icon("fire", 150), x, base - 85, fa * fl, fa)
        blit(c, haze_sprite(620, 520), 515 + 20 * math.sin(t * 0.7), 860 - 40 * fa, 1.0, fa * 0.9)
        blit_st(c, pill((("1997–98: అడవుల్లో మంటలు + పొగ", WHITE),), 34, border=CORAL, bw=3), 540, 590,
                ap(t, T.burned, 0.35))
    if t >= T.to_farms - 0.4:
        sf = ap(t, T.to_farms - 0.4, 0.4)
        for x, nm, s in ((800, "hut", 140), (880, "mango", 110), (950, "pig", 120)):
            blit(c, icon(nm, s), x, base - s / 2 + 10, sf[0], sf[1])
        blit_st(c, pill((("ఫార్మ్స్", NAVY),), 40, fill=GOLD, border=None), 870, 1200, sf)
    footer(c, "Chua et al. 2002: fires + haze (Indonesia, Malaysia)", t, T.malaysia_fire, T.ban_q)


def sc_tg_map(c, t):
    st = ap(t, T.no_ban - 0.1, 0.5)
    if not st:
        return
    c.save()
    c.translate(590, 950)
    c.scale(st[0], st[0])
    c.translate(-590, -950)
    hi_t = dict(JAG=T.districts, KAR=T.karimnagar)
    hi = [k for k, v in hi_t.items() if t >= v]
    sc, ox, oy = draw_telangana(c, 590, 950, 600, t, hi, hi_t, u=st[1])
    c.restore()
    for code, t0, name, dx, dy in (("JAG", T.districts, "Jagtial", -170, -70),
                                   ("KAR", T.karimnagar, "Karimnagar", 200, -20)):
        if t >= t0:
            x, y = tg_point(code, sc, ox, oy)
            sp = ap(t, t0, 0.35)
            blit(c, icon("round-pushpin", 80), x, y - 40 - 20 * (1 - sp[0]), 1.0, sp[1])
            blit_st(c, pill(((name, NAVY),), 38, fill=AMBER, border=None), x + dx, y + dy, sp)
    stt = ap(t, T.temporary, 0.4)
    if stt:
        blit_st(c, pill((("⏳ తాత్కాలికం", WHITE),), 44, border=AMBER), 700, 1270, stt)
    footer(c, "Minister Ponnam Prabhakar, 11 Dec 2026", t, T.no_ban + 0.5, T.link)


def sc_link(c, t):
    st = ap(t, T.link - 0.1, 0.45)
    if not st:
        return
    px, vx, y = 330, 800, 880
    blit(c, g.pot_sprite(230, 0.9), px, y, st[0], st[1])
    glow(c, vx, y, 170, (120, 230, 140), 0.4 * st[1])
    blit(c, icon("microbe", 200), vx, y + bob(t, 5, 3), st[0], st[1], 0.2 * math.sin(t))
    blit_st(c, text((("Nipah", (140, 240, 160)),), 50, "k"), vx, y + 150, st)
    blit_st(c, text((("కల్లు", AMBER),), 50, "x"), px, y + 160, st)
    if t >= T.kallu_link:
        c.save()
        c.set_dash([20, 16])
        g.set_rgb(c, WHITE, 0.85)
        c.set_line_width(7)
        u = ease_out((t - T.kallu_link) / 0.5)
        c.move_to(px + 140, y)
        c.line_to(lerp(px + 140, vx - 120, u), y)
        c.stroke()
        c.restore()
    sq = ap(t, T.not_confirmed - 0.2, 0.45)
    if sq:
        blit_st(c, icon("red-question-mark", 130), (px + vx) / 2, y - 10, sq)
        blit_st(c, pill((("ఇంకా కన్ఫర్మ్ కాలేదు", WHITE),), 44, border=AMBER), 560, 1180, sq)


def sc_tappers(c, t):
    st = ap(t, T.tappers - 0.1, 0.45)
    if not st:
        return
    # a palm with a tapper climbing it
    c.save()
    c.translate(0, 40 * (1 - st[0]))
    blit(c, g.palm_sprite(520), 430, 1010, 1.0, st[1])
    climb = 0.5 + 0.05 * math.sin(t * 1.5)
    tx, ty = 430 + 25, 1240 - 330 * climb
    g.draw_person(c, tx - 26, ty + 60, 120, (232, 200, 160))
    g.set_rgb(c, (90, 60, 30))
    c.set_line_width(6)
    c.arc(tx, ty + 20, 46, 0, 2 * math.pi)
    c.stroke()
    c.restore()
    if t >= T.thousands - 0.1:
        k = ease_out((t - T.thousands + 0.1) / 1.4)
        n = int(18890 * k)
        sc = ap(t, T.thousands - 0.1, 0.4)
        blit_st(c, text(((f"~{n:,}", GOLD),), 110, "k"), 790, 720, sc)
        blit_st(c, text((("గీత కార్మికులు", WHITE),), 44, "x"), 790, 820, sc)
        blit_st(c, text((("(Jagtial)", MUTED),), 34, "s"), 790, 880, sc)
        for i in range(18):
            x, y = 660 + (i % 6) * 56, 960 + (i // 6) * 70
            sp = ap(t, T.thousands + 0.04 * i, 0.3)
            if sp:
                blit(c, g.person_sprite(60, (214, 226, 240)), x, y, sp[0], sp[1])
    sl = ap(t, T.livelihood, 0.4)
    if sl:
        blit_st(c, pill((("బతుకుదెరువు ఆగిపోయింది", WHITE),), 40, border=CORAL, bw=3), 800, 1230, sl)
    footer(c, "District estimate for Jagtial (news reports, Dec 2026)", t, T.thousands, T.solution)


def sc_solution(c, t):
    st = ap(t, T.solution - 0.1, 0.45)
    if not st:
        return
    k = ease((t - T.bangladesh) / 0.5) if t >= T.bangladesh else 0.0
    bx, by, bs = lerp(540, 250, k), lerp(840, 640, k), lerp(1.0, 0.5, k)
    rays(c, bx, by, 360 * bs, t, GOLD, 0.3 * st[1])
    glow(c, bx, by, 260 * bs, GOLD, 0.5 * st[1])
    blit(c, icon("light-bulb", 260), bx, by, st[0] * bs, st[1])
    if k < 1:
        blit(c, big_title("సొల్యూషన్!", 96), 540, 1100, st[0], st[1] * (1 - k))
    if t >= T.bangladesh:
        sm = ap(t, T.bangladesh, 0.45)
        blit(c, india_map(420, 440, "Bangladesh", (52, 84, 116)), 820, 720, sm[0], sm[1])
        x, y = g.proj(90.3, 23.7, IND_BOX, (820 - 210, 720 - 220, 420, 440))
        blit_st(c, pill((("Bangladesh", NAVY),), 34, fill=GOLD, border=None), x - 20, y - 90, sm)
    if t >= T.date_palm - 0.1:
        sp = ap(t, T.date_palm - 0.1, 0.45)
        cover = clamp((t - T.bamboo) / 1.0) if t >= T.bamboo else 0.0
        c.save()
        c.translate(0, 60 * (1 - sp[0]))
        ph = 560
        base_x, base_y = 560, 1330

        def draw(cc):
            g.draw_palm(cc, base_x, base_y, ph, cover=cover, foam=0.7)
        c.push_group()
        draw(c)
        c.pop_group_to_source()
        c.paint_with_alpha(sp[1])
        c.restore()
        if t >= T.bamboo:
            blit_st(c, pill((("వెదురు తడికె", NAVY),), 38, fill=g.BAMBOO, border=None), 860, 960,
                    ap(t, T.bamboo + 0.3, 0.4))
    footer(c, "Khan et al., PLoS ONE 2012 (icddr,b + US CDC)", t, T.test, T.no_cover)


def moon_row(c, x0, y0, t, t0, bats_on, label_t, color):
    for i in range(10):
        x, y = x0 + (i % 5) * 62, y0 + (i // 5) * 70
        st = ap(t, t0 + 0.05 * i, 0.3)
        if not st:
            continue
        blit(c, icon("crescent-moon", 50), x, y, st[0], st[1])
        if i < len(bats_on) and t >= bats_on[i]:
            sb = ap(t, bats_on[i], 0.25)
            c.save()
            c.translate(x + 6, y - 6)
            c.scale(1.0, flap(t, 16, i))
            blit(c, icon("bat", 50), 0, 0, sb[0], sb[1])
            c.restore()
    _ = label_t, color


def sc_nights(c, t):
    st = ap(t, T.no_cover - 0.1, 0.45)
    if not st:
        return
    lx, rx, base = 450, 840, 1150
    blit(c, g.palm_sprite(420), lx, base - 300, st[0], st[1])
    blit(c, g.palm_sprite(420, 1), rx, base - 300, st[0], st[1])
    blit_st(c, pill((("కవర్ లేదు", WHITE),), 36, border=CORAL, bw=3), lx - 20, 655, st)
    blit_st(c, pill((("వెదురు కవర్", NAVY),), 36, fill=g.BAMBOO, border=None), rx + 20, 655, ap(t, T.cover, 0.4))
    # bats visiting the open pot
    if t >= T.bats_came - 0.3:
        for k in range(3):
            p = (t - T.bats_came + 0.3 - 0.2 * k) % 1.6 / 1.6
            ang = p * 2 * math.pi
            x = lx + 10 + 70 * math.cos(ang)
            y = 740 + 40 * math.sin(ang)
            c.save()
            c.translate(x, y)
            c.scale(1.0, flap(t, 15, k))
            blit(c, icon("bat", 70), 0, 0, 1.0, 1.0)
            c.restore()
    # a bat trying the covered pot and bouncing off
    if t >= T.not_one - 0.4:
        p = clamp((t - T.not_one + 0.4) / 1.4)
        x = lerp(rx + 260, rx + 120, ease_out(min(1, p * 2))) + (120 * ease_out(max(0, p * 2 - 1)) if p > 0.5 else 0)
        y = 700 - 60 * max(0, p * 2 - 1)
        c.save()
        c.translate(x, y)
        c.scale(1.0, flap(t, 15, 3))
        blit(c, icon("bat", 70), 0, 0, 1.0, 1.0 if p < 0.9 else (1 - p) / 0.1)
        c.restore()
    eights = [T.eight + 0.16 * i for i in range(8)]
    moon_row(c, lx - 124, 1200, t, T.ten_nights, eights, None, CORAL)
    moon_row(c, rx - 124, 1200, t, T.ten_nights + 0.3, [], None, TEAL)
    if t >= T.eight:
        n = sum(1 for e in eights if t >= e)
        blit(c, text(((f"{n}/10 రాత్రులు", CORAL),), 44, "k"), lx + 10, 1338, 1.0, 1.0)
    if t >= T.not_one:
        sz = ap(t, T.not_one, 0.4)
        blit_st(c, text((("0/10 ✅", TEAL),), 50, "k"), rx, 1338, sz)


def sc_safe(c, t):
    st = ap(t, T.cheap - 0.1, 0.45)
    if not st:
        return
    blit(c, g.palm_sprite(360, 1), 560, 690, st[0], st[1])
    rows = [(T.cheap, "🪙 తక్కువ ఖర్చు", GOLD), (T.lives_safe, "🛡 ప్రాణాలు సేఫ్ ✅", TEAL),
            (T.work_safe, "🌴 గీత కార్మికుల పని సేఫ్ ✅", TEAL)]
    for i, (t0, s_, col) in enumerate(rows):
        sr = ap(t, t0, 0.4)
        if sr:
            blit_st(c, pill(((s_, WHITE),), 50, border=col, bw=4, padx=40), 620, 1010 + i * 125, sr)


def sc_verdict(c, t):
    st = ap(t, T.officials - 0.1, 0.45)
    if not st:
        return
    c.save()
    c.translate(360, 680)
    c.scale(st[0], st[0])
    c.translate(-360, -680)
    draw_telangana(c, 360, 680, 380, t, ("JAG", "KAR"), None, u=st[1])
    c.restore()
    blit(c, icon("megaphone", 200), 800, 660, st[0], st[1], -0.15 + 0.05 * math.sin(t * 6))
    blit_st(c, pill((("అధికారుల మాట వినండి", WHITE),), 48, border=AMBER), 620, 900, ap(t, T.listen - 0.2, 0.4))
    if t >= T.not_stop - 0.1:
        ss = ap(t, T.not_stop - 0.1, 0.4)
        blit_st(c, pill((("పూర్తిగా ఆపేయడం", WHITE),), 48, border=(150, 160, 180), bw=3), 600, 1040, ss)
        if t >= T.stop_word:
            u = ease_out((t - T.stop_word) / 0.3)
            g.set_rgb(c, CORAL)
            c.set_line_width(9)
            c.move_to(400, 1040)
            c.line_to(lerp(400, 800, u), 1040)
            c.stroke()
            blit_st(c, icon("cross-mark", 80), 880, 1040, ap(t, T.stop_word + 0.15, 0.3))
    if t >= T.safe_tap - 0.1:
        sp = ap(t, T.safe_tap - 0.1, 0.45)
        blit_st(c, pill((("సేఫ్ గా గీయడం ✅", NAVY),), 52, fill=TEAL, border=None, padx=40), 620, 1180, sp)
        if t >= T.real:
            glow(c, 620, 1180, 300, TEAL, 0.35 + 0.15 * math.sin(t * 5))
            blit_st(c, text((("= అసలు పరిష్కారం", GOLD),), 46, "x"), 640, 1280, ap(t, T.real, 0.4))


SCENES = dict(hook=sc_hook, r1_map=sc_r1_map, r1_student=sc_r1_student, r1_village=sc_r1_village,
              r1_india=sc_r1_india, r2_power=sc_r2_power, r2_chain=sc_r2_chain, r3_forest=sc_r3_forest,
              tg_map=sc_tg_map, link=sc_link, tappers=sc_tappers, solution=sc_solution, nights=sc_nights,
              safe=sc_safe, verdict=sc_verdict)


# ---------------------------------------------------------------------------------- avatar shots: overlays ---
def ov_ban_q(c, t):
    st = ap(t, T.ban_q + 0.05, 0.4)
    if st:
        blit_st(c, big_title("కల్లు బంద్ చేయాలా? 🤔", 92), 540, 1180, st)


def ov_close(c, t):
    st = ap(t, T.comment - 0.15, 0.45)
    if st and t < EC_START:
        blit(c, icon("speech-balloon", 200), 820, 1060 + bob(t, 8, 3), st[0], st[1])
        blit_st(c, pill((("కామెంట్ చేయండి 👇", NAVY),), 52, fill=GOLD, border=None, padx=40), 540, 1230, st)
    so = ap(t, T.opinion + 0.1, 0.4, T.comment - 0.15)
    if so:
        blit_st(c, big_title("మీ ఒపీనియన్? 🤔", 92), 540, 1200, so)


B = 0.15  # visuals land this much before the voice cue
SHOTS = [
    ("scene", 0.0, T.r1 - B, "hook"),
    ("scene", T.r1 - B, T.student - B, "r1_map"),
    ("scene", T.student - B, T.village - B, "r1_student"),
    ("scene", T.village - B, T.india - B, "r1_village"),
    ("scene", T.india - B, T.r2 - B, "r1_india"),
    ("scene", T.r2 - B, T.chain_bat - B, "r2_power"),
    ("scene", T.chain_bat - B, T.r3 - B, "r2_chain"),
    ("scene", T.r3 - B, T.ban_q - B, "r3_forest"),
    ("avatar", T.ban_q - B, T.no_ban - B, dict(z=(1.0, 1.12), ov=ov_ban_q)),
    ("scene", T.no_ban - B, T.link - B, "tg_map"),
    ("scene", T.link - B, T.tappers - B, "link"),
    ("scene", T.tappers - B, T.solution - B, "tappers"),
    ("scene", T.solution - B, T.no_cover - B, "solution"),
    ("scene", T.no_cover - B, T.cheap - B, "nights"),
    ("scene", T.cheap - B, T.officials - B, "safe"),
    ("scene", T.officials - B, T.opinion - B, "verdict"),
    ("avatar", T.opinion - B, OUT_TOTAL, dict(z=(1.0, 1.1), ov=ov_close)),
]

# section header chips (number, title, from, to)
HEADERS = [
    (1, "Nipah కొత్తది కాదు", T.y1998 - 0.1, T.r2 - B - 0.05),
    (2, "గబ్బిలాల సూపర్ పవర్", T.superpower + 0.5, T.r3 - B - 0.05),
    (3, "అడవుల నాశనం", T.not_bats - 0.1, T.ban_q - B - 0.05),
    ("?", "కల్లు బంద్ చేయాలా?", T.no_ban - 0.1, T.solution - B - 0.05),
    ("💡", "సొల్యూషన్", T.solution + 0.6, T.opinion - B - 0.05),
]

# the creator's English fact cards (two fixed: 83% from the same 2010 round as the 0; link "suspected")
def _ln(*parts):
    return tuple(parts)


CARDS = [
    ((_ln(("1998 Malaysia", GOLD)), _ln(("student nobody believed → he was right ✅", WHITE))),
     T.correct, T.village - B),
    ((_ln(("Telangana: NO statewide toddy ban", TEAL)), _ln(("Jagtial & Karimnagar only (temporary)", WHITE))),
     T.no_ban + 0.3, T.link - B),
    ((_ln(("Toddy link: suspected", AMBER)), _ln(("NOT confirmed yet", WHITE))), T.not_confirmed, T.tappers - B),
    ((_ln(("Jagtial: ~18,890 toddy tappers affected", WHITE)),), T.thousands + 0.3, T.solution - B),
    ((_ln(("Bangladesh: ", GOLD), ("no cover → bats on 83% of nights", WHITE)),
      _ln(("full bamboo cover → 0 bats ✅", TEAL))), T.not_one, T.cheap - B),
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
def header_sprite(n, title):
    if isinstance(n, int):
        b = g.surface_to_pil(g.num_badge(n, 70))
    elif n == "💡":
        b = Image.open(__import__("io").BytesIO(__import__("cairosvg").svg2png(
            url=str(g.ICONS / "light-bulb.svg"), output_width=74, output_height=74))).convert("RGBA")
        b = g.soft_shadow(b, 6, 0.4, 3)
    else:
        b = g.surface_to_pil(g.num_badge(n, 70, AMBER))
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
        g.draw_background(c, t)
        env = g.fade(t, a, 0.22) * (1 - clamp((t - (b - 0.18)) / 0.18) if i + 1 < len(SHOTS) else 1)
        c.push_group()
        SCENES[spec](c, t)
        c.pop_group_to_source()
        c.paint_with_alpha(max(0.0, env))
        draw_header(c, t)
        draw_cards(c, t)
        if prev and prev[0] == "avatar":
            u = clamp((t - a) / MORPH)
        elif i == 0:
            u = 1.0
        else:
            u = 1.0
        if i == 0:
            sc = ease_out_back((t - 0.25) / 0.4) if t >= 0.25 else 0.0
            if sc > 0:
                c.save()
                c.translate(CIRC[0], CIRC[1])
                c.scale(sc, sc)
                c.translate(-CIRC[0], -CIRC[1])
                draw_avatar(c, av, 1.0)
                c.restore()
        else:
            draw_avatar(c, av, u, prev[3]["z"][1] if prev and prev[0] == "avatar" else 1.0)
    else:
        z0, z1 = spec["z"]
        z = lerp(z0, z1, ease((t - a) / max(0.1, b - a)))
        if prev and prev[0] == "scene" and t < a + MORPH:
            g.draw_background(c, t)
            u = 1 - clamp((t - a) / MORPH)
            draw_avatar(c, av, u, z)
        else:
            draw_avatar(c, av, 0.0, z)
        # soft bottom gradient so titles and captions read over the shirt
        gr = cairo.LinearGradient(0, 1000, 0, 1920)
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
            el = time.time() - t_start
            print(f"  frame {fi - f0}/{f1 - f0}  t={t:6.2f}  {el:5.0f}s", flush=True)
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
def flutter(dur=0.7, rate=13.0):
    n = int(dur * mm.SR)
    tt = np.arange(n) / mm.SR
    x = mm.RNG.standard_normal(n)
    band = mm.smooth(x, 6) - mm.smooth(x, 40)
    env = (0.5 + 0.5 * np.sin(2 * np.pi * rate * tt)) ** 3 * np.sin(np.pi * tt / dur)
    out = band * env
    return out / (np.max(np.abs(out)) + 1e-9) * 0.4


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


def tick():
    return mm.pop(dur=0.05, low=1800.0, high=3200.0)


def music_and_sfx(total):
    music = mm.write_wav(TMP / "music.wav", mm.music("awareness", total + 0.5))
    track = np.zeros(int((total + 0.5) * mm.SR))
    whoosh, riser, boom, chime, shimmer = mm.whoosh(), mm.riser(), mm.boom(), mm.chime(), mm.shimmer()
    pop1, pop2 = mm.pop(), mm.pop(dur=0.12, low=420.0, high=1300.0)
    ding = mm.pop(dur=0.3, low=900.0, high=2200.0)
    thud = mm.boom(0.45)

    def at(clip, t, gain):
        mm.place(track, clip, max(0.0, t), gain)
    for kind, a, _, _ in SHOTS[1:]:
        at(whoosh, a - 0.25, 0.8)
    for n, _, a, _ in HEADERS:
        at(pop1, a, 0.45)
    for _, a, _ in CARDS:
        at(pop2, a, 0.4)
    # hook
    at(pop1, T.kallu, 0.4)
    for k in range(10):
        at(tick(), T.k2000 + 0.1 * k, 0.18)
    at(flutter(0.9), T.bats - 0.1, 0.5)
    for k in range(6):
        at(tick(), T.crore5 + 0.14 * k, 0.18)
    at(boom, T.nipah_q - 0.05, 0.7)
    at(pop2, T.ippude, 0.4)
    for k in range(3):
        at(pop1, T.three + 0.22 * k, 0.4)
    at(shimmer, T.solution1 + 0.5, 0.35)
    # reason 1
    at(boom, T.r1 - 0.05, 0.55)
    at(pop1, T.malaysia, 0.4)
    for k in range(10):
        at(pop2, T.hundreds + 0.054 * k, 0.12)
    at(pop1, T.student + 0.25, 0.35)
    for k in range(3):
        at(mm.pop(dur=0.14, low=200.0, high=500.0), T.nobody - 0.1 + 0.12 * k, 0.35)
    at(ding, T.correct, 0.5)
    at(thud, T.correct + 0.1, 0.5)
    at(whoosh, T.nipah_word, 0.5)
    at(ding, T.virus_named, 0.35)
    at(whoosh, T.fever, 0.35)
    # reason 2
    at(boom, T.r2 - 0.05, 0.55)
    at(flutter(1.2, 10), T.superpower + 0.35, 0.45)
    at(shimmer, T.sp_word, 0.4)
    for k in range(6):
        at(mm.pop(dur=0.08, low=600.0, high=1600.0), T.deadly + 0.15 + 0.18 * k + 0.55, 0.3)
    at(ding, T.no_sick, 0.45)
    at(flutter(0.6), T.chain_bat, 0.35)
    at(pop1, T.chain_pot, 0.4)
    at(mm.pop(dur=0.2, low=300.0, high=700.0), T.saliva + 0.9, 0.4)
    at(pop1, T.chain_drink, 0.4)
    at(thud, T.rare_word - 0.05, 0.75)
    # reason 3
    at(riser, T.r3 - 0.05 - len(riser) / mm.SR, 0.45)
    at(boom, T.r3 - 0.05, 0.8)
    for k in range(4):
        at(mm.clink(0.55), T.we_destroyed + 0.35 + 0.28 * k, 0.3)
    at(crackle(2.6), T.malaysia_fire, 0.5)
    at(flutter(1.3), T.to_farms, 0.45)
    # ban
    at(boom, T.ban_q - 0.05, 0.4)
    at(pop1, T.no_ban + 0.35, 0.4)
    at(ding, T.districts, 0.35)
    at(ding, T.karimnagar, 0.35)
    at(pop2, T.temporary, 0.4)
    at(pop1, T.not_confirmed - 0.2, 0.45)
    for k in range(14):
        at(tick(), T.thousands - 0.1 + 0.1 * k, 0.16)
    at(mm.pop(dur=0.2, low=180.0, high=400.0), T.livelihood, 0.5)
    # solution
    at(riser, T.solution - 0.1 - len(riser) / mm.SR, 0.4)
    at(shimmer, T.solution - 0.05, 0.6)
    at(pop1, T.bangladesh, 0.4)
    for k in range(6):
        at(mm.clink(0.7 + 0.05 * k), T.bamboo + 0.15 * k, 0.18)
    for k in range(10):
        at(tick(), T.ten_nights + 0.05 * k, 0.14)
    for k in range(8):
        at(flutter(0.25), T.eight + 0.16 * k, 0.25)
    at(mm.pop(dur=0.12, low=250.0, high=600.0), T.not_one + 0.35, 0.5)
    at(ding, T.not_one, 0.5)
    at(ding, T.lives_safe + 0.2, 0.4)
    at(ding, T.work_safe + 0.2, 0.4)
    at(pop1, T.cheap, 0.4)
    # verdict + close
    at(pop1, T.listen - 0.2, 0.4)
    at(mm.pop(dur=0.14, low=200.0, high=500.0), T.stop_word, 0.5)
    at(ding, T.safe_tap, 0.45)
    at(shimmer, T.real, 0.4)
    at(pop1, T.opinion + 0.1, 0.4)
    at(pop1, T.comment - 0.15, 0.45)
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
           f"[1:a]{fmt},atrim=0:{D},volume=-10dB,afade=t=in:d=1.0,afade=t=out:st={t1 - t0 - 1.5:.3f}:d=1.5[mu];"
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


def mix_final(picture, t0, t1, ass, mix, gain, final, platform, window=None):
    ec = EC_START - t0
    sub = f"ass=filename='{ass}':fontsdir='{FONTS}':shaping=complex"
    vfc = (f"[0:v]setpts=PTS-STARTPTS[v0];"
           f"[1:v]scale={W}:{H},format=rgba,fade=in:st={max(0, ec):.3f}:d=0.4:alpha=1[ec];"
           f"[v0][ec]overlay=0:0:shortest=1[v1];[v1]{sub}[v]")
    afc = f"[2:a]volume={gain:.2f}dB,alimiter=limit=0.89:level=disabled[a]"
    out_opts = ["-t", f"{t1 - t0:.3f}"]
    run(["ffmpeg", "-y", "-v", "error", "-i", picture, "-loop", "1", "-i", end_card(platform), "-i", mix,
         "-filter_complex", vfc + ";" + afc, "-map", "[v]", "-map", "[a]"] + out_opts +
        ["-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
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
        events = caption_events()
        ass = TMP / "captions_window.ass"
        write_captions(events, t0, ass)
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
