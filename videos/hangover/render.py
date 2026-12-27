#!/usr/bin/env python3
"""Render the hangover reel ("ఒక్క పెగ్ వేస్తే హ్యాంగోవర్ దిగుతది అంటరు. నిజమా?") as a full animation.

  python3 videos/hangover/render.py                  # -> out/hangover/final_youtube.mp4 + final_instagram.mp4 + srt
  python3 videos/hangover/render.py --shots          # shot timings
  python3 videos/hangover/render.py --still 3,12     # a sheet of test frames (output seconds)
  python3 videos/hangover/render.py --window 10 20   # picture + mix for a window only (preview_window.mp4)
  python3 videos/hangover/render.py --reuse          # keep the rendered picture; redo captions, audio and mix

Only HeyGen's voice is used, and its avatar on the three on-camera lines (1, 4 and 11). The voice is tightened
(pauses trimmed) and sped up 1.2x. Every other line is a drawn shot in a night-lab look (list in notes.md): the
calendar flip, the blood-alcohol vial draining overnight, the fever-like immune reaction, the broken sleep graph,
the water hormone lock, the myth cards and the 90-person study, the congener flasks, the home-remedy stamps, the
paracetamol warning, the liver's one-drink-an-hour, and the morning-after breath test. No drinking is shown
(no glasses, bottles, pouring or cheers). The follow line pops a Follow pill (Subscribe on the YouTube version) with
the logo. Original score (score.py) ducked under the voice; earshot sound design; Telugu captions (Ramabhadra);
corner badge; logo end card (Subscribe / Follow).
"""
import importlib.util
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
import hkit as h  # noqa: E402
from gfx import W, H, NAVY, clamp, ease, ease_out, lerp, blit  # noqa: E402
from hkit import (WHITE, GOLD, AMBER, CORAL, RED, ROSE, TEAL, CYAN, ICE, VIOLET, LIME)  # noqa: E402

SRC = HERE / "sources"
OUT = REPO / "out" / "hangover"
TMP = REPO / "tmp" / "hangover"
PART1, PART2 = SRC / "heygen.mp4", SRC / "heygen_end.mp4"
JOIN_AT = 108.30   # cut in heygen.mp4: the pause after "...ఉండొచ్చు." (its take stops mid line 10)
P2_GAIN_DB = -1.6  # the second take is 1.6 LU louder (-24.5 vs -26.1 LUFS for the speech either side of the join)
AVATAR = TMP / "avatar_edit.mov"
SFX_DIR = TMP / "sfx"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.2, 0.22, 0.14, 0.05, 2.2
PAUSE_KEEP = {}                  # filled from cues (longer beats between lines)
FACE = (475.0, 526.0)            # face centre in the 1080x1920 avatar frame
CAP_MARGIN_V = 420


def run(cmd):
    return br.run([str(c) for c in cmd])


def join_parts():
    """heygen.mp4 up to JOIN_AT, then heygen_end.mp4 (the re-recorded close) from just before its first word.

    Cues past JOIN_AT in cues.py are in the joined file's seconds. Without part 2 the first take is used alone."""
    if not PART2.exists():
        return PART1
    TMP.mkdir(parents=True, exist_ok=True)
    out, stamp = TMP / "heygen_joined.mov", TMP / "heygen_joined.json"
    sil = br.detect_silences(PART2, "-38dB", 0.18)
    p2_in = max(0.0, (sil[0][1] if sil and sil[0][0] < 0.05 else 0.0) - 0.20)
    want = json.dumps(dict(join=JOIN_AT, p2_in=round(p2_in, 3), p2=PART2.stat().st_size, gain=P2_GAIN_DB))
    if out.exists() and stamp.exists() and stamp.read_text() == want:
        return out
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:stream_side_data",
         "-of", "json", str(PART1)], capture_output=True, text=True, check=True).stdout)["streams"][0]
    w, hh = probe["width"], probe["height"]
    if any(abs(sd.get("rotation", 0)) == 90 for sd in probe.get("side_data_list", [])):
        w, hh = hh, w                    # HeyGen stores portrait as rotated landscape; ffmpeg decodes it upright
    gr = (f"[0:v]trim=0:{JOIN_AT},setpts=PTS-STARTPTS,fps=25,format=yuv420p[v0];"
          f"[0:a]atrim=0:{JOIN_AT},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=mono[a0];"
          f"[1:v]trim=start={p2_in:.3f},setpts=PTS-STARTPTS,fps=25,scale={w}:{hh}:flags=lanczos,setsar=1,"
          f"format=yuv420p[v1];"
          f"[1:a]atrim=start={p2_in:.3f},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=mono,"
          f"volume={P2_GAIN_DB}dB[a1];"
          f"[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]")
    run(["ffmpeg", "-y", "-v", "error", "-i", PART1, "-i", PART2, "-filter_complex", gr, "-map", "[v]", "-map", "[a]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-c:a", "pcm_s16le", out])
    stamp.write_text(want)
    return out


AVATAR_RAW = join_parts()


# --------------------------------------------------------------------------------------------- voice edit ---
def _local(name):
    """Import this folder's module (supermoon has its own cues.py and score.py on the path)."""
    spec = importlib.util.spec_from_file_location(f"hangover_{name}", HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_cues = _local("cues")
CUES_SRC, LINES, KEEP = _cues.CUES_SRC, _cues.LINES, _cues.KEEP
if PART2.exists():
    LINES = LINES + _cues.LINES_END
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
    ("avatar_open", T.nijama - B, "flash"),
    ("cause", T.l2 - B, "whip"),
    ("vial", T.blood - B, "cut"),
    ("fever", T.l3 - B, "whip"),
    ("immune", T.immune - B, "cut"),
    ("symptoms", T.talanoppi - B, "cut"),
    ("avatar_follow", T.l4 - B, "flash"),
    ("sleep", T.l5 - B, "whip"),
    ("water", T.l6 - B, "whip"),
    ("thirst", T.anduke - B, "cut"),
    ("myths", T.l7 - B, "flash"),
    ("congeners", T.kani7 - B, "whip"),
    ("remedies", T.l8 - B, "whip"),
    ("drinks", T.nimma - B, "cut"),
    ("pill", T.l9 - B, "whip"),
    ("unlock", T.l10 - B, "flash"),
    ("no_shortcut", T.coffee - B, "cut"),
    ("morning", T.anduke10 - B, "dissolve"),
    ("breath", T.bandi10 - B, "whip"),
    ("avatar_close", T.l11 - B, "flash"),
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


def scrim(c, x, y, w, hh, a):
    if a <= 0:
        return
    c.save()
    c.translate(x, y)
    c.scale(w / 2, hh / 2)
    gr = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
    gr.add_color_stop_rgba(0, 0.01, 0.01, 0.04, 0.60 * a)
    gr.add_color_stop_rgba(0.6, 0.01, 0.01, 0.04, 0.38 * a)
    gr.add_color_stop_rgba(1, 0.01, 0.01, 0.04, 0.0)
    c.set_source(gr)
    c.arc(0, 0, 1, 0, 2 * math.pi)
    c.fill()
    c.restore()


def te(c, s, x, y, t, t0, t1=None, size=110, col=WHITE, glow=CYAN, slam=False, a=1.0):
    """Title that lands B before the voice cue t0 (and leaves B before t1)."""
    ta, tb = t0 - B, None if t1 is None else t1 - B
    if t >= ta and (tb is None or t < tb):
        al = min(1.0, (t - ta) / 0.2) * (1.0 if tb is None else min(1.0, (tb - t) / 0.2)) * a
        wdt = min(980, h.te_title(s, size, tuple(col), tuple(glow) if glow else None).get_width())
        scrim(c, x, y, wdt * 1.3 + 120, size * 2.2, al)
    h.draw_te(c, s, x, y, t, ta, tb, size, col, glow, slam, a)


def chip(c, s, x, y, t, t0, col=CYAN, size=46, t1=None, sc=1.0):
    popb(c, h.chip(s, size, col), x, y, t, t0 - B, 0.35, None if t1 is None else t1 - B, sc)


def ic(c, name, x, y, t, t0, size=150, t1=None, rot=0.0, a=1.0, sc=1.0):
    """Icon popping in B before the cue."""
    popb(c, h.icon(name, size), x, y, t, t0 - B, 0.35, None if t1 is None else t1 - B, sc, a, rot)


def check(c, x, y, t, t0, ok=True, size=90):
    popb(c, h.icon("check-mark-button" if ok else "cross-mark", size), x, y, t, t0 - B, 0.3)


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


def counter(c, txt, x, y, size, col=GOLD, a=1.0, sc=1.0):
    blit(c, h.te_title(txt, size, col, col, 0.45, "InterDisplay-Black.otf"), x, y, sc, a)


def ring_halo(c, x, y, r, t, t0, col=GOLD):
    if t < t0:
        return
    u = clamp((t - t0) / 0.5)
    cn.add_blit(c, cn.halo(int(r * 1.6), col), x, y, 1.0, 0.45 * u)
    h.set_c(c, col, 0.9 * u)
    c.set_line_width(5)
    c.arc(x, y, r * (1.25 - 0.25 * ease_out(u)), 0, 2 * math.pi)
    c.stroke()


def firework(c, x, y, age, col, a=1.0):
    """A burst of sparks: age in seconds since it went off."""
    if age < 0 or a <= 0:
        return
    r = 40 + 420 * (1 - math.exp(-age * 5))
    fade = a * clamp(1.2 - age * 0.8)
    cn.add_blit(c, cn.halo(int(r * 0.8), col), x, y, 1.0, 0.35 * fade)
    for j in range(18):
        th = j * 2 * math.pi / 18
        for k_ in range(3):
            rr_ = r * (1 - 0.18 * k_)
            cn.add_blit(c, g.soft_dot(10 - 2 * k_, h.mix(col, WHITE, 0.4)), x + rr_ * math.cos(th),
                        y + rr_ * math.sin(th) + 40 * age * age, 1.0, fade * (1 - 0.3 * k_))


def calendar_page(c, cx, cy, w, day, month, col_top, a=1.0, flip=0.0):
    """A tear-off calendar page; flip 0..1 folds it up and away."""
    hh = w * 1.15
    c.save()
    c.translate(cx, cy - hh / 2)
    c.scale(1.0, max(0.02, 1 - flip))
    c.rotate(-0.25 * flip)
    h.rr(c, -w / 2, 0, w, hh, 26)
    h.set_c(c, (250, 248, 240), a)
    c.fill()
    h.rr(c, -w / 2, 0, w, hh * 0.26, 26)
    h.set_c(c, col_top, a)
    c.fill()
    c.rectangle(-w / 2, hh * 0.14, w, hh * 0.12)
    c.fill()
    m = h.te_title(month, int(w * 0.16), WHITE, None, 0, "InterDisplay-Black.otf")
    blit(c, m, 0, hh * 0.13, 1.0, a)
    d = h.te_title(day, int(w * 0.48), (30, 30, 40), None, 0, "InterDisplay-Black.otf")
    blit(c, d, 0, hh * 0.62, 1.0, a)
    c.restore()


# --------------------------------------------------------------------------------------------- the shots ---
def sh_hook(c, t, t0, t1):
    """31 Dec tears off to 1 Jan; the morning after; 'ఒక్క పెగ్ = విరుగుడు?'"""
    u = u_of(t, t0, t1)
    tear = 0.30
    c.save()
    zoom(c, 1.0 + 0.06 * u, 540, 900)
    h.sky_night_to_morning(c, 0.15 + 0.7 * ease(u_of(t, tear, t1)), t)
    h.city_skyline(c, 1560, (6, 6, 16), 1.0, 2, 0.6 * (1 - u), t)
    if t < tear + 0.3:
        for j, (x, y, col) in enumerate(((220, 360, GOLD), (860, 300, ROSE), (650, 520, CYAN))):
            firework(c, x, y, t - 0.02 - 0.09 * j, col, 1 - clamp((t - tear) / 0.3))
    calendar_page(c, 540, 760, 400, "1", "JAN", (220, 50, 60))
    if t < tear + 0.25:
        calendar_page(c, 540, 760, 400, "31", "DEC", (40, 60, 140), 1.0, ease(u_of(t, tear, tear + 0.25)))
    c.restore()
    # the morning-after head, throbbing
    st = g.pop(t, tear + 0.15, 0.3)
    if st:
        k = 1.0 + 0.06 * math.sin(t * 12)
        cn.add_blit(c, cn.halo(170, RED), 540, 1160, 1.0 + 0.2 * math.sin(t * 12), 0.6 * st[1])
        blit(c, h.icon("face-with-head-bandage", 230), 540, 1160, st[0] * k, st[1])
    te(c, "ఒక్క పెగ్ = విరుగుడు?", 540, 300, t, T.peg + 0.05, size=96, col=WHITE, glow=CORAL, slam=True)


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
    gr.add_color_stop_rgba(0, 0.02, 0.02, 0.06, 0.0)
    gr.add_color_stop_rgba(1, 0.02, 0.02, 0.06, 0.55)
    c.set_source(gr)
    c.rectangle(0, 1000, W, H - 1000)
    c.fill()


def avatar_shot(c, name, av, t, t0, t1):
    u = u_of(t, t0, t1)
    if name == "avatar_open":
        punch = ease_out(clamp((t - t0) / 0.18)) * (1 - ease(u_of(t, t0 + 0.3, t0 + 0.8)))
        draw_avatar(c, av, 1.0 + 0.05 * u + 0.06 * punch)
        popb(c, h.icon("red-question-mark", 220), 860, 380, t, t0 + 0.02, 0.35, T.chitkalu - B, rot=0.15)
        out1 = T.science - B
        for j, (nm, lb) in enumerate((("lemon", "నిమ్మరసం"), ("glass-of-milk", "మజ్జిగ"), ("coconut", "కొబ్బరి నీళ్లు"))):
            x = 220 + 320 * j
            popb(c, h.icon(nm, 150), x, 1090, t, T.chitkalu - B + 0.1 * j, 0.35, T.last - B)
            popb(c, h.chip(lb, 36, CYAN), x, 1210, t, T.chitkalu - B + 0.1 * j + 0.05, 0.35, out1)
        if out1 <= t < T.last - B:
            popb(c, h.icon("microscope", 170), 860, 420, t, out1, 0.35, T.last - B)
            popb(c, h.chip("సైన్స్ తో చెక్", 50, LIME), 540, 1220, t, out1 + 0.05, 0.35, T.last - B)
        if t >= T.last - B:
            st = g.pop(t, T.last - B, 0.35)
            pulse = 1.0 + 0.03 * math.sin(t * 9)
            if st:
                blit(c, h.card((("లాస్ట్ పాయింట్", GOLD),), 520, GOLD, (14, 12, 26), 60), 540, 1120,
                     st[0] * pulse, st[1])
                blit(c, h.icon("locked", 110), 820, 1040, st[0], st[1], 0.2 * math.sin(t * 6))
            popb(c, h.icon("motorcycle", 150), 250, 1270, t, T.bandi - B, 0.35)
            popb(c, h.icon("key", 100), 370, 1290, t, T.bandi - B + 0.12, 0.35, rot=0.3 * math.sin(t * 5))
            popb(c, h.chip("దోస్తు బండి", 44, CORAL), 720, 1290, t, T.bandi - B + 0.08, 0.35)
    elif name == "avatar_follow":
        draw_avatar(c, av, 1.03 + 0.04 * u)
        # the platform pill itself is overlaid per platform in mix_final (follow_overlay)
        for j, (key, txt, col, x, y) in enumerate((("prathisari1", "పక్కా నాలెడ్జ్", CYAN, 300, 1040),
                                                   ("prathisari2", "కొత్త ముచ్చట", GOLD, 780, 1040))):
            popb(c, h.chip(txt, 46, col), x, y, t, T[key] - B, 0.35, t1 - 0.05)
            ring = g.pop(t, T[key] - B, 0.3, t1 - 0.05)
            if ring:
                cn.add_blit(c, h.icon("sparkles", 90), x + 170, y - 60, ring[0], ring[1])
        if t >= T.confirm - B:
            h.stamp_in(c, h.stamp("కన్ఫర్మ్!", TEAL, 84, -0.1), 540, 860, t, T.confirm - B)
    elif name == "avatar_close":
        draw_avatar(c, av, 1.02 + 0.05 * u)
        out1 = T.mee_intlo - B
        popb(c, h.chip("అసలైన విరుగుడు?", 58, GOLD), 540, 900, t, T.l11 - B + 0.15, 0.35, T.takkuva - B)
        if t < out1:
            popb(c, h.chip("తక్కువ తాగడం", 50, CYAN), 540, 1060, t, T.takkuva - B, 0.35, out1)
            if t >= T.tagakapovadam - B:
                popb(c, h.chip("తాగకపోవడమే బెస్ట్", 54, LIME), 540, 1190, t, T.tagakapovadam - B, 0.35, out1)
                popb(c, h.icon("check-mark-button", 100), 890, 1100, t, T.tagakapovadam - B + 0.1, 0.3, out1)
        out2 = T.december - B
        if out1 <= t < out2:
            popb(c, h.chip("మీ ఇంటి చిట్కా?", 54, WHITE), 540, 900, t, out1, 0.35, out2)
            popb(c, h.icon("red-question-mark", 90), 830, 860, t, out1 + 0.1, 0.3, out2, rot=0.15)
            popb(c, h.icon("lemon", 140), 300, 1050, t, T.nimmarasama - B, 0.35, out2)
            popb(c, h.chip("నిమ్మరసమా?", 46, GOLD), 300, 1180, t, T.nimmarasama - B + 0.05, 0.35, out2)
            popb(c, h.icon("glass-of-milk", 140), 780, 1050, t, T.majjiga - B, 0.35, out2)
            popb(c, h.chip("మజ్జిగా?", 46, CYAN), 780, 1180, t, T.majjiga - B + 0.05, 0.35, out2)
            if t >= T.comment - B:
                popb(c, h.chip("కామెంట్ చేయండి!", 52, LIME), 540, 1290, t, T.comment - B, 0.3, out2)
                for j in range(4):
                    popb(c, h.icon("speech-balloon", 80), (130, 950, 170, 910)[j], (880, 860, 1330, 1310)[j], t,
                         T.comment - B + 0.06 * j, 0.25, out2)
        out3 = T.mana - B
        if out2 <= t < out3:
            popb(c, h.icon("party-popper", 140), 230, 1080, t, out2, 0.35, out3)
            popb(c, h.chip("డిసెంబర్ 31 పార్టీ", 46, GOLD), 600, 1080, t, out2 + 0.05, 0.35, out3)
            popb(c, h.icon("mobile-phone-with-arrow", 130), 230, 1240, t, T.pampandi - B - 0.4, 0.35, out3)
            popb(c, h.chip("దోస్తుకు పంపండి", 50, CORAL), 600, 1240, t, T.pampandi - B - 0.35, 0.35, out3)


def sh_cause(c, t, t0, t1):
    u = u_of(t, t0, t1)
    h.bg(c, "lab", t)
    c.save()
    zoom(c, 1.0 + 0.05 * u, 540, 820)
    h.throbbing_head(c, 560, 820, 620, t, 0.0)
    c.restore()
    te(c, "అసలు కారణం?", 540, 300, t, T.l2 + 0.05, size=120, col=WHITE, glow=CYAN, slam=True)
    if t >= T.tagetappudu - B:
        popb(c, h.icon("party-popper", 130), 280, 1220, t, T.tagetappudu - B, 0.35)
        popb(c, h.chip("తాగేటప్పుడు: ఏం కాదు", 50, TEAL), 640, 1220, t, T.tagetappudu - B + 0.05, 0.35)


def sh_vial(c, t, t0, t1):
    """The night ticks by; the blood-alcohol vial drains; when it hits zero the hangover starts."""
    t_zero = T.modalaitadi - B
    v = ease(u_of(t, t0 + 0.1, t_zero))
    h.sky_night_to_morning(c, 0.05 + 0.75 * v, t)
    h.city_skyline(c, 1600, (6, 6, 16), 1.0, 5, 0.5 * (1 - v), t)
    h.vial(c, 320, 420, 170, 820, 0.95 * (1 - v), t)
    blit(c, h.icon("droplet", 90), 320, 360, 1.0, 1.0)
    chip_a = 1 - clamp((t - T.enimidi + B) / 0.2)
    blit(c, h.chip("బ్లడ్ లో ఆల్కహాల్", 40, RED), 320, 1300, 1.0, chip_a)
    h.clock(c, 780, 560, 170, 23 + 9 * v)
    blit(c, h.chip("రాత్రి నుంచి పొద్దున", 40, ICE), 780, 790)
    if t >= t_zero:
        pk = clamp((t - t_zero) / 0.3)
        h.throbbing_head(c, 780, 1030, 300, t, pk)
        h.stamp_in(c, h.stamp("హ్యాంగోవర్ మొదలు!", RED, 70, -0.08), 600, 260, t, t_zero)
    if t >= T.enimidi - B:
        st = g.pop(t, T.enimidi - B, 0.35)
        h.set_c(c, (10, 8, 24), 0.8 * st[1])
        h.rr(c, 250, 1220, 580, 160, 40)
        c.fill()
        counter(c, "8-16", 440, 1300, 96, GOLD, st[1], st[0])
        blit(c, h.te_title("గంటల తర్వాత", 50, WHITE, None), 690, 1305, st[0], st[1])


def sh_fever(c, t, t0, t1):
    u = u_of(t, t0, t1)
    h.bg(c, "warm", t)
    c.save()
    zoom(c, 1.0 + 0.05 * u, 540, 800)
    rise = ease(u_of(t, t0 + 0.2, t0 + 1.4))
    cn.add_blit(c, cn.halo(260, RED), 330, 760, 1.0, 0.5 * rise)
    blit(c, h.icon("thermometer", 420), 330, 780, 1.0, 1.0, -0.1)
    h.meter_bar(c, 160, 1060, 340, 40, 0.3 + 0.65 * rise, RED)
    popb(c, h.icon("face-with-thermometer", 300), 770, 760, t, t0 + 0.25, 0.4)
    c.restore()
    te(c, "జ్వరం లెక్కనే!", 540, 300, t, T.jwaram, size=116, col=WHITE, glow=CORAL, slam=True)
    chip(c, "బాడీ రియాక్షన్", 540, 1250, t, T.reaction, CORAL, 52)


def sh_immune(c, t, t0, t1):
    u = u_of(t, t0, t1)
    h.bg(c, "lab", t, 0.4)
    c.save()
    zoom(c, 1.0 + 0.06 * u, 540, 900)
    h.xray_body(c, 540, 360, 1060, t)
    # inflammation glows at the head and the joints
    infl = ease(u_of(t, T.inflammation - B - 0.2, T.inflammation - B + 0.8))
    k = 1060 / 1000
    for (x, y, r) in ((540, 360 + 70 * k, 120), (540 - 190 * k, 360 + 490 * k, 70), (540 + 190 * k, 360 + 490 * k, 70),
                      (540 - 80 * k, 360 + 760 * k, 70), (540 + 80 * k, 360 + 760 * k, 70)):
        cn.add_blit(c, cn.halo(int(r * 1.7), RED), x, y, 1.0 + 0.12 * math.sin(t * 7 + x), 0.85 * infl)
    # immune cells swarm in
    rng = np.random.default_rng(4)
    targets = [(540, 430), (340, 880), (740, 880), (455, 1150), (625, 1150)]
    sw = ease(u_of(t, t0 + 0.05, t0 + 1.3))
    for j in range(16):
        tx, ty = targets[j % 5]
        sx, sy = rng.uniform(-200, W + 200), rng.choice([-150, H + 150])
        x = lerp(sx, tx + rng.uniform(-90, 90), sw) + 10 * math.sin(t * 3 + j)
        y = lerp(sy, ty + rng.uniform(-70, 70), sw) + 10 * math.cos(t * 2.6 + j)
        h.immune_cell(c, x, y, rng.uniform(26, 40), t, j, a=1.0, angry=infl * 0.6)
    c.restore()
    te(c, "ఇమ్యూన్ సిస్టమ్", 540, 250, t, T.immune, size=100, col=WHITE, glow=CYAN)
    if t >= T.vapu - B:
        popb(c, h.card((("ఇన్‌ఫ్లమేషన్", WHITE), ("= వాపు", CORAL)), 600, RED, (20, 8, 14), 88), 540, 1290, t,
             T.vapu - B, 0.35)


def sh_symptoms(c, t, t0, t1):
    h.bg(c, "warm", t, 0.5)
    sci = T.scientists - B
    up = ease(u_of(t, sci, sci + 0.4))
    rows = (("talanoppi", "face-with-head-bandage", "తలనొప్పి"), ("ollu", "tired-face", "ఒళ్లు నొప్పులు"),
            ("chiraku", "face-with-steam-from-nose", "చిరాకు"))
    for j, (key, icn, txt) in enumerate(rows):
        y = lerp(560 + 270 * j, 420 + 170 * j, up)
        sc = lerp(1.0, 0.7, up)
        st = g.pop(t, T[key] - B, 0.35)
        if not st:
            continue
        x0 = 540 + 160 * (1 - ease_out(clamp((t - T[key] + B) / 0.3)))
        h.set_c(c, (24, 10, 16), 0.85 * st[1])
        h.rr(c, x0 - 400 * sc, y - 110 * sc, 800 * sc, 220 * sc, 50 * sc)
        c.fill()
        blit(c, h.icon(icn, int(180 * sc)), x0 - 260 * sc, y, st[0], st[1])
        blit(c, h.te_title(txt, int(84 * sc), WHITE, CORAL, 0.5), x0 + 70 * sc, y, st[0], st[1])
    if t >= sci:
        popb(c, h.icon("man-scientist", 220), 330, 1150, t, sci, 0.4)
        popb(c, h.icon("microscope", 170), 560, 1170, t, sci + 0.1, 0.4)
        popb(c, h.chip("మెయిన్ కారణం", 54, LIME), 800, 1150, t, T.main_karanam - B, 0.35)
        popb(c, h.icon("check-mark-button", 100), 800, 1040, t, T.main_karanam - B + 0.1, 0.3)


def sh_sleep(c, t, t0, t1):
    h.bg(c, "night", t, 0.5, (160, 140, 255))
    rng = np.random.default_rng(14)
    for j in range(70):
        h.set_c(c, WHITE, 0.25 + 0.4 * (0.5 + 0.5 * math.sin(t * 2 + j)))
        c.arc(rng.uniform(0, W), rng.uniform(0, 700), rng.uniform(1, 2.5), 0, 2 * math.pi)
        c.fill()
    blit(c, h.icon("crescent-moon", 200), 860, 250, 1.0, 1.0, -0.2)
    te(c, "నిద్ర", 400, 270, t, T.l5, size=130, col=WHITE, glow=VIOLET, slam=True)
    # the hypnogram: smooth until midnight, then broken
    if t >= T.mandu - B:
        g_u = 0.5 * ease(u_of(t, T.mandu - B, T.ardharatri - B))
        g_u += 0.5 * u_of(t, T.ardharatri - B, T.enimidi_gantalu - B)
        h.sleep_graph(c, 110, 560, 860, 380, g_u, t)
        blit(c, h.te_title("గాఢ నిద్ర", 40, TEAL, None), 260, 1010, 1.0, clamp((t - T.mandu + B) / 0.3))
        if t >= T.ardharatri - B:
            blit(c, h.te_title("మెలకువ!", 40, CORAL, None), 760, 1010, 1.0, clamp((t - T.ardharatri + B) / 0.3))
        else:
            popb(c, h.icon("sleeping-face", 150), 300, 1180, t, T.mandu - B + 0.1, 0.35)
    if T.ardharatri - B <= t < T.enimidi_gantalu - B:
        jolt = math.sin(t * 40) * 0.25 * (math.sin(t * 6) > 0)
        popb(c, h.icon("alarm-clock", 170), 540, 1200, t, T.ardharatri - B, 0.3, rot=jolt)
    if t >= T.enimidi_gantalu - B:
        popb(c, h.icon("bed", 150), 300, 1200, t, T.enimidi_gantalu - B, 0.35)
        st = g.pop(t, T.enimidi_gantalu - B + 0.05, 0.35)
        if st:
            counter(c, "8", 560, 1200, 120, GOLD, st[1], st[0])
            blit(c, h.te_title("గంటలు", 54, WHITE, None), 700, 1205, st[0], st[1])
    if t >= T.alasate - B:
        popb(c, h.icon("yawning-face", 200), 880, 1180, t, T.alasate - B, 0.35, rot=0.1 * math.sin(t * 3))


def sh_water(c, t, t0, t1):
    u = u_of(t, t0, t1)
    h.bg(c, "teal", t, 0.5, (120, 200, 255))
    hor = T.hormone - B
    if t < hor:
        k = 1.0 + 0.04 * math.sin(t * 5)
        popb(c, h.icon("droplet", 380), 540, 800, t, t0 + 0.02, 0.4, sc=k)
        te(c, "నీళ్ల ముచ్చట?", 540, 330, t, T.l6 + 0.05, size=120, col=WHITE, glow=CYAN, slam=True)
        return
    st = g.pop(t, hor, 0.4)
    c.save()
    zoom(c, 1.0 + 0.04 * u, 540, 900)
    h.kidney(c, 270, 640, 330 * st[0], 1, st[1])
    h.kidney(c, 810, 640, 330 * st[0], -1, st[1])
    open_k = ease(u_of(t, T.aaputadi - B, T.aaputadi - B + 0.8))
    h.tap_lock(c, 520, 960, 400 * st[0], open_k, t, st[1])
    c.restore()
    blit(c, h.chip("నీళ్లు పట్టే హార్మోన్", 46, CYAN), 540, 300, st[0], st[1])
    if t >= T.aaputadi - B:
        popb(c, h.chip("ఆల్కహాల్ ఆపుతది", 50, CORAL), 540, 410, t, T.aaputadi - B, 0.35)
        popb(c, h.icon("prohibited", 130), 300, 900, t, T.aaputadi - B + 0.05, 0.35)


def sh_thirst(c, t, t0, t1):
    h.bg(c, "teal", t, 0.4, (120, 200, 255))
    items = (("toilet", "బాత్రూమ్", T.bathroom), ("hot-face", "నోరు ఎండిపోవడం", T.noru), ("droplet", "దాహం", T.daham))
    for j, (icn, txt, tk) in enumerate(items):
        x = 200 + 340 * j
        popb(c, h.icon(icn, 170), x, 520, t, tk - B, 0.35)
        popb(c, h.chip(txt, 36, CYAN), x, 660, t, tk - B + 0.05, 0.35)
    # the body's water meter drains, then refills when you drink water
    drain = ease(u_of(t, t0, T.daham))
    refill = ease(u_of(t, T.neellu - B, T.neellu - B + 0.9))
    lvl = (1 - 0.8 * drain) + 0.8 * refill
    blit(c, h.icon("droplet", 90), 150, 880, 1.0, 1.0)
    h.meter_bar(c, 220, 850, 700, 60, lvl, mix_col(RED, (90, 190, 255), lvl))
    if t >= T.neellu - B:
        popb(c, h.chip("దాహం పోతది", 48, LIME), 360, 1060, t, T.neellu - B + 0.3, 0.35)
        check(c, 590, 1060, t, T.neellu + 0.35, True, 80)
    if t >= T.kani6 - B:
        k = 1.0 + 0.05 * math.sin(t * 12)
        cn.add_blit(c, cn.halo(140, RED), 760, 1230, 1.0, 0.5)
        popb(c, h.icon("face-with-head-bandage", 170), 760, 1230, t, T.kani6 - B, 0.35, sc=k)
        popb(c, h.chip("హ్యాంగోవర్ పోదు", 48, RED), 360, 1230, t, T.kani6 - B + 0.05, 0.35)
        check(c, 880, 1140, t, T.podu, False, 90)


def mix_col(a, b, u):
    return h.mix(a, b, clamp(u))


def sh_myths(c, t, t0, t1):
    h.bg(c, "violet", t)
    if t < T.beer - B:
        h.stamp_in(c, h.stamp("మిత్స్!", ROSE, 150, -0.1), 540, 760, t, t0 + 0.02)
        shake(c, t, t0 + 0.12)
        return
    # the two orders, then they merge into one
    eq = ease(u_of(t, T.edi - B, T.edi - B + 0.5))
    stud = T.study - B
    up = ease(u_of(t, stud, stud + 0.4))
    yy = lerp(620, 380, up)
    for j, (txt, col) in enumerate((("బీర్ తర్వాత వైన్", GOLD), ("వైన్ తర్వాత బీర్", ROSE))):
        st = g.pop(t, T.beer - B + 0.25 * j, 0.35)
        if st:
            x = lerp(540 + (-1 if j == 0 else 1) * 0, 540, 0)
            y = yy + (-1 if j == 0 else 1) * lerp(150, 120, eq)
            blit(c, h.card(((txt, col),), 600, col, (18, 10, 30), 66), x, y, st[0] * lerp(1.0, 0.82, up), st[1])
    if t < T.edi - B:
        popb(c, h.icon("red-question-mark", 150), 900, 420, t, T.beer - B + 0.3, 0.35)
    else:
        blit(c, h.te_title("=", 120, WHITE, VIOLET), 880, yy, 1.0, eq)
        popb(c, h.chip("హ్యాంగోవర్ ఒక్కటే", 50, LIME), 540, lerp(1000, 640, up), t, T.edi + 0.4, 0.35)
    if t >= stud:
        n = int(90 * ease(u_of(t, stud + 0.1, stud + 1.0)))
        h.people_grid(c, 190, 800, 15, 6, 50, 24, n / 90, CYAN)
        counter(c, f"{n}", 400, 1190, 110, GOLD)
        blit(c, h.te_title("మంది మీద స్టడీ", 54, WHITE, None), 700, 1195, 1.0, clamp((t - stud) / 0.3))


def sh_congeners(c, t, t0, t1):
    u = u_of(t, t0, t1)
    h.bg(c, "lab", t, 0.5)
    c.save()
    zoom(c, 1.0 + 0.05 * u, 540, 800)
    mol = ease(u_of(t, T.congeners - B, T.congeners - B + 1.2))
    h.flask(c, 300, 760, 420, 0.55, t, (210, 225, 240), 1.0, 0.08)
    h.flask(c, 780, 760, 420, 0.55, t, (130, 64, 24), 1.0, 0.08 + 0.92 * mol)
    c.restore()
    blit(c, h.chip("లైట్", 44, ICE), 300, 1060)
    blit(c, h.chip("డార్క్", 44, AMBER), 780, 1060)
    te(c, "డార్క్ డ్రింక్స్", 540, 290, t, T.kani7 + 0.1, size=104, col=WHITE, glow=AMBER)
    if t >= T.congeners - B:
        popb(c, h.chip("కంజెనర్స్ ఎక్కువ", 50, GOLD), 780, 420, t, T.congeners - B + 0.2, 0.35)
    if t >= T.hangover7 - B:
        v = ease(u_of(t, T.hangover7 - B, T.hangover7 - B + 0.7))
        blit(c, h.icon("face-with-head-bandage", 90), 150, 1215, 1.0, v)
        h.meter_bar(c, 220, 1160, 220, 46, 0.4 * v, ICE)
        h.meter_bar(c, 560, 1160, 440, 46, 0.95 * v, RED)
        popb(c, h.chip("హ్యాంగోవర్ ఎక్కువ", 46, RED), 780, 1280, t, T.hangover7 - B + 0.3, 0.35)


def sh_remedies(c, t, t0, t1):
    h.bg(c, "warm", t, 0.5)
    te(c, "ఇంటి చిట్కాలు", 540, 260, t, T.l8 + 0.05, size=112, col=WHITE, glow=AMBER, slam=True)
    ab = T.abaddham - B
    if t >= T.tellari - B:
        lift = ease(u_of(t, T.late - B, T.late - B + 0.4))
        st = g.pop(t, T.tellari - B, 0.35)
        y = lerp(720, 520, lift)
        blit(c, h.card((("తెల్లారి ఒక్క పెగ్?", WHITE),), 760, AMBER, (26, 12, 10), 70), 540, y,
             st[0] * lerp(1.0, 0.8, lift), st[1])
        if t >= ab:
            c.save()
            shake(c, t, ab + 0.08, 18)
            h.stamp_in(c, h.stamp("అబద్ధం!", RED, 120, -0.14), 720, y + 175 * lerp(1.0, 0.8, lift), t, ab,
                       lerp(1.0, 0.8, lift))
            c.restore()
    if t >= T.late - B:
        # the hangover curve: pushed later and higher
        x0, y0, w, hh = 150, 820, 780, 400
        a = clamp((t - T.late + B) / 0.3)
        h.set_c(c, (14, 8, 10), 0.85 * a)
        h.rr(c, x0 - 30, y0 - 40, w + 60, hh + 120, 30)
        c.fill()
        h.set_c(c, WHITE, 0.4 * a)
        c.set_line_width(4)
        c.move_to(x0, y0 + hh)
        c.line_to(x0 + w, y0 + hh)
        c.stroke()
        shift = ease(u_of(t, T.late - B + 0.2, T.ekkuva - B + 0.3))

        def curve(cx, peak, col, al):
            h.set_c(c, col, al)
            c.set_line_width(9)
            c.move_to(x0, y0 + hh)
            for j in range(61):
                xx = x0 + w * j / 60
                yy = y0 + hh - peak * math.exp(-((xx - cx) / 120) ** 2)
                c.line_to(xx, yy)
            c.stroke()
        curve(x0 + 260, 200, ICE, 0.55 * a)
        curve(x0 + 260 + 260 * shift, 200 + 140 * clamp((t - T.ekkuva + B) / 0.5), RED, a)
        blit(c, h.te_title("లేట్", 56, GOLD, None), x0 + 560, y0 + hh + 46, 1.0, a * shift)
        if t >= T.ekkuva - B:
            popb(c, h.chip("ఇంకా ఎక్కువ", 44, RED), x0 + 560, y0 - 10, t, T.ekkuva - B + 0.1, 0.35)


def sh_drinks(c, t, t0, t1):
    h.bg(c, "teal", t, 0.5, (160, 230, 200))
    kani = T.kani8 - B
    items = (("lemon", "నిమ్మరసం", T.nimma), ("glass-of-milk", "మజ్జిగ", T.majjiga8), ("coconut", "కొబ్బరి నీళ్లు", T.kobbari))
    for j, (icn, txt, tk) in enumerate(items):
        x = 200 + 340 * j
        popb(c, h.icon(icn, 210), x, 560, t, tk - B, 0.35)
        popb(c, h.chip(txt, 40, CYAN), x, 740, t, tk - B + 0.05, 0.35)
    if t >= T.daham8 - B:
        popb(c, h.chip("దాహానికి మంచిదే", 52, LIME), 470, 920, t, T.daham8 - B, 0.35)
        check(c, 790, 920, t, T.daham8 + 0.15, True, 90)
    if t >= kani:
        popb(c, h.chip("హ్యాంగోవర్ కి విరుగుడు", 50, RED), 470, 1100, t, kani + 0.1, 0.35)
        check(c, 850, 1100, t, T.kadu8, False, 90)
        if t >= T.kadu8 - B:
            c.save()
            shake(c, t, T.kadu8 - B + 0.08)
            h.stamp_in(c, h.stamp("కాదు!", RED, 110, 0.12), 760, 560, t, T.kadu8 - B)
            c.restore()


def sh_pill(c, t, t0, t1):
    jag = T.jagratta - B
    h.bg(c, "alarm" if t >= jag else "lab", t, 0.4)
    if t >= jag:
        fl = 1 - clamp((t - jag) / 0.3)
        c.set_source_rgba(1, 0.2, 0.2, 0.35 * fl)
        c.paint()
    # the head and the strip
    alc = T.alcohol9 - B
    left = ease(u_of(t, alc, alc + 0.4))
    sx = lerp(540, 250, left)
    sy = lerp(760, 560, left)
    st = g.pop(t, t0 + 0.02, 0.35)
    if st:
        h.tablet_strip(c, sx, sy, 420 * st[0] * lerp(1.0, 0.7, left), st[1], 2)
    if t < alc:
        popb(c, h.icon("face-with-head-bandage", 170), 820, 480, t, t0 + 0.15, 0.35)
        popb(c, h.chip("పారాసిటమాల్?", 52, ICE), 540, 1060, t, T.paracetamol - B, 0.35, jag)
    if t >= jag and t < alc + 0.2:
        h.warning_sign(c, 540, 300, 200, t, clamp((t - jag) / 0.2))
        te(c, "జాగ్రత్త!", 540, 1150, t, T.jagratta, alc + 0.2, size=140, col=WHITE, glow=RED, slam=True)
    if t >= alc:
        a = clamp((t - alc) / 0.3)
        blit(c, h.te_title("+", 120, WHITE, None), 450, 560, 1.0, a)
        popb(c, h.chip("ఆల్కహాల్", 48, AMBER), 700, 560, t, alc + 0.05, 0.35)
        warn = clamp((t - T.liver9 + B) / 0.4)
        sl = g.pop(t, alc + 0.25, 0.4)
        if sl:
            h.liver(c, 540, 930, 460 * sl[0], t, warn, 0.0, sl[1])
            if warn > 0:
                h.warning_sign(c, 800, 820, 140, t, warn)
                blit(c, h.chip("లివర్ కు డేంజర్", 48, RED), 540, 1140, 1.0, warn)
    if t >= T.mayo - B:
        popb(c, h.label("Mayo Clinic", 44, WHITE, (10, 18, 40), CYAN), 540, 300, t, T.mayo - B, 0.35)
    if t >= T.doctor - B:
        popb(c, h.icon("health-worker", 170), 230, 1290, t, T.doctor - B, 0.35)
        popb(c, h.chip("డాక్టర్ ని అడగండి", 52, LIME), 620, 1290, t, T.doctor - B + 0.05, 0.35)


def sh_unlock(c, t, t0, t1):
    u = u_of(t, t0, t1)
    h.bg(c, "lab", t, 0.6, (255, 210, 120))
    lv = T.liver10 - B
    if t < lv:
        opn = ease(u_of(t, t0 + 0.1, t0 + 0.6))
        blit(c, h.card((("లాస్ట్ పాయింట్", GOLD),), 620, GOLD, (14, 12, 26), 80), 540, 800, 1.0 + 0.05 * opn, 1.0)
        blit(c, h.icon("locked", 150), 540 + 200 * opn, 640 - 160 * opn, 1.0, 1 - opn, 1.2 * opn)
        cn.add_blit(c, cn.halo(420, GOLD), 540, 800, 1.0, 0.6 * opn)
        return
    st = g.pop(t, lv, 0.4)
    c.save()
    zoom(c, 1.0 + 0.04 * u, 540, 760)
    h.liver(c, 540, 700, 640 * st[0], t, 0.0, 1.0, st[1])
    c.restore()
    blit(c, h.te_title("లివర్", 90, WHITE, LIVER_GLOW), 540, 330, st[0], st[1])
    if t >= T.gantaku - B:
        popb(c, h.icon("hourglass-not-done", 150), 260, 1080, t, T.gantaku - B, 0.35, rot=0.2 * math.sin(t * 3))
        popb(c, h.card((("గంటకు ~1 డ్రింక్", GOLD),), 560, GOLD, (14, 12, 26), 62), 640, 1080, t,
             T.gantaku - B + 0.05, 0.35)


LIVER_GLOW = (230, 100, 90)


def sh_no_shortcut(c, t, t0, t1):
    h.bg(c, "lab", t, 0.5)
    for j, (icn, txt, tk) in enumerate((("hot-beverage", "కాఫీ", T.coffee), ("shower", "చల్లని నీళ్ల స్నానం", T.snanam))):
        x = 280 + 520 * j
        popb(c, h.icon(icn, 230), x, 540, t, tk - B, 0.35)
        popb(c, h.chip(txt, 40, ICE), x, 720, t, tk - B + 0.05, 0.35)
        check(c, x + 110, 440, t, T.dinchavu, False, 100)
    if t >= T.time - B:
        k = ease(u_of(t, T.time - B, T.time - B + 0.5))
        blit(c, h.icon("hourglass-not-done", 230), 540, 1040, 0.6 + 0.4 * k, k, 0.15 * math.sin(t * 2))
        popb(c, h.chip("టైమ్ ఒక్కటే దించుతది", 54, GOLD), 540, 1250, t, T.time - B + 0.1, 0.35)


def sh_morning(c, t, t0, t1):
    v = ease(u_of(t, t0, T.poddunna - B + 0.6))
    h.sky_night_to_morning(c, 0.05 + 0.85 * v, t)
    h.city_skyline(c, 1620, (6, 6, 16), 1.0, 7, 0.6 * (1 - v), t)
    h.clock(c, 300, 560, 170, 2 + 6 * v)
    blit(c, h.chip("2 AM → 8 AM", 40, ICE), 300, 800)
    h.vial(c, 760, 380, 150, 700, 0.85 - 0.45 * v, t)
    blit(c, h.chip("బ్లడ్ లో ఆల్కహాల్", 38, RED), 760, 1135)
    if t >= T.poddunna - B:
        popb(c, h.chip("పొద్దున కూడా ఉండొచ్చు!", 52, CORAL), 540, 1310, t, T.poddunna - B + 0.2, 0.35)
        h.warning_sign(c, 760, 300, 110, t, clamp((t - T.poddunna + B) / 0.3))


def sh_breath(c, t, t0, t1):
    h.bg(c, "night", t, 0.3)
    h.police_lights(c, t, clamp((t - T.breath_test + B) / 0.3))
    fine = T.fine - B
    if t < fine:
        ride = ease(u_of(t, t0, t0 + 0.6))
        blit(c, h.icon("motorcycle", 320), lerp(-200, 300, ride), 1220, 1.0, 1.0)
        popb(c, h.icon("key", 120), 300, 1020, t, t0 + 0.05, 0.35, rot=0.3 * math.sin(t * 6))
        if t >= T.breath_test - B:
            st = g.pop(t, T.breath_test - B, 0.4)
            val = 45 * ease(u_of(t, T.breath_test - B + 0.1, T.breath_test - B + 0.6))
            red = clamp((val - 30) / 6)
            h.breath_tester(c, 760, 850, 560 * st[0], f"{int(val)}", red, t, st[1])
            if red > 0:
                popb(c, h.chip("లిమిట్ 30 దాటింది", 46, RED), 760, 1250, t, T.breath_test - B + 0.5, 0.3)
        if t >= T.dorukutaru - B:
            popb(c, h.icon("man-police-officer", 220), 280, 700, t, T.dorukutaru - B, 0.35)
        return
    shake(c, t, fine + 0.02, 16)
    st = g.pop(t, fine, 0.4)
    cn.add_blit(c, cn.halo(400, RED), 540, 830, 1.0, 0.5)
    h.set_c(c, (24, 6, 10), 0.88 * st[1])
    h.rr(c, 140, 660, 800, 340, 50)
    c.fill()
    counter(c, "₹10,000", 540, 800, 150, GOLD, st[1], st[0])
    blit(c, h.te_title("ఫైన్", 76, WHITE, None), 540, 935, st[0], st[1])
    popb(c, h.icon("money-with-wings", 160), 870, 640, t, fine + 0.15, 0.35)
    if t >= T.jail - B:
        popb(c, h.icon("man-police-officer", 180), 250, 1140, t, T.jail - B, 0.35)
        popb(c, h.chip("+ జైలు కూడా", 64, RED), 620, 1140, t, T.jail - B + 0.05, 0.35)
    popb(c, h.chip("బండి తీయకండి, క్యాబ్ బుక్ చేసుకోండి", 42, LIME), 540, 1310, t, fine + 0.8, 0.35)


SCENES = {n[3:]: f for n, f in list(globals().items()) if n.startswith("sh_")}


# ----------------------------------------------------------------------------------------------- composer ---
def draw_shot(c, i, t, av):
    name, t0, _ = SHOTS[i]
    t1 = shot_end(i)
    if name.startswith("avatar"):
        avatar_shot(c, name, av, t, t0, t1)
    else:
        SCENES[name](c, t, t0, t1)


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
        c.set_source_rgba(0.85, 0.95, 1.0, 0.6 * (1 - (t - t0) / 0.22))
        c.paint()
    if tr == "cut" and i > 0 and t < t0 + 0.05:
        c.set_source_rgba(0, 0, 0, 0.25)
        c.paint()
    c.set_source_surface(cn.vignette(0.45), 0, 0)
    c.paint()
    cn.draw_grain(c, t, 0.06)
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
    """(start, end) output seconds of the platform pill: the mid-video follow line and the closing CTA."""
    wins = ((T.follow - B - 0.2, T.l5 - B - 0.05), (T.mana - B, EC_START + 0.05))
    return tuple(w for w in wins if w[1] - w[0] > 1.2)   # the close needs part 2 (heygen_end.mp4)


def cta_frame(platform, t, a, b):
    s, c = g.new_surface(W, H)
    tap = a + 0.95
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
    """One transparent clip per CTA window; mix_final lays them over the picture."""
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

SFX_IDS = ["whoosh/airy", "whoosh/low", "whoosh_fast/crisp", "whoosh_fast/whip", "swoosh/out", "swoosh/in",
           "whoosh_big/thump_airy", "pop/soft", "pop/pluck", "pop/bubble", "like/pop", "paper/rip", "party_popper/pop",
           "sparkle/burst", "clock/ticktock", "clock/tick", "heartbeat/pulse", "heart/beat", "hit/crit", "slam/title",
           "stamp/press", "glitch/short", "notify/single", "error/fall", "buzzer/deny", "warning/pulse",
           "riser/build", "riser/tension", "lock/key", "door/slide", "drip/plink", "drip/drop", "water/drop",
           "bubble/rise", "toilet/flush", "yawn/person", "snore/person", "alarm/chip", "tick/switch", "tick/glass",
           "coin/bright", "cash_register/open", "siren/pass", "motorcycle/pass", "keys/jingle", "boom/deep",
           "impact/punch", "checkpoint/chime", "success/rise", "success/done", "sparkle/magic", "swell/air",
           "zap/laser", "typewriter/key", "bubblewrap/pop", "receive/drop", "dash/air", "like/twinkle"]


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
    # a whoosh on every scene change
    for name, t0, tr in SHOTS[1:]:
        if tr == "whip":
            place(buf, sfx("whoosh_fast/whip"), t0 - 0.3, db(-12))
        elif tr == "flash":
            place(buf, sfx("swoosh/out"), t0 - 0.12, db(-12))
            place(buf, sfx("whoosh_big/thump_airy"), t0 - 0.2, db(-16))
        elif tr == "dissolve":
            place(buf, sfx("whoosh/low"), t0 - 0.25, db(-14))
        else:
            place(buf, sfx("whoosh/airy"), t0 - 0.2, db(-13))
    # hook: fireworks, the page tears, the head throbs
    place(buf, sfx("party_popper/pop"), 0.03, db(-16))
    place(buf, sfx("sparkle/burst"), 0.15, db(-18))
    place(buf, sfx("paper/rip"), 0.28, db(-12))
    place(buf, sfx("heart/beat"), 0.45, db(-14), max_len=1.5, fade_out=0.4)
    place(buf, sfx("slam/title"), T.peg - B + 0.05, db(-14))
    # line 1 on camera
    place(buf, sfx("buzzer/deny"), sh["avatar_open"] + 0.02, db(-20))
    for j in range(3):
        place(buf, sfx("pop/soft"), T.chitkalu - B + 0.1 * j, db(-15))
    place(buf, sfx("zap/laser"), T.science - B, db(-22))
    place(buf, sfx("lock/key"), T.last - B, db(-14), max_len=0.6)
    place(buf, sfx("keys/jingle"), T.bandi - B + 0.1, db(-18), max_len=0.7, fade_out=0.3)
    # the cause: heartbeat; the vial drains through the night
    place(buf, sfx("pop/pluck"), T.tagetappudu - B, db(-16))
    bed(buf, sfx("clock/ticktock"), sh["vial"], T.modalaitadi - B, db(-15), fade=0.1)
    place(buf, sfx("bubble/rise"), sh["vial"] + 0.2, db(-18))
    place(buf, sfx("stamp/press"), T.modalaitadi - B, db(-9))
    place(buf, sfx("heartbeat/pulse"), T.modalaitadi - B + 0.1, db(-14))
    place(buf, sfx("coin/bright"), T.enimidi - B, db(-18))
    # fever and immune cells
    place(buf, sfx("swell/air"), sh["fever"] + 0.1, db(-18))
    place(buf, sfx("glitch/short"), T.reaction - B, db(-22))
    for j in range(6):
        place(buf, sfx("pop/bubble"), sh["immune"] + 0.1 + 0.18 * j, db(-20))
    place(buf, sfx("boom/deep"), T.inflammation - B, db(-14))
    for key in ("talanoppi", "ollu", "chiraku"):
        place(buf, sfx("like/pop"), T[key] - B, db(-15))
    place(buf, sfx("success/rise"), T.main_karanam - B, db(-16))
    # follow line: pop of the pill, the tap
    a, _ = cta_windows()[0]
    place(buf, sfx("pop/soft"), a, db(-10))
    place(buf, sfx("tick/switch"), a + 0.95, db(-10))
    place(buf, sfx("like/twinkle"), a + 1.0, db(-16))
    for key in ("prathisari1", "prathisari2"):
        place(buf, sfx("sparkle/burst"), T[key] - B, db(-20))
    place(buf, sfx("stamp/press"), T.confirm - B, db(-10))
    # sleep
    place(buf, sfx("snore/person"), sh["sleep"] + 0.3, db(-24), max_len=1.6, fade_out=0.5)
    place(buf, sfx("alarm/chip"), T.ardharatri - B, db(-22), max_len=1.0, fade_out=0.3)
    place(buf, sfx("tick/glass"), T.enimidi_gantalu - B, db(-16))
    place(buf, sfx("yawn/person"), T.alasate - B, db(-20), max_len=1.6, fade_out=0.5)
    # water
    for j in range(5):
        place(buf, sfx("drip/plink"), sh["water"] + 0.1 + 0.3 * j, db(-18))
    place(buf, sfx("lock/key"), T.aaputadi - B, db(-12))
    place(buf, sfx("door/slide"), T.aaputadi - B + 0.2, db(-20))
    place(buf, sfx("toilet/flush"), T.bathroom - B, db(-26), max_len=1.2, fade_out=0.5)
    place(buf, sfx("water/drop"), T.daham - B, db(-14))
    place(buf, sfx("bubble/rise"), T.neellu - B, db(-16))
    place(buf, sfx("error/fall"), T.kani6 - B, db(-16))
    # myths
    place(buf, sfx("stamp/press"), sh["myths"] + 0.02, db(-8))
    place(buf, sfx("paper/rip"), T.beer - B, db(-20))
    place(buf, sfx("notify/single"), T.edi - B + 0.4, db(-18))
    for j in range(12):
        place(buf, sfx("typewriter/key"), T.study - B + 0.1 + 0.075 * j, db(-24))
    place(buf, sfx("bubble/rise"), T.congeners - B, db(-16))
    place(buf, sfx("hit/crit"), T.hangover7 - B, db(-16))
    # home remedies
    place(buf, sfx("slam/title"), T.l8 - B + 0.05, db(-15))
    place(buf, sfx("stamp/press"), T.abaddham - B, db(-7))
    place(buf, sfx("buzzer/deny"), T.abaddham - B + 0.05, db(-20))
    place(buf, sfx("swoosh/in"), T.late - B + 0.2, db(-16))
    for key in ("nimma", "majjiga8", "kobbari"):
        place(buf, sfx("pop/pluck"), T[key] - B, db(-15))
    place(buf, sfx("success/done"), T.daham8 - B + 0.1, db(-16))
    place(buf, sfx("stamp/press"), T.kadu8 - B, db(-8))
    # paracetamol warning
    place(buf, sfx("pop/bubble"), sh["pill"] + 0.05, db(-14))
    place(buf, sfx("warning/pulse"), T.jagratta - B, db(-12))
    place(buf, sfx("impact/punch"), T.jagratta - B, db(-16), max_len=1.2, fade_out=0.4)
    place(buf, sfx("heartbeat/pulse"), T.liver9 - B, db(-14))
    place(buf, sfx("notify/single"), T.mayo - B, db(-18))
    place(buf, sfx("success/rise"), T.doctor - B, db(-18))
    # the last point
    place(buf, sfx("lock/key"), sh["unlock"] + 0.05, db(-10))
    place(buf, sfx("sparkle/burst"), sh["unlock"] + 0.4, db(-14))
    bed(buf, sfx("clock/ticktock"), T.gantaku - B, sh["no_shortcut"], db(-18), fade=0.1)
    place(buf, sfx("buzzer/deny"), T.dinchavu - B, db(-18))
    place(buf, sfx("error/fall"), T.dinchavu - B + 0.25, db(-18))
    place(buf, sfx("coin/bright"), T.time - B + 0.1, db(-18))
    bed(buf, sfx("clock/ticktock"), sh["morning"], T.poddunna - B + 0.5, db(-17), fade=0.2)
    place(buf, sfx("warning/pulse"), T.poddunna - B + 0.2, db(-18))
    place(buf, sfx("motorcycle/pass"), sh["breath"] - 0.1, db(-20), max_len=1.8, fade_out=0.6)
    place(buf, sfx("siren/pass"), T.breath_test - B, db(-28), max_len=2.4, fade_out=0.8)
    place(buf, sfx("alarm/chip"), T.breath_test - B + 0.9, db(-22), max_len=0.8, fade_out=0.3)
    place(buf, sfx("hit/crit"), T.fine - B, db(-10))
    place(buf, sfx("cash_register/open"), T.fine - B + 0.15, db(-20), max_len=1.2, fade_out=0.4)
    place(buf, sfx("stamp/press"), T.jail - B, db(-12))
    # close
    place(buf, sfx("success/rise"), T.tagakapovadam - B, db(-18))
    for j in range(4):
        place(buf, sfx("bubblewrap/pop"), T.comment - B + 0.06 * j, db(-20))
    place(buf, sfx("party_popper/pop"), T.december - B, db(-16))
    place(buf, sfx("dash/air"), T.pampandi - B - 0.4, db(-16))
    place(buf, sfx("receive/drop"), T.pampandi - B, db(-18))
    for a2, _ in cta_windows()[1:]:
        place(buf, sfx("pop/soft"), a2, db(-10))
        place(buf, sfx("tick/switch"), a2 + 0.95, db(-10))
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


MUSIC_DB = -8.5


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
    if "--timing" in sys.argv:          # for clone_voice.py: cue times and line spans in reel seconds
        print(json.dumps(dict(T=dict(T), spans=[(s2o(a), s2o(b)) for a, b, _ in LINES])))
        return
    if "--voice" in sys.argv:           # the finished picture with another voice track, up to --until seconds
        voice = Path(sys.argv[sys.argv.index("--voice") + 1]).resolve()
        t1 = float(sys.argv[sys.argv.index("--until") + 1]) if "--until" in sys.argv else OUT_TOTAL
        picture = TMP / "picture_full.mp4"
        if not picture.exists():
            render_picture(picture, 0.0, OUT_TOTAL)
        ass = TMP / "captions_voice.ass"
        write_captions(caption_events(), 0.0, ass)
        music, fx = TMP / "music.wav", TMP / "sfx.wav"
        if not (music.exists() and fx.exists()):
            music, fx = music_and_sfx(OUT_TOTAL)
        mix, gain, gap = mix_audio(0.0, t1, music, fx, voice)
        final = OUT / f"{voice.stem}_instagram.mp4"
        mix_final(picture, 0.0, t1, ass, mix, gain, final, "instagram", 0.35 if t1 < OUT_TOTAL else 0.0)
        li, pk = loudness(final)
        print(f"wrote {final} ({br.duration(final):.2f}s, {li:.1f} LUFS, peak {pk:.1f} dBFS, "
              f"voice {gap:.1f} dB above the music)")
        return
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
