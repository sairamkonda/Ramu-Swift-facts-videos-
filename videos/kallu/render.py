#!/usr/bin/env python3
"""Render the kallu reel ("మీరు అసలైన కల్లు లవర్ ఐతే..."), Script D, as a cinematic animation.

  python3 videos/kallu/render.py                  # -> out/kallu/final_youtube.mp4 + final_instagram.mp4 + final.srt
  python3 videos/kallu/render.py --shots          # shot timings
  python3 videos/kallu/render.py --still 3,12     # a sheet of test frames (output seconds)
  python3 videos/kallu/render.py --window 10 20   # picture + mix for a window only (preview_window.mp4)
  python3 videos/kallu/render.py --reuse          # keep the rendered picture; redo captions, audio and mix

Only HeyGen's voice is used, and its avatar on lines 1 and 10; none of HeyGen's own graphics. The avatar is pushed in
so HeyGen's burned-in pills fall below y 1640, and a dark earth band covers that strip. Every other line is a drawn
shot (list in notes.md): the dawn grove, the stalk not the trunk, the tapper's climb, the slice and the pot, neera,
the yeast, the kallu calendar with its three seasons, munjalu, the three-day wait, the winter ఈత, the cut that heals,
rain and festival, the unlocked fact and the 25-year time-lapse. Original score (score.py) ducked under the voice;
earshot sound design; Telugu captions (Ramabhadra); corner badge; logo end card (Subscribe / Follow).
"""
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
import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(REPO / "videos" / "supermoon"))
sys.path.insert(0, str(HERE))
import build_reel as br  # noqa: E402
import gfx as g  # noqa: E402
import cine as cn  # noqa: E402
import kit as k  # noqa: E402
from gfx import W, H, NAVY, clamp, ease, ease_out, lerp, blit  # noqa: E402
from kit import WHITE, CREAM, GOLD, SAFFRON, ROSE, CORAL, TEAL, ICE, RED, INK  # noqa: E402

SRC = HERE / "sources"
AVATAR_RAW = SRC / "heygen.mp4"
OUT = REPO / "out" / "kallu"
TMP = REPO / "tmp" / "kallu"
AVATAR = TMP / "avatar_edit.mov"
SFX_DIR = TMP / "sfx"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.2, 0.26, 0.18, 0.05, 2.2
PAUSE_KEEP = {}                  # filled from cues (longer beats)
FACE = (494.0, 530.0)            # face centre in the 1080x1920 avatar frame
AV_Z = 1.35                      # avatar push-in: HeyGen's pills then sit below y 1640
PANEL_Y = 1622                   # the opaque earth band starts here on avatar shots
CAP_MARGIN_V = 420


def run(cmd):
    return br.run([str(c) for c in cmd])


# --------------------------------------------------------------------------------------------- voice edit ---
import importlib.util  # noqa: E402


def _local(name):
    """Import this folder's module (supermoon has its own cues.py and score.py on the path)."""
    spec = importlib.util.spec_from_file_location(f"kallu_{name}", HERE / f"{name}.py")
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
          f"unsharp=5:5:0.55,format=yuv420p,tpad=stop_mode=clone:stop_duration=4[v];"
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
    ("avatar_open", T.moodu - B, "flash"),
    ("stalk_reveal", T.l2 - B, "whip"),
    ("climb", T.gouda - B, "cut"),
    ("slice", T.kona - B, "cut"),
    ("neera", T.l3 - B, "flash"),
    ("yeast", T.kani3 - B, "cut"),
    ("calendar", T.l4 - B, "whip"),
    ("poddadu", T.moga - B, "cut"),
    ("parupu", T.l5 - B, "whip"),
    ("munjalu", T.manam - B, "cut"),
    ("pandu", T.l6 - B, "whip"),
    ("three_days", T.kani6 - B, "cut"),
    ("winter", T.l7 - B, "dissolve"),
    ("eetha_night", T.gatu - B, "cut"),
    ("compare", T.thiyyaga - B, "cut"),
    ("heal", T.l8 - B, "whip"),
    ("rain", T.anduke - B, "cut"),
    ("festival", T.panduga - B, "flash"),
    ("unlock", T.l9 - B, "flash"),
    ("timelapse", T.thati9 - B, "cut"),
    ("older", T.mee_ooru - B, "dissolve"),
    ("avatar_close", T.l10 - B, "flash"),
]
XF = {"dissolve": 0.40}


def shot_index(t):
    i = 0
    for j, s in enumerate(SHOTS):
        if t >= s[1]:
            i = j
    return i


def shot_end(i):
    return SHOTS[i + 1][1] if i + 1 < len(SHOTS) else OUT_TOTAL


# ----------------------------------------------------------------------------------------------- helpers ---
def u_of(t, a, b):
    return clamp((t - a) / max(1e-3, b - a))


def zoom(c, z, cx, cy):
    c.translate(cx, cy)
    c.scale(z, z)
    c.translate(-cx, -cy)


def shake(c, t, t0, amp=14, dur=0.35):
    if t0 <= t < t0 + dur:
        kk = 1 - (t - t0) / dur
        c.translate(amp * kk * math.sin(t * 91), amp * kk * math.cos(t * 77))


def popb(c, spr, x, y, t, t0, dur=0.35, t1=None, sc=1.0, a=1.0, rot=0.0):
    st = g.pop(t, t0, dur, t1)
    if st:
        blit(c, spr, x, y, st[0] * sc, st[1] * a, rot)


def scrim(c, x, y, w, h, a):
    if a <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(w / 2, h / 2)
    gr = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    gr.add_color_stop_rgba(0, 0.02, 0.01, 0.01, 0.62 * a)
    gr.add_color_stop_rgba(0.6, 0.02, 0.01, 0.01, 0.40 * a)
    gr.add_color_stop_rgba(1, 0.02, 0.01, 0.01, 0.0)
    c.set_source(gr)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.fill()
    c.restore()


def te(c, s, x, y, t, t0, t1=None, size=110, col=WHITE, glow=GOLD, slam=False, a=1.0):
    ta, tb = t0 - B, None if t1 is None else t1 - B
    if t >= ta and (tb is None or t < tb):
        al = min(1.0, (t - ta) / 0.2) * (1.0 if tb is None else min(1.0, (tb - t) / 0.25)) * a
        wdt = min(980, k.te_title(s, size, tuple(col), tuple(glow) if glow else None).get_width())
        scrim(c, x, y, wdt * 1.35 + 120, size * 2.3, al)
    k.draw_te(c, s, x, y, t, t0 - B, None if t1 is None else t1 - B, size, col, glow, slam, a)


def chip(c, s, x, y, t, t0, col=GOLD, size=44, t1=None, sc=1.0):
    popb(c, k.chip(s, size, col), x, y, t, t0 - B, 0.35, None if t1 is None else t1 - B, sc)


@lru_cache(maxsize=None)
def corner_badge():
    im = Image.open(BRAND / "corner-badge.png").convert("RGBA")
    im = im.resize((int(im.width * 0.66), int(im.height * 0.66)), Image.LANCZOS)
    return g.pil_to_surface(im)


def surface_array(s):
    s.flush()
    return np.ndarray((H, s.get_stride() // 4, 4), np.uint8, buffer=s.get_data())[:, :W]


def whip_blur(s, amt):
    """Horizontal motion smear for whip pans."""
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


@lru_cache(maxsize=None)
def icon(name, size):
    return cn.icon(name, size)


def label_line(c, x0, y0, x1, y1, a, col=WHITE):
    if a <= 0:
        return
    k.set_c(c, col, 0.85 * a)
    c.set_line_width(3)
    c.move_to(x0, y0)
    c.line_to(x1, y1)
    c.stroke()
    c.arc(x1, y1, 7, 0, 2 * math.pi)
    c.fill()


def ring_halo(c, x, y, r, t, t0, col=GOLD):
    if t < t0:
        return
    u = clamp((t - t0) / 0.5)
    cn.add_blit(c, cn.halo(int(r * 1.6), col), x, y, 1.0, 0.45 * u)
    k.set_c(c, col, 0.9 * u)
    c.set_line_width(5)
    c.arc(x, y, r * (1.25 - 0.25 * ease_out(u)), 0, 2 * math.pi)
    c.stroke()


def counter(c, val, x, y, size, col=GOLD, suffix="", a=1.0):
    blit(c, k.te_title(f"{val}{suffix}", size, col, col, 0.45, "InterDisplay-Black.otf"), x, y, 1.0, a)


def small_wheel(c, t, t0, focus, x=150, y=430, r=108, rot_to=0.0):
    u = ease(u_of(t, t0 - B, t0 - B + 0.6))
    rot = lerp(rot_to + 0.9, rot_to, u)
    k.calendar_wheel(c, x, y, r, rot, {focus}, clamp((t - t0 + B) / 0.3), t, focus)


def season_rot(j):
    """Rotation that brings season j's middle to the top of the wheel."""
    _, m0, m1, _, _ = k.SEASONS[j]
    mid = (m0 + m1 + 1) / 2
    return -mid * 2 * math.pi / 12


# ---------------------------------------------------------------------------------------------- scenery ---
FAR = ((40, 360, 21), (170, 300, 22), (320, 420, 23), (470, 330, 24), (640, 380, 25), (790, 300, 26),
       (930, 400, 27), (1070, 340, 28))
MID = ((-20, 620, 31), (230, 520, 32), (880, 600, 33), (1110, 680, 34))


def grove(c, t, kind="dawn", horizon=1260, sun=None, drift=0.0, near=True, stars=0.0, haze_col=None):
    k.sky(c, kind, t, horizon, sun, stars)
    k.palm_row(c, t, horizon + 4, FAR, True, drift * 0.3, 1.0, 0.75)
    if haze_col:
        k.haze(c, horizon - 60, 220, haze_col, 0.35)
    if near:
        k.palm_row(c, t, horizon + 30, MID, True, drift, 1.0, 1.0)
    k.ground(c, horizon + 10, (10, 8, 8))


def hero_palm_lit(c, x, base, h, seed=11, sex=None, ripe=0.0, pot=False, light=0.4, sc=1.0):
    spr = k.palmyra_sprite(h, seed, False, sex, round(ripe, 1), 0.0, pot, light)
    blit(c, spr, x, base - spr.get_height() / 2 * sc, sc)
    return x, base - (h + 10) * sc + 0.3 * h * sc        # crown centre


# --------------------------------------------------------------------------------------------- the shots ---
def sh_hook(c, t, t0, t1):
    u = u_of(t, t0, t1)
    c.save()
    zoom(c, 1.0 + 0.10 * ease(u), 540, 1000)
    grove(c, t, "dawn", 1280, (300, 1210 - 90 * u, 70), drift=-30 * u, stars=0.25)
    # hero silhouette palm with a climbing tapper and a pot at the crown
    spr = k.palmyra_sprite(1500, 41, True, None, 0.0, 0.0, True)
    blit(c, spr, 790, 1720 - spr.get_height() / 2)
    k.tapper(c, 790 - 22, 1180 - 120 * u, 230, t * 0.9, True, 1, trunk_w=44)
    k.fireflies(c, t, 0.5, 18, 5, 900, 1500)
    c.restore()
    te(c, "అసలైన", 540, 380, t, T.asalaina, size=92, col=CREAM)
    te(c, "కల్లు లవర్?", 540, 520, t, T.kallu_lover, size=150, col=WHITE, glow=SAFFRON, slam=True)
    if t >= T.kallu_lover - B:
        popb(c, icon("red-heart", 120), 850, 440, t, T.kallu_lover - B + 0.15, 0.4, rot=0.2)


def sh_stalk_reveal(c, t, t0, t1):
    u = u_of(t, t0, t1)
    tilt = ease(u_of(t, T.putha - B - 0.5, T.putha - B + 0.35))
    c.save()
    k.sky(c, "gold", t, 1500, (820, 1300 - 300 * tilt, 60))
    c.translate(0, -1500 + 1500 * tilt)            # start low on the trunk, tilt up to the crown
    zoom(c, 1.0 + 0.04 * u, 540, 960)
    spr = k.palmyra_sprite(3000, 11, False, "male", 0.0, 0.0, True, 0.5)
    blit(c, spr, 540, 3420 - spr.get_height() / 2)
    c.restore()
    # trunk: crossed out
    if tilt < 0.5:
        a = 1 - tilt * 2
        if t >= T.kandam - B:
            g.draw_cross(c, 540, 1000, 170, k.RED, ease_out(u_of(t, T.kandam - B, T.kandam - B + 0.3)))
        te(c, "కాండం నుంచి కాదు", 540, 420, t, T.l2, size=96, col=WHITE, glow=RED, a=a)
    if tilt > 0.5:
        ring_halo(c, 560, 1100, 170, t, T.putha - B + 0.25)
        te(c, "పూత కొమ్మ నుంచి!", 540, 360, t, T.putha + 0.1, size=104, col=WHITE, glow=k.LEAFG, slam=True)
        if t >= T.putha:
            g.draw_check(c, 800, 1180, 90, TEAL, ease_out(u_of(t, T.putha, T.putha + 0.35)))


def sh_climb(c, t, t0, t1):
    u = u_of(t, t0, t1)
    grove(c, t, "dawn", 1500, (860, 1400 - 120 * u, 60), drift=-20 * u, near=False, stars=0.15)
    # the trunk scrolls down as he climbs; the camera follows him
    scroll = (t - t0) * 150
    c.save()
    zoom(c, 1.0 + 0.06 * u, 540, 960)
    k.palmyra_trunk(c, 560, 2400, 560, -200, 78, 72, True, rings=False)
    k.set_c(c, (52, 40, 34), 0.8)
    c.set_line_width(5)
    for j in range(-2, 30):
        y = (j * 70 + scroll) % 2300 - 150
        c.move_to(484, y)
        c.curve_to(520, y + 16, 600, y + 16, 636, y)
        c.stroke()
    k.tapper(c, 484, 1080, 520, (t - t0) * 0.75, True, 1, knife=False, trunk_w=152)
    c.restore()
    if t >= T.moku - B:
        a = clamp((t - T.moku + B) / 0.3)
        label_line(c, 260, 880, 360, 1010, a, CREAM)
        popb(c, k.chip("మోకు", 50, GOLD), 220, 840, t, T.moku - B)
    if t >= T.rendusarlu - B:
        popb(c, icon("sunrise-over-mountains", 110), 330, 330, t, T.rendusarlu - B)
        popb(c, icon("full-moon", 100), 750, 330, t, T.rendusarlu - B + 0.15)
        te(c, "రోజుకు 2 సార్లు", 540, 470, t, T.rendusarlu, size=96, col=WHITE, glow=GOLD, slam=True)


def stalk_scene(c, t, x0=-60, y0=420, x1=640, y1=980, w=190, fresh=1.0, sky_kind="gold", sun=(860, 380, 50)):
    k.sky(c, sky_kind, t, 2000, sun)
    # blurred crown behind
    spr = k.palmyra_sprite(2600, 12, True)
    blit(c, spr, 360, 1500, 1.0, 0.55)
    k.stalk(c, x0, y0, x1, y1, w, 0.0, fresh)


def sh_slice(c, t, t0, t1):
    u = u_of(t, t0, t1)
    c.save()
    zoom(c, 1.05 + 0.05 * u, 600, 1000)
    stalk_scene(c, t, fresh=0.6 + 0.4 * clamp((t - T.kosi + B) / 0.2))
    # the knife comes down and a thin slice falls away
    tk = T.kosi - B
    if t < tk + 0.25:
        sw = clamp((t - (tk - 0.4)) / 0.4)
        k.knife(c, 700 + 40 * sw, 860 + 160 * ease(sw), 2.2 - 0.5 * sw, 300, 1.0)
    if t >= tk:
        v = t - tk
        sx, sy = 660 + 140 * v, 1000 + 400 * v + 900 * v * v
        c.save()
        c.translate(sx, sy)
        c.rotate(v * 6)
        c.scale(0.35, 1.0)
        k.set_c(c, (240, 226, 190))
        c.arc(0, 0, 90, 0, 2 * math.pi)
        c.fill()
        c.restore()
        # drops start
        for j in range(6):
            tj = tk + 0.35 + j * 0.42
            if t >= tj:
                yy = 1040 + (t - tj) * 1400
                if yy < 1900:
                    k.drop(c, 660, yy, 13)
    # the pot swings in under the tip
    if t >= T.kunda - B:
        v = ease_out(u_of(t, T.kunda - B, T.kunda - B + 0.5))
        k.pot(c, 690 + 300 * (1 - v), 1080 + 200 * (1 - v), 330, 0.0)
        k.set_c(c, (200, 170, 110))
        c.set_line_width(6)
        c.move_to(560, 940)
        c.line_to(690 + 300 * (1 - v) - 50, 1110 + 200 * (1 - v))
        c.stroke()
    c.restore()
    te(c, "కొమ్మ కొన సన్నగా కోసి", 540, 300, t, T.kona, size=84, col=WHITE, glow=GOLD)
    if t >= T.kunda - B:
        te(c, "కుండ కడతడు", 540, 430, t, T.kunda, size=84, col=WHITE, glow=SAFFRON, slam=True)


def pot_cutaway(c, cx, top, w, level, foam=0.0, t=0.0):
    """The pot with an x-ray look inside: sap filling it up to level."""
    h = w * 1.1
    k.pot(c, cx, top, w, foam)
    c.save()
    g._pot_path(c, cx, top, w, h)
    c.clip()
    wy = top + h * (0.95 - 0.75 * level)
    gr = cairo.LinearGradient(0, wy, 0, top + h)
    gr.add_color_stop_rgba(0, 1, 0.98, 0.92, 0.55)
    gr.add_color_stop_rgba(1, 0.95, 0.90, 0.80, 0.70)
    c.set_source(gr)
    c.rectangle(cx - w, wy, 2 * w, top + h - wy + 10)
    c.fill()
    k.set_c(c, WHITE, 0.85)
    c.set_line_width(5)
    c.move_to(cx - w, wy)
    for j in range(21):
        xx = cx - w + j * w / 10
        c.line_to(xx, wy + 5 * math.sin(t * 4 + j * 0.8))
    c.stroke()
    c.restore()


def warm_room(c, t):
    c.set_source_surface(k.sky_surface("warm", 1500), 0, 0)
    c.paint()
    cn.add_blit(c, cn.halo(700, (255, 170, 90)), 540, 900, 1.0, 0.35)
    k.fireflies(c, t, 0.35, 16, 12, 200, 1500)


def sh_neera(c, t, t0, t1):
    u = u_of(t, t0, t1)
    warm_room(c, t)
    c.save()
    zoom(c, 1.0 + 0.06 * u, 540, 900)
    px = lerp(540, 390, ease(u_of(t, T.ruchi - B, T.ruchi - B + 0.5)))
    for j in range(8):
        tj = t0 + j * 0.35
        if t >= tj:
            yy = 360 + (t - tj) * 1300
            if yy < 640:
                k.drop(c, px, yy, 14)
    pot_cutaway(c, px, 640, 440, 0.25 + 0.25 * u, 0.0, t)
    c.restore()
    te(c, "నీరా", px, 330, t, T.neera, size=170, col=WHITE, glow=k.LEAFG, slam=True)
    if t >= T.mathu - B:
        a = clamp((t - T.mathu + B) / 0.3)
        k.meter(c, 800, 760, 120, 0.0, 8, None, GOLD, a)
        counter(c, 0, 800, 690, 70, TEAL, "%", a)
        popb(c, k.chip("మత్తు జీరో", 42, TEAL), 800, 840, t, T.mathu - B + 0.1)
    if t >= T.ruchi - B:
        popb(c, k.soda_glass(200), 810, 1120, t, T.ruchi - B, 0.4)
        popb(c, k.chip("Limca లెక్క!", 42, (190, 230, 90)), 810, 1330, t, T.ruchi - B + 0.15)


def clock_face(c, cx, cy, r, ang, a=1.0):
    k.set_c(c, (30, 20, 14), 0.85 * a)
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.fill()
    k.set_c(c, CREAM, a)
    c.set_line_width(6)
    c.arc(cx, cy, r, 0, 2 * math.pi)
    c.stroke()
    for j in range(12):
        aa = j * math.pi / 6
        c.move_to(cx + math.cos(aa) * r * 0.8, cy + math.sin(aa) * r * 0.8)
        c.line_to(cx + math.cos(aa) * r * 0.92, cy + math.sin(aa) * r * 0.92)
        c.stroke()
    c.set_line_width(8)
    c.move_to(cx, cy)
    c.line_to(cx + math.cos(ang / 12 - math.pi / 2) * r * 0.5, cy + math.sin(ang / 12 - math.pi / 2) * r * 0.5)
    c.stroke()
    c.set_line_width(5)
    c.move_to(cx, cy)
    c.line_to(cx + math.cos(ang - math.pi / 2) * r * 0.78, cy + math.sin(ang - math.pi / 2) * r * 0.78)
    c.stroke()


def sh_yeast(c, t, t0, t1):
    u = u_of(t, t0, t1)
    warm_room(c, t)
    ferm = ease(u_of(t, T.kalluga - B, T.beer - B + 0.3))
    c.save()
    zoom(c, 1.0 + 0.05 * u, 540, 1000)
    pot_cutaway(c, 400, 760, 440, 0.55, ferm * 0.9, t)
    k.bubbles(c, t, 300, 500, 780, 380, int(10 + 30 * ferm), 4, 0.7 * (0.3 + ferm), 12)
    c.restore()
    clock_face(c, 400, 400, 150, (t - t0) * 14, clamp((t - t0) / 0.3) * (1 - 0.7 * ferm))
    chip(c, "కొన్ని గంటల్లోనే", 400, 600, t, T.kani3, CREAM, 40)
    # yeast drifting in from the air and into the pot
    if t >= T.yeast - B:
        r = np.random.default_rng(8)
        for j in range(14):
            tj = T.yeast - B + j * 0.09
            if t < tj:
                continue
            v = min(1.0, (t - tj) / 1.4)
            sx, sy = r.uniform(600, 1050), r.uniform(150, 500)
            x = lerp(sx, 400 + r.uniform(-90, 90), ease(v))
            y = lerp(sy, 780 + r.uniform(0, 40), ease(v)) + 20 * math.sin(t * 3 + j)
            blit(c, k.yeast_sprite(30, j % 3, j % 2 == 0), x, y, 1.0 + 0.3 * math.sin(t * 4 + j), 1 - 0.6 * v ** 3)
        popb(c, k.chip("గాల్లోని ఈస్ట్", 42, (240, 210, 120)), 800, 300, t, T.yeast - B)
    # the meter climbs to 4-6 % and a beer mug lands next to it
    if t >= T.kalluga - B:
        a = clamp((t - T.kalluga + B) / 0.3)
        val = 5.0 * ferm
        k.meter(c, 820, 860, 140, val, 8, None, GOLD, a)
        counter(c, "4-6" if ferm > 0.95 else f"{val:.0f}", 820, 790, 64, GOLD if ferm < 0.95 else SAFFRON,
                "%", a)
    if t >= T.beer - B:
        popb(c, k.beer_mug(150), 820, 1130, t, T.beer - B, 0.4)
        popb(c, k.chip("బీర్ అంత మత్తు!", 42, SAFFRON), 820, 1320, t, T.beer - B + 0.15)


def night_bg(c, t, kind="night"):
    k.sky(c, kind, t, 1700, None, 1.0)
    k.palm_row(c, t, 1730, FAR, True, -8 * t, 1.0, 0.8)


def sh_calendar(c, t, t0, t1):
    u = u_of(t, t0, t1)
    night_bg(c, t, "dusk")
    v = ease_out(u_of(t, t0, t0 + 0.7))
    turn = ease(u_of(t, T.feb - B, T.feb - B + 0.8))
    rot = lerp(-2.0 * (1 - v) + 0.15 * u_of(t, t0, T.feb), season_rot(0), turn)
    lit = None if turn < 0.5 else frozenset({0})
    c.save()
    zoom(c, 1.0 + 0.12 * turn, 540, 900 - 380 * turn)
    k.calendar_wheel(c, 540, 960, 380 * (0.6 + 0.4 * v), rot, lit, v, t, 0 if turn >= 0.5 else None)
    c.restore()
    te(c, "కల్లు క్యాలెండర్", 540, 300, t, T.l4, T.feb, size=110, col=WHITE, glow=GOLD, slam=True)
    te(c, "పొద్దాడు", 540, 300, t, T.feb + 0.5, size=130, col=WHITE, glow=GOLD, slam=True)
    chip(c, "ఫిబ్రవరి - మార్చి", 540, 1560, t, T.feb, GOLD, 48)


def season_shot(c, t, t0, t1, j, title, months, sky_kind, sun, sex, ripe, col, seed):
    u = u_of(t, t0, t1)
    c.save()
    zoom(c, 1.0 + 0.07 * u, 540, 1100)
    k.sky(c, sky_kind, t, 1600, sun, 0.0, 1.0)
    k.palm_row(c, t, 1620, FAR, True, -15 * u, 1.0, 0.6)
    hero_palm_lit(c, 600, 2050, 1900, seed, sex, ripe, False, 0.5)
    c.restore()
    small_wheel(c, t, t0 + B, j, rot_to=season_rot(j))
    te(c, title, 640, 270, t, t0 + B, size=118, col=WHITE, glow=col, slam=True)
    chip(c, months, 640, 400, t, t0 + B + 0.25, col, 40)


def sh_poddadu(c, t, t0, t1):
    season_shot(c, t, t0, t1, 0, "పొద్దాడు", "ఫిబ్రవరి - మార్చి", "dawn", (880, 1520, 60), "male", 0.0, GOLD, 51)
    if t >= T.moga - B:
        ring_halo(c, 620, 900, 210, t, T.moga - B, GOLD)
        label_line(c, 330, 1010, 470, 950, clamp((t - T.moga + B) / 0.3), CREAM)
        popb(c, k.chip("మొగ చెట్టు", 44, GOLD), 230, 1050, t, T.moga - B)
    chip(c, "పెద్ద సీజన్", 860, 1080, t, T.season, SAFFRON, 44)
    if t >= T.litres - B:
        v = ease_out(u_of(t, T.litres - B, T.litres - B + 0.9))
        k.set_c(c, (16, 10, 6), 0.7 * clamp((t - T.litres + B) / 0.2))
        g.rounded_rect(c, 140, 1140, 800, 220, 40)
        c.fill()
        counter(c, int(round(20 * v)), 470, 1250, 150, GOLD, "+")
        blit(c, k.te_title("లీటర్లు", 70, CREAM, GOLD, 0.4), 750, 1262)


def sh_parupu(c, t, t0, t1):
    season_shot(c, t, t0, t1, 1, "పరుపు తాడు", "ఏప్రిల్ - జూన్", "day", (860, 1150, 70), "female", 0.0, ROSE, 52)
    if t >= T.aada - B:
        ring_halo(c, 610, 1010, 200, t, T.aada - B, ROSE)
        label_line(c, 320, 1150, 470, 1060, clamp((t - T.aada + B) / 0.3), CREAM)
        popb(c, k.chip("ఆడ చెట్టు", 44, ROSE), 230, 1190, t, T.aada - B)


def sh_munjalu(c, t, t0, t1):
    u = u_of(t, t0, t1)
    k.sky(c, "day", t, 1500, (840, 300, 70))
    cn.add_blit(c, cn.halo(560, (255, 240, 200)), 540, 900, 1.0, 0.5)
    v = ease_out(u_of(t, t0, t0 + 0.45))
    blit(c, k.munjalu_sprite(760), 540, 920, (0.6 + 0.4 * v) * (1.0 + 0.05 * u), v)
    for j in range(6):
        tj = t0 + 0.3 + j * 0.12
        if t >= tj:
            ph = (t - tj) * 2
            cn.add_blit(c, g.soft_dot(10, (255, 255, 240)), 540 + 300 * math.cos(j * 1.1),
                        900 + 240 * math.sin(j * 1.7), 1.0 + 0.4 * math.sin(ph * 6), 0.8)
    te(c, "ముంజలు!", 540, 340, t, T.munjalu, size=150, col=WHITE, glow=ROSE, slam=True)


def sh_pandu(c, t, t0, t1):
    rp = clamp((t - T.kayalu + B) / 0.8) if t >= T.kayalu - B else 0.0
    season_shot(c, t, t0, t1, 2, "పండు తాడు", "జూన్ - డిసెంబర్", "gold", (860, 1500, 60), "female",
                round(rp * 4) / 4, SAFFRON, 53)
    if t >= T.kayalu - B:
        ring_halo(c, 610, 1010, 200, t, T.kayalu - B, SAFFRON)
        popb(c, k.chip("కాయలు పండినంక", 44, SAFFRON), 300, 1190, t, T.kayalu - B)


@lru_cache(maxsize=None)
def sky_blend(a, b, u100):
    s, c = g.new_surface(W, H)
    c.set_source_surface(k.sky_surface(a, 2000), 0, 0)
    c.paint()
    c.set_source_surface(k.sky_surface(b, 2000), 0, 0)
    c.paint_with_alpha(u100 / 100)
    return s


def sh_three_days(c, t, t0, t1):
    dur = max(1.0, T.chukka - B - t0)
    p = clamp((t - t0) / dur) * 3.0                    # three days
    day = min(2, int(p))
    ph = p - int(p) if p < 3 else 1.0
    night = 0.5 - 0.5 * math.cos(ph * 2 * math.pi)     # day -> night -> day each cycle
    c.set_source_surface(sky_blend("day", "night", int(night * 20) * 5), 0, 0)
    c.paint()
    ang = math.pi * (1 + ph)
    sx, sy = 540 + 520 * math.cos(ang), 1100 + 700 * math.sin(ang)
    if night < 0.5:
        cn.add_blit(c, cn.halo(200, (255, 230, 160)), sx, sy, 1.0, 0.8 * (1 - night * 2))
    else:
        cn.add_blit(c, cn.halo(120, (220, 235, 255)), sx, sy, 1.0, 0.7 * (night * 2 - 1))
    blit(c, k.palmyra_sprite(2600, 12, True), 360, 1500, 1.0, 0.55)
    fresh = 1.0
    k.stalk(c, -60, 420, 640, 980, 190, 0.0, fresh)
    # a slice each day (knife flick), no drops until the third
    for d_ in range(3):
        td = t0 + dur * (d_ + 0.15) / 3
        if td - 0.3 < t < td + 0.15:
            sw = clamp((t - (td - 0.3)) / 0.3)
            k.knife(c, 700 + 40 * sw, 860 + 160 * ease(sw), 2.2 - 0.5 * sw, 280)
        popb(c, k.chip(f"రోజు {d_ + 1}", 50, GOLD if d_ < 2 else SAFFRON), 300 + 240 * d_, 1220, t,
             t0 + dur * d_ / 3, 0.3)
        if t >= t0 + dur * (d_ + 0.9) / 3 and d_ < 2:
            g.draw_cross(c, 300 + 240 * d_, 1320, 34, RED, 1.0)
    if t >= T.chukka - B:
        v = t - (T.chukka - B)
        yy = 1000 + v * 900
        cn.add_blit(c, cn.halo(110, (255, 250, 230)), 660, min(yy, 1150), 1.0, 0.8)
        k.drop(c, 660, min(yy, 1150), 22)
        te(c, "ఒక్క చుక్క!", 540, 380, t, T.chukka, size=130, col=WHITE, glow=SAFFRON, slam=True)
    else:
        te(c, "3 రోజులు ఆగాలి", 540, 380, t, T.kani6, size=110, col=WHITE, glow=GOLD)


def sh_winter(c, t, t0, t1):
    u = u_of(t, t0, t1)
    c.save()
    zoom(c, 1.0 + 0.08 * u, 540, 1000)
    k.sky(c, "winter", t, 1500, (300, 420, 46), 1.0)
    k.palm_row(c, t, 1510, FAR, True, -10 * u, 1.0, 0.7)
    k.mist(c, t, 1350, 0.9)
    spr = k.date_palm_sprite(1150)
    blit(c, spr, 600, 1600 - spr.get_height() / 2 + 120)
    k.ground(c, 1560, (8, 12, 20))
    k.mist(c, t * 1.3, 1560, 0.7)
    c.restore()
    te(c, "చలికాలం?", 540, 330, t, T.l7, size=110, col=ICE, glow=k.SKYB, t1=T.eetha)
    te(c, "ఈత కల్లు!", 540, 330, t, T.eetha, size=150, col=WHITE, glow=k.SKYB, slam=True)


def sh_eetha_night(c, t, t0, t1):
    u = u_of(t, t0, t1)
    nt = ease(u_of(t, T.rathri - B, t1))
    c.set_source_surface(sky_blend("winter", "dawn", int(nt * 20) * 5), 0, 0)
    c.paint()
    cn.draw_stars(c, t, 5, a=1 - nt, hmax=1400)
    ang = math.pi * (1.15 + 0.7 * nt)
    cn.draw_moon(c, 540 + 480 * math.cos(ang), 1200 + 900 * math.sin(ang), 90, 0.2, 1.0, 0.0, 0.6, 1 - nt * 0.7)
    c.save()
    zoom(c, 1.0 + 0.05 * u, 540, 1000)
    # a close-up of the date palm trunk with a V-cut and a pot tied under it
    k.set_c(c, (70, 52, 36))
    c.rectangle(380, -50, 320, 2100)
    c.fill()
    for j in range(16):
        y = j * 130 - 40
        k.set_c(c, (46, 34, 24))
        c.move_to(380, y)
        c.line_to(540, y + 60)
        c.line_to(700, y)
        c.line_to(700, y + 30)
        c.line_to(540, y + 90)
        c.line_to(380, y + 30)
        c.close_path()
        c.fill()
    cut = ease_out(u_of(t, T.gatu - B, T.gatu - B + 0.4))
    if cut > 0:
        k.set_c(c, (240, 222, 180))
        c.move_to(440, 700)
        c.line_to(540, 700 + 90 * cut)
        c.line_to(640, 700)
        c.line_to(620, 720)
        c.line_to(540, 720 + 90 * cut)
        c.line_to(460, 720)
        c.close_path()
        c.fill()
    for j in range(10):
        tj = T.gatu - B + 0.4 + j * 0.3
        if t >= tj:
            yy = 830 + (t - tj) * 900
            if yy < 1000:
                k.drop(c, 540, yy, 12)
    level = 0.15 + 0.6 * nt
    pot_cutaway(c, 540, 980, 380, level, 0.0, t)
    c.restore()
    te(c, "కాండానికి గాటు", 540, 330, t, T.gatu, size=96, col=WHITE, glow=k.SKYB, t1=T.rathri)
    te(c, "రాత్రంతా", 540, 330, t, T.rathri, size=120, col=WHITE, glow=k.SKYB)


def bar_pair(c, x, y, label, a_val, b_val, a_col, b_col, t, t0):
    v = ease_out(u_of(t, t0, t0 + 0.7))
    blit(c, k.te_title(label, 56, CREAM, None), x, y - 70)
    for j, (val, col) in enumerate(((a_val, a_col), (b_val, b_col))):
        yy = y + j * 80
        k.set_c(c, WHITE, 0.12)
        g.rounded_rect(c, x - 360, yy - 26, 720, 52, 26)
        c.fill()
        k.set_c(c, col)
        g.rounded_rect(c, x - 360, yy - 26, max(52, 720 * val * v), 52, 26)
        c.fill()


def sh_compare(c, t, t0, t1):
    night_bg(c, t, "dawn")
    k.set_c(c, (10, 8, 12), 0.55)
    c.paint()
    blit(c, k.date_palm_sprite(420), 330, 560, 1.0, clamp((t - t0) / 0.3))
    blit(c, k.palmyra_sprite(480, 61, False), 760, 560, 1.0, clamp((t - t0) / 0.3))
    blit(c, k.te_title("ఈత", 70, ICE, k.SKYB), 330, 820)
    blit(c, k.te_title("తాటి", 70, GOLD, GOLD), 760, 820)
    bar_pair(c, 540, 1010, "తీపి", 0.9, 0.6, ICE, GOLD, t, T.thiyyaga - B)
    bar_pair(c, 540, 1260, "మత్తు", 0.35, 0.75, ICE, GOLD, t, T.telikaga - B)
    te(c, "ఈత × తాటి", 540, 250, t, t0 + B, size=96, col=WHITE, glow=GOLD)


def sh_heal(c, t, t0, t1):
    u = u_of(t, t0, t1)
    fresh = 1.0 - ease(u_of(t, T.gayam - B, T.taggipoth - B))
    c.save()
    zoom(c, 1.05 + 0.08 * u, 640, 980)
    stalk_scene(c, t, fresh=fresh, sky_kind="day", sun=(860, 300, 50))
    rate = 0.3 + 0.9 * (1 - fresh)
    j = 0
    tj = t0 + 0.1
    while tj < t:
        if t - tj < 0.8 and fresh > 0.15:
            yy = 1040 + (t - tj) * 1300
            k.drop(c, 660, yy, 13 * (0.4 + 0.6 * fresh))
        tj += rate * (1.0 + 2.5 * (1 - fresh))
        j += 1
    c.restore()
    te(c, "రోజూ కొత్త కోత", 540, 330, t, T.roju, size=100, col=WHITE, glow=TEAL, t1=T.gayam)
    te(c, "గాయం మానిపోతే...", 540, 330, t, T.gayam, size=100, col=WHITE, glow=CORAL, t1=T.taggipoth)
    if t >= T.taggipoth - B:
        te(c, "కల్లు తగ్గుతది", 540, 330, t, T.taggipoth, size=100, col=WHITE, glow=RED, slam=True)
        v = ease_out(u_of(t, T.taggipoth - B, T.taggipoth - B + 0.4))
        g.draw_arrow(c, 860, 1150, 860, 1150 + 260 * v, 34, RED)


def sh_rain(c, t, t0, t1):
    u = u_of(t, t0, t1)
    flash = 0.0
    for tf in (t0 + 0.25, t0 + 0.42):
        if tf <= t < tf + 0.12:
            flash = 1 - (t - tf) / 0.12
    c.save()
    zoom(c, 1.0 + 0.05 * u, 540, 960)
    grove(c, t, "rain", 1500, None, drift=-15 * u, near=False)
    k.palmyra_trunk(c, 560, 2200, 560, -200, 70, 66, True)
    k.tapper(c, 492, 1100 - 60 * u, 440, (t - t0) * 0.8, True, 1, trunk_w=136)
    c.restore()
    k.rain(c, t, 0.65)
    if flash > 0:
        c.set_source_rgba(0.85, 0.9, 1.0, 0.55 * flash)
        c.paint()
    te(c, "వాన అయినా", 540, 360, t, T.anduke + 0.2, size=120, col=WHITE, glow=k.SKYB, slam=True)


def diya(c, x, y, s, t, seed):
    k.set_c(c, (180, 90, 40))
    c.save()
    c.translate(x, y)
    c.scale(1.0, 0.45)
    c.arc(0, 0, s, 0, math.pi)
    c.restore()
    c.fill()
    fl = 1.0 + 0.15 * math.sin(t * 17 + seed)
    cn.add_blit(c, cn.halo(int(s * 2.6), (255, 170, 60)), x, y - s * 0.5, 1.0, 0.8)
    k.set_c(c, (255, 220, 120))
    c.move_to(x, y - s * 1.3 * fl)
    c.curve_to(x + s * 0.3, y - s * 0.6, x + s * 0.2, y - s * 0.1, x, y - s * 0.1)
    c.curve_to(x - s * 0.2, y - s * 0.1, x - s * 0.3, y - s * 0.6, x, y - s * 1.3 * fl)
    c.fill()


def firework(c, x, y, t, t0, col, n=26, r=240):
    if t < t0:
        return
    v = t - t0
    if v > 1.6:
        return
    rad = r * ease_out(min(1.0, v / 0.9))
    a = 1.0 - max(0.0, (v - 0.7) / 0.9)
    for j in range(n):
        ang = j * 2 * math.pi / n
        px, py = x + math.cos(ang) * rad, y + math.sin(ang) * rad + 60 * v * v
        cn.add_blit(c, g.soft_dot(8, col), px, py, 1.0, a)


def sh_festival(c, t, t0, t1):
    u = u_of(t, t0, t1)
    k.sky(c, "night", t, 1450, None, 0.8)
    firework(c, 300, 500, t, t0 + 0.05, (255, 200, 90))
    firework(c, 780, 420, t, t0 + 0.4, (255, 110, 140))
    firework(c, 560, 650, t, t0 + 0.8, (130, 220, 255))
    blit(c, cn.village_sprite(1400, 3, (10, 10, 22), True), 540 - 30 * u, 1340)
    k.ground(c, 1460, (8, 8, 14))
    for j in range(9):
        diya(c, 80 + j * 115, 1560 + 18 * (j % 2), 34, t, j)
    te(c, "పండగ అయినా", 540, 330, t, T.panduga, size=120, col=WHITE, glow=SAFFRON, slam=True, t1=T.selavu)
    if t >= T.selavu - B:
        k.set_c(c, (8, 6, 10), 0.6 * clamp((t - T.selavu + B) / 0.2))
        c.paint()
        # a month: every day ticked
        for d_ in range(30):
            x, y = 210 + (d_ % 6) * 132, 700 + (d_ // 6) * 132
            td = T.selavu - B + d_ * 0.025
            if t >= td:
                k.set_c(c, (40, 30, 24), 0.95)
                g.rounded_rect(c, x - 56, y - 56, 112, 112, 16)
                c.fill()
                g.draw_check(c, x, y, 40, TEAL, ease_out(clamp((t - td) / 0.2)))
        te(c, "సెలవు లేదు!", 540, 380, t, T.selavu + 0.3, size=140, col=WHITE, glow=RED, slam=True)


@lru_cache(maxsize=None)
def mystery_card(opened=False):
    s, c = g.new_surface(460, 560)
    g.rounded_rect(c, 30, 30, 400, 500, 36)
    gr = cairo.LinearGradient(0, 30, 0, 530)
    gr.add_color_stop_rgb(0, 0.35, 0.20, 0.08)
    gr.add_color_stop_rgb(1, 0.12, 0.07, 0.04)
    c.set_source(gr)
    c.fill_preserve()
    k.set_c(c, GOLD)
    c.set_line_width(7)
    c.stroke()
    im = g.surface_to_pil(s)
    q = g.text_pil((("?" if not opened else "!", GOLD),), 260, "k", 0, True)
    im.alpha_composite(q, ((460 - q.width) // 2, 70))
    lab = g.text_pil((("FACT", CREAM),), 60, "k", 0, False)
    im.alpha_composite(lab, ((460 - lab.width) // 2, 420))
    return g.pil_to_surface(g.soft_shadow(im, 16, 0.6, 10))


def draw_lock(c, x, y, s, open_k=0.0, a=1.0):
    k.set_c(c, (230, 190, 90), a)
    c.set_line_width(s * 0.14)
    c.arc(x, y - s * 0.45 - open_k * s * 0.4, s * 0.34, math.pi, 2 * math.pi)
    c.stroke()
    g.rounded_rect(c, x - s * 0.5, y - s * 0.45, s, s * 0.8, s * 0.12)
    c.fill()
    k.set_c(c, (60, 40, 20), a)
    c.arc(x, y - s * 0.12, s * 0.1, 0, 2 * math.pi)
    c.fill()


def sh_unlock(c, t, t0, t1):
    u = u_of(t, t0, t1)
    c.set_source_rgb(0.04, 0.03, 0.03)
    c.paint()
    cn.add_blit(c, cn.halo(820, (255, 190, 100)), 540, 900, 1.0, 0.35 + 0.3 * u)
    op = ease_out(u_of(t, T.fact2 - B, T.fact2 - B + 0.3))
    shake(c, t, T.promise - B, 10, 0.5)
    blit(c, mystery_card(op > 0.5), 540, 920, 1.0 + 0.08 * u + 0.1 * op)
    if op < 1:
        draw_lock(c, 540, 1240, 120, op, 1 - op)
    if op > 0:
        for j in range(18):
            ang = j * 2 * math.pi / 18
            rad = 300 + 500 * op
            cn.add_blit(c, g.soft_dot(9, (255, 230, 150)), 540 + math.cos(ang) * rad, 920 + math.sin(ang) * rad,
                        1.0, 1 - op * 0.7)
    te(c, "ఇగ లాస్ట్ లో...", 540, 330, t, T.l9, size=100, col=CREAM, glow=GOLD, t1=T.fact2)
    te(c, "ఇంట్రెస్టింగ్ ఫ్యాక్ట్!", 540, 330, t, T.fact2, size=110, col=WHITE, glow=SAFFRON, slam=True)


def growing_palm(c, x, base, grow, t):
    """A palmyra growing from a seedling (grow 0) to a tall tree (grow 1)."""
    if grow < 0.12:
        s = 0.5 + grow / 0.12
        blit(c, k.seedling_sprite(160), x, base - 80 * s, s)
        return
    v = (grow - 0.12) / 0.88
    h_tr = 1200 * v ** 1.2
    size = 260 + 360 * min(1.0, v * 1.6)
    k.palmyra_trunk(c, x, base, x, base - h_tr - 10, 26 + 18 * v, 20 + 12 * v, False, 0.4)
    k.palmyra_crown(c, x, base - h_tr - 10, size, False, 71, None, 0.0, 0.3 * math.sin(t))


def sh_timelapse(c, t, t0, t1):
    gr = ease(u_of(t, t0, T.pathikellu - B + 0.2))
    p = gr * 6
    night = 0.5 - 0.5 * math.cos((p % 1.0) * 2 * math.pi)
    c.set_source_surface(sky_blend("day", "night", int(night * 20) * 5), 0, 0)
    c.paint()
    k.palm_row(c, t, 1640, FAR, True, 0, 1.0, 0.5)
    k.ground(c, 1640, (16, 12, 10))
    c.save()
    zoom(c, 1.0 + 0.12 * (1 - gr), 540, 1640)
    growing_palm(c, 540, 1660, gr, t)
    blit(c, k.person_sprite(220), 760, 1640 - 110)
    c.restore()
    yrs = int(round(25 * gr))
    k.set_c(c, (10, 8, 6), 0.55)
    g.rounded_rect(c, 190, 220, 700, 220, 40)
    c.fill()
    counter(c, yrs, 440, 330, 150, GOLD if yrs < 25 else SAFFRON)
    blit(c, k.te_title("ఏళ్లు", 80, CREAM, GOLD, 0.4), 700, 345)
    if t >= T.pathikellu - B:
        te(c, "పాతికేళ్లు!", 540, 560, t, T.pathikellu, size=140, col=WHITE, glow=SAFFRON, slam=True)
        shake(c, t, T.pathikellu - B, 12, 0.3)


def sh_older(c, t, t0, t1):
    u = u_of(t, t0, t1)
    c.save()
    zoom(c, 1.0 + 0.08 * u, 540, 1300)
    k.sky(c, "dusk", t, 1450, (300, 1380, 70), 0.3)
    blit(c, cn.village_sprite(1500, 7, (10, 10, 20), True), 540, 1330)
    k.ground(c, 1450, (8, 8, 12))
    spr = k.palmyra_sprite(1500, 81, True, None, 0.0, 0.0, True)
    blit(c, spr, 640, 1460 - spr.get_height() / 2)
    blit(c, k.person_sprite(200, (240, 226, 200)), 420, 1460 - 100)
    c.restore()
    popb(c, k.chip("మీ ఊరి కల్లు చెట్టు", 44, GOLD), 640, 300, t, T.mee_ooru - B)
    popb(c, k.chip("మీరు", 40, CREAM), 420, 1180, t, T.mee_ooru - B + 0.3)
    if t >= T.peddade - B:
        te(c, "మీకంటే పెద్దదే!", 540, 470, t, T.peddade, size=130, col=WHITE, glow=SAFFRON, slam=True)


SCENES = {n[3:]: f for n, f in list(globals().items()) if n.startswith("sh_")}


# ----------------------------------------------------------------------------------------------- avatar ---
@lru_cache(maxsize=None)
def avatar_bg_fx():
    """Warm light for the avatar's blue backdrop: faint palm silhouettes in amber and fireflies (float RGB)."""
    s, c = g.new_surface(W, H)
    for x, hh, seed in ((80, 900, 91), (980, 1000, 92), (220, 620, 93), (860, 680, 94)):
        spr = k.palmyra_sprite(hh, seed, True)
        c.save()
        c.set_operator(cairo.OPERATOR_OVER)
        blit(c, spr, x, 1500 - spr.get_height() / 2, 1.0, 1.0)
        c.restore()
    a = np.asarray(g.surface_to_pil(s), np.float32) / 255
    sil = a[..., 3:4]
    yy = np.linspace(0, 1, H)[:, None, None]
    warm = np.array([1.0, 0.55, 0.22], np.float32)[None, None, :] * (0.25 + 0.4 * yy)
    rgb = warm * (1 - sil) * 0.45
    r = np.random.default_rng(12)
    for _ in range(40):
        x, y, rad = int(r.uniform(0, W)), int(r.uniform(200, 1500)), int(r.uniform(3, 7))
        rgb[max(0, y - rad):y + rad, max(0, x - rad):x + rad] += np.array([1.0, 0.8, 0.4]) * 0.7
    return np.clip(rgb, 0, 1).astype(np.float32)


def avatar_fx_surface(buf):
    a = np.frombuffer(buf, np.uint8).reshape(H, W, 4)
    b, gg, r = a[..., 0].astype(np.int16), a[..., 1].astype(np.int16), a[..., 2].astype(np.int16)
    m = np.clip((b - np.maximum(r, gg) - 10) / 30.0, 0, 1).astype(np.float32)
    fx = avatar_bg_fx() * m[..., None]
    out = np.empty((H, W, 4), np.uint8)
    v = (np.clip(fx, 0, 1) * 255).astype(np.uint8)
    out[..., 0], out[..., 1], out[..., 2] = v[..., 2], v[..., 1], v[..., 0]
    out[..., 3] = v.max(-1)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    np.ndarray((H, s.get_stride() // 4, 4), np.uint8, buffer=s.get_data())[:, :W] = out
    s.mark_dirty()
    return s


def draw_avatar(c, av, buf, z, dx=0.0, dy=0.0):
    if av is None:
        return
    c.save()
    c.translate(FACE[0] + dx, FACE[1] + dy)
    c.scale(z, z)
    c.translate(-FACE[0], -FACE[1])
    c.set_source_surface(av, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    if buf is not None:
        c.set_operator(cairo.OPERATOR_ADD)
        c.set_source_surface(avatar_fx_surface(buf), 0, 0)
        c.paint()
    c.restore()
    gr = cairo.LinearGradient(0, 1250, 0, PANEL_Y)
    gr.add_color_stop_rgba(0, 0, 0, 0, 0)
    gr.add_color_stop_rgba(1, 0.06, 0.04, 0.03, 0.75)
    c.set_source(gr)
    c.rectangle(0, 1250, W, PANEL_Y - 1250)
    c.fill()
    k.lower_panel(c, PANEL_Y, 1.0)


def avatar_shot(c, name, av, buf, t, t0, t1):
    if name == "avatar_open":
        punch = ease_out(clamp((t - (T.telavada - B)) / 0.16)) * (1 - ease(u_of(t, T.okka - B, T.okka - B + 0.4)))
        z = AV_Z + 0.03 * u_of(t, t0, t1) + 0.10 * punch
        draw_avatar(c, av, buf, z)
        out_k = T.okka - B
        for j, (key, name_, col, sub) in enumerate((("poddadu", "పొద్దాడు", GOLD, "కల్లు 1"),
                                                     ("parupu", "పరుపు", ROSE, "కల్లు 2"),
                                                     ("pandu_tadu", "పండు తాడు", SAFFRON, "కల్లు 3"))):
            st = g.pop(t, T[key] - B, 0.35, out_k)
            if st:
                wob = 0.06 * math.sin((t - T.telavada) * 20) if T.telavada - B < t < T.telavada + 0.4 else 0
                blit(c, k.name_card(name_, sub, col), 200 + 340 * j, 1230, st[0] * 0.92, st[1], wob)
        if T.telavada - B <= t < out_k:
            te(c, "తెలవదా?", 540, 1020, t, T.telavada, out_k, size=120, col=WHITE, glow=CORAL, slam=True)
        if t >= out_k:
            v = clamp((t - out_k) / 0.4)
            last = T.last - B
            if t < last:
                st = g.pop(t, out_k, 0.35)
                k.set_c(c, (16, 10, 6), 0.75 * v)
                g.rounded_rect(c, 270, 1110, 540, 210, 105)
                c.fill()
                g.draw_ring_progress(c, 380, 1215, 70, ease(v), GOLD, 14)
                blit(c, k.te_title("1", 80, GOLD, None, 0.4, "InterDisplay-Black.otf"), 380, 1215)
                blit(c, k.te_title("నిమిషం", 70, WHITE, GOLD, 0.4), 610, 1220, 1.0, v)
            else:
                pulse = 1.0 + 0.03 * math.sin(t * 9)
                popb(c, mystery_card(False), 540, 1180, t, last, 0.4, sc=0.62 * pulse)
                draw_lock(c, 540, 1360, 60, 0.0, clamp((t - last) / 0.3))
    elif name == "avatar_close":
        z = AV_Z + 0.04 * u_of(t, t0, t1)
        draw_avatar(c, av, buf, z)
        out1 = T.emaina - B
        for j, (nm, col) in enumerate((("పొద్దాడు", GOLD), ("పరుపు", ROSE), ("పండు తాడు", SAFFRON), ("ఈత", ICE))):
            x, y = (310, 770)[j % 2], (1110, 1240)[j // 2]
            popb(c, k.chip(nm, 50, col), x, y, t, t0 + 0.1 + 0.1 * j, 0.35, out1)
        out2 = T.comment1 - B
        out3 = T.dosthu - B
        if out1 <= t < out3:
            popb(c, k.chip("ఏ కల్లు మిస్ అయింది?", 50, CORAL), 540, 1100, t, out1, 0.35, out3)
            popb(c, icon("thinking-face", 100), 540, 960, t, out1 + 0.1, 0.35, out2)
        if out2 <= t < out3:
            popb(c, k.chip("కామెంట్ చేయండి!", 52, GOLD), 540, 1250, t, out2, 0.3, out3)
            for j in range(4):
                popb(c, icon("speech-balloon", 74), (150, 930, 190, 890)[j], (980, 960, 1330, 1310)[j], t,
                     out2 + 0.06 * j, 0.25, out3)
        if out3 <= t < EC_START:
            st = g.pop(t, out3, 0.35)
            if st:
                share_icon(c, 300, 1200, 90 * st[0], st[1])
                popb(c, k.chip("కల్లు లవర్ దోస్తుకు", 44, GOLD), 660, 1200, t, out3 + 0.1)
        if T.subscribe - B <= t < EC_START:
            popb(c, icon("bell", 100), 900, 1030, t, T.subscribe - B, 0.35, rot=0.15 * math.sin(t * 18))


def share_icon(c, x, y, s, a=1.0):
    k.set_c(c, (16, 10, 6), 0.8 * a)
    c.arc(x, y, s, 0, 2 * math.pi)
    c.fill()
    k.set_c(c, GOLD, a)
    c.set_line_width(s * 0.13)
    c.move_to(x - s * 0.45, y + s * 0.35)
    c.curve_to(x - s * 0.4, y - s * 0.15, x - s * 0.05, y - s * 0.25, x + s * 0.3, y - s * 0.25)
    c.stroke()
    c.move_to(x + s * 0.5, y - s * 0.25)
    c.line_to(x + s * 0.15, y - s * 0.55)
    c.line_to(x + s * 0.15, y + s * 0.05)
    c.close_path()
    c.fill()


# ----------------------------------------------------------------------------------------------- composer ---
def draw_shot(c, i, t, av, buf):
    name, t0, _ = SHOTS[i]
    t1 = shot_end(i)
    if name.startswith("avatar"):
        avatar_shot(c, name, av, buf, t, t0, t1)
    else:
        SCENES[name](c, t, t0, t1)


def compose(t, av, buf, surf=None):
    s, c = surf if surf else g.new_surface(W, H)
    i = shot_index(t)
    name, t0, tr = SHOTS[i]
    if tr == "whip" and t < t0 + 0.18 and i > 0:
        u = (t - t0) / 0.18
        c.save()
        c.translate(-W * 0.25 * (1 - ease_out(u)), 0)
        draw_shot(c, i, t, av, buf)
        c.restore()
    else:
        draw_shot(c, i, t, av, buf)
    if tr == "dissolve" and t < t0 + XF["dissolve"] and i > 0:
        kk = clamp((t - t0) / XF["dissolve"])
        s2, c2 = g.new_surface(W, H)
        draw_shot(c2, i - 1, t, av, buf)
        c.set_source_surface(s2, 0, 0)
        c.paint_with_alpha(1 - ease(kk))
    if tr == "whip" and t < t0 + 0.18:
        whip_blur(s, 1 - (t - t0) / 0.18)
    if i + 1 < len(SHOTS) and SHOTS[i + 1][2] == "whip" and t > shot_end(i) - 0.12:
        whip_blur(s, (t - (shot_end(i) - 0.12)) / 0.12)
    if tr == "flash" and t < t0 + 0.25:
        c.set_source_rgba(1, 0.95, 0.85, 0.65 * (1 - (t - t0) / 0.25))
        c.paint()
    if tr == "cut" and i > 0 and t < t0 + 0.05:
        c.set_source_rgba(0, 0, 0, 0.25)
        c.paint()
    c.set_source_surface(cn.vignette(0.5), 0, 0)
    c.paint()
    cn.draw_grain(c, t, 0.07)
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
        return self.last, self.buf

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
        frame, buf = av.next()
        idx = shot_index(t)
        name = SHOTS[idx][0]
        need = name.startswith("avatar") or (idx > 0 and SHOTS[idx - 1][0].startswith("avatar"))
        surf[1].set_operator(cairo.OPERATOR_SOURCE)
        surf[1].set_source_rgb(0, 0, 0)
        surf[1].paint()
        surf[1].set_operator(cairo.OPERATOR_OVER)
        compose(t, frame, buf if need else None, surf)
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
                lo = starts[-1] + 0.22          # keep chunks in order and never collapse one to nothing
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
        if any(ch.isascii() and ch.isalpha() for ch in tok):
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

SFX_IDS = ["whoosh/low", "whoosh/heavy", "whoosh/airy", "swoosh/out", "dash/air", "like/pop", "pop/mouth",
           "boom/heavy", "hit/crit", "cymbal/reverse", "timpani/hit", "heal/glow", "gem/sparkle", "like/twinkle",
           "level_up/fanfare", "checkpoint/chime", "stopwatch/tick", "coin/bright", "swell/air", "riser/tone",
           "shine/sweep", "tick/glass", "bubblewrap/pop", "heart/beat", "next/page", "swing/creak", "knife/slice",
           "water/drop", "receive/cork", "water/plop", "straw/bubbles", "pot/boil", "clock/mechanical",
           "thunder/crack", "rain/leaves", "party_popper/pop", "sparkle/burst", "pad/air", "owl/hoot", "lock/key",
           "chest/open", "chain/rattle", "crowd/cheer", "wings/flap", "buzzer/deny", "error/fall", "notify/single",
           "receive/drop", "glass/cheers", "bottle/clink", "can/open"]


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


def bed(buf, clip, a, b, gain, fade=0.4):
    n = int((b - a) * SR)
    if n <= 0 or len(clip) < 20:
        return
    reps = int(math.ceil(n / len(clip))) + 1
    x = np.concatenate([clip] * reps)[:n].copy()
    f = min(int(fade * SR), n // 2)
    env = np.ones(n, np.float32)
    env[:f] = np.linspace(0, 1, f)
    env[-f:] = np.linspace(1, 0, f)
    place(buf, x * env[:, None], a, gain)


def sound_design(total):
    make_sfx()
    buf = np.zeros((int((total + 1) * SR), 2), np.float32)
    db = lambda v: 10 ** (v / 20)   # noqa: E731
    sh = {n: s for n, s, _ in SHOTS}
    for name, t0, tr in SHOTS[1:]:
        if tr == "whip":
            place(buf, sfx("whoosh/heavy"), t0 - 0.22, db(-11))
        elif tr == "flash":
            place(buf, sfx("swoosh/out"), t0 - 0.12, db(-12))
            place(buf, sfx("shine/sweep"), t0 - 0.05, db(-20))
        elif tr == "dissolve":
            place(buf, sfx("whoosh/low"), t0 - 0.2, db(-13))
        else:
            place(buf, sfx("whoosh/airy"), t0 - 0.2, db(-13))
    # hook
    bed(buf, sfx("pad/air"), 0.0, sh["avatar_open"] + 0.3, db(-26))
    place(buf, sfx("wings/flap"), 0.25, db(-20))
    place(buf, sfx("hit/crit"), T.kallu_lover - B, db(-12))
    place(buf, sfx("like/pop"), T.kallu_lover - B + 0.15, db(-14))
    for key in ("poddadu", "parupu", "pandu_tadu"):
        place(buf, sfx("pop/mouth"), T[key] - B, db(-14))
    place(buf, sfx("buzzer/deny"), T.telavada - B, db(-22))
    place(buf, sfx("stopwatch/tick"), T.okka - B, db(-16), max_len=1.2)
    place(buf, sfx("chain/rattle"), T.last - B, db(-18), max_len=1.0, fade_out=0.3)
    place(buf, sfx("gem/sparkle"), T.fact1 - B, db(-16))
    # stalk, climb, slice
    place(buf, sfx("buzzer/deny"), T.kandam - B, db(-18))
    place(buf, sfx("heal/glow"), T.putha - B, db(-14))
    place(buf, sfx("swing/creak"), T.gouda - B + 0.2, db(-14), max_len=1.5, fade_out=0.4)
    place(buf, sfx("swing/creak"), T.moku - B, db(-14), max_len=1.2, fade_out=0.4)
    place(buf, sfx("coin/bright"), T.rendusarlu - B, db(-18))
    place(buf, sfx("knife/slice"), T.kosi - B, db(-9))
    for j in range(5):
        place(buf, sfx("receive/cork"), T.kosi - B + 0.5 + j * 0.42, db(-16))
    place(buf, sfx("swing/creak"), T.kunda - B, db(-14), max_len=1.0, fade_out=0.3)
    # neera and yeast
    for j in range(6):
        place(buf, sfx("water/drop"), sh["neera"] + 0.2 + j * 0.35, db(-18))
    place(buf, sfx("tick/glass"), T.mathu - B, db(-14))
    place(buf, sfx("can/open"), T.ruchi - B, db(-14))
    place(buf, sfx("glass/cheers"), T.ruchi - B + 0.3, db(-18))
    bed(buf, sfx("clock/mechanical"), T.kani3 - B, T.yeast - B + 0.3, db(-15), fade=0.1)
    place(buf, sfx("swell/air"), T.yeast - B, db(-14))
    bed(buf, sfx("pot/boil"), T.kalluga - B, sh["calendar"] - 0.1, db(-22))
    place(buf, sfx("straw/bubbles"), T.kalluga - B, db(-16))
    place(buf, sfx("riser/tone"), T.beer - B - 0.7, db(-18), fade_out=0.3, max_len=0.8)
    place(buf, sfx("bottle/clink"), T.beer - B, db(-10))
    # calendar
    place(buf, sfx("timpani/hit"), T.l4 - B, db(-10), fade_out=1.0, max_len=1.8)
    place(buf, sfx("next/page"), T.l4 - B + 0.1, db(-16))
    for key in ("feb", "l5", "l6"):
        place(buf, sfx("stopwatch/tick"), T[key] - B, db(-18), max_len=0.25)
    place(buf, sfx("heal/glow"), T.moga - B, db(-18))
    for j in range(10):
        place(buf, sfx("tick/glass"), T.litres - B + 0.08 * j, db(-22))
    place(buf, sfx("coin/bright"), T.litres - B + 0.85, db(-14))
    place(buf, sfx("heal/glow"), T.aada - B, db(-18))
    place(buf, sfx("gem/sparkle"), T.munjalu - B, db(-12))
    place(buf, sfx("like/twinkle"), T.munjalu - B + 0.3, db(-16))
    place(buf, sfx("heal/glow"), T.kayalu - B, db(-18))
    for j in range(3):
        place(buf, sfx("knife/slice"), sh["three_days"] + (T.chukka - B - sh["three_days"]) * (j + 0.15) / 3 - 0.1,
              db(-16))
    place(buf, sfx("water/plop"), T.chukka - B + 0.1, db(-9), max_len=0.8, fade_out=0.3)
    place(buf, sfx("checkpoint/chime"), T.chukka - B + 0.15, db(-16))
    # winter
    bed(buf, sfx("pad/air"), sh["winter"], sh["compare"], db(-20))
    place(buf, sfx("owl/hoot"), sh["winter"] + 0.5, db(-20))
    place(buf, sfx("owl/hoot"), sh["eetha_night"] + 1.2, db(-24))
    place(buf, sfx("knife/slice"), T.gatu - B, db(-12))
    for j in range(6):
        place(buf, sfx("receive/cork"), T.gatu - B + 0.5 + j * 0.3, db(-20))
    place(buf, sfx("swell/air"), T.rathri - B, db(-16))
    place(buf, sfx("pop/mouth"), T.thiyyaga - B, db(-16))
    place(buf, sfx("pop/mouth"), T.telikaga - B, db(-16))
    # heal, rain, festival
    place(buf, sfx("receive/cork"), sh["heal"] + 0.2, db(-16))
    place(buf, sfx("error/fall"), T.taggipoth - B, db(-16))
    bed(buf, sfx("rain/leaves"), sh["rain"] - 0.2, sh["festival"] + 0.2, db(-13))
    place(buf, sfx("thunder/crack"), sh["rain"] + 0.2, db(-10))
    for j, dt in enumerate((0.05, 0.4, 0.8)):
        place(buf, sfx("party_popper/pop"), sh["festival"] + dt, db(-14))
        place(buf, sfx("sparkle/burst"), sh["festival"] + dt + 0.12, db(-16))
    place(buf, sfx("crowd/cheer"), T.panduga - B, db(-24), max_len=1.5, fade_out=0.5)
    for j in range(10):
        place(buf, sfx("tick/glass"), T.selavu - B + j * 0.075, db(-22))
    place(buf, sfx("hit/crit"), T.selavu - B + 0.3, db(-12))
    # the fact
    place(buf, sfx("chain/rattle"), T.promise - B, db(-14), max_len=1.2, fade_out=0.3)
    place(buf, sfx("lock/key"), T.fact2 - B - 0.15, db(-10))
    place(buf, sfx("chest/open"), T.fact2 - B + 0.1, db(-12))
    place(buf, sfx("gem/sparkle"), T.fact2 - B + 0.05, db(-12))
    bed(buf, sfx("clock/mechanical"), T.thati9 - B, T.pathikellu - B, db(-17), fade=0.1)
    place(buf, sfx("boom/heavy"), T.pathikellu - B, db(-9))
    place(buf, sfx("like/pop"), T.peddade - B, db(-14))
    # close
    for j in range(4):
        place(buf, sfx("bubblewrap/pop"), T.comment1 - B + 0.08 * j, db(-20))
    place(buf, sfx("notify/single"), T.emaina - B, db(-16))
    place(buf, sfx("dash/air"), T.dosthu - B, db(-14))
    place(buf, sfx("receive/drop"), T.share - B, db(-16))
    place(buf, sfx("like/twinkle"), T.subscribe - B, db(-16))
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
    cues.update(ec=EC_START, total=total, grid0=T.l2 - B, shots={n: s for n, s, _ in SHOTS})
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


MUSIC_DB = -16.0


def mix_audio(t0, t1, music, fx):
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    D = f"{t1 - t0:.3f}"
    afc = (f"[0:a]{fmt},volume=3dB,apad=whole_dur={D},atrim=0:{D},asplit=3[vmix][vkey][vout];"
           f"[1:a]{fmt},atrim=0:{D},volume={MUSIC_DB}dB,afade=t=out:st={t1 - t0 - 1.2:.3f}:d=1.2[mu];"
           f"[mu][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350,asplit=2[mud][mout];"
           f"[2:a]{fmt},atrim=0:{D},volume=-3dB[fx];"
           f"[vmix][mud][fx]amix=inputs=3:duration=first:dropout_transition=0:normalize=0[mix]")
    mix, vo, mo = TMP / "mix.wav", TMP / "voice_only.wav", TMP / "music_ducked.wav"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.3f}", "-i", AVATAR, "-ss", f"{t0:.3f}", "-i", music,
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


def mix_final(picture, t0, t1, ass, mix, gain, final, platform):
    ec = EC_START - t0
    sub = f"ass=filename='{ass}':fontsdir='{FONTS}':shaping=complex"
    vfc = (f"[0:v]setpts=PTS-STARTPTS[v0];"
           f"[1:v]scale={W}:{H},format=rgba,fade=in:st={max(0, ec):.3f}:d=0.4:alpha=1[ec];"
           f"[v0][ec]overlay=0:0:shortest=1[v1];[v1]{sub}[v]")
    afc = f"[2:a]volume={gain:.2f}dB,alimiter=limit=0.85:level=disabled[a]"
    run(["ffmpeg", "-y", "-v", "error", "-i", picture, "-loop", "1", "-i", end_card(platform), "-i", mix,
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
    fr, buf = av.next()
    s = compose(t, fr, buf)
    av.close()
    im = g.surface_to_pil(s).convert("RGB")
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
        mix_final(picture, t0, t1, ass, mix, gain, final, "youtube")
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
    contact_sheet(OUT / "final_youtube.mp4", times, OUT / "contact_sheet.jpg")
    print(f"wrote {OUT / 'contact_sheet.jpg'}")


if __name__ == "__main__":
    main()
