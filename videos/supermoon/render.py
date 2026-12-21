#!/usr/bin/env python3
"""Render the Supermoon reel ("ఒక్క బఠానీ గింజతో చంద్రుడిని మాయం చేయొచ్చు!"), as a cinematic animation.

  python3 videos/supermoon/render.py                  # -> out/supermoon/final_youtube.mp4 + final_instagram.mp4
  python3 videos/supermoon/render.py --still 3,12     # a sheet of test frames (output seconds)
  python3 videos/supermoon/render.py --window 10 20   # picture + mix for a window only (preview_window.mp4)
  python3 videos/supermoon/render.py --reuse          # keep the rendered picture; redo captions, audio and mix

Every line is a designed shot with a camera move (shot list in notes.md): the pea eclipsing a golden Moon, a crane
down to a Telangana village at moonrise, a pull-back from India's evening lights, Charminar under the Supermoon, a
to-scale dolly from the Earth to the Moon with two Earths dropping into the 27,732 km gap, the size comparison,
calendar pages to 2028, a sunset-to-moonrise whip pan, the eye, the POV hand with the pea, the Moon illusion and the
Telugu-states night map. The HeyGen avatar comes in full screen on the lines said to the viewer, with stars and a
moon glow added to its blue backdrop. Night grade, bloom, lens streaks, vignette and film grain on every frame.
Original cinematic score (score.py) ducked under the voice; earshot sound design; Telugu captions (Ramabhadra);
corner badge; logo end card (Subscribe on YouTube, Follow on Instagram).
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
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(HERE))
import build_reel as br  # noqa: E402
import gfx as g  # noqa: E402
import scenery as sc  # noqa: E402
import cine as cn  # noqa: E402
from gfx import W, H, WHITE, NAVY, clamp, ease, ease_out, lerp, blit  # noqa: E402

SRC = HERE / "sources"
AVATAR_RAW = SRC / "heygen.mp4"
OUT = REPO / "out" / "supermoon"
TMP = REPO / "tmp" / "supermoon"
AVATAR = TMP / "avatar_edit.mov"
SFX_DIR = TMP / "sfx"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.10, 0.40, 0.30, 0.25, 2.2
FACE = (470.0, 540.0)            # face centre in the 1080x1920 avatar frame
CAP_MARGIN_V = 380
GOLD = (255, 206, 120)
GOLD2 = (255, 224, 170)
SOFTW = (226, 232, 246)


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
          f"unsharp=5:5:0.45,format=yuv420p,tpad=stop_mode=clone:stop_duration=4[v];"
          f"[0:a]aselect='{sel}',asetpts=N/SR/TB,atempo={SPEED},apad=pad_dur=4[a]")
    run(["ffmpeg", "-y", "-v", "error", "-i", AVATAR_RAW, "-filter_complex", gr, "-map", "[v]", "-map", "[a]",
         "-t", f"{total_out:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14",
         "-c:a", "pcm_s16le", "-ar", "48000", AVATAR])
    stamp.write_text(want)


# ------------------------------------------------------------------------------------------------ timeline ---
from cues import CUES_SRC, LINES  # noqa: E402


class _T(dict):
    __getattr__ = dict.__getitem__


T = _T({k: s2o(v) for k, v in CUES_SRC.items()})
OUT_TOTAL = T.speech_end + TAIL_HOLD
EC_START = T.subscribe - 0.1
B = 0.12  # pictures land this much before the voice cue

SHOTS = [  # (name, start, transition in)
    ("hook", 0.0, "cut"),
    ("avatar_q", T.nammatleda - B, "cut"),
    ("village", T.daniki - B, "cut"),
    ("space", T.endukante - B, "dissolve"),
    ("hero", T.supermoon - B, "flash"),
    ("distance", T.entha + 0.45, "cut"),
    ("size", T.edadilo - B, "dissolve"),
    ("avatar_miss", T.miss - B, "cut"),
    ("y2028", T.inta - B, "cut"),
    ("west", T.ippudu - B, "cut"),
    ("east", T.toorpu - 0.2, "whip"),
    ("eye", T.kannu - B, "cut"),
    ("arm", T.cheyyi - B, "cut"),
    ("brain", T.aa_pedda - B, "dissolve"),
    ("map", T.meeru - B, "cut"),
    ("avatar_share", T.friends - B, "cut"),
    ("reprise", T.rsf - B, "dissolve"),
]
XF = {"dissolve": 0.45, "whip": 0.32, "flash": 0.0, "cut": 0.0}


def shot_index(t):
    i = 0
    for k, s in enumerate(SHOTS):
        if t >= s[1]:
            i = k
    return i


def shot_end(i):
    return SHOTS[i + 1][1] if i + 1 < len(SHOTS) else OUT_TOTAL


# ----------------------------------------------------------------------------------------------- helpers ---
def u_of(t, a, b):
    return clamp((t - a) / max(1e-3, b - a))


def sky(c, stops, y0=0, y1=H):
    cn.grad_v(c, 0, y0, W, y1 - y0, stops)


@lru_cache(maxsize=None)
def earth_surface():
    p = TMP / "assets" / "earth_1600.png"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(sc.earth_frame(1600, 80, 16, light_dir=(-0.95, 0.18, 0.12))).save(p)
    return g.pil_to_surface(Image.open(p))


@lru_cache(maxsize=None)
def earth_small():
    im = Image.open(TMP / "assets" / "earth_1600.png") if (TMP / "assets" / "earth_1600.png").exists() else None
    if im is None:
        earth_surface()
        im = Image.open(TMP / "assets" / "earth_1600.png")
    return g.pil_to_surface(im.resize((400, 400), Image.LANCZOS))


@lru_cache(maxsize=None)
def pea_surface(blur_q, kind="pea"):
    base = Image.fromarray(sc.pea_sprite(1024) if kind == "pea" else sc.pebble_sprite(1024))
    if blur_q:
        pad = blur_q * 3
        big = Image.new("RGBA", (1024 + 2 * pad, 1024 + 2 * pad), (0, 0, 0, 0))
        big.alpha_composite(base, (pad, pad))
        base = big.filter(ImageFilter.GaussianBlur(blur_q))
    return g.pil_to_surface(base)


def draw_pea(c, x, y, d, blur=0.0, a=1.0, kind="pea"):
    bq = int(round(blur * 1024 / max(d, 1) / 2)) * 2
    bq = min(bq, 60)
    s = pea_surface(bq, kind)
    blit(c, s, x, y, d / 1024, a)


@lru_cache(maxsize=None)
def ring_glow(r, color, width):
    s, c = g.new_surface(2 * (r + width) + 4, 2 * (r + width) + 4)
    cx = r + width + 2
    gr = cairo.RadialGradient(cx, cx, max(1, r - width * 0.4), cx, cx, r + width)
    gr.add_color_stop_rgba(0, *g.rgb(color, 0))
    gr.add_color_stop_rgba(0.35, *g.rgb(color, 0.9))
    gr.add_color_stop_rgba(1, *g.rgb(color, 0))
    c.set_source(gr)
    c.paint()
    return s


def fireflies(c, t, n=14, y0=1450, y1=1850, seed=4, a=1.0):
    r = np.random.default_rng(seed)
    xs, ys, ph, sp = r.uniform(0, W, n), r.uniform(y0, y1, n), r.uniform(0, 6.3, n), r.uniform(0.6, 1.4, n)
    for i in range(n):
        x = xs[i] + 30 * math.sin(t * 0.5 * sp[i] + ph[i])
        y = ys[i] + 20 * math.sin(t * 0.7 * sp[i] + ph[i] * 2)
        k = 0.5 + 0.5 * math.sin(t * 2.2 * sp[i] + ph[i])
        cn.add_blit(c, cn.halo(26, (255, 220, 120)), x, y, 1.0, 0.5 * k * a)
        blit(c, g.soft_dot(3, (255, 240, 170)), x, y, 1.0, 0.9 * k * a)


def zoom(c, z, cx, cy):
    c.translate(cx, cy)
    c.scale(z, z)
    c.translate(-cx, -cy)


@lru_cache(maxsize=None)
def label(s, size=30, color=SOFTW, track=0.14, font="Inter-SemiBold.otf"):
    return cn.title_sprite(s, size, color, track, font, None)


@lru_cache(maxsize=None)
def corner_badge():
    im = Image.open(BRAND / "corner-badge.png").convert("RGBA")
    im = im.resize((int(im.width * 0.66), int(im.height * 0.66)), Image.LANCZOS)
    return g.pil_to_surface(im)


# --------------------------------------------------------------------------------------------- the shots ---
def sh_hook(c, t, t0, t1, cover_at=None, start=0.35, title=True):
    sky(c, [(0, (2, 3, 10)), (0.55, (5, 8, 22)), (1, (2, 3, 8))])
    cn.draw_stars(c, t, 1, ox=-t * 8, a=0.9)
    u = u_of(t, t0, t1)
    D = 700 * (1 + 0.07 * ease(u))
    mx, my = 540, 950
    cover_at = cover_at if cover_at is not None else T.mayam1 - 0.15
    p = ease(u_of(t, t0 + start, cover_at))
    P = D * 1.16
    px, py = lerp(-P * 0.75, mx, p), lerp(my + 300, my, p)
    focus = ease(u_of(t, t0 + start + 0.5, cover_at - 0.3))
    cn.draw_moon(c, mx, my, D, warm=0.5, blur=lerp(0, 5, focus), glow=0.8, streak_k=0.3)
    overlap = clamp(1 - math.hypot(px - mx, py - my) / (P * 0.9))
    if overlap > 0:
        cn.add_blit(c, ring_glow(int(P * 0.465), (255, 214, 150), 26), px, py, 1.0, 0.9 * overlap)
    draw_pea(c, px, py, P, blur=lerp(30, 0, focus))
    if title:
        cn.draw_title(c, "CAN A PEA", 540, 270, t, t0 + 0.25, None, 92, WHITE, 0.10)
        cn.draw_title(c, "HIDE THE MOON?", 540, 378, t, t0 + 0.45, None, 92, GOLD, 0.10)


def sh_village(c, t, t0, t1):
    u = t - t0
    crane = ease(clamp(u / 2.0))
    dy = lerp(760, 0, crane)
    c.save()
    zoom(c, 1.0 + 0.035 * clamp((u - 2.0) / 3.0), 540, 1200)
    hz = 1470 + dy
    sky(c, [(0, (2, 4, 14)), (0.45, (12, 18, 48)), (0.78, (58, 44, 98)), (0.93, (196, 104, 88)),
            (1, (255, 166, 104))], hz - 3000, hz)
    if hz < H:
        cn.grad_v(c, 0, hz, W, H - hz + 2, [(0, (14, 10, 24)), (1, (2, 2, 6))])
    cn.draw_stars(c, t, 2, ox=0, oy=dy * 0.6 - 300, a=1.0, hmax=hz - 380)
    my = 1185 + dy * 0.92 - 40 * clamp(u / 5)
    cn.draw_moon(c, 690, my, 560, warm=0.82, glow=0.85, streak_k=0.2)
    blit(c, cn.ridge_sprite(1500, 260, 7, (40, 28, 60)), 540, hz - 70 + dy * 0.0, 1.0, 1.0)
    blit(c, cn.gopuram_sprite(560), 600, hz + 10 - 280, 1.0, 1.0)
    blit(c, cn.village_sprite(1500, 3), 540, hz + 40 - 130, 1.0, 1.0)
    blit(c, cn.palm_sprite(760, 0.05, 1), 140, hz + 150 - 388, 1.0, 1.0)
    blit(c, cn.palm_sprite(640, -0.07, 2), 950, hz + 120 - 326, 1.0, 1.0)
    blit(c, cn.palm_sprite(520, 0.03, 3), 1050, hz + 80 - 265, 1.0, 1.0)
    fireflies(c, t, y0=hz + 40, y1=hz + 420)
    c.restore()
    cn.draw_title(c, "23 • 24 DEC", 540, 380, t, T.december - B, None, 130, GOLD, 0.08)
    cn.draw_title(c, "SUPERMOON  ·  EVENINGS", 540, 495, t, T.december + 0.25, None, 40, SOFTW, 0.25, None,
                  "Inter-ExtraBold.otf")


def sh_space(c, t, t0, t1):
    u = u_of(t, t0, t1)
    sky(c, [(0, (1, 2, 6)), (1, (3, 5, 12))])
    cn.draw_stars(c, t, 3, ox=-u * 30, a=1.0)
    k = ease(u_of(t, t0, t0 + 3.0))
    d = lerp(1750, 620, k)
    ex, ey = lerp(560, 480, k), lerp(1340, 1230, k)
    cn.add_blit(c, cn.halo(int(d * 0.62), (80, 140, 255)), ex, ey, 1.0, 0.35)
    blit(c, earth_surface(), ex, ey, d / 1600, 1.0)
    st = u_of(t, T.bhoomiki - B, T.full_moon)
    if st > 0:
        e = ease(st)
        cx, cy = ex, ey
        mx, my = lerp(960, 800, e), lerp(330, 600, e)
        md = lerp(40, 130, e)
        a = clamp(st * 3)
        c.save()               # its orbit
        c.translate(cx, cy)
        c.scale(1.0, 0.62)
        c.arc(0, 0, math.hypot(mx - cx, (my - cy) / 0.62), math.pi * 1.05, math.pi * 1.95)
        c.restore()
        c.set_source_rgba(0.7, 0.8, 1.0, 0.35 * a)
        c.set_line_width(2.5)
        c.set_dash([10, 12])
        c.stroke()
        c.set_dash([])
        cn.draw_moon(c, mx, my, md, warm=0.12, glow=0.7, a=a)
    cn.draw_title(c, "CLOSEST FULL MOON", 540, 250, t, T.y2018 - B, None, 70, WHITE, 0.08)
    cn.draw_title(c, "SINCE 2018", 540, 360, t, T.y2018 + 0.2, None, 110, GOLD, 0.10)


def sh_hero(c, t, t0, t1):
    u = t - t0
    c.save()
    zoom(c, 1.0 + 0.05 * u / max(0.5, t1 - t0), 540, 900)
    sky(c, [(0, (3, 5, 16)), (0.6, (14, 20, 50)), (0.85, (38, 36, 80)), (1, (60, 46, 86))])
    cn.draw_stars(c, t, 4, a=0.8, hmax=1300)
    cn.draw_moon(c, 540, 820, 880, warm=0.55, glow=0.95, streak_k=0.7)
    blit(c, cn.skyline_sprite(700, 5), 170, 1720 - 210, 1.0, 1.0)
    blit(c, cn.skyline_sprite(700, 6), 930, 1730 - 210, 1.0, 1.0)
    blit(c, cn.charminar_sprite(1060), 540, 1760 - 530, 1.0, 1.0)
    cn.grad_v(c, 0, 1700, W, 220, [(0, (4, 4, 10)), (1, (1, 1, 3))])
    c.restore()
    cn.draw_title(c, "SUPERMOON", 540, 300, t, t0 + 0.02, None, 150, GOLD, 0.16, (255, 190, 100), slam=True)
    fl = 1 - clamp(u / 0.28)
    if fl > 0:
        c.set_source_rgba(1, 0.97, 0.9, 0.9 * fl)
        c.paint()


# the dolly from the Earth to the Moon, to scale (km)
MOON_KM, AVG_KM, R_E, R_M = 356740.0, 384472.0, 6371.0, 1737.0
GAP_MID = (MOON_KM + AVG_KM) / 2


Y_MID = 900.0
Z_WIDE = 1200.0 / AVG_KM               # px per km: the whole Earth-Moon line on screen
Z_GAP = 800.0 / (AVG_KM - MOON_KM)     # px per km: the 27,732 km gap is 800 px


def dist_cam(t, t0):
    """A zoom from the whole Earth-Moon line (to scale) into the gap at the Moon's end."""
    e = ease(u_of(t, t0 + 0.25, T.km27 - 0.15))
    z = math.exp(lerp(math.log(Z_WIDE), math.log(Z_GAP), e))
    s0 = Y_MID + (GAP_MID - AVG_KM / 2) * Z_WIDE
    sy = lerp(s0, Y_MID, e)
    return GAP_MID - (sy - Y_MID) / z, z, e


def sh_distance(c, t, t0, t1):
    sky(c, [(0, (1, 2, 6)), (1, (2, 3, 9))])
    cam, z, e = dist_cam(t, t0)
    Y = lambda km: Y_MID + (km - cam) * z          # noqa: E731
    cn.draw_stars(c, t, 5, oy=-e * 160, a=0.9)
    # centre line from the Earth to the average distance
    c.set_source_rgba(0.75, 0.82, 1.0, 0.28)
    c.set_line_width(2)
    c.set_dash([6, 14])
    c.move_to(540, max(-10, Y(R_E)))
    c.line_to(540, min(H + 10, Y(AVG_KM)))
    c.stroke()
    c.set_dash([])
    # distance markers every 50,000 km (they spread apart as the camera zooms in)
    for km in range(50000, 350001, 50000):
        y = Y(km)
        if -40 < y < H + 40:
            al = 0.7 * (1 - clamp((e - 0.6) / 0.35))
            c.set_source_rgba(0.8, 0.86, 1.0, al)
            c.set_line_width(2)
            c.move_to(515, y)
            c.line_to(565, y)
            c.stroke()
            blit(c, label(f"{km:,} KM", 26), 700, y, 1.0, al)
    wa = 1 - clamp(e / 0.35)                 # the wide shot's own labels
    if wa > 0:
        blit(c, label("TO SCALE", 26, SOFTW, 0.3), 300, Y(AVG_KM / 2), 1.0, 0.8 * wa)
    # the Earth (a small marble in the wide shot; a min size keeps it readable)
    ed = 2 * R_E * z
    ey = Y(0)
    if ey + ed / 2 > -60:
        dd = max(ed, 46)
        cn.add_blit(c, cn.halo(max(24, int(dd * 0.9)), (80, 140, 255)), 540, ey, 1.0, 0.45)
        blit(c, earth_surface(), 540, ey, dd / 1600, 1.0)
        blit(c, label("EARTH", 26, SOFTW, 0.3), 700, ey, 1.0, 0.8 * wa)
    # two Earths drop into the gap (drawn before the Moon so the Moon stays in front)
    for k in range(2):
        t_drop = T.rendu - B + 0.24 * k
        if t >= t_drop:
            yk = Y(MOON_KM + (AVG_KM - MOON_KM - 4 * R_E) / 2 + R_E * (1 + 2 * k))
            p = clamp((t - t_drop) / 0.42)
            bounce = 1 - (1 - p) ** 2 if p < 1 else 1
            y = lerp(-250, yk, bounce) + (math.sin((t - t_drop - 0.42) * 22) * 10 * math.exp(-(t - t_drop - 0.42) * 8)
                                          if p >= 1 else 0)
            cn.add_blit(c, cn.halo(int(R_E * z * 1.3), (80, 140, 255)), 540, y, 1.0, 0.3)
            blit(c, earth_small(), 540, y, 2 * R_E * z / 400, 1.0)
    # the ghost Moon at the average distance, and the Moon on 23 Dec
    md = max(2 * R_M * z, 16)
    gy, my = Y(AVG_KM), Y(MOON_KM)
    c.arc(540, gy, md / 2, 0, 2 * math.pi)
    c.set_source_rgba(0.85, 0.88, 1.0, 0.6)
    c.set_line_width(2.5)
    c.set_dash([7, 7])
    c.stroke()
    c.set_dash([])
    cn.draw_moon(c, 540, my, md, warm=0.3, glow=0.9, halo_r=3.0)
    arrived = T.km27 - 0.15
    la = g.fade(t, arrived, 0.4)
    if la > 0:
        blit(c, label("23 DEC", 34, GOLD), 300, my, 1.0, la)
        blit(c, label("356,740 KM", 24, GOLD2), 300, my + 38, 1.0, la * 0.9)
        blit(c, label("AVERAGE", 34, SOFTW), 300, gy, 1.0, la * 0.85)
        blit(c, label("384,472 KM", 24, SOFTW), 300, gy + 38, 1.0, la * 0.75)
        bx = 770                              # bracket and the counter
        c.set_source_rgba(1.0, 0.82, 0.5, la)
        c.set_line_width(3)
        for yy in (my, gy):
            c.move_to(bx - 16, yy)
            c.line_to(bx + 16, yy)
        c.move_to(bx, my)
        c.line_to(bx, gy)
        c.stroke()
        n = int(27732 * ease_out(u_of(t, T.km27, T.km27 + 1.3)))
        blit(c, cn.title_sprite(f"{n:,}", 72, GOLD, 0.04), 915, (my + gy) / 2 - 22, 1.0, la)
        blit(c, label("KM CLOSER", 28, GOLD2), 915, (my + gy) / 2 + 40, 1.0, la)
    cn.draw_title(c, "27,000+ KM CLOSER", 540, 265, t, T.km27 - 0.1, None, 66, WHITE, 0.06)
    cn.draw_title(c, "THAN AVERAGE", 540, 352, t, T.km27 + 0.1, None, 50, GOLD, 0.12)


def sh_size(c, t, t0, t1):
    u = t - t0
    c.save()
    zoom(c, 1.0 + 0.04 * u_of(t, t0, t1), 540, 900)
    sky(c, [(0, (2, 3, 9)), (1, (4, 6, 16))])
    cn.draw_stars(c, t, 6, a=0.6)
    gr = cairo.LinearGradient(0, 560, 0, 1220)
    gr.add_color_stop_rgba(0, 1, 1, 1, 0)
    gr.add_color_stop_rgba(0.5, 1, 1, 1, 0.22)
    gr.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(gr)
    c.rectangle(539, 560, 2, 660)
    c.fill()
    la = g.fade(t, t0 + 0.1, 0.5)
    cn.draw_moon(c, 290, 880, 360, warm=0.12, gain=0.78, glow=0.35, a=la)
    blit(c, label("SMALLEST", 30, SOFTW), 290, 1120, 1.0, la * 0.8)
    blit(c, label("FULL MOON", 30, SOFTW), 290, 1160, 1.0, la * 0.8)
    ra = g.fade(t, T.pedda14 - B - 0.35, 0.5)
    if ra > 0:
        br_ = 1.0 + 0.18 * ease(u_of(t, T.bright30 - B, T.bright30 + 0.8))
        cn.draw_moon(c, 800, 880, 410, warm=0.3, gain=min(1.25, br_), glow=0.55 + 0.5 * (br_ - 1) / 0.18,
                     a=ra, streak_k=0.25 * (br_ - 1) / 0.18)
        blit(c, label("SUPERMOON", 34, GOLD), 800, 1140, 1.0, ra)
        c.set_source_rgba(1, 0.85, 0.6, 0.45 * ra)       # size guides from the small Moon's edges
        c.set_line_width(2)
        c.set_dash([8, 10])
        for yy in (880 - 180, 880 + 180):
            c.move_to(110, yy)
            c.line_to(1030, yy)
        c.stroke()
        c.set_dash([])
    if t >= T.pedda14 - B:
        n = int(round(14 * ease_out(u_of(t, T.pedda14 - B, T.pedda14 + 0.6))))
        blit(c, cn.title_sprite(f"+{n}% BIGGER", 66, GOLD, 0.06), 540, 1255,
             1.0, g.fade(t, T.pedda14 - B, 0.3))
    if t >= T.bright30 - B:
        n = int(round(30 * ease_out(u_of(t, T.bright30 - B, T.bright30 + 0.6))))
        blit(c, cn.title_sprite(f"+{n}% BRIGHTER", 66, GOLD2, 0.06), 540, 1345,
             1.0, g.fade(t, T.bright30 - B, 0.3))
    c.restore()
    cn.draw_title(c, "vs the smallest full moon of the year", 540, 330, t, t0 + 0.25, None, 38, SOFTW, 0.03, None,
                  "Inter-SemiBold.otf")


@lru_cache(maxsize=None)
def cal_page(month, year, final=False):
    w, h = 520, 600
    s, c = g.new_surface(w + 40, h + 40)
    g.rounded_rect(c, 20, 24, w, h, 26)
    c.set_source_rgba(0, 0, 0, 0.45)
    c.fill()
    g.rounded_rect(c, 20, 20, w, h, 26)
    c.set_source_rgb(0.95, 0.93, 0.89)
    c.fill()
    c.save()
    g.rounded_rect(c, 20, 20, w, h, 26)
    c.clip()
    c.rectangle(20, 20, w, 150)
    c.set_source_rgb(*(np.array((214, 68, 56) if not final else (232, 160, 40)) / 255))
    c.fill()
    c.restore()
    for k in range(5):
        c.arc(80 + k * 100, 26, 12, 0, 2 * math.pi)
        c.set_source_rgb(0.25, 0.25, 0.3)
        c.fill()
    blit(c, cn.title_sprite(month, 70, (255, 255, 255), 0.18, "InterDisplay-Black.otf", None), 20 + w / 2, 100)
    blit(c, cn.title_sprite(year, 170, (32, 30, 44), 0.02, "InterDisplay-Black.otf", None), 20 + w / 2, 390)
    return s


PAGES = [("DEC", "2026"), ("JAN", "2027"), ("APR", "2027"), ("JUL", "2027"), ("OCT", "2027"), ("DEC", "2027"),
         ("FEB", "2028")]


def page_times(t0):
    a, b = t0 + 0.35, T.y2028 - 0.12
    return [a + (b - a) * k / (len(PAGES) - 2) for k in range(len(PAGES) - 1)]


def sh_2028(c, t, t0, t1):
    sky(c, [(0, (3, 5, 16)), (1, (12, 16, 40))])
    cn.draw_stars(c, t, 7, a=0.8)
    cn.draw_moon(c, 880, 560, 110, warm=0.25, glow=0.6)
    cx, cy = 540, 930
    flips = page_times(t0)
    landed = g.fade(t, flips[-1], 0.2)
    if landed > 0:
        cn.add_blit(c, cn.halo(420, (255, 190, 90)), cx, cy, 1.0, 0.45 * landed)
    blit(c, cal_page("FEB", "2028", True), cx, cy, 1.0 + 0.04 * (1 - ease_out(clamp((t - flips[-1]) / 0.3)))
         if t >= flips[-1] else 1.0, 1.0)
    for k in range(len(PAGES) - 2, -1, -1):
        tf = flips[k]
        if t >= tf + 0.5:
            continue
        e = ease(clamp((t - tf) / 0.5)) if t >= tf else 0.0
        c.save()
        c.translate(cx - 760 * e, cy - 520 * e)
        c.rotate(-0.9 * e)
        c.scale(max(0.05, math.cos(e * 1.3)), 1.0)
        blit(c, cal_page(*PAGES[k]), 0, 0, 1.0, 1.0 - e * 0.8)
        c.restore()
    cn.draw_title(c, "NEXT TIME THIS CLOSE", 540, 300, t, t0 + 0.1, None, 60, WHITE, 0.08)


def west_scene(c, t, t0):
    u = t - t0
    hz = 1440
    sky(c, [(0, (30, 28, 74)), (0.45, (120, 62, 96)), (0.75, (238, 124, 78)), (1, (255, 196, 128))], 0, hz)
    sy = 1380 + 50 * clamp(u / 3)
    cn.add_blit(c, cn.halo(520, (255, 170, 90)), 540, sy, 1.0, 0.8)
    c.arc(540, sy, 88, 0, 2 * math.pi)
    c.set_source_rgb(1.0, 0.9, 0.7)
    c.fill()
    cn.add_blit(c, cn.streak(1400, (255, 180, 110)), 540, sy, 1.0, 0.5)
    blit(c, cn.ridge_sprite(1500, 220, 11, (90, 44, 66)), 540, hz - 60, 1.0, 1.0)
    cn.grad_v(c, 0, hz, W, H - hz, [(0, (34, 16, 24)), (1, (5, 3, 6))])
    blit(c, cn.palm_sprite(820, 0.06, 4, (14, 6, 10)), 150, hz + 230 - 418, 1.0, 1.0)
    blit(c, cn.palm_sprite(600, -0.05, 5, (14, 6, 10)), 930, hz + 150 - 306, 1.0, 1.0)
    blit(c, label("WEST", 30, (255, 230, 200), 0.4), 540, 1250, 1.0, 0.75)


def east_scene(c, t, t0, push=0.0):
    u = t - t0
    hz = 1440
    c.save()
    my = 1400 - 120 * clamp(u / 3.0)
    zoom(c, 1.0 + push, 560, my)
    sky(c, [(0, (8, 12, 38)), (0.55, (30, 36, 86)), (0.82, (150, 104, 132)), (0.92, (196, 132, 140)),
            (1, (92, 92, 132))], 0, hz)
    cn.draw_stars(c, t, 8, a=0.7, hmax=900)
    cn.draw_moon(c, 560, my, 330, warm=0.78, glow=0.9, streak_k=0.25)
    blit(c, cn.ridge_sprite(1500, 220, 12, (40, 34, 66)), 540, hz - 60, 1.0, 1.0)
    blit(c, cn.village_sprite(1400, 9), 520, hz + 30 - 130, 1.0, 1.0)
    cn.grad_v(c, 0, hz, W, H - hz, [(0, (12, 10, 22)), (1, (2, 2, 6))])
    blit(c, cn.palm_sprite(780, 0.05, 6), 120, hz + 220 - 398, 1.0, 1.0)
    blit(c, cn.palm_sprite(560, -0.06, 7), 980, hz + 140 - 286, 1.0, 1.0)
    fireflies(c, t, y0=hz + 60, y1=hz + 420, seed=8)
    c.restore()
    blit(c, label("EAST", 30, (220, 228, 255), 0.4), 560, 1010, 1.0, 0.75 * clamp(1 - push * 4))


def sh_west(c, t, t0, t1):
    west_scene(c, t, t0)
    cn.draw_title(c, "THE TRICK", 540, 560, t, T.ippudu - B, T.suryastamayam - 0.05, 130, GOLD, 0.2)
    cn.draw_chip(c, 1, "LOOK EAST AFTER SUNSET", 540, 300, t, T.suryastamayam - B)


def sh_east(c, t, t0, t1):
    push = 0.24 * ease(u_of(t, T.chandrudu - B, T.chandrudu + 1.8))
    east_scene(c, t, t0, push)
    cn.draw_chip(c, 1, "LOOK EAST AFTER SUNSET", 540, 300, t, T.suryastamayam - B)
    cn.draw_title(c, "LOOKS HUGE NEAR THE HORIZON", 540, 420, t, T.pedda2 - B, None, 44, WHITE, 0.06, None,
                  "Inter-ExtraBold.otf")


def sh_eye(c, t, t0, t1):
    c.save()
    zoom(c, 1.0 + 0.05 * u_of(t, t0, t1), 540, 960)
    cn.draw_eye(c, 540, 1000, 800, clamp((t - (T.moosi - 0.25)) / 0.4), t)
    c.restore()
    cn.draw_chip(c, 2, "CLOSE ONE EYE", 540, 300, t, t0 + 0.05)


def hand_pos(t):
    hold = (585.0, 1110.0)
    mx, my = 560.0, 760.0
    e_in = ease(u_of(t, T.cheyyi - B, T.chachi + 0.35))
    x, y = lerp(1250, hold[0], e_in), lerp(2500, hold[1], e_in)
    e_cov = ease(u_of(t, T.addam - 0.05, T.mayam2 - 0.2))
    x, y = lerp(x, mx, e_cov), lerp(y, my, e_cov)
    x += 2.5 * math.sin(t * 7.3)
    y += 2.0 * math.sin(t * 5.1 + 1)
    return x, y


def sh_arm(c, t, t0, t1):
    hz = 1680
    sky(c, [(0, (6, 9, 30)), (0.6, (26, 32, 78)), (0.88, (120, 92, 128)), (1, (70, 70, 110))], 0, hz)
    gone = g.fade(t, T.mayam2 - 0.2, 0.25)
    cn.draw_stars(c, t, 9, a=0.6 + 0.4 * gone, hmax=1500)
    mx, my, md = 560, 760, 150
    cn.draw_moon(c, mx, my, md, warm=0.6, glow=0.85, streak_k=0.2)
    blit(c, cn.village_sprite(1400, 10), 540, hz + 20 - 130, 1.0, 1.0)
    cn.grad_v(c, 0, hz, W, H - hz, [(0, (10, 8, 18)), (1, (2, 2, 5))])
    blit(c, cn.palm_sprite(700, 0.04, 13), 90, hz + 220 - 357, 1.0, 1.0)
    rp = md * 1.24 / 2
    x, y = hand_pos(t)
    peb = g.fade(t, T.leda - B, 0.25, T.addam - 0.1)
    if gone > 0:
        cn.add_blit(c, ring_glow(int(rp * 0.93), (255, 214, 150), 14), x, y, 1.0, 0.7 * gone)
    draw_pea(c, x, y, 2 * rp, a=1 - peb)
    if peb > 0:
        draw_pea(c, x, y, 2 * rp * 1.05, a=peb, kind="pebble")
    hs, ax, ay = cn.hand_sprite(int(rp))
    blit(c, hs, x - ax + hs.get_width() / 2, y - ay + hs.get_height() / 2, 1.0, 1.0)
    if peb > 0:
        blit(c, label("OR A SMALL STONE", 32, GOLD2), x, y - rp - 70, 1.0, peb)
    cn.draw_chip(c, 3, "HOLD A PEA AT ARM'S LENGTH", 540, 300, t, t0 + 0.05)


def sh_brain(c, t, t0, t1):
    hz = 1470
    sky(c, [(0, (4, 6, 20)), (0.6, (18, 24, 62)), (0.9, (80, 60, 110)), (1, (150, 96, 110))], 0, hz)
    cn.draw_stars(c, t, 10, a=0.7, hmax=1300)
    cn.draw_moon(c, 300, 1340, 230, warm=0.82, glow=0.85)
    cn.draw_moon(c, 790, 560, 230, warm=0.05, glow=0.55)
    blit(c, cn.village_sprite(1400, 11), 540, hz + 30 - 130, 1.0, 1.0)
    cn.grad_v(c, 0, hz, W, H - hz, [(0, (12, 10, 22)), (1, (2, 2, 6))])
    blit(c, cn.palm_sprite(700, 0.05, 14), 90, hz + 200 - 357, 1.0, 1.0)
    blit(c, cn.palm_sprite(520, -0.04, 15), 520, hz + 120 - 265, 1.0, 1.0)
    ra = g.fade(t, T.size - B, 0.35)
    if ra > 0:
        c.set_source_rgba(1, 0.82, 0.5, ra)
        c.set_line_width(4)
        c.set_dash([12, 9])
        for x, y in ((300, 1340), (790, 560)):
            c.arc(x, y, 115 + 18, 0, 2 * math.pi)
            c.stroke()
        c.set_dash([])
        blit(c, cn.title_sprite("SAME SIZE", 56, GOLD, 0.12), 540, 950, 1.0, ra)
    ba = g.pop(t, T.brain - B, 0.45)
    if ba:
        blit(c, cn.glow_icon("brain", 190), 540, 1135, ba[0], ba[1])
        for k in range(6):
            a_ = k / 6 * 2 * math.pi + t * 1.5
            cn.add_blit(c, cn.halo(18, (255, 230, 150)), 540 + math.cos(a_) * 150, 1135 + math.sin(a_) * 120, 1.0,
                        ba[1] * (0.5 + 0.5 * math.sin(t * 6 + k)))
    cn.draw_title(c, "MOON ILLUSION", 540, 280, t, t0 + 0.2, None, 96, GOLD, 0.10)
    cn.draw_title(c, "your brain makes it look bigger", 540, 380, t, T.brain - B, None, 38, SOFTW, 0.03, None,
                  "Inter-SemiBold.otf")


TOWNS = [("Hyderabad", 78.4867, 17.385, 1), ("Warangal", 79.5941, 17.9689, 1), ("Karimnagar", 79.1288, 18.4386, 1),
         ("Nizamabad", 78.0941, 18.6725, 1), ("Khammam", 80.1514, 17.2473, 1), ("Adilabad", 78.532, 19.6641, 0),
         ("Mahabubnagar", 77.9855, 16.7488, 0), ("Nalgonda", 79.2684, 17.0575, 0), ("Vijayawada", 80.648, 16.5062, 1),
         ("Visakhapatnam", 83.2185, 17.6868, 1), ("Guntur", 80.4365, 16.3067, 0), ("Nellore", 79.9865, 14.4426, 1),
         ("Tirupati", 79.4192, 13.6288, 1), ("Kurnool", 78.0373, 15.8281, 1), ("Rajahmundry", 81.804, 17.0005, 1),
         ("Kakinada", 82.2475, 16.9891, 0), ("Anantapur", 77.6006, 14.6819, 0), ("Kadapa", 78.8242, 14.4673, 0),
         ("Ongole", 80.0499, 15.5057, 0), ("Srikakulam", 83.8938, 18.2949, 0), ("Siddipet", 78.85, 18.10, 0),
         ("Suryapet", 79.62, 17.14, 0), ("Eluru", 81.10, 16.71, 0), ("Machilipatnam", 81.13, 16.19, 0)]
MAP_BOX = (76.6, 12.5, 84.9, 19.95)
MAP_OUT = (110, 470, 860, 900)
BUBBLES = [("Hyderabad నుంచి 🌕", "Hyderabad", -1), ("Warangal నుంచి!", "Warangal", 1),
           ("Vizag నుంచి 👋", "Visakhapatnam", -1), ("Tirupati నుంచి", "Tirupati", 1)]


def proj(lon, lat):
    return g.proj(lon, lat, MAP_BOX, MAP_OUT)


@lru_cache(maxsize=None)
def map_base():
    s, c = g.new_surface(W, H)
    st = sc.states()
    for name, rings in st.items():
        for ring in rings:
            for i, (lo, la) in enumerate(ring):
                x, y = proj(lo, la)
                (c.move_to if i == 0 else c.line_to)(x, y)
            c.close_path()
        c.set_source_rgba(0.06, 0.09, 0.2, 0.92)
        c.fill_preserve()
        c.set_source_rgba(1.0, 0.8, 0.45, 0.85)
        c.set_line_width(3)
        c.stroke()
    glow = g.surface_to_pil(s).filter(ImageFilter.GaussianBlur(10))
    out = Image.alpha_composite(glow, g.surface_to_pil(s))
    return g.pil_to_surface(out)


@lru_cache(maxsize=None)
def bubble(s, side):
    return g.pill(((s, NAVY),), 34, fill=(255, 226, 160), border=None, padx=24, pady=12)


def sh_map(c, t, t0, t1):
    sky(c, [(0, (2, 3, 10)), (1, (5, 8, 22))])
    cn.draw_stars(c, t, 11, a=0.5)
    cn.draw_moon(c, 140, 480, 90, warm=0.3, glow=0.7)
    a = g.fade(t, t0, 0.4)
    c.save()
    zoom(c, 1.0 + 0.04 * u_of(t, t0, t1 + 1.0), 540, 1000)
    blit(c, map_base(), 540, 960, 1.0, a)
    r = np.random.default_rng(3)
    order = r.permutation(len(TOWNS))
    for rank, i in enumerate(order):
        name, lo, la, lab = TOWNS[i]
        x, y = proj(lo, la)
        tp = t0 + 0.25 + rank * 0.05
        if t < tp:
            continue
        k = ease_out(clamp((t - tp) / 0.3))
        tw = 0.8 + 0.2 * math.sin(t * 5 + i)
        cn.add_blit(c, cn.halo(46, (255, 196, 100)), x, y, k, 0.8 * tw)
        blit(c, g.soft_dot(5, (255, 246, 210)), x, y, 1.0, k)
        if lab:
            blit(c, label(name, 24, (255, 236, 200), 0.04), x, y + 30, 1.0, k * 0.85)
    c.restore()
    for k, (s, town, side) in enumerate(BUBBLES):
        tb = T.comment - B + 0.22 * k
        st = g.pop(t, tb, 0.35)
        if st:
            lo, la = next((lo, la) for n, lo, la, _ in TOWNS if n == town)
            x, y = proj(lo, la)
            spr = bubble(s, side)
            bx = x + side * (spr.get_width() / 2 + 30)
            bx = min(W - 20 - spr.get_width() / 2, max(20 + spr.get_width() / 2, bx))
            blit(c, spr, bx, y - 60, st[0], st[1])
    cn.draw_title(c, "WHICH TOWN ARE YOU", 540, 250, t, t0 + 0.05, None, 62, WHITE, 0.06)
    cn.draw_title(c, "WATCHING FROM?", 540, 340, t, t0 + 0.2, None, 62, GOLD, 0.08)


def sh_reprise(c, t, t0, t1):
    sh_hook(c, t, t0, t1 + 1.6, cover_at=EC_START + 0.25, start=0.05, title=False)
    cn.draw_title(c, "SUPERMOON", 540, 300, t, t0 + 0.05, None, 110, GOLD, 0.16)
    cn.draw_title(c, "23 • 24 DEC  ·  LOOK EAST", 540, 400, t, t0 + 0.25, None, 40, SOFTW, 0.2, None,
                  "Inter-ExtraBold.otf")


SCENES = dict(hook=sh_hook, village=sh_village, space=sh_space, hero=sh_hero, distance=sh_distance, size=sh_size,
              y2028=sh_2028, west=sh_west, east=sh_east, eye=sh_eye, arm=sh_arm, brain=sh_brain, map=sh_map,
              reprise=sh_reprise)


# ----------------------------------------------------------------------------------------------- avatar ---
@lru_cache(maxsize=None)
def avatar_bg_fx():
    """Stars and a warm moon glow for the avatar's blue backdrop (float RGB, premultiplied-ready)."""
    st = np.asarray(g.surface_to_pil(cn.star_layer(21, W, H, 1100, 1.2)), np.float32) / 255
    rgb = st[..., :3] * st[..., 3:4]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt((xx - 930) ** 2 + (yy - 260) ** 2)
    glow = np.exp(-(d / 260) ** 2) * 0.55 + np.exp(-(d / 70) ** 2) * 0.6
    rgb += glow[..., None] * np.array([1.0, 0.8, 0.55], np.float32)
    return np.clip(rgb, 0, 1)


def avatar_fx_surface(buf):
    """The backdrop-only light layer for this avatar frame (stars and glow where the backdrop is blue)."""
    a = np.frombuffer(buf, np.uint8).reshape(H, W, 4)
    b, gg, r = a[..., 0].astype(np.int16), a[..., 1].astype(np.int16), a[..., 2].astype(np.int16)
    m = np.clip((b - np.maximum(r, gg) - 14) / 30.0, 0, 1).astype(np.float32)
    fx = avatar_bg_fx() * m[..., None]
    out = np.empty((H, W, 4), np.uint8)
    v = (fx * 255).astype(np.uint8)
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
    gr = cairo.LinearGradient(0, 1150, 0, 1920)          # soft bottom gradient so the captions read
    gr.add_color_stop_rgba(0, 0, 0, 0, 0)
    gr.add_color_stop_rgba(1, 0, 0, 0, 0.5)
    c.set_source(gr)
    c.rectangle(0, 1150, W, 770)
    c.fill()


@lru_cache(maxsize=None)
def share_pill():
    return g.pill((("📲 Friends & Family కి షేర్!", NAVY),), 46, fill=(255, 214, 140), border=None, padx=34, pady=18)


def avatar_shot(c, name, av, buf, t, t0, t1):
    if name == "avatar_q":
        z = 1.0 + 0.06 * u_of(t, t0, t1)
        draw_avatar(c, av, buf, z)
    elif name == "avatar_miss":
        z = 1.0 + 0.30 * ease_out(clamp((t - t0) / 0.16)) + 0.04 * u_of(t, t0, t1)
        draw_avatar(c, av, buf, z, 0, 60 * ease_out(clamp((t - t0) / 0.16)))
        cn.draw_title(c, "MISS IT?", 540, 1180, t, t0 + 0.05, None, 120, GOLD, 0.12, slam=True)
    else:
        z = 1.02 + 0.05 * u_of(t, t0, t1)
        draw_avatar(c, av, buf, z)
        st = g.pop(t, T.friends - B + 0.15, 0.4)
        if st:
            blit(c, share_pill(), 540, 1260, st[0], st[1])


# ----------------------------------------------------------------------------------------------- composer ---
def draw_shot(c, i, t, av, buf):
    name, t0, _ = SHOTS[i]
    t1 = shot_end(i)
    if name.startswith("avatar"):
        avatar_shot(c, name, av, buf, t, t0, t1)
    else:
        SCENES[name](c, t, t0, t1)


def whip(c, t, i, av, buf):
    """Whip pan from the sunset (west) to the moonrise (east), with horizontal motion blur."""
    t0 = SHOTS[i][1]
    e = ease(clamp((t - t0) / XF["whip"]))
    s1, c1 = g.new_surface(W, H)
    west_scene(c1, t, SHOTS[i - 1][1])
    s2, c2 = g.new_surface(W, H)
    east_scene(c2, t, t0)
    c.set_source_surface(s1, -W * e, 0)
    c.paint()
    c.set_source_surface(s2, W * (1 - e), 0)
    c.paint()
    k = int(140 * math.sin(math.pi * e))
    if k > 2:
        from scipy import ndimage
        s = c.get_target()
        s.flush()
        a = np.ndarray((H, s.get_stride() // 4, 4), np.uint8, buffer=s.get_data())
        a[:, :W] = ndimage.uniform_filter1d(a[:, :W], k, axis=1, mode="nearest")
        s.mark_dirty()
    cn.draw_chip(c, 1, "LOOK EAST AFTER SUNSET", 540, 300, t, T.suryastamayam - B)


def compose(t, av, buf, surf=None):
    s, c = surf if surf else g.new_surface(W, H)
    i = shot_index(t)
    name, t0, tr = SHOTS[i]
    if tr == "whip" and t < t0 + XF["whip"]:
        whip(c, t, i, av, buf)
    else:
        draw_shot(c, i, t, av, buf)
        if tr == "dissolve" and t < t0 + XF["dissolve"] and i > 0:
            k = clamp((t - t0) / XF["dissolve"])
            s2, c2 = g.new_surface(W, H)
            draw_shot(c2, i - 1, t, av, buf)
            c.set_source_surface(s2, 0, 0)
            c.paint_with_alpha(1 - ease(k))
    if tr == "cut" and i > 0 and t < t0 + 0.06:     # a tiny dip on hard cuts
        c.set_source_rgba(0, 0, 0, 0.25)
        c.paint()
    c.set_source_surface(cn.vignette(0.6), 0, 0)
    c.paint()
    cn.draw_grain(c, t, 0.09)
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
        name = SHOTS[shot_index(t)][0]
        need = name.startswith("avatar") or (shot_index(t) > 0 and SHOTS[shot_index(t) - 1][0].startswith("avatar"))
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
        for k in range(len(chunks)):
            est = a + (b - a) * acc / tot
            if k > 0:
                near = [w for w in words if a + 0.15 < w < b - 0.15 and abs(w - est) < 0.45]
                if near:
                    est = min(near, key=lambda w: abs(w - est))
            starts.append(est)
            acc += syl[k]
        starts[0] = a
        for k, ch in enumerate(chunks):
            s_ = starts[k]
            e_ = starts[k + 1] if k + 1 < len(chunks) else b + 0.25
            ev.append((s2o(s_) - 0.05, s2o(e_) - 0.05, ch.rstrip(",.")))
    out = []
    for k, (a, b, ch) in enumerate(ev):
        nb = ev[k + 1][0] if k + 1 < len(ev) else b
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
    pre = r"{\fad(60,0)\fscx94\fscy94\t(0,120,\fscx100\fscy100)}"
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


def make_sfx():
    """Render the earshot sounds this reel uses (once)."""
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    for sid in SFX_IDS:
        p = SFX_DIR / (sid.replace("/", "_") + ".wav")
        if not p.exists():
            run(["earshot", "make", "--sound", sid, "-o", p])


SFX_IDS = ["night/crickets", "wind/open", "owl/hoot", "boom/heavy", "bass_drum/orchestral", "timpani/hit", "gong/hit",
           "cymbal/reverse", "swell/cymbal", "riser/tone", "rise/reverse", "downlifter/sub_sink",
           "logo_sting/reverse_bloom", "heal/glow", "gem/sparkle", "like/twinkle", "shine/sweep", "page/turn",
           "next/page", "clock/mechanical", "whoosh/low", "whoosh/heavy", "whoosh/airy", "pass/air", "swoosh/out",
           "pop/mouth", "like/pop", "heavy_drop/floor", "land/grass", "checkpoint/chime", "bubblewrap/pop"]


@lru_cache(maxsize=None)
def sfx(name):
    import soundfile as sf
    x, sr = sf.read(str(SFX_DIR / (name.replace("/", "_") + ".wav")), dtype="float32", always_2d=True)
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


def bed(buf, clip, a, b, gain, fade=0.6):
    """A looped ambience from a to b with fades."""
    n = int((b - a) * SR)
    if n <= 0:
        return
    reps = int(math.ceil(n / len(clip))) + 1
    x = np.concatenate([clip] * reps)[:n].copy()
    f = int(fade * SR)
    env = np.ones(n, np.float32)
    env[:f] = np.linspace(0, 1, f)
    env[-f:] = np.linspace(1, 0, f)
    place(buf, x * env[:, None], a, gain)


def sound_design(total):
    make_sfx()
    buf = np.zeros((int((total + 1) * SR), 2), np.float32)
    db = lambda v: 10 ** (v / 20)   # noqa: E731
    # transitions: whooshes into each new shot, a reverse cymbal into the big reveals
    for name, t0, tr in SHOTS[1:]:
        if tr == "whip":
            place(buf, sfx("pass/air"), t0 - 0.35, db(-6))
        elif name in ("hero",):
            place(buf, sfx("cymbal/reverse"), t0 - 1.55, db(-8))
        elif name.startswith("avatar"):
            place(buf, sfx("swoosh/out"), t0 - 0.1, db(-14))
        else:
            place(buf, sfx("whoosh/low"), t0 - 0.9, db(-12))
    # hook: the pea slides in, the Moon goes dark
    place(buf, sfx("whoosh/airy"), 0.2, db(-14))
    place(buf, sfx("downlifter/sub_sink"), T.mayam1 - 0.55, db(-8))
    place(buf, sfx("boom/heavy"), T.mayam1 - 0.12, db(-9))
    place(buf, sfx("like/twinkle"), T.nammatleda - 0.1, db(-18))
    # village: crickets, an owl, a soft wind
    v0, v1 = SHOTS[2][1], SHOTS[3][1] + 0.4
    bed(buf, sfx("night/crickets"), v0 - 0.3, v1, db(-17))
    bed(buf, sfx("wind/open"), v0 - 0.3, v1, db(-22))
    place(buf, sfx("owl/hoot"), v0 + 1.6, db(-20))
    place(buf, sfx("shine/sweep"), T.december - B - 0.2, db(-14))
    # space and the hero
    place(buf, sfx("heal/glow"), T.y2018 - 0.1, db(-14))
    place(buf, sfx("bass_drum/orchestral"), T.supermoon - B, db(-5))
    place(buf, sfx("gong/hit"), T.supermoon - B + 0.02, db(-14), fade_out=2.5, max_len=4.0)
    # distance: the dolly, the counter, two Earths landing
    place(buf, sfx("whoosh/heavy"), T.entha + 0.55, db(-8))
    place(buf, sfx("riser/tone"), T.km27 - 0.8, db(-18), fade_out=0.6, max_len=1.6)
    for k in range(14):
        place(buf, sfx("like/pop"), T.km27 + 0.09 * k, db(-26))
    for k in range(2):
        place(buf, sfx("timpani/hit"), T.rendu - B + 0.24 * k + 0.4, db(-9), fade_out=1.0, max_len=1.8)
        place(buf, sfx("land/grass"), T.rendu - B + 0.24 * k + 0.4, db(-12))
    # size: a shimmer as the Supermoon brightens
    place(buf, sfx("rise/reverse"), T.pedda14 - B - 1.3, db(-16))
    place(buf, sfx("gem/sparkle"), T.bright30 - B, db(-14))
    # 2028: pages and a clock
    for tf in page_times(SHOTS[8][1]):
        place(buf, sfx("next/page"), tf, db(-12))
        place(buf, sfx("clock/mechanical"), tf + 0.05, db(-18))
    place(buf, sfx("timpani/hit"), page_times(SHOTS[8][1])[-1] + 0.05, db(-10), fade_out=1.2, max_len=2.0)
    # the trick
    place(buf, sfx("logo_sting/reverse_bloom"), T.ippudu - B - 0.45, db(-12))
    bed(buf, sfx("night/crickets"), SHOTS[10][1], SHOTS[13][1] + 2.0, db(-21))
    place(buf, sfx("shine/sweep"), T.chandrudu, db(-16))
    place(buf, sfx("pop/mouth"), T.moosi - 0.05, db(-16))
    place(buf, sfx("whoosh/airy"), T.cheyyi - B, db(-14))
    place(buf, sfx("bubblewrap/pop"), T.leda, db(-20))
    place(buf, sfx("whoosh/airy"), T.addam - 0.1, db(-16))
    place(buf, sfx("downlifter/sub_sink"), T.mayam2 - 0.55, db(-7))
    place(buf, sfx("boom/heavy"), T.mayam2 - 0.15, db(-8))
    place(buf, sfx("gem/sparkle"), T.mayam2 + 0.1, db(-16))
    place(buf, sfx("heal/glow"), T.brain - B, db(-12))
    # close
    for k in range(10):
        place(buf, sfx("like/pop"), SHOTS[14][1] + 0.25 + 0.1 * k, db(-24))
    for k in range(len(BUBBLES)):
        place(buf, sfx("pop/mouth"), T.comment - B + 0.22 * k, db(-18))
    place(buf, sfx("like/twinkle"), T.friends, db(-18))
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
    import score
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


MUSIC_DB = -12.0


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
           f"[1:v]scale={W}:{H},format=rgba,fade=in:st={max(0, ec):.3f}:d=0.45:alpha=1[ec];"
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
    cols = 5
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
    d = ImageDraw.Draw(im)
    d.line([(0, 192), (W, 192)], fill=(255, 0, 0), width=2)
    d.line([(0, 1536), (W, 1536)], fill=(255, 0, 0), width=2)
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
            print(f"  {n:13s} {a:6.2f} - {shot_end(i):6.2f}  ({shot_end(i) - a:4.2f}s)  {tr}")
        return
    if "--still" in sys.argv:
        ts = [float(v) for v in sys.argv[sys.argv.index("--still") + 1].split(",")]
        tiles = []
        for t in ts:
            p = TMP / f"still_{t:06.2f}.png"
            still(t, p)
            tiles.append((t, p))
        cols = min(4, len(tiles))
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
