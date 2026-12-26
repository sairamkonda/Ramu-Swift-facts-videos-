"""Original score for the hangover reel (synthesised here; no samples, no borrowed melodies).

A minor, 112 BPM, a clean "night lab" groove. The hook is the party next door: the groove heard through a wall
(low-passed), with a clock ticking, cut dead on "నిజమా?" with a hit. The science runs on a steady pulse (soft kick,
off-beat hats, a sixteenth-note pluck arpeggio, sub bass, pads) through Am F C G; the follow line brightens it. Sleep
drops the drums to pads and a slow bell lullaby that stutters when the sleep breaks at midnight. Water brings the
pulse back with drop-like plucks. Myths and home remedies play the full groove with hits on the stamps. The
paracetamol warning falls to a drone and a high held string. The last point rises into the unlock, then runs a
heartbeat kick and a clock tick under the morning-after, with a hit on the fine. The close is warm (F C G Am) and
resolves to C (add9) on the end card with the bell motif. One stereo convolution reverb on everything.

    score(cues, total) -> float32 array (n, 2) at 48 kHz, peak about 0.9
"""
import importlib.util
from pathlib import Path

import numpy as np
from scipy import signal

_spec = importlib.util.spec_from_file_location(
    "sm_score", Path(__file__).resolve().parents[1] / "supermoon" / "score.py")
sm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sm)
SR, add, saw, lowpass, highpass, env, mtof = sm.SR, sm.add, sm.saw, sm.lowpass, sm.highpass, sm.env, sm.mtof
pad_chord, bass, bell, pluck, thump, hit, riser, reverb_ir = (sm.pad_chord, sm.bass, sm.bell, sm.pluck, sm.thump,
                                                             sm.hit, sm.riser, sm.reverb_ir)

BPM = 112.0
S16 = 60.0 / BPM / 4
CH = {   # pad voicing (MIDI), bass note
    "Am": ([57, 60, 64, 69], 33), "F": ([53, 57, 60, 65], 29), "C": ([55, 60, 64, 67], 36),
    "G": ([55, 59, 62, 67], 31), "Dm": ([53, 57, 62, 65], 38), "Esus": ([52, 57, 59, 64], 28),
    "E": ([52, 56, 59, 64], 28), "Fmaj7": ([53, 57, 60, 64], 29), "Cadd9": ([55, 60, 62, 64, 67], 36),
    "Am9": ([55, 59, 60, 64], 33),
}
ARP = {   # sixteenth-note pluck pattern per chord (one bar = 16 steps, cycled)
    "Am": [69, 72, 76, 72, 81, 76, 72, 76], "F": [65, 69, 72, 69, 77, 72, 69, 72],
    "C": [67, 72, 76, 72, 79, 76, 72, 76], "G": [67, 71, 74, 71, 79, 74, 71, 74],
    "Dm": [62, 65, 69, 65, 74, 69, 65, 69], "Esus": [64, 69, 71, 69, 76, 71, 69, 71],
    "E": [64, 68, 71, 68, 76, 71, 68, 71], "Fmaj7": [65, 69, 72, 76, 77, 76, 72, 69],
    "Cadd9": [67, 72, 74, 76, 79, 76, 74, 72], "Am9": [69, 71, 72, 76, 79, 76, 72, 71],
}
MOTIF = [(0, 76), (2, 79), (4, 81), (7, 76)]   # the bell motif (sixteenth steps, MIDI)


def kick(gain=1.0):
    return thump(gain, 50)


def clap(gain=1.0, seed=4):
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    x = np.random.default_rng(seed).normal(0, 1, n).astype(np.float32)
    x = highpass(lowpass(x, 5200), 900)
    e = np.exp(-t * 26) + 0.6 * np.exp(-((t - 0.012) % 0.011) * 400) * (t < 0.035)
    return (x * e * gain * 0.45).astype(np.float32)


def hat(gain=1.0, seed=0, open_=False):
    n = int((0.16 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    x = highpass(np.random.default_rng(seed).normal(0, 1, n).astype(np.float32), 7500, 4)
    return (x * np.exp(-t * (20 if open_ else 70)) * gain * 0.4).astype(np.float32)


def tick(gain=1.0, hi=True):
    n = int(0.03 * SR)
    t = np.arange(n) / SR
    f = 3200 if hi else 2400
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 260) * gain * 0.5).astype(np.float32)


def string_hold(m, dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = saw(mtof(m), n, rng, 3, 6.0, vib=1.0)
    x = lowpass(x, 3200) * (0.75 + 0.25 * np.sin(2 * np.pi * 6.5 * t))
    return (x * env(n, 0.6, 0.6)).astype(np.float32)


def drone(m, dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.sin(2 * np.pi * f * t) * 0.8 + np.sin(2 * np.pi * 2 * f * t) * 0.3 + 0.2 * lowpass(saw(f, n, rng, 2), 500)
    x *= 0.8 + 0.2 * np.sin(2 * np.pi * 0.2 * t)
    return (x * env(n, 0.6, 0.8)).astype(np.float32)


def score(cues, total):
    T = cues
    S = cues["shots"]
    n = int((total + 1.0) * SR)
    rng = np.random.default_rng(29)
    pads = np.zeros((n, 2), np.float32)
    lead = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    hook = np.zeros((n, 2), np.float32)
    end = total + 0.6
    g0 = T["nijama"] - 0.04                      # the groove grid starts on "నిజమా?"

    # ---- hook: the party through a wall, a clock ticking, cut on "నిజమా?"
    hk = np.zeros((n, 2), np.float32)
    step = 0
    tt = 0.0
    while tt < g0:
        if step % 4 == 0:
            add(hk, kick(1.0), tt, 0.9)
        if step % 8 == 4:
            add(hk, clap(0.8, step), tt, 0.6)
        add(hk, pluck(ARP["Am"][step % 8] - 12, 0.3), tt, 0.25, pan=0.2 * (-1) ** step)
        if step % 16 == 0:
            add(hk, bass(CH["Am" if (step // 16) % 2 == 0 else "F"][1], 16 * S16, rng), tt, 0.25)
        tt += S16
        step += 1
    hk = np.stack([lowpass(hk[:, ch], 420, 4) for ch in range(2)], 1)
    i_cut = int(g0 * SR)
    hk[i_cut:] = 0
    fl = int(0.02 * SR)
    hk[i_cut - fl:i_cut] *= np.linspace(1, 0, fl)[:, None]
    hook += hk * 1.3
    tt = 0.25
    while tt < g0 - 0.1:
        add(hook, tick(1.0, int(tt / 0.5) % 2 == 0), tt, 0.35)
        tt += 0.5

    # ---- chord plan (time, chord, level, brightness, drums 0 none / 1 light / 2 full)
    plan = [
        (g0, "Am", 0.55, 0.55, 1), (T["l2"] - 0.1, "F", 0.62, 0.6, 2), (T["blood"] - 0.1, "C", 0.62, 0.6, 2),
        (T["modalaitadi"] - 0.1, "Esus", 0.68, 0.7, 2), (T["l3"] - 0.1, "Am", 0.66, 0.7, 2),
        (T["immune"] - 0.1, "F", 0.70, 0.75, 2), (T["talanoppi"] - 0.1, "Dm", 0.70, 0.75, 2),
        (T["scientists"] - 0.1, "E", 0.72, 0.8, 2),
        (T["l4"] - 0.1, "C", 0.75, 0.9, 2), (T["prathisari1"] - 0.1, "G", 0.78, 0.95, 2),
        (T["confirm"] - 0.1, "Am", 0.78, 0.95, 2),
        (T["l5"] - 0.1, "Fmaj7", 0.50, 0.45, 0), (T["ardharatri"] - 0.1, "Dm", 0.50, 0.5, 0),
        (T["alasate"] - 0.5, "Esus", 0.52, 0.5, 0),
        (T["l6"] - 0.1, "Am", 0.62, 0.6, 1), (T["hormone"] - 0.1, "F", 0.64, 0.65, 1),
        (T["anduke"] - 0.1, "C", 0.68, 0.7, 2), (T["neellu"] - 0.1, "G", 0.70, 0.75, 2),
        (T["kani6"] - 0.1, "Am", 0.68, 0.7, 2),
        (T["l7"] - 0.1, "F", 0.80, 0.95, 2), (T["edi"] - 0.1, "C", 0.78, 0.9, 2),
        (T["kani7"] - 0.1, "Dm", 0.76, 0.85, 2), (T["hangover7"] - 0.1, "E", 0.80, 0.9, 2),
        (T["l8"] - 0.1, "Am", 0.78, 0.9, 2), (T["abaddham"] - 0.05, "F", 0.82, 0.95, 2),
        (T["nimma"] - 0.1, "C", 0.78, 0.9, 2), (T["kani8"] - 0.1, "G", 0.78, 0.9, 2),
        (T["l9"] - 0.1, "Dm", 0.60, 0.55, 1), (T["jagratta"] - 0.05, "Esus", 0.62, 0.5, 0),
        (T["doctor"] - 0.1, "Am", 0.60, 0.6, 0),
        (T["l10"] - 0.1, "F", 0.66, 0.7, 1), (T["liver10"] - 0.1, "Am", 0.70, 0.75, 1),
        (T["coffee"] - 0.1, "F", 0.70, 0.75, 1), (T["time"] - 0.1, "C", 0.72, 0.8, 1),
        (T["anduke10"] - 0.1, "Dm", 0.74, 0.8, 1), (T["bandi10"] - 0.1, "E", 0.80, 0.9, 2),
        (T["fine"] - 0.1, "Am", 0.85, 1.0, 2),
        (T["l11"] - 0.1, "F", 0.70, 0.8, 1), (T["mee_intlo"] - 0.1, "C", 0.72, 0.85, 2),
        (T["december"] - 0.1, "G", 0.75, 0.9, 2), (T["mana"] - 0.1, "Am9", 0.75, 0.9, 2),
        (T["ec"], "Cadd9", 0.80, 0.9, 0),
    ]
    plan.sort(key=lambda p: p[0])

    def seg_end(i):
        return plan[i + 1][0] if i + 1 < len(plan) else end

    for i, (t0, ch, lv, brt, dr) in enumerate(plan):
        t1 = seg_end(i)
        notes, bm = CH[ch]
        dur = t1 - t0 + 0.4
        add(pads, pad_chord(notes, dur, rng, brt), t0, 0.30 * lv, pan=-0.15)
        add(pads, pad_chord([m + 12 for m in notes[1:]], dur, rng, brt), t0, 0.12 * lv * brt, pan=0.25)
        add(pads, bass(bm, dur, rng), t0, 0.18 * lv if dr else 0.10 * lv)
        # the sixteenth grid inside this segment
        k0 = int(np.ceil((t0 - g0) / S16 - 1e-6))
        k1 = int(np.floor((t1 - g0) / S16 - 1e-6))
        for kk in range(max(0, k0), k1 + 1):
            ts = g0 + kk * S16
            if ts >= t1 or ts >= T["ec"] + 0.02:
                break
            st = kk % 16
            if dr >= 1 or ch == "Cadd9":
                arp_g = 0.16 if dr == 2 else 0.11
                add(lead, pluck(ARP[ch][kk % 8], 0.32), ts, arp_g * lv * (1.0 if st % 2 == 0 else 0.7),
                    pan=0.35 * np.sin(kk * 0.7))
            if dr >= 1:
                if st % 4 == 0:
                    add(drums, kick(1.0), ts, 0.50 if dr == 2 else 0.36)
                if st % 4 == 2:
                    add(drums, hat(1.0, kk), ts, 0.30 if dr == 2 else 0.20, pan=0.25)
            if dr == 2:
                if st in (4, 12):
                    add(drums, clap(1.0, kk), ts, 0.38)
                if st % 2 == 1:
                    add(drums, hat(0.6, kk + 7), ts, 0.10, pan=-0.25)
                if st == 14 and kk % 32 == 30:
                    add(drums, hat(1.0, kk, True), ts, 0.16, pan=0.2)

    # ---- sleep: a slow bell lullaby that stutters when the sleep breaks
    tt, j = T["l5"] + 0.2, 0
    lull = [76, 72, 74, 69, 72, 67, 69, 64]
    while tt < T["l6"] - 0.4:
        broken = tt > T["ardharatri"]
        add(lead, bell(lull[j % 8], 1.8, 0.8), tt, 0.16, pan=0.3 * (-1) ** j)
        if broken and j % 2 == 1:
            add(lead, bell(lull[j % 8] + 1, 0.6, 1.2), tt + 0.12, 0.10)         # the jolt awake
            add(drums, kick(0.8), tt + 0.12, 0.25)
        tt += 0.55 if not broken else 0.38
        j += 1
    # ---- water: drop-like plucks on top of the pulse
    for j in range(10):
        add(lead, pluck(88 - (j % 4) * 3, 0.25), T["l6"] + 0.05 + j * 0.27, 0.10, pan=0.4 * (-1) ** j)
    # ---- warning: drone and a high held string from "జాగ్రత్త" to the last point
    add(pads, drone(28, T["l10"] - T["jagratta"] + 0.5, rng), T["jagratta"] - 0.05, 0.22)
    add(lead, string_hold(88, T["l10"] - T["jagratta"], rng), T["jagratta"], 0.05, pan=0.15)
    # ---- the morning after: heartbeat and a clock tick
    tt, j = T["anduke10"], 0
    while tt < T["bandi10"] - 0.1:
        add(drums, tick(1.0, j % 2 == 0), tt, 0.25)
        tt += 0.5
        j += 1
    # ---- bell motif at the hook payoff and on the end card
    for base in (g0 + 0.05, T["ec"] + 0.05):
        for s, m in MOTIF:
            add(lead, bell(m, 2.6), base + s * S16 * 1.6, 0.22, pan=0.2)
    add(lead, bell(84, 3.5), T["ec"] + 1.0, 0.16)
    # ---- risers and hits
    for a, b in ((T["l7"] - 0.9, T["l7"] - 0.05), (T["l10"] - 1.0, T["l10"] - 0.05),
                 (S["avatar_follow"] - 0.8, S["avatar_follow"] - 0.05), (T["ec"] - 1.0, T["ec"] - 0.05)):
        if b - a > 0.3:
            add(lead, riser(b - a), a, 0.16)
    for t_at, g_ in ((g0, 1.0), (T["l7"] - 0.05, 0.8), (T["abaddham"] - 0.05, 0.9), (T["jagratta"] - 0.05, 0.8),
                     (T["l10"] - 0.05, 0.7), (T["fine"] - 0.05, 1.0), (T["ec"], 0.5)):
        add(drums, hit(), t_at, 0.30 * g_)

    dry = pads + lead + drums
    # fade the groove in from the cut on "నిజమా?"
    i0, f = int(g0 * SR), int(0.6 * SR)
    dry[:i0] = 0
    dry[i0:i0 + f] *= np.linspace(0.4, 1, f)[:, None]
    dry = dry + hook
    ir = reverb_ir(2.2, 17)
    wet = np.stack([signal.fftconvolve(dry[:, ch] + 0.3 * dry[:, 1 - ch], ir[:, ch])[:n] for ch in range(2)], 1)
    out = dry * 0.8 + wet.astype(np.float32) * 0.34
    out = out + np.stack([highpass(out[:, ch], 2500) for ch in range(2)], 1) * 0.4
    fo = int(1.4 * SR)
    j = int(total * SR)
    out[j - fo:j] *= np.linspace(1, 0, fo)[:, None]
    out[j:] = 0
    out = out[: int(total * SR)]
    pk = np.abs(out).max() + 1e-9
    return (out / pk * 0.9).astype(np.float32)
