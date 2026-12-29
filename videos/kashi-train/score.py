"""Original score for the Kashi-Ayodhya train reel (synthesised here; no samples, no borrowed melodies).

D major, 96 BPM, a warm devotional travel groove. The hook is a tanpura drone with a temple bell and a slow bansuri
phrase (the mother's wish); "కాశీ" lands on a bell and a pad swell. When the train comes in the groove starts: a
dholak-like pattern (dha, tin, ge), a santoor sixteenth-note ostinato, pads and bass through D A Bm G. The open loop
"మరి అయోధ్య రామయ్య దర్శనం ఎప్పుడు?" drops to the drone and a big temple bell with a rising flute question. Body 2
plays the full groove with a shaker. The twist strips the drums, filters the pads (Bm A) and rises into a hit on
"పావు తులం బంగారం". Body 3 runs the groove again; the CTA goes half time with the flute melody and resolves to D (add9)
on the end card with the bell. One stereo convolution reverb on everything.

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

BPM = 96.0
S16 = 60.0 / BPM / 4
BAR = S16 * 16
CH = {   # pad voicing (MIDI), bass note
    "D": ([50, 57, 62, 66], 38), "A": ([49, 57, 61, 64], 33), "Bm": ([47, 54, 59, 62], 35),
    "G": ([43, 55, 59, 62], 31), "Em": ([52, 55, 59, 64], 40), "Dadd9": ([50, 57, 62, 64, 66, 69], 38),
}
ARP = {
    "D": [74, 81, 78, 81, 86, 81, 78, 81], "A": [73, 76, 81, 76, 85, 81, 76, 81],
    "Bm": [71, 78, 74, 78, 83, 78, 74, 78], "G": [71, 74, 79, 74, 83, 79, 74, 79],
    "Em": [71, 76, 79, 76, 83, 79, 76, 79], "Dadd9": [74, 76, 78, 81, 86, 81, 78, 76],
}


def tanpura(m, dur, rng):
    """One plucked tanpura string: bright harmonics with a slow decay and a little shimmer (jawari)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.zeros(n, np.float32)
    for k in range(1, 14):
        sh = 1 + 0.35 * np.sin(2 * np.pi * (0.7 + 0.13 * k) * t + rng.uniform(0, 6))
        x += (np.sin(2 * np.pi * k * f * t + rng.uniform(0, 6)) / k ** 0.9 * sh *
              np.exp(-t * (0.35 + 0.08 * k))).astype(np.float32)
    x = lowpass(x, 3500)
    x[: int(0.01 * SR)] *= np.linspace(0, 1, int(0.01 * SR))
    return x * 0.12


def flute(m, dur, rng, breath=0.05):
    """Bansuri-like: sine with a little 2nd/3rd harmonic, delayed vibrato and breath noise."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    vib = 1 + 0.005 * np.sin(2 * np.pi * 5.2 * t) * np.clip((t - 0.22) / 0.3, 0, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    x = np.sin(ph) + 0.22 * np.sin(2 * ph + 0.4) + 0.07 * np.sin(3 * ph + 1.1)
    nz = rng.normal(0, 1, n).astype(np.float32)
    nz = highpass(lowpass(nz, f * 3), f * 0.8) * breath * (1 + 2 * np.exp(-t * 12))
    return ((x + nz) * env(n, 0.07, min(0.25, dur * 0.4))).astype(np.float32) * 0.5


def santoor(m, dur=0.9):
    x = pluck(m, dur) + 0.7 * pluck(m + 0.05, dur)
    hi = pluck(m + 12, dur * 0.6)
    x[: len(hi)] += 0.25 * hi
    n = len(x)
    t = np.arange(n) / SR
    click = highpass(np.random.default_rng(m).normal(0, 1, n).astype(np.float32), 3000) * np.exp(-t * 300) * 0.15
    return (x + click).astype(np.float32) * 0.5


def dha(gain=1.0):
    return thump(gain * 0.9, 92)


def ge(gain=1.0):
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    f = 70 * (1 + 0.6 * np.exp(-t * 9)) * (1 + 0.25 * np.clip(t / 0.25, 0, 1))      # the bayan's glide
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6) * gain).astype(np.float32)


def tin(gain=1.0, seed=1):
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    f = 540 * (1 - 0.04 * t)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 16) + 0.4 * np.sin(2 * np.pi * 1210 * t) * np.exp(-t * 30)
    nz = highpass(np.random.default_rng(seed).normal(0, 1, n).astype(np.float32), 2500) * np.exp(-t * 90) * 0.4
    return ((x + nz) * gain * 0.35).astype(np.float32)


def shaker(gain=1.0, seed=2):
    n = int(0.07 * SR)
    t = np.arange(n) / SR
    x = highpass(np.random.default_rng(seed).normal(0, 1, n).astype(np.float32), 6000, 4)
    return (x * np.sin(np.pi * t / t[-1]) ** 2 * gain * 0.25).astype(np.float32)


def temple_bell(m=62, dur=5.0, gain=1.0):
    """A big brass bell: low strike with its hum, plus the ring an octave and a bit up."""
    x = bell(m, dur, 1.2) * 0.9 + bell(m - 12, dur, 0.4) * 0.5
    hi = bell(m + 12, dur * 0.7, 0.8) * 0.45
    x[: len(hi)] += hi
    return x * gain


def score(cues, total):
    T = cues
    S = cues["shots"]
    n = int((total + 1.0) * SR)
    rng = np.random.default_rng(72)
    pads = np.zeros((n, 2), np.float32)
    lead = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    drone = np.zeros((n, 2), np.float32)
    end = total + 0.6

    # ---- tanpura drone under everything (Pa Sa Sa Sa), quieter while the groove plays
    t_ = 0.0
    k = 0
    while t_ < end:
        m = (45, 50, 50, 38)[k % 4]
        g_ = 0.9 if (t_ < S["platform"] or S["bell"] <= t_ < S["ayodhya"] or T["l6"] - 0.3 <= t_ < T["l7"] - 0.1
                     or t_ >= S["cta"]) else 0.45
        add(drone, tanpura(m, 3.2, rng), t_, g_, (-0.4, 0.3, -0.1, 0.4)[k % 4])
        t_ += 0.62
        k += 1

    # ---- hook: bell, a slow flute phrase, swell on "కాశీ"
    add(lead, temple_bell(66, 4.0, 0.35), 0.02, 1.0, 0.2)
    tt = 0.45
    for m, d in ((69, 0.7), (71, 0.35), (74, 0.95), (76, 0.3), (74, 0.6)):
        add(lead, flute(m, d + 0.12, rng), tt, 0.55, -0.15)
        tt += d
    add(lead, temple_bell(74, 3.5, 0.5), T["kashi1"] - 0.12, 1.0, -0.2)
    add(pads, pad_chord(CH["D"][0], S["platform"] - T["kashi1"] + 1.0, rng, 0.4), T["kashi1"] - 0.3, 0.5)

    # ---- the groove: sections (start, end, chords, level, extras)
    g0 = S["platform"] - 0.02
    secs = [
        (g0, S["bell"], ["D", "A", "Bm", "G"], 1.0, dict(arp_from=S["stations"], shaker=False)),
        (S["ayodhya"] - 0.02, T["l6"] - 0.15, ["G", "D", "A", "Bm"], 1.1, dict(arp_from=0, shaker=True)),
        (T["l7"] - 0.12, S["cta"], ["D", "A", "Bm", "G", "Em", "A"], 1.15, dict(arp_from=0, shaker=True)),
        (S["cta"], T["ec"], ["G", "A", "D", "D"], 0.8, dict(half=True)),
    ]
    for a, b, prog, lvl, ex in secs:
        nb = max(1, int(np.ceil((b - a) / BAR)))
        for j in range(nb):
            bt = a + j * BAR
            if bt >= b:
                break
            ch = prog[j % len(prog)]
            dur = min(BAR, b - bt) + 0.5
            add(pads, pad_chord(CH[ch][0], dur, rng, 0.6), bt, 0.28 * lvl)
            add(pads, bass(CH[ch][1], min(BAR, b - bt) * 0.95, rng), bt, 0.32 * lvl)
            for s16 in range(16):
                ts = bt + s16 * S16
                if ts >= b - 0.02:
                    break
                half = ex.get("half")
                # dholak-like pattern: dha . . tin . . ge . | dha . tin . ge . tin .
                if s16 in ((0, 8) if half else (0, 8)):
                    add(drums, dha(0.9 * lvl), ts, 0.8, 0.0)
                if not half and s16 in (3, 6, 11, 14):
                    add(drums, tin(0.8 * lvl, s16), ts, 0.7, 0.25)
                if s16 in ((12,) if half else (6, 12)):
                    add(drums, ge(0.6 * lvl), ts, 0.6, -0.1)
                if half and s16 in (4, 14):
                    add(drums, tin(0.5, s16), ts, 0.6, 0.25)
                if ex.get("shaker") and s16 % 2 == 1:
                    add(drums, shaker(0.9 if s16 % 4 == 3 else 0.6, s16), ts, 0.7, 0.35)
                if not half and ts >= ex.get("arp_from", 0):
                    add(lead, santoor(ARP[ch][s16 % 8], 0.8), ts, 0.16 * lvl, 0.3 * (1 if s16 % 2 else -1))

    # the train coming in: one bar of just pulse and bells before the groove fills
    add(lead, temple_bell(78, 2.5, 0.25), S["stations"] - 0.05, 1.0, 0.3)

    # ---- open loop 04: the temple bell shot, a flute question
    add(lead, temple_bell(62, 5.0, 1.0), S["bell"] + 0.02, 1.0, 0.0)
    add(pads, pad_chord(CH["Bm"][0], S["ayodhya"] - S["bell"] + 0.8, rng, 0.35), S["bell"], 0.35)
    tt = S["bell"] + 0.35
    for m, d in ((74, 0.3), (76, 0.3), (78, 0.75)):
        add(lead, flute(m, d + 0.1, rng), tt, 0.5, 0.1)
        tt += d

    # ---- open loop 06: the twist; filtered pads, riser into the hit on "పావు తులం బంగారం"
    a6, b6 = T["l6"] - 0.15, T["l7"] - 0.12
    tw = np.zeros((n, 2), np.float32)
    add(tw, pad_chord(CH["Bm"][0], (b6 - a6) / 2 + 0.3, rng, 0.2), a6, 0.4)
    add(tw, pad_chord(CH["A"][0], (b6 - a6) / 2 + 0.3, rng, 0.25), a6 + (b6 - a6) / 2, 0.4)
    add(tw, riser(b6 - a6), a6, 0.55)
    for j in range(int((b6 - a6) / (2 * S16))):
        add(tw, tin(0.25 + 0.5 * j / 12, j), a6 + j * 2 * S16, 0.5, 0.2 * (-1) ** j)
    pads += tw
    add(drums, hit(), b6, 0.38)
    add(lead, temple_bell(74, 3.0, 0.55), b6 + 0.02, 1.0, 0.1)

    # ---- the close: flute melody, then the end card resolves to D add9 with the bell
    tt = S["cta"] + 0.3
    for m, d in ((78, 0.55), (76, 0.3), (74, 0.6), (71, 0.3), (74, 0.9), (76, 0.35), (78, 1.1)):
        if tt > T["ec"] - 0.2:
            break
        add(lead, flute(m, d + 0.12, rng), tt, 0.45, -0.1)
        tt += d
    ec = T["ec"]
    add(pads, pad_chord(CH["Dadd9"][0], end - ec + 0.5, rng, 0.7), ec, 0.4)
    add(pads, bass(38, end - ec, rng), ec, 0.3)
    for j, m in enumerate((74, 78, 81, 86)):
        add(lead, santoor(m, 1.6), ec + 0.12 * j, 0.22, 0.3 * (j - 1.5))
    add(lead, temple_bell(74, 4.0, 0.7), ec + 0.05, 1.0, 0.0)

    dry = pads + lead + drums + drone
    ir = reverb_ir(2.4, 23)
    wet = np.stack([signal.fftconvolve(dry[:, ch] + 0.3 * dry[:, 1 - ch], ir[:, ch])[:n] for ch in range(2)], 1)
    out = dry * 0.8 + wet.astype(np.float32) * 0.36
    out = out + np.stack([highpass(out[:, ch], 2500) for ch in range(2)], 1) * 0.3
    fo = int(1.4 * SR)
    j = int(total * SR)
    out[j - fo:j] *= np.linspace(1, 0, fo)[:, None]
    out[j:] = 0
    out = out[: int(total * SR)]
    pk = np.abs(out).max() + 1e-9
    return (out / pk * 0.9).astype(np.float32)
