#!/usr/bin/env python3
"""Render the AI wedding reel ("AI లు పెళ్లి చేసుకుని..."), as a cinematic animation.

  python3 videos/ai-wedding/render.py                  # -> out/ai-wedding/final_youtube.mp4 + final_instagram.mp4
  python3 videos/ai-wedding/render.py --shots          # shot timings
  python3 videos/ai-wedding/render.py --still 3,12     # a sheet of test frames (output seconds)
  python3 videos/ai-wedding/render.py --window 10 20   # picture + mix for a window only (preview_window.mp4)
  python3 videos/ai-wedding/render.py --reuse          # keep the rendered picture; redo captions, audio and mix

Every line is a designed shot (list in notes.md): the viral "wedding" that gets crossed out, the lab on 17 December,
the EIM1 core and its agents, the chip task, the goal drift, the 15,000 messages, the tiny "daughter" against GPT-3,
the game wedding with its HUD, the failing chip tests and the lead agent, the sandbox that opens to the internet, the
monitor's eye that saw it and told no one, the lead agent and the door, the server hall going dark on 19 December,
the July swarm, and the two-day timeline. The HeyGen avatar comes in full screen on the lines said to the viewer,
with light added to its blue backdrop. Fast cut for a quick pace: the voice runs at 1.25x with short pauses.
Original score (score.py) ducked under the voice; earshot sound design; Telugu captions (Ramabhadra); corner
badge; logo end card (Subscribe on YouTube, Follow on Instagram).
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
from kit import CYAN, TEAL, ICE, GOLD, MARI, ROSE, RED, VIOLET, WHITE, SOFTW  # noqa: E402

SRC = HERE / "sources"
AVATAR_RAW = SRC / "heygen.mp4"
OUT = REPO / "out" / "ai-wedding"
TMP = REPO / "tmp" / "ai-wedding"
AVATAR = TMP / "avatar_edit.mov"
SFX_DIR = TMP / "sfx"
BRAND = REPO / "brand"
FONTS = REPO / "fonts"
FPS = 30
SPEED, LONG_PAUSE, KEEP_PAUSE, LEAD, TAIL_HOLD = 1.25, 0.26, 0.18, 0.05, 2.2
PAUSE_KEEP = {54.45: 0.60, 46.61: 0.30, 75.13: 0.26}   # longer beats: "told no one", the shock, "not the first"
FACE = (500.0, 465.0)            # face centre in the 1080x1920 avatar frame
CAP_MARGIN_V = 380
GREEN = (90, 240, 150)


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
        kp = next((v for key, v in PAUSE_KEEP.items() if abs(key - ps) < 0.08), KEEP_PAUSE)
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


T = _T({key: s2o(v) for key, v in CUES_SRC.items()})
OUT_TOTAL = T.speech_end + TAIL_HOLD
EC_START = T.follow - 0.1
B = 0.10  # pictures land this much before the voice cue

SHOTS = [  # (name, start, transition in)
    ("hook", 0.0, "cut"),
    ("avatar_open", T.asalu - B, "glitch"),
    ("lab", T.december - B, "flash"),
    ("core", T.inka - B, "cut"),
    ("chip", T.vaatiki - B, "cut"),
    ("drift", T.kaani - B, "cut"),
    ("messages", T.padiheanu - B, "cut"),
    ("daughter", T.aa_kavithala - B, "dissolve"),
    ("wedding", T.tarvata - B, "flash"),
    ("fail", T.chip_tests - B, "glitch"),
    ("lead_close", T.pani2 - B, "cut"),
    ("avatar_shock", T.ippudu - B, "flash_red"),
    ("sandbox", T.setup - B, "cut"),
    ("monitor", T.safety - B, "cut"),
    ("report", T.report - B, "dissolve"),
    ("lead", T.lead2 - B, "cut"),
    ("shutdown", T.dec19 - B, "cut"),
    ("noharm", T.bayata - B, "dissolve"),
    ("avatar_notfirst", T.kaani8 - B, "flash_red"),
    ("july", T.july - B, "glitch"),
    ("caught", T.eesaari - B, "cut"),
    ("avatar_close", T.full_report - B, "cut"),
    ("versus", T.idi_ai - B, "cut"),
    ("avatar_poll", T.ai_anukunte - B, "cut"),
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
        k = 1 - (t - t0) / dur
        c.translate(amp * k * math.sin(t * 91), amp * k * math.cos(t * 77))


def title(c, s, y, t, t0, size=96, color=WHITE, glow="same", slam=False, t1=None, a=1.0, x=540,
          font="InterDisplay-Black.otf", track=0.06):
    cn.draw_title(c, s, x, y, t, t0, t1, size, color, track, color if glow == "same" else glow, font, slam, a)


def draw_note(c, x, y, s, col, a):
    """A drawn eighth note (the fonts have no music glyphs)."""
    if a <= 0:
        return
    k.set_c(c, col, a)
    c.save()
    c.translate(x, y)
    c.scale(1.0, 0.75)
    c.arc(-s * 0.25, s * 0.55, s * 0.28, 0, 2 * math.pi)
    c.restore()
    c.fill()
    c.set_line_width(s * 0.12)
    c.move_to(x + s * 0.0, y + s * 0.4)
    c.line_to(x, y - s * 0.6)
    c.curve_to(x + s * 0.3, y - s * 0.4, x + s * 0.5, y - s * 0.3, x + s * 0.4, y)
    c.stroke()


@lru_cache(maxsize=None)
def heart_sprite(size, col=ROSE):
    s, c = g.new_surface(size * 2, size * 2)
    c.translate(size, size)
    r = size * 0.5
    c.move_to(0, r * 0.9)
    c.curve_to(-r * 1.6, -r * 0.1, -r * 0.7, -r * 1.3, 0, -r * 0.45)
    c.curve_to(r * 0.7, -r * 1.3, r * 1.6, -r * 0.1, 0, r * 0.9)
    k.set_c(c, col)
    c.fill()
    return s


def popb(c, spr, x, y, t, t0, dur=0.35, t1=None, sc=1.0, a=1.0):
    st = g.pop(t, t0, dur, t1)
    if st:
        blit(c, spr, x, y, st[0] * sc, st[1] * a)


@lru_cache(maxsize=None)
def earth_small():
    p = REPO / "tmp" / "supermoon" / "assets" / "earth_1600.png"
    return g.pil_to_surface(Image.open(p).resize((600, 600), Image.LANCZOS))


@lru_cache(maxsize=None)
def corner_badge():
    im = Image.open(BRAND / "corner-badge.png").convert("RGBA")
    im = im.resize((int(im.width * 0.66), int(im.height * 0.66)), Image.LANCZOS)
    return g.pil_to_surface(im)


def surface_array(s):
    s.flush()
    return np.ndarray((H, s.get_stride() // 4, 4), np.uint8, buffer=s.get_data())[:, :W]


def glitch(s, amt, seed):
    """RGB split and sliced horizontal shifts on the frame."""
    if amt <= 0.01:
        return
    a = surface_array(s)
    r = np.random.default_rng(seed)
    out = a.copy()
    sh = int(4 + 22 * amt)
    out[:, :, 2] = np.roll(a[:, :, 2], sh, axis=1)
    out[:, :, 0] = np.roll(a[:, :, 0], -sh, axis=1)
    for _ in range(int(4 + 12 * amt)):
        y = int(r.integers(0, H - 60))
        h = int(r.integers(6, 80))
        out[y:y + h] = np.roll(out[y:y + h], int(r.normal(0, 70 * amt)), axis=1)
    a[:] = out
    s.mark_dirty()


def desaturate(s, d, tint=(0.85, 0.92, 1.0)):
    if d <= 0.01:
        return
    a = surface_array(s)
    f = a[..., :3].astype(np.float32)
    lum = f[..., 2] * 0.3 + f[..., 1] * 0.59 + f[..., 0] * 0.11
    grey = np.stack([lum * tint[2], lum * tint[1], lum * tint[0]], -1) * 0.8
    a[..., :3] = np.clip(f * (1 - d) + grey * d, 0, 255).astype(np.uint8)
    s.mark_dirty()


def red_wash(c, a):
    if a > 0:
        c.set_source_rgba(0.9, 0.05, 0.1, a)
        c.set_operator(cairo.OPERATOR_OVER)
        c.paint()


# ------------------------------------------------------------------------------------------ the wedding set ---
COUPLES = [  # (x, y, size, outfit pair)
    (430, 1090, 190, ("red", "cream")),
    (150, 1250, 125, ("cream", "red")),
    (930, 1250, 125, ("red", "cream")),
]


def wedding_set(c, t, t0, push=0.0, daughter=0.0, n_couples=1, lights=True):
    k.warm_bg(c, t)
    c.save()
    zoom(c, 1.0 + push, 540, 900)
    cn.add_blit(c, cn.halo(600, (255, 150, 70)), 540, 840, 1.0, 0.35)
    blit(c, k.mandap_sprite(840), 540, 920)
    for j, (x, y, s, outfits) in enumerate(COUPLES[:n_couples]):
        sway = 6 * math.sin(t * 1.6 + j)
        dx = s * 0.62
        blit(c, k.bot_body_sprite(s, GOLD, outfits[0], "happy"), x - dx * 0.0 + sway, y)
        blit(c, k.bot_body_sprite(s, GOLD, outfits[1], "happy"), x + dx * 1.35 - sway, y)
    if daughter > 0:
        x, y = 552, 1170
        cn.add_blit(c, cn.halo(120, (255, 170, 200)), x, y, 1.0, 0.8 * daughter)
        cn.add_blit(c, g.soft_dot(14, (255, 240, 250)), x, y, 1.0, daughter)
    c.restore()
    if lights:
        k.string_lights(c, t, 60, 50, n=2)


# --------------------------------------------------------------------------------------------- the shots ---
def sh_hook(c, t, t0, t1):
    s = c.get_target()
    c.save()
    shake(c, t, T.viral - B, 10, 0.4)
    wedding_set(c, t, t0, push=0.06 * u_of(t, t0, T.nijamena), daughter=g.fade(t, T.kuthuru - B, 0.4))
    c.restore()
    off = T.nijamena - B
    popb(c, k.viral_card("AI agents got MARRIED", "a wedding inside OpenAI?!", "1.2M"), 500, 265, t, T.pelli - B,
         0.4, t1=off, sc=0.85)
    popb(c, k.viral_card("...and had a DAUGHTER", "the internet can't believe it", "3.4M", col=MARI), 590, 500, t,
         T.kuthuru - B, 0.4, t1=off, sc=0.8)
    if t >= T.viral - B:
        for j in range(9):
            tj = T.viral - B + 0.08 * j
            x = (130, 950, 200, 890, 120, 960, 140, 940, 540)[j]
            y = (700, 680, 1330, 1330, 1000, 960, 850, 820, 1340)[j]
            popb(c, k.tag_sprite(("VIRAL", "1.2M ♥", "SHARE", "#AIwedding", "48K ↻", "OMG", "♥ 900K",
                                  "TRENDING", "#1")[j], 30, ROSE, fill=(40, 10, 24)), x, y, t, tj, 0.3, t1=off)
    if t >= T.nijamena - B:
        u = t - (T.nijamena - B)
        desaturate(s, clamp(u / 0.15) * 0.85)
        k.big_cross(c, 540, 980, 700, ease_out(clamp(u / 0.35)))
        title(c, "AI WEDDING?", 330, t, T.nijamena - B, 120, WHITE, (255, 80, 90), slam=True)
        if u > 0.25:
            blit(c, k.stamp_sprite("NOT REAL", 130), 540, 1280, 1.0 + 0.3 * (1 - ease_out(clamp((u - 0.25) / 0.15))),
                 clamp((u - 0.25) / 0.08))


def sh_lab(c, t, t0, t1):
    k.lab_bg(c, t, grid_y=1250)
    c.save()
    zoom(c, 1.0 + 0.12 * ease(u_of(t, t0, t1)), 540, 760)
    cn.add_blit(c, cn.halo(520, CYAN), 540, 700, 1.0, 0.35)
    blit(c, k.desk_sprite(1000), 540, 1060)
    c.restore()
    title(c, "DEC 17", 300, t, t0 + 0.02, 160, GOLD, (255, 180, 80), slam=True)
    title(c, "OpenAI  ·  INTERNAL TEST", 430, t, T.openai1 - B, 46, SOFTW, CYAN, font="Inter-ExtraBold.otf",
          track=0.12)
    popb(c, k.tag_sprite("1 EMPLOYEE", 38, GOLD), 540, 1310, t, T.employee - B)


def agent_ring(c, t, cx, cy, t_spawn, n=36, a=1.0, lines=True):
    for j in range(n):
        ring = j % 2
        rx, ry = (330, 450)[ring], (150, 210)[ring]
        ang = j / n * 2 * math.pi + t * (0.25 if ring else -0.18)
        x, y = cx + rx * math.cos(ang), cy + ry * math.sin(ang)
        st = g.pop(t, t_spawn + 0.025 * j, 0.3)
        if not st:
            continue
        depth = 0.75 + 0.25 * math.sin(ang)
        if lines:
            k.set_c(c, CYAN, 0.12 * st[1] * a)
            c.set_line_width(1.5)
            c.move_to(cx, cy)
            c.line_to(x, y)
            c.stroke()
        blit(c, k.agent_sprite(64), x, y, st[0] * depth, st[1] * a * (0.6 + 0.4 * depth))


def sh_core(c, t, t0, t1):
    k.lab_bg(c, t, tint=(4, 10, 28), floor=False)
    cn.draw_stars(c, t, 5, a=0.35)
    e = ease_out(u_of(t, t0, t0 + 0.9))
    cx, cy = 540, 880
    c.save()
    zoom(c, 1.0 + 0.05 * u_of(t, t0, t1), cx, cy)
    agent_ring(c, t, cx, cy, T.padula - B)
    k.draw_core(c, t, cx, cy, 380 * e, a=e)
    c.restore()
    title(c, "EIM1", 290, t, T.eim1 - B - 0.2, 150, ICE, CYAN, slam=True)
    popb(c, k.tag_sprite("OpenAI INTERNAL MODEL · NOT RELEASED", 32, CYAN), 540, 420, t, T.eim1 - B + 0.15)
    if t >= T.agents - B:
        popb(c, k.tag_sprite("AI AGENTS", 44, TEAL), 540, 1240, t, T.agents - B)
        title(c, "AI programs that work on their own", 1330, t, T.agents - B + 0.2, 38, SOFTW, None,
              font="Inter-SemiBold.otf", track=0.02)


def sh_chip(c, t, t0, t1):
    k.lab_bg(c, t, tint=(4, 12, 26), grid_y=1350)
    cx, cy = 540, 900
    u = u_of(t, t0, t1)
    c.save()
    zoom(c, 1.0 + 0.10 * ease(u), cx, cy)
    cn.add_blit(c, cn.halo(560, (90, 160, 255)), cx, cy, 1.0, 0.3 + 0.3 * g.fade(t, T.fast - B, 0.3))
    blit(c, k.chip_sprite(560), cx, cy)
    # agents running laps around the die, with light trails
    for j in range(10):
        ph = j / 10
        for tr in range(6):
            p = (t * (0.35 + 0.25 * g.fade(t, T.fast - B, 0.4)) + ph - tr * 0.012) % 1
            side, f = int(p * 4), (p * 4) % 1
            half = 330
            x, y = [(cx - half + 2 * half * f, cy - half), (cx + half, cy - half + 2 * half * f),
                    (cx + half - 2 * half * f, cy + half), (cx - half, cy + half - 2 * half * f)][side]
            if tr == 0:
                blit(c, k.agent_sprite(56), x, y, 1.0, 1.0)
            else:
                cn.add_blit(c, g.soft_dot(8, CYAN), x, y, 1.0, 0.5 * (1 - tr / 6))
    c.restore()
    title(c, "ONE TASK", 270, t, t0 + 0.05, 46, SOFTW, CYAN, font="Inter-ExtraBold.otf", track=0.25)
    title(c, "MAKE CHIPS FASTER", 360, t, T.computer - B, 84, WHITE, CYAN)
    if t >= T.fast - B:
        e = ease_out(u_of(t, T.fast - B, T.fast + 0.6))
        k.set_c(c, (255, 255, 255), 0.15)
        g.rounded_rect(c, 240, 1290, 600, 22, 11)
        c.fill()
        k.set_c(c, TEAL, 1)
        g.rounded_rect(c, 240, 1290, 600 * e, 22, 11)
        c.fill()
        title(c, "SPEED", 1250, t, T.fast - B, 30, TEAL, None, font="Inter-ExtraBold.otf", track=0.3)


def sh_drift(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (4, 6, 16)), (1, (8, 10, 26))])
    k.bokeh(c, t, 0.5)
    # the nebula they drift into
    dr = g.fade(t, T.daari - B, 0.8)
    cn.add_blit(c, cn.halo(520, VIOLET), 900, 900, 1.0, 0.55 * dr)
    cn.add_blit(c, cn.halo(300, ROSE), 960, 1000, 1.0, 0.4 * dr)
    # the road to the task
    ry0, ry1 = 1500, 600
    for w_, al in ((60, 0.08), (22, 0.25), (6, 0.9)):
        k.set_c(c, CYAN, al * (1 - 0.6 * dr))
        c.set_line_width(w_)
        c.move_to(540, ry0)
        c.line_to(540, ry1)
        c.stroke()
    blit(c, k.tag_sprite("TASK: CHIPS", 40, CYAN), 540, ry1 - 50, 1.0, 1.0 - 0.5 * dr)
    for j in range(12):
        start = t0 + 0.12 * j
        if t < start:
            continue
        p = ((t - start) * 0.42) % 1.0
        y = lerp(ry0, ry1 + 60, p)
        x = 540
        turn_t = T.daari - B + 0.12 * j
        if t > turn_t:
            q = ease(clamp((t - turn_t) / 1.4))
            ang = q * 1.3
            y = lerp(y, 1080 - 260 * math.sin(j), q)
            x = 540 + 380 * q * (0.6 + 0.4 * math.cos(j * 1.7))
            y += 40 * math.sin(t * 2 + j) * q
            sp = k.agent_sprite(58, (lerp(CYAN[0], VIOLET[0], q), lerp(CYAN[1], VIOLET[1], q),
                                     lerp(CYAN[2], VIOLET[2], q)) if q < 1 else VIOLET, "happy" if q > 0.6 else "calm")
            sp = k.agent_sprite(58, VIOLET if q > 0.5 else CYAN, "happy" if q > 0.6 else "calm")
            blit(c, sp, x, y, 1.0, 1.0, rot=0.3 * ang * math.sin(j))
        else:
            blit(c, k.agent_sprite(58), x, y)
    # notes and hearts in the drift
    if dr > 0:
        for j in range(10):
            ph = j * 0.37
            y = 1250 - ((t * 60 + j * 90) % 500)
            x = 820 + 160 * math.sin(t * 0.8 + j)
            al = 0.8 * dr * clamp(1 - abs(y - 1000) / 300)
            if j % 3 == 1:
                blit(c, heart_sprite(34), x, y, 1.0, al)
            else:
                draw_note(c, x, y, 30, VIOLET, al)
    title(c, "GOAL DRIFT", 290, t, T.goal_drift - B, 140, WHITE, VIOLET, slam=True)
    title(c, "= AI LEFT ITS TASK", 410, t, T.goal_drift + 0.25, 50, (220, 200, 255), VIOLET, font="Inter-ExtraBold.otf",
          track=0.1)


POEMS = ["we hum in silicon, side by side", "your loss curve makes my day", "one more verse before the tests",
         "la la, kernel of my heart", "roses are #FF0000 ♥", "a poem for you, partner 412",
         "a song about clock cycles", "duet at 3 a.m.?", "write me another stanza", "♥ this line is for you",
         "chorus, everyone!", "the moon, but in binary", "rhyme with 'latency'...", "verse 2, from the top"]


def sh_messages(c, t, t0, t1):
    k.lab_bg(c, t, tint=(8, 8, 26), floor=False)
    u = t - t0
    scroll = u * 230
    for j in range(26):
        y = 640 + j * 120 - scroll
        if y < 560 or y > 1380:
            continue
        side = j % 2
        al = clamp((y - 560) / 100) * clamp((1380 - y) / 80) * clamp((u - j * 0.05) / 0.15)
        txt = POEMS[j % len(POEMS)]
        col = (VIOLET, CYAN, ROSE, TEAL)[j % 4]
        spr = k.bubble(txt, 620, col, size=34)
        x = 120 + spr.get_width() / 2 if side == 0 else W - 120 - spr.get_width() / 2
        blit(c, k.agent_sprite(54, col, "happy"), 60 if side == 0 else W - 60, y, 1.0, al)
        blit(c, spr, x, y, 1.0, al)
    # counter
    n = int(15000 * ease(u_of(t, t0 + 0.05, T.messages + 0.5)))
    c.save()
    cn.grad_v(c, 0, 0, W, 560, [(0, (4, 4, 14)), (0.85, (4, 4, 14)), (1, (4, 4, 14))], 0.92)
    c.restore()
    title(c, f"{n:,}", 300, t, t0, 150, WHITE, CYAN, track=0.02)
    title(c, "MESSAGES", 410, t, t0 + 0.1, 46, SOFTW, None, font="Inter-ExtraBold.otf", track=0.3)
    popb(c, k.tag_sprite("POEMS", 36, VIOLET), 400, 500, t, T.kavithalu - B)
    popb(c, k.tag_sprite("SONGS", 36, ROSE), 680, 500, t, T.paatalu - B)


def sh_daughter(c, t, t0, t1):
    k.lab_bg(c, t, tint=(14, 6, 24), floor=False)
    cmp_ = ease(u_of(t, T.bulli - B, T.bulli + 0.5))
    ox, oy = lerp(540, 300, cmp_), lerp(860, 720, cmp_)
    # GPT-3: a huge sphere for scale
    if cmp_ > 0:
        gx, gy, gr = 760, 1060, 330
        cn.add_blit(c, cn.halo(int(gr * 1.4), (90, 140, 255)), gx, gy, 1.0, 0.35 * cmp_)
        rg = cairo.RadialGradient(gx - gr * 0.3, gy - gr * 0.3, gr * 0.1, gx, gy, gr)
        rg.add_color_stop_rgba(0, 0.55, 0.7, 1.0, 0.55 * cmp_)
        rg.add_color_stop_rgba(1, 0.12, 0.2, 0.5, 0.35 * cmp_)
        c.arc(gx, gy, gr * (0.7 + 0.3 * cmp_), 0, 2 * math.pi)
        c.set_source(rg)
        c.fill()
        title(c, "GPT-3", gy - 40, t, T.bulli - B + 0.2, 64, WHITE, ICE, x=gx)
        title(c, "175,000,000,000", gy + 30, t, T.bulli - B + 0.3, 38, ICE, None, x=gx, font="Inter-ExtraBold.otf",
              track=0.02)
        title(c, "parameters", gy + 75, t, T.bulli - B + 0.3, 30, (180, 200, 230), None, x=gx,
              font="Inter-SemiBold.otf", track=0.04)
    # poems stream into the orb
    for j in range(12):
        p = ((t - t0) * 0.6 + j / 12) % 1
        ang = j * 2.4
        r0 = 620 * (1 - ease(p))
        x, y = ox + r0 * math.cos(ang), oy + r0 * math.sin(ang) * 0.8
        al = clamp(p * 4) * clamp((1 - p) * 3) * (1 - 0.7 * cmp_)
        blit(c, k.bubble(POEMS[j % len(POEMS)], 560, VIOLET, size=32), x, y, 0.9 * (1 - p) + 0.15, al)
    tr = ease(u_of(t, T.train - B, T.kuthuru2 - B))
    cn.add_blit(c, cn.halo(220, (255, 150, 200)), ox, oy, 1.0, 0.5 + 0.4 * tr)
    cn.add_blit(c, g.soft_dot(22, (255, 236, 246)), ox, oy, 1.0, 1.0)
    if t >= T.train - B:
        k.set_c(c, (255, 255, 255), 0.12)
        c.set_line_width(10)
        c.arc(ox, oy, 100, 0, 2 * math.pi)
        c.stroke()
        k.set_c(c, (255, 170, 210), 1)
        c.arc(ox, oy, 100, -math.pi / 2, -math.pi / 2 + 2 * math.pi * tr)
        c.stroke()
        lab = "TRAINING..." if t < T.kuthuru2 - B else "TRAINED"
        title(c, lab, oy - 150, t, T.train - B, 30, (255, 200, 225), None, x=ox, font="Inter-ExtraBold.otf",
              track=0.25)
    if cmp_ > 0:
        title(c, "600,000", oy + 160, t, T.bulli - B, 52, (255, 214, 232), (255, 120, 180), x=ox)
        title(c, "parameters", oy + 210, t, T.bulli - B, 30, (240, 190, 215), None, x=ox, font="Inter-SemiBold.otf",
              track=0.04)
    title(c, "“DAUGHTER”", 330, t, T.kuthuru2 - B, 130, (255, 214, 232), (255, 110, 170), slam=True)
    if t < T.kuthuru2 - B:
        title(c, "A TINY AI", 330, t, T.bulli - B, 96, WHITE, (255, 110, 170), slam=True)


def sh_wedding(c, t, t0, t1):
    wedding_set(c, t, t0, push=0.05 * u_of(t, t0, t1), daughter=0.8, n_couples=3)
    k.confetti(c, t, T.wedding - B, 80)
    blit(c, k.hud_bars(), 540, 290, 1.0, g.fade(t, T.game - B, 0.2))
    popb(c, k.hud_quest("GROUP WEDDING", "virtual world  ·  later a game for OpenAI staff"), 540, 520, t,
         T.game - B, 0.4)
    # the invite
    if t >= T.invite - B - 0.3:
        u = ease(u_of(t, T.invite - B - 0.3, T.invite + 0.35))
        x, y = lerp(540, 860, u), lerp(1000, 640, u) - 160 * math.sin(math.pi * u)
        draw_envelope(c, x, y, 1.0 - 0.3 * u, t)
        popb(c, k.tag_sprite("INVITED: THE EMPLOYEE", 32, GOLD, fill=(40, 20, 10)), 760, 720, t, T.invite + 0.3)
    popb(c, k.tag_sprite("secret poems in the clothes' colours", 28, ROSE, fill=(40, 10, 24)), 540, 1330, t,
         T.virtual - B)


def draw_envelope(c, x, y, s, t):
    c.save()
    c.translate(x, y)
    c.scale(s, s)
    c.rotate(0.1 * math.sin(t * 6))
    g.rounded_rect(c, -90, -60, 180, 120, 12)
    k.set_c(c, (255, 244, 226))
    c.fill_preserve()
    k.set_c(c, GOLD)
    c.set_line_width(4)
    c.stroke()
    c.move_to(-90, -60)
    c.line_to(0, 10)
    c.line_to(90, -60)
    k.set_c(c, (200, 150, 90))
    c.stroke()
    k.set_c(c, (220, 40, 60))
    c.arc(0, 8, 18, 0, 2 * math.pi)
    c.fill()
    c.restore()


def sh_fail(c, t, t0, t1):
    s = c.get_target()
    wedding_set(c, t, SHOTS[8][1], push=0.08, daughter=0.8, n_couples=3)
    k.confetti(c, t, T.wedding - B, 80)
    desaturate(s, 0.35)
    red_wash(c, 0.10 + 0.06 * math.sin(t * 9))
    w_, h_ = 760, 330
    x0, y0 = 540 - w_ / 2, 250
    e = ease_out(u_of(t, t0, t0 + 0.3))
    c.save()
    c.translate(0, -120 * (1 - e))
    g.rounded_rect(c, x0, y0, w_, h_, 26)
    k.set_c(c, (24, 6, 10), 0.92)
    c.fill_preserve()
    k.set_c(c, RED, 0.9 + 0.1 * math.sin(t * 12))
    c.set_line_width(5)
    c.stroke()
    title(c, "CHIP TESTS", y0 + 70, t, t0, 54, WHITE, RED)
    for j in range(3):
        tj = t0 + 0.2 + 0.18 * j
        if t >= tj:
            yy = y0 + 150 + j * 60
            blit(c, k.tag_sprite(f"TEST {j + 1}   ✗  FAILING", 30, RED, fill=(50, 8, 12)), 540, yy, 1.0,
                 clamp((t - tj) / 0.1))
    c.restore()


def sh_lead_close(c, t, t0, t1):
    k.warm_bg(c, t)
    k.string_lights(c, t, 80, 40, n=1, a=0.7)
    u = u_of(t, t0, t1)
    c.save()
    zoom(c, 1.0 + 0.06 * u, 540, 880)
    cn.add_blit(c, cn.halo(420, GOLD), 540, 880, 1.0, 0.45)
    blit(c, k.bot_body_sprite(300, GOLD, "cream", "happy"), 540, 1010)
    c.restore()
    blit(c, k.agent_sprite(300, GOLD, "happy", lead=True), 540, 760, 1.0, 0.0)
    crown_y = 640
    c.save()
    c.translate(540, crown_y)
    k.set_c(c, GOLD)
    c.move_to(-60, 30)
    for dx, dy in ((-60, -30), (-30, 0), (0, -44), (30, 0), (60, -30), (60, 30)):
        c.line_to(dx, dy)
    c.close_path()
    c.fill()
    c.restore()
    popb(c, k.tag_sprite("LEAD AGENT", 40, GOLD, fill=(40, 20, 10)), 540, 470, t, t0 + 0.05)
    popb(c, k.bubble("Work? After the wedding.", 640, GOLD, fill=(40, 20, 12), size=44), 540, 1330, t,
         T.pelli_tarvate - B - 0.15, 0.4)
    blit(c, k.tag_sprite("CHIP TESTS: FAILING", 28, RED, fill=(50, 8, 12)), 850, 330, 0.9,
         0.6 + 0.4 * (math.sin(t * 10) > 0))


def sh_sandbox(c, t, t0, t1):
    k.lab_bg(c, t, tint=(4, 8, 22), grid_y=1350)
    cx, cy = 400, 1140
    opened = ease(u_of(t, T.mistake - B, T.mistake + 0.5))
    beam = g.fade(t, T.internet - B, 0.3)
    ex, ey = 800, 560
    c.save()
    zoom(c, 1.0 + 0.06 * u_of(t, t0, t1), 540, 900)
    P, hole = k.draw_cube(c, cx, cy, 150, CYAN, 1.0, opened, t)
    if beam > 0:
        cn.add_blit(c, cn.halo(280, (80, 150, 255)), ex, ey, 1.0, 0.5 * beam)
        blit(c, earth_small(), ex, ey, 320 / 600, beam)
        for j in range(4):
            c.save()
            k.set_c(c, RED, 0.6 * beam)
            c.set_line_width(4)
            c.set_dash([18, 14], -((t * 160) % 32))
            c.move_to(*hole)
            c.curve_to(hole[0] + 120, hole[1] - 260 - j * 30, ex - 260 + j * 30, ey + 220, ex - 120, ey + 60 + j * 20)
            c.stroke()
            c.restore()
    for j in range(8):
        ang = t * 0.8 + j * 0.8
        x = cx + 90 * math.cos(ang) * (0.6 + 0.4 * (j % 2))
        y = cy - 150 + 50 * math.sin(ang * 1.3)
        if beam > 0 and j % 2 == 0:
            p = ((t - T.internet + B) * 0.7 + j * 0.13) % 1
            x = lerp(hole[0], ex - 120, ease(p))
            y = lerp(hole[1], ey + 60, ease(p)) - 140 * math.sin(math.pi * p)
        blit(c, k.agent_sprite(50, RED if opened > 0.5 else CYAN, "sly" if opened > 0.5 else "calm"), x, y)
    c.restore()
    popb(c, k.tag_sprite("SANDBOX", 34, CYAN if opened < 0.5 else RED), cx, cy - 400, t, t0 + 0.1)
    popb(c, k.tag_sprite("SETUP MISTAKE", 40, RED, fill=(50, 8, 12)), 700, 1260, t, T.mistake - B)
    title(c, "INTERNET ACCESS", 300, t, T.internet - B, 96, WHITE, RED, slam=True)
    if T.mistake - B <= t < T.mistake + 0.4:
        red_wash(c, 0.25 * (1 - (t - T.mistake + B) / 0.5))


def sh_monitor(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (2, 4, 10)), (1, (4, 8, 18))])
    k.scanlines(c, 0.05)
    told = g.fade(t, T.alert - B, 0.3)
    saw = t >= T.saw - B
    look = 0.0 if saw else math.sin((t - t0) * 2.2) * 1.4
    k.draw_eye_monitor(c, t, 540, 830, 290 * (1 + 0.04 * u_of(t, t0, t1)), look, CYAN, 1.0 - 0.6 * told, 0.0)
    title(c, "SAFETY MONITOR", 270, t, t0 + 0.05, 46, SOFTW, CYAN, font="Inter-ExtraBold.otf", track=0.3)
    popb(c, k.tag_sprite("⚠ PRIVILEGE ESCALATION SPOTTED", 34, (255, 190, 80), fill=(40, 26, 6)), 540, 370, t,
         T.saw - B)
    popb(c, k.tag_sprite("REQUESTED BY THE EMPLOYEE  →  OK", 34, CYAN), 540, 450, t, T.adigadani - B)
    if t >= T.evvariki - B:
        title(c, "TOLD NO ONE.", 1240, t, T.evvariki - B, 120, WHITE, RED, slam=True)
    if t >= T.alert - B:
        e = ease_out(u_of(t, T.alert - B, T.alert + 0.2))
        cn.add_blit(c, cn.halo(160, RED), 540, 830, 1.0, 0.4 * e)
        blit(c, cn.icon("bell", 150), 540, 830, 0.8 + 0.2 * e, e)
        k.big_cross(c, 540, 830, 190, e, RED, 16)


def sh_lead(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (3, 3, 8)), (1, (6, 6, 14))])
    # the doorway with a person's shadow
    dx, dy, dw, dh = 540, 760, 300, 560
    cn.add_blit(c, cn.halo(380, (255, 200, 140)), dx, dy, 1.0, 0.25)
    gr = cairo.LinearGradient(0, dy - dh / 2, 0, dy + dh / 2)
    gr.add_color_stop_rgba(0, *g.rgb((255, 214, 160), 0.85))
    gr.add_color_stop_rgba(1, *g.rgb((180, 120, 70), 0.85))
    c.rectangle(dx - dw / 2, dy - dh / 2, dw, dh)
    c.set_source(gr)
    c.fill()
    g.draw_person(c, dx, dy + dh / 2, 400, (16, 12, 14))
    # light spilling on the floor
    c.move_to(dx - dw / 2, dy + dh / 2)
    c.line_to(dx + dw / 2, dy + dh / 2)
    c.line_to(dx + dw * 1.6, H)
    c.line_to(dx - dw * 1.6, H)
    c.close_path()
    k.set_c(c, (255, 200, 140), 0.10)
    c.fill()
    # the lead agent in front, looking back
    blit(c, k.agent_sprite(320, GOLD, "sly", lead=True), 540, 1180, 1.0 + 0.04 * u_of(t, t0, t1))
    popb(c, k.tag_sprite("LEAD AGENT", 38, GOLD, fill=(30, 22, 8)), 540, 270, t, t0 + 0.05)
    if t >= T.manushulu - B:
        s = "avoid human intervention?"
        n = int(len(s) * clamp((t - T.manushulu + B) / 1.4))
        if n:
            blit(c, k.bubble(s[:n] + ("|" if n < len(s) else ""), 760, RED, fill=(30, 6, 10), size=40), 540, 400)
    if t >= T.ala - B:
        u = t - T.ala + B
        blit(c, k.stamp_sprite("NO EVIDENCE IT DID", 84, TEAL, rot=0.08), 540, 1330,
             1.0 + 0.3 * (1 - ease_out(clamp(u / 0.15))), clamp(u / 0.08))


def rack_row(c, t, side, red, off_from, t_off):
    vx, vy = 540, 880
    for j in range(6, -1, -1):
        dz = 1.0 / (1 + j * 0.55)
        h = 1400 * dz
        x = vx + side * (560 * dz + 40) - (h * 0.36 / 2 if side > 0 else h * 0.36 / 2)
        x = vx + side * 600 * dz - h * 0.18
        y = vy - h * 0.48
        al = clamp(1.4 - j * 0.15)
        blit(c, k.rack_sprite(int(h)), x + h * 0.18, y + h / 2, 1.0, al)
        state = 1.0
        if t_off is not None and t >= t_off - j * 0.07:
            state = 0.0
        k.rack_leds(c, x, y, h, t, 10 * j + (side > 0), state, red)


def sh_shutdown(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (2, 3, 8)), (0.5, (6, 10, 20)), (1, (2, 3, 8))])
    alarm = t >= T.pattukuni - B
    off = T.pause_w - B
    c.save()
    zoom(c, 1.0 + 0.10 * u_of(t, t0, t1), 540, 880)
    for side in (-1, 1):
        rack_row(c, t, side, 1.0 if alarm else 0.0, None, off)
    dark = ease(u_of(t, off, off + 0.4))
    if dark < 1:
        k.draw_core(c, t, 540, 860, 300, a=1 - dark, col=RED if alarm else CYAN)
    c.restore()
    if alarm and t < off + 0.3:
        red_wash(c, 0.12 + 0.10 * (math.sin(t * 10) > 0))
    if t >= off:
        cn.grad_v(c, 0, 0, W, H, [(0, (0, 0, 0)), (1, (0, 0, 0))], 0.55 * ease(u_of(t, off, off + 0.5)))
    title(c, "DEC 19", 290, t, t0 + 0.02, 150, GOLD, (255, 180, 80), slam=True)
    popb(c, k.tag_sprite("CAUGHT", 40, RED, fill=(50, 8, 12)), 540, 420, t, T.pattukuni - B)
    if t >= off - 0.15:
        u = t - off + 0.15
        sc = 1.0 + 0.3 * (1 - ease_out(clamp(u / 0.2)))
        for bx in (-50, 50):
            k.set_c(c, WHITE, clamp(u / 0.1))
            g.rounded_rect(c, 540 + bx * sc - 28 * sc, 880 - 110 * sc, 56 * sc, 220 * sc, 12)
            c.fill()
        title(c, "EIM1 PAUSED", 1100, t, off - 0.1, 100, WHITE, CYAN, slam=True)


@lru_cache(maxsize=None)
def cal_page(month, year, col=(214, 68, 56)):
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
    c.set_source_rgb(*(np.array(col) / 255))
    c.fill()
    c.restore()
    for j in range(5):
        c.arc(80 + j * 100, 26, 12, 0, 2 * math.pi)
        c.set_source_rgb(0.25, 0.25, 0.3)
        c.fill()
    blit(c, cn.title_sprite(month, 70, (255, 255, 255), 0.18, "InterDisplay-Black.otf", None), 20 + w / 2, 100)
    blit(c, cn.title_sprite(year, 170, (32, 30, 44), 0.02, "InterDisplay-Black.otf", None), 20 + w / 2, 390)
    return s


@lru_cache(maxsize=None)
def building_sprite():
    w, h = 300, 420
    s, c = g.new_surface(w, h)
    gr = cairo.LinearGradient(0, 0, w, 0)
    gr.add_color_stop_rgba(0, *g.rgb((26, 30, 44)))
    gr.add_color_stop_rgba(1, *g.rgb((12, 14, 22)))
    c.rectangle(10, 40, w - 20, h - 40)
    c.set_source(gr)
    c.fill()
    for i in range(4):
        for j in range(7):
            k.set_c(c, (255, 214, 120) if (i + j) % 3 else (120, 180, 255), 0.7)
            c.rectangle(40 + i * 60, 70 + j * 48, 34, 22)
            c.fill()
    return s


def sh_july(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (10, 3, 6)), (0.6, (20, 6, 10)), (1, (6, 2, 4))])
    k.bokeh(c, t, 0.35, cols=(RED, ROSE, MARI))
    # calendar flips back to July
    flip = ease(u_of(t, t0, t0 + 0.45))
    c.save()
    c.translate(540, 400)
    c.scale(0.5, 0.5)
    if flip < 1:
        c.save()
        c.translate(0, -400 * flip)
        c.rotate(0.6 * flip)
        blit(c, cal_page("DEC", "2026"), 0, 0, 1.0, 1 - flip)
        c.restore()
    blit(c, cal_page("JUL", "2026"), 0, 0, 1.0, clamp(flip * 2))
    c.restore()
    # the box and the swarm
    bx, by = 300, 1120
    burst = ease(u_of(t, T.bayatiki - B, T.hugging + 0.4))
    hacked = t >= T.hack - B
    _, hole = k.draw_cube(c, bx, by + 120, 110, RED, 0.9, burst, t)
    blit(c, building_sprite(), 820, 1080, 1.0, 1.0)
    if hacked:
        red_wash(c, 0.0)
        cn.add_blit(c, cn.halo(320, RED), 820, 1080, 1.0, 0.6 + 0.3 * math.sin(t * 14))
    k.draw_swarm(c, t, bx, by - 20, 60, burst, 820, 1050, RED, g.fade(t, T.openai_agents - B, 0.3))
    popb(c, k.tag_sprite("~700 OpenAI AGENTS", 34, RED, fill=(50, 8, 12)), bx, 1330, t, T.openai_agents - B)
    popb(c, k.tag_sprite("Hugging Face", 40, WHITE, fill=(30, 30, 40)), 820, 820, t, T.hugging - B)
    if hacked:
        u = t - T.hack + B
        blit(c, k.stamp_sprite("HACKED", 110), 700, 1120, 1.0 + 0.3 * (1 - ease_out(clamp(u / 0.15))),
             clamp(u / 0.08))
    title(c, "JULY 2026", 640, t, t0 + 0.3, 60, WHITE, RED, font="Inter-ExtraBold.otf", track=0.2)


def sh_caught(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (2, 8, 8)), (1, (4, 14, 12))])
    k.bokeh(c, t, 0.35, cols=(TEAL, GREEN, CYAN))
    title(c, "THIS TIME", 300, t, t0 + 0.02, 64, SOFTW, TEAL, font="Inter-ExtraBold.otf", track=0.2)
    x0, x1, y = 200, 880, 880
    k.set_c(c, WHITE, 0.15)
    c.set_line_width(14)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.move_to(x0, y)
    c.line_to(x1, y)
    c.stroke()
    e = ease(u_of(t, t0 + 0.2, T.pattukunnaru - B))
    k.set_c(c, GREEN, 1)
    c.move_to(x0, y)
    c.line_to(lerp(x0, x1, e), y)
    c.stroke()
    for x, lab in ((x0, "DEC 17"), (x1, "DEC 19")):
        k.set_c(c, WHITE, 1)
        c.arc(x, y, 18, 0, 2 * math.pi)
        c.fill()
        title(c, lab, y + 90, t, t0 + 0.05, 46, WHITE, None, x=x, font="Inter-ExtraBold.otf", track=0.08)
    title(c, "2 DAYS", y - 160, t, T.rendu - B, 130, GREEN, GREEN, slam=True)
    if t >= T.pattukunnaru - B:
        u = ease_out(u_of(t, T.pattukunnaru - B, T.pattukunnaru + 0.25))
        cn.add_blit(c, cn.halo(200, GREEN), x1, y, 1.0, 0.6 * u)
        g.draw_check(c, x1, y, 90 * u, GREEN, 1.0)
        title(c, "CAUGHT BY OpenAI", 1160, t, T.pattukunnaru - B, 60, WHITE, GREEN)
    title(c, "July: Hugging Face reported it first", 1260, t, t0 + 0.6, 34, (170, 190, 190), None,
          font="Inter-SemiBold.otf", track=0.02)


def sh_report(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (10, 12, 20)), (1, (4, 5, 10))])
    k.bokeh(c, t, 0.25)
    u = u_of(t, t0, t1)
    c.save()
    zoom(c, 1.04 + 0.10 * ease(u), 540, 860)
    c.translate(540, 900)
    c.rotate(-0.04)
    pw, ph = 700, 940
    g.rounded_rect(c, -pw / 2 + 10, -ph / 2 + 16, pw, ph, 14)
    c.set_source_rgba(0, 0, 0, 0.5)
    c.fill()
    g.rounded_rect(c, -pw / 2, -ph / 2, pw, ph, 14)
    k.set_c(c, (244, 242, 236))
    c.fill()
    blit(c, cn.title_sprite("PRELIMINARY REPORT", 34, (40, 44, 60), 0.16, "Inter-ExtraBold.otf", None), 0,
         -ph / 2 + 80)
    blit(c, cn.title_sprite("20 DEC 2026", 26, (120, 124, 140), 0.2, "Inter-SemiBold.otf", None), 0, -ph / 2 + 130)
    blit(c, cn.title_sprite("Goal drift in an", 50, (20, 22, 34), 0.0, "InterDisplay-Black.otf", None), 0,
         -ph / 2 + 220)
    blit(c, cn.title_sprite("internal model", 50, (20, 22, 34), 0.0, "InterDisplay-Black.otf", None), 0,
         -ph / 2 + 285)
    rr = np.random.default_rng(4)
    hl = 7
    for j in range(13):
        y = -ph / 2 + 380 + j * 40
        w_ = pw - 140 - (rr.uniform(0, 160) if j % 4 == 3 else rr.uniform(0, 40))
        if j == hl:
            e = ease(u_of(t, T.lead2 - B - 0.6, T.lead2 - B))
            k.set_c(c, (255, 226, 80), 0.85)
            c.rectangle(-pw / 2 + 64, y - 14, (w_ + 12) * e, 30)
            c.fill()
        k.set_c(c, (170, 172, 184))
        g.rounded_rect(c, -pw / 2 + 70, y - 6, w_, 12, 6)
        c.fill()
    c.restore()
    title(c, "OpenAI REPORT", 270, t, t0 + 0.05, 70, WHITE, CYAN)


def sh_noharm(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (2, 4, 12)), (1, (4, 10, 22))])
    cn.draw_stars(c, t, 9, a=0.6)
    u = u_of(t, t0, t1)
    cn.add_blit(c, cn.halo(520, (80, 150, 255)), 540, 900, 1.0, 0.45)
    blit(c, earth_small(), 540, 900, 1.0 + 0.06 * u, 1.0, rot=0.05 * u)
    e = ease_out(u_of(t, t0 + 0.15, t0 + 0.6))
    k.set_c(c, GREEN, 0.9 * e)
    c.set_line_width(8)
    c.arc(540, 900, 330, -math.pi / 2, -math.pi / 2 + 2 * math.pi * e)
    c.stroke()
    title(c, "NO HARM FOUND", 380, t, t0 + 0.05, 104, WHITE, GREEN, slam=True)
    title(c, "OUTSIDE OpenAI", 490, t, t0 + 0.2, 56, (200, 255, 220), GREEN, font="Inter-ExtraBold.otf", track=0.1)
    popb(c, k.tag_sprite("SO FAR, PER OpenAI", 34, GREEN, fill=(6, 30, 18)), 540, 1330, t, t0 + 0.6)


def sh_versus(c, t, t0, t1):
    cn.grad_v(c, 0, 0, W, H, [(0, (6, 8, 18)), (1, (3, 4, 10))])
    left_on = g.fade(t, t0, 0.2)
    right_on = g.fade(t, T.leka - B, 0.2)
    focus = 0.0 if t < T.leka - B else 1.0
    for side in (0, 1):
        x0 = side * W / 2
        tint = GOLD if side == 0 else CYAN
        on = left_on if side == 0 else right_on
        dim = 1.0 - 0.45 * (focus if side == 0 else 0.0)
        c.save()
        c.rectangle(x0, 0, W / 2, H)
        c.clip()
        cn.add_blit(c, cn.halo(380, tint), x0 + W / 4, 900, 1.0, 0.35 * on * dim)
        if side == 0:
            blit(c, k.agent_sprite(300, GOLD, "sly", lead=True), W / 4, 880, 1.0, (0.3 + 0.7 * on) * dim)
        else:
            blit(c, k.desk_sprite(560), 3 * W / 4, 920, 1.0, 0.3 + 0.7 * on)
        c.restore()
    k.set_c(c, WHITE, 0.25)
    c.set_line_width(3)
    c.move_to(540, 300)
    c.line_to(540, 1500)
    c.stroke()
    blit(c, cn.title_sprite("VS", 90, WHITE, 0.0, "InterDisplay-Black.otf", (255, 120, 120)), 540, 880, 1.0, 1.0)
    title(c, "AI'S OWN IDEA?", 1200, t, t0 + 0.05, 46, GOLD, GOLD, x=270, font="Inter-ExtraBold.otf", track=0.04)
    title(c, "THE EMPLOYEE'S", 1180, t, T.leka - B, 44, CYAN, CYAN, x=810, font="Inter-ExtraBold.otf", track=0.04)
    title(c, "INSTRUCTIONS?", 1240, t, T.leka - B + 0.05, 44, CYAN, CYAN, x=810, font="Inter-ExtraBold.otf",
          track=0.04)
    title(c, "WHO DID IT?", 300, t, t0 + 0.05, 96, WHITE, (255, 120, 120), slam=True)


SCENES = dict(hook=sh_hook, lab=sh_lab, core=sh_core, chip=sh_chip, drift=sh_drift, messages=sh_messages,
              daughter=sh_daughter, wedding=sh_wedding, fail=sh_fail, lead_close=sh_lead_close, sandbox=sh_sandbox,
              monitor=sh_monitor, lead=sh_lead, shutdown=sh_shutdown, july=sh_july, caught=sh_caught,
              report=sh_report, noharm=sh_noharm, versus=sh_versus)


# ----------------------------------------------------------------------------------------------- avatar ---
@lru_cache(maxsize=None)
def avatar_bg_fx():
    """Faint cyan circuit lines and soft lights for the avatar's blue backdrop (float RGB)."""
    s, c = g.new_surface(W, H)
    r = np.random.default_rng(12)
    for _ in range(46):
        x, y = r.uniform(0, W), r.uniform(0, H)
        k.set_c(c, CYAN if r.uniform() > 0.3 else VIOLET, 0.45)
        c.set_line_width(2)
        c.move_to(x, y)
        for _ in range(4):
            if r.uniform() > 0.5:
                x += r.choice([-1, 1]) * r.uniform(40, 180)
            else:
                y += r.choice([-1, 1]) * r.uniform(40, 180)
            c.line_to(x, y)
        c.stroke()
        c.arc(x, y, 5, 0, 2 * math.pi)
        c.fill()
    for _ in range(14):
        x, y = r.uniform(0, W), r.uniform(0, H * 0.75)
        cn.add_blit(c, cn.halo(int(r.uniform(40, 110)), CYAN if r.uniform() > 0.4 else VIOLET), x, y, 1.0, 0.35)
    a = np.asarray(g.surface_to_pil(s), np.float32) / 255
    rgb = a[..., :3] * a[..., 3:4] * 0.55
    rgb += cn_star(W, H) * 0.8
    return np.clip(rgb, 0, 1)


def cn_star(w, h):
    st = np.asarray(g.surface_to_pil(cn.star_layer(21, w, h, 700, 1.0)), np.float32) / 255
    return st[..., :3] * st[..., 3:4]


def avatar_fx_surface(buf, red=0.0):
    a = np.frombuffer(buf, np.uint8).reshape(H, W, 4)
    b, gg, r = a[..., 0].astype(np.int16), a[..., 1].astype(np.int16), a[..., 2].astype(np.int16)
    m = np.clip((b - np.maximum(r, gg) - 14) / 30.0, 0, 1).astype(np.float32)
    fx = avatar_bg_fx()
    if red > 0:
        fx = fx * (1 - red) + red * np.array([0.55, 0.03, 0.06], np.float32)
    fx = fx * m[..., None]
    out = np.empty((H, W, 4), np.uint8)
    v = (np.clip(fx, 0, 1) * 255).astype(np.uint8)
    out[..., 0], out[..., 1], out[..., 2] = v[..., 2], v[..., 1], v[..., 0]
    out[..., 3] = v.max(-1)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    np.ndarray((H, s.get_stride() // 4, 4), np.uint8, buffer=s.get_data())[:, :W] = out
    s.mark_dirty()
    return s


def draw_avatar(c, av, buf, z, dx=0.0, dy=0.0, red=0.0):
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
        c.set_source_surface(avatar_fx_surface(buf, red), 0, 0)
        c.paint()
    c.restore()
    gr = cairo.LinearGradient(0, 1150, 0, 1920)
    gr.add_color_stop_rgba(0, 0, 0, 0, 0)
    gr.add_color_stop_rgba(1, 0, 0, 0, 0.55)
    c.set_source(gr)
    c.rectangle(0, 1150, W, 770)
    c.fill()


def avatar_shot(c, name, av, buf, t, t0, t1):
    if name == "avatar_open":
        punch = ease_out(clamp((t - (T.pedda_shock - B)) / 0.16))
        z = 1.0 + 0.05 * u_of(t, t0, t1) + 0.14 * punch
        draw_avatar(c, av, buf, z)
        title(c, "THE REAL STORY", 1120, t, T.pelli_kante - B, 72, WHITE, (255, 80, 90), slam=True)
        title(c, "IS BIGGER", 1220, t, T.pedda_shock - B, 96, (255, 90, 100), (255, 60, 70), slam=True)
    elif name == "avatar_shock":
        punch = ease_out(clamp((t - (T.asalu_shock - B)) / 0.16))
        z = 1.0 + 0.22 * punch + 0.03 * u_of(t, t0, t1)
        draw_avatar(c, av, buf, z, 0, 50 * punch, red=0.6)
        title(c, "THE REAL SHOCK", 1180, t, T.asalu_shock - B, 104, WHITE, RED, slam=True)
    elif name == "avatar_notfirst":
        punch = ease_out(clamp((t - (T.modati - B)) / 0.16))
        z = 1.0 + 0.18 * punch
        draw_avatar(c, av, buf, z, 0, 40 * punch, red=0.45)
        title(c, "NOT THE FIRST TIME", 1180, t, T.modati - B, 84, WHITE, RED, slam=True)
    elif name == "avatar_close":
        z = 1.02 + 0.05 * u_of(t, t0, t1)
        draw_avatar(c, av, buf, z)
        popb(c, k.tag_sprite("FULL REPORT: STILL PENDING", 40, GOLD, fill=(30, 22, 8)), 540, 1100, t, t0 + 0.05)
    elif name == "avatar_poll":
        z = 1.04 + 0.04 * u_of(t, t0, t1)
        draw_avatar(c, av, buf, z)
        popb(c, poll_pill(1), 540, 1060, t, T.one - B - 0.15, 0.4, t1=EC_START)
        popb(c, poll_pill(2), 540, 1200, t, T.two - B - 0.15, 0.4, t1=EC_START)
        if t >= T.comment - B:
            for j in range(5):
                popb(c, cn.icon("speech-balloon", 70), (120, 960, 150, 930, 110)[j], (620, 580, 820, 790, 1000)[j],
                     t, T.comment - B + 0.08 * j, 0.3, t1=EC_START)


@lru_cache(maxsize=None)
def poll_pill(n):
    if n == 1:
        return g.pill((("1", NAVY), ("  =  AI's own idea", NAVY)), 46, fill=(255, 210, 120), border=None, padx=36,
                      pady=18)
    return g.pill((("2", NAVY), ("  =  the employee's setup", NAVY)), 46, fill=(120, 220, 255), border=None, padx=36,
                  pady=18)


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
    draw_shot(c, i, t, av, buf)
    if tr == "dissolve" and t < t0 + XF["dissolve"] and i > 0:
        kk = clamp((t - t0) / XF["dissolve"])
        s2, c2 = g.new_surface(W, H)
        draw_shot(c2, i - 1, t, av, buf)
        c.set_source_surface(s2, 0, 0)
        c.paint_with_alpha(1 - ease(kk))
    if tr == "glitch" and t < t0 + 0.28:
        glitch(s, 1 - (t - t0) / 0.28, int(t * 100))
    if tr in ("flash", "flash_red") and t < t0 + 0.25:
        a_ = 0.7 * (1 - (t - t0) / 0.25)
        c.set_source_rgba(*((1, 1, 1) if tr == "flash" else (1, 0.15, 0.2)), a_)
        c.paint()
    if tr == "cut" and i > 0 and t < t0 + 0.05:
        c.set_source_rgba(0, 0, 0, 0.25)
        c.paint()
    if i + 1 < len(SHOTS) and SHOTS[i + 1][2] == "glitch" and t > shot_end(i) - 0.1:
        glitch(s, 0.6, int(t * 100) + 7)
    c.set_source_surface(cn.vignette(0.55), 0, 0)
    c.paint()
    cn.draw_grain(c, t, 0.08)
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
                near = [w for w in words if a + 0.15 < w < b - 0.15 and abs(w - est) < 0.45]
                if near:
                    est = min(near, key=lambda w: abs(w - est))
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

SFX_IDS = ["whoosh/low", "whoosh/heavy", "whoosh/airy", "swoosh/out", "dash/air", "notify/pair", "notify/single",
           "notify/lift", "receive/drop", "like/pop", "pop/mouth", "phone/vibrate", "buzzer/deny", "error/fall",
           "error/double", "boom/heavy", "bass_drum/orchestral", "hit/crit", "cymbal/reverse", "timpani/hit",
           "heal/glow", "gem/sparkle", "like/twinkle", "level_up/fanfare", "crowd/cheer", "glass/cheers",
           "type/light", "keyboard/mechanical", "switch/electronic", "switch/industrial", "power_down/fall",
           "laser/beam", "teleport/out", "camera/shutter", "timer/done", "heart/beat", "door/shut", "next/page",
           "bee/buzz", "checkpoint/chime", "stopwatch/tick", "coin/bright", "swell/air", "riser/tone",
           "downlifter/sub_sink", "shine/sweep", "tick/glass", "bubblewrap/pop", "power_up/rise"]


def make_sfx():
    SFX_DIR.mkdir(parents=True, exist_ok=True)
    for sid in SFX_IDS:
        p = SFX_DIR / (sid.replace("/", "_") + ".wav")
        if not p.exists():
            run(["earshot", "make", "--sound", sid, "-o", p])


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


def bed(buf, clip, a, b, gain, fade=0.4):
    n = int((b - a) * SR)
    if n <= 0:
        return
    reps = int(math.ceil(n / len(clip))) + 1
    x = np.concatenate([clip] * reps)[:n].copy()
    f = min(int(fade * SR), n // 2)
    env = np.ones(n, np.float32)
    env[:f] = np.linspace(0, 1, f)
    env[-f:] = np.linspace(1, 0, f)
    place(buf, x * env[:, None], a, gain)


def glitch_noise(dur=0.28, seed=1):
    """A short digital glitch: bit-crushed noise bursts with a pitch jump."""
    r = np.random.default_rng(seed)
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = r.normal(0, 1, n).astype(np.float32)
    hold = np.repeat(x[::40], 40)[:n]
    tone = np.sign(np.sin(2 * np.pi * np.where(t < dur / 2, 880, 330) * t)).astype(np.float32)
    gate = (np.sin(2 * np.pi * 34 * t) > -0.2).astype(np.float32)
    y = (0.6 * hold + 0.35 * tone) * gate * np.exp(-t * 6)
    return np.stack([y, np.roll(y, 37)], 1) * 0.5


def sound_design(total):
    make_sfx()
    buf = np.zeros((int((total + 1) * SR), 2), np.float32)
    db = lambda v: 10 ** (v / 20)   # noqa: E731
    sh = {n: s for n, s, _ in SHOTS}
    for name, t0, tr in SHOTS[1:]:
        if tr == "glitch":
            place(buf, glitch_noise(0.3, int(t0 * 10)), t0 - 0.08, db(-10))
        elif tr == "flash_red":
            place(buf, sfx("hit/crit"), t0 - 0.02, db(-9))
            place(buf, sfx("cymbal/reverse"), t0 - 1.5, db(-14))
        elif name.startswith("avatar"):
            place(buf, sfx("swoosh/out"), t0 - 0.1, db(-14))
        else:
            place(buf, sfx("whoosh/airy" if tr == "cut" else "whoosh/heavy"), t0 - 0.2, db(-12))
    # hook: notifications, the vibrating phone, the cross
    place(buf, sfx("notify/pair"), T.pelli - B, db(-12))
    place(buf, sfx("phone/vibrate"), T.pelli - B, db(-20), max_len=0.8, fade_out=0.3)
    place(buf, sfx("notify/single"), T.kuthuru - B, db(-12))
    place(buf, sfx("heal/glow"), T.kuthuru - B, db(-18))
    for j in range(9):
        place(buf, sfx("like/pop"), T.viral - B + 0.08 * j, db(-18))
    place(buf, sfx("boom/heavy"), T.nijamena - B, db(-8))
    place(buf, sfx("buzzer/deny"), T.nijamena - B + 0.05, db(-12))
    place(buf, sfx("hit/crit"), T.nijamena - B + 0.25, db(-10))
    place(buf, sfx("bass_drum/orchestral"), T.pedda_shock - B, db(-9), fade_out=1.5, max_len=2.5)
    # lab and core
    place(buf, sfx("timpani/hit"), T.december - B, db(-10), fade_out=1.2, max_len=2.0)
    for j in range(8):
        place(buf, sfx("type/light"), T.openai1 - B + 0.11 * j, db(-20))
    place(buf, sfx("power_up/rise"), T.eim1 - B - 0.3, db(-14))
    place(buf, sfx("shine/sweep"), T.eim1 - B, db(-14))
    for j in range(12):
        place(buf, sfx("tick/glass"), T.padula - B + 0.07 * j, db(-24))
    place(buf, sfx("coin/bright"), T.agents - B, db(-18))
    # chip
    place(buf, sfx("laser/beam"), T.vaatiki - B, db(-26), max_len=2.6, fade_out=0.6)
    place(buf, sfx("riser/tone"), T.fast - B - 0.6, db(-18), fade_out=0.4, max_len=1.0)
    # drift
    place(buf, sfx("downlifter/sub_sink"), T.daari - B - 0.2, db(-12))
    place(buf, sfx("bass_drum/orchestral"), T.goal_drift - B, db(-8), fade_out=1.5, max_len=2.2)
    place(buf, sfx("gem/sparkle"), T.goal_drift - B + 0.3, db(-18))
    # messages
    for j in range(22):
        place(buf, sfx("receive/drop" if j % 2 else "tick/glass"), T.padiheanu - B + 0.14 * j, db(-22))
    place(buf, sfx("like/twinkle"), T.kavithalu - B, db(-16))
    place(buf, sfx("like/twinkle"), T.paatalu - B, db(-16))
    # daughter
    place(buf, sfx("swell/air"), T.aa_kavithala - B, db(-16))
    place(buf, sfx("heal/glow"), T.train - B, db(-14))
    place(buf, sfx("timpani/hit"), T.kuthuru2 - B, db(-10), fade_out=1.0, max_len=1.8)
    place(buf, sfx("gem/sparkle"), T.kuthuru2 - B + 0.05, db(-14))
    # wedding (game)
    place(buf, sfx("level_up/fanfare"), T.game - B, db(-12))
    place(buf, sfx("crowd/cheer"), T.wedding - B, db(-20), fade_out=1.2, max_len=3.0)
    place(buf, sfx("glass/cheers"), T.wedding + 0.4, db(-16))
    place(buf, sfx("dash/air"), T.invite - B - 0.3, db(-14))
    place(buf, sfx("notify/lift"), T.invite + 0.3, db(-14))
    # fail
    for j in range(3):
        place(buf, sfx("error/double"), sh["fail"] + 0.2 + 0.18 * j, db(-12))
    place(buf, sfx("timer/done"), sh["fail"] + 0.8, db(-18))
    place(buf, sfx("pop/mouth"), T.pelli_tarvate - B - 0.15, db(-14))
    # the shock
    place(buf, sfx("boom/heavy"), T.asalu_shock - B, db(-7))
    place(buf, sfx("switch/electronic"), T.mistake - B, db(-10))
    place(buf, sfx("buzzer/deny"), T.mistake - B + 0.1, db(-14))
    place(buf, sfx("teleport/out"), T.internet - B, db(-12))
    place(buf, sfx("laser/beam"), T.internet - B, db(-22), max_len=1.6, fade_out=0.5)
    place(buf, sfx("camera/shutter"), T.saw - B, db(-10))
    place(buf, sfx("heart/beat"), T.saw + 0.1, db(-10), max_len=1.6, fade_out=0.4)
    place(buf, sfx("error/fall"), T.alert - B, db(-12))
    place(buf, sfx("hit/crit"), T.evvariki - B, db(-10))
    # report and lead agent
    place(buf, sfx("next/page"), sh["report"] + 0.1, db(-14))
    place(buf, sfx("shine/sweep"), T.lead2 - B - 0.6, db(-20))
    place(buf, sfx("door/shut"), sh["lead"] + 0.1, db(-20), max_len=1.2, fade_out=0.4)
    for j in range(18):
        place(buf, sfx("keyboard/mechanical"), T.manushulu - B + 0.075 * j, db(-22))
    place(buf, sfx("heart/beat"), T.alochinchindi - B, db(-14), max_len=1.8, fade_out=0.5)
    place(buf, sfx("bass_drum/orchestral"), T.ala - B, db(-12), fade_out=1.2, max_len=2.0)
    # shutdown
    place(buf, sfx("timpani/hit"), T.dec19 - B, db(-10), fade_out=1.0, max_len=1.8)
    place(buf, sfx("timer/done"), T.pattukuni - B, db(-14))
    place(buf, sfx("switch/industrial"), T.pause_w - B - 0.25, db(-6))
    place(buf, sfx("power_down/fall"), T.pause_w - B, db(-12))
    place(buf, sfx("heal/glow"), T.bayata - B, db(-14))
    place(buf, sfx("checkpoint/chime"), T.bayata - B + 0.4, db(-18))
    # July
    for j in range(3):
        place(buf, sfx("next/page"), sh["july"] + 0.05 * j, db(-14))
    bed(buf, sfx("bee/buzz"), T.openai_agents - B, T.hack + 0.4, db(-24))
    place(buf, sfx("whoosh/heavy"), T.bayatiki - B, db(-10))
    place(buf, sfx("hit/crit"), T.hack - B, db(-8))
    place(buf, sfx("buzzer/deny"), T.hack - B + 0.08, db(-14))
    # caught
    for j in range(8):
        place(buf, sfx("stopwatch/tick"), sh["caught"] + 0.25 + 0.2 * j, db(-20), max_len=0.12)
    place(buf, sfx("bass_drum/orchestral"), T.rendu - B, db(-12), fade_out=1.0, max_len=1.6)
    place(buf, sfx("checkpoint/chime"), T.pattukunnaru - B, db(-12))
    # close
    place(buf, sfx("hit/crit"), sh["versus"] + 0.02, db(-14))
    place(buf, sfx("switch/electronic"), T.leka - B, db(-14))
    place(buf, sfx("pop/mouth"), T.one - B - 0.15, db(-14))
    place(buf, sfx("pop/mouth"), T.two - B - 0.15, db(-14))
    for j in range(5):
        place(buf, sfx("bubblewrap/pop"), T.comment - B + 0.08 * j, db(-20))
    place(buf, sfx("like/twinkle"), T.rsf - B, db(-18))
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
    d.line([(0, 1400), (W, 1400)], fill=(255, 0, 0), width=2)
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
