"""Original cinematic score for the Supermoon reel (synthesised here; no samples, no borrowed melodies).

D minor. A low drone and string pads change chord on the story's beats, a celesta-like bell states a four-note
motif at the hook and again at the close, a plucked ostinato drives the facts, soft heartbeat drums build the
suspense, and risers lead into the two big reveals. The music cuts to silence on "Miss అయితే?" and comes back on
2028; it resolves to a warm F major on the end card. Everything goes through one stereo convolution reverb.

    score(cues, total) -> float32 array (n, 2) at 48 kHz, peak about 0.9
"""
import math

import numpy as np
from scipy import signal

SR = 48000
BPM = 92.0
E8 = 60.0 / BPM / 2          # an eighth note

CH = {   # pad voicing (MIDI), bass note
    "Dm": ([50, 57, 62, 65], 38), "Bb": ([46, 53, 58, 62], 34), "F": ([53, 57, 60, 65], 41),
    "C": ([48, 55, 60, 64], 36), "Gm": ([55, 58, 62, 67], 43), "A": ([52, 57, 61, 64], 45),
    "Fadd9": ([53, 60, 65, 67, 69], 41),
}
ARP = {  # ostinato notes per chord (an octave up)
    "Dm": [62, 69, 65, 69, 74, 69, 65, 69], "Bb": [58, 65, 62, 65, 70, 65, 62, 65],
    "F": [60, 65, 69, 65, 72, 65, 69, 65], "C": [60, 67, 64, 67, 72, 67, 64, 67],
    "Gm": [62, 67, 70, 67, 74, 67, 70, 67], "A": [61, 64, 69, 64, 73, 64, 69, 64],
    "Fadd9": [65, 72, 69, 72, 77, 72, 67, 72],
}


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a, r, sus=1.0):
    """Attack / sustain / release envelope over n samples (a and r in seconds)."""
    e = np.full(n, sus, np.float32)
    na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    if na:
        e[:na] = np.linspace(0, sus, na) ** 1.5
    if nr:
        e[n - nr:] *= np.linspace(1, 0, nr) ** 1.6
    return e


def saw(f, n, rng, voices=3, cents=9.0, vib=0.0):
    """Band-limited detuned saw (additive), for pads and strings."""
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    for v in range(voices):
        fd = f * 2 ** ((v - (voices - 1) / 2) * cents / 1200)
        ph = rng.uniform(0, 2 * np.pi)
        mod = vib * np.sin(2 * np.pi * rng.uniform(4.6, 5.6) * t + rng.uniform(0, 6)) if vib else 0
        nh = int(min(14, 7000 / fd))
        for k in range(1, nh + 1):
            out += (np.sin(2 * np.pi * k * fd * t * (1 + mod * 0.003) + ph * k) / k).astype(np.float32)
    return out / voices


def lowpass(x, fc, order=2):
    sos = signal.butter(order, fc / (SR / 2), "low", output="sos")
    return signal.sosfilt(sos, x).astype(np.float32)


def highpass(x, fc, order=2):
    sos = signal.butter(order, fc / (SR / 2), "high", output="sos")
    return signal.sosfilt(sos, x).astype(np.float32)


def add(buf, x, t, gain=1.0, pan=0.0):
    i = int(t * SR)
    if i >= len(buf) or i + len(x) <= 0:
        return
    if i < 0:
        x, i = x[-i:], 0
    x = x[: len(buf) - i]
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[i:i + len(x), 0] += x * gain * l * 1.414
    buf[i:i + len(x), 1] += x * gain * r * 1.414


# ------------------------------------------------------------------------------------------------ voices ---
def pad_chord(notes, dur, rng, bright=1.0):
    n = int(dur * SR)
    x = sum(saw(mtof(m), n, rng, 3, 8.0, vib=1.0) for m in notes) / len(notes)
    x = lowpass(x, 1600 + 2600 * bright)
    return x * env(n, 0.6, min(1.2, dur * 0.4))


def bass(m, dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.sin(2 * np.pi * f * t) + 0.6 * np.sin(2 * np.pi * 2 * f * t + 0.3) + 0.4 * lowpass(saw(f, n, rng, 2), 700)
    return (x * env(n, 0.25, min(1.0, dur * 0.4))).astype(np.float32)


def drone(dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(26)                  # D1, felt more than heard
    x = np.sin(2 * np.pi * f * t) * 0.8 + np.sin(2 * np.pi * 2 * f * t) * 0.35 + np.sin(2 * np.pi * 3 * f * t) * 0.1
    x *= 0.75 + 0.25 * np.sin(2 * np.pi * 0.09 * t)
    return (x * env(n, 2.0, 2.0)).astype(np.float32)


def bell(m, dur=2.6, bright=1.0):
    """Celesta / glass bell: inharmonic partials with their own decays."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.zeros(n, np.float32)
    for ratio, amp, dec in ((1.0, 1.0, 1.6), (2.0, 0.45, 1.0), (3.01, 0.22 * bright, 0.55), (4.17, 0.12 * bright, 0.35),
                            (5.43, 0.06 * bright, 0.25)):
        x += (amp * np.sin(2 * np.pi * f * ratio * t) * np.exp(-t / dec)).astype(np.float32)
    x[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    return x * 0.5


def pluck(m, dur=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.zeros(n, np.float32)
    for k in range(1, 7):
        x += (np.sin(2 * np.pi * f * k * t) / k ** 1.3 * np.exp(-t * (6 + 5 * k))).astype(np.float32)
    x[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    return x * 0.5


def thump(gain=1.0, f0=70.0):
    """A soft low drum (heartbeat, taiko-like)."""
    n = int(0.6 * SR)
    t = np.arange(n) / SR
    f = f0 * (1 + 1.2 * np.exp(-t * 30))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)
    nz = lowpass(np.random.default_rng(3).normal(0, 1, n).astype(np.float32), 400) * np.exp(-t * 40) * 0.3
    return ((x + nz) * gain).astype(np.float32)


def hit(dur=3.5):
    """Orchestral-style downbeat: sub drop, low drum and a filtered noise bloom."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 55 * (1 + 0.8 * np.exp(-t * 12))
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.6)
    nz = lowpass(np.random.default_rng(5).normal(0, 1, n).astype(np.float32), 1800) * np.exp(-t * 3.0) * 0.18
    return (sub * 0.9 + nz).astype(np.float32)


def riser(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    u = t / dur
    rng = np.random.default_rng(int(dur * 100))
    nz = rng.normal(0, 1, n).astype(np.float32)
    lo = lowpass(nz, 6000)
    bands = []
    for k in range(6):                               # a crude sweeping band: crossfade fixed bands
        fc = 300 * 2 ** (k * 0.9)
        b = highpass(lowpass(lo, min(fc * 1.6, 20000)), fc)
        w = np.clip(1 - np.abs(u * 5 - k), 0, 1)
        bands.append(b * w)
    sweep = sum(bands)
    tone = np.sin(2 * np.pi * np.cumsum(220 * 2 ** (u * 2.0)) / SR) * 0.12
    e = u ** 2.2
    return ((sweep * 0.5 + tone) * e).astype(np.float32)


def reverb_ir(rt=2.6, seed=7):
    n = int(rt * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    ir = np.zeros((n, 2), np.float32)
    for ch in range(2):
        nz = rng.normal(0, 1, n).astype(np.float32)
        nz = lowpass(nz, 5200) * 0.7 + lowpass(nz, 1800) * 0.3
        ir[:, ch] = nz * np.exp(-6.9 * t / rt)
    pre = int(0.022 * SR)
    ir = np.vstack([np.zeros((pre, 2), np.float32), ir])
    return ir / np.sqrt((ir ** 2).sum(0, keepdims=True))


# ------------------------------------------------------------------------------------------------- score ---
def score(cues, total):
    T = cues
    n = int((total + 1.0) * SR)
    rng = np.random.default_rng(11)
    pads = np.zeros((n, 2), np.float32)       # pads, bass, drone
    lead = np.zeros((n, 2), np.float32)       # bells, plucks
    drums = np.zeros((n, 2), np.float32)
    end = total + 0.6

    plan = [  # (time, chord, level, brightness)
        (0.0, "Dm", 0.45, 0.4), (T["mayam1"], "Bb", 0.42, 0.4), (T["daniki"] - 0.1, "F", 0.48, 0.5),
        (T["december"] - 0.1, "Gm", 0.52, 0.55), (T["december"] + 1.3, "A", 0.55, 0.6),
        (T["endukante"] - 0.1, "Dm", 0.58, 0.6), (T["y2018"] + 1.6, "Bb", 0.64, 0.7),
        (T["supermoon"] - 1.4, "Gm", 0.70, 0.8), (T["supermoon"] - 0.1, "Bb", 1.0, 1.0),
        (T["entha"], "Dm", 0.80, 0.8), (T["km27"] - 0.1, "Bb", 0.85, 0.9), (T["km27"] + 1.7, "F", 0.80, 0.85),
        (T["rendu"] - 0.1, "C", 0.85, 0.9), (T["edadilo"] - 0.1, "Dm", 0.70, 0.7),
        (T["pedda14"] - 0.1, "Bb", 0.75, 0.8), (T["bright30"] - 0.1, "F", 0.88, 1.0),
        (T["bright30"] + 1.35, "C", 0.82, 0.95),
        (T["inta"] - 0.05, "Gm", 0.60, 0.6), (T["y2028"] - 0.1, "A", 0.70, 0.75),
        (T["ippudu"] - 0.1, "F", 0.62, 0.65), (T["suryastamayam"] + 0.6, "C", 0.62, 0.65),
        (T["toorpu"] - 0.2, "Dm", 0.66, 0.7), (T["chandrudu"] - 0.1, "Bb", 0.72, 0.8),
        (T["kannu"] - 0.1, "Dm", 0.50, 0.5), (T["batani2"] - 0.1, "Gm", 0.56, 0.55),
        (T["leda"] + 0.5, "A", 0.62, 0.65), (T["mayam2"] - 0.1, "Bb", 0.95, 1.0),
        (T["aa_pedda"] - 0.1, "F", 0.72, 0.8), (T["brain"] - 0.1, "C", 0.70, 0.8),
        (T["magic"] - 0.05, "Dm", 0.70, 0.8), (T["meeru"] - 0.1, "Bb", 0.66, 0.75),
        (T["comment"] - 0.1, "F", 0.66, 0.75), (T["friends"] - 0.1, "C", 0.66, 0.75),
        (T["rsf"] - 0.1, "Dm", 0.70, 0.8), (T["ec"], "Fadd9", 0.80, 0.85),
    ]
    silent = (T["miss"] - 0.06, T["inta"] - 0.05)      # the cut to silence on "Miss అయితే?"

    def seg_end(i):
        e = plan[i + 1][0] if i + 1 < len(plan) else end
        if plan[i][0] < silent[0] < e:
            e = silent[0]
        return e

    for i, (t0, ch, lv, br) in enumerate(plan):
        t1 = seg_end(i)
        ov = 0.5                                        # chords overlap a little (legato)
        notes, bm = CH[ch]
        dur = t1 - t0 + ov
        add(pads, pad_chord(notes, dur, rng, br), t0, 0.34 * lv, pan=-0.15)
        add(pads, pad_chord([m + 12 for m in notes[1:]], dur, rng, br), t0, 0.16 * lv * br, pan=0.25)
        add(pads, bass(bm, dur, rng), t0, 0.16 * lv)
    for a, b in ((0.0, silent[0]), (silent[1], end)):
        add(pads, drone(b - a + 0.3, rng), a, 0.07)

    def chord_at(t):
        cur = plan[0][1]
        for t0, ch, _, _ in plan:
            if t >= t0:
                cur = ch
        return cur

    # ostinato: (start, end, step in eighths, level, octave shift)
    ost = [(T["endukante"], T["supermoon"] - 0.2, 2, 0.45, 0), (T["entha"] + 0.1, silent[0], 1, 0.55, 0),
           (T["inta"], T["ippudu"] - 0.15, 1, 0.45, 12), (T["ippudu"], T["kannu"] - 0.1, 1, 0.35, 0),
           (T["kannu"], T["mayam2"] - 0.15, 2, 0.4, 0), (T["aa_pedda"], T["ec"] + 1.2, 1, 0.38, 0)]
    for a, b, step, lv, sh in ost:
        k, t = 0, a
        while t < b:
            notes = ARP[chord_at(t + 0.01)]
            m = notes[k % len(notes)] + sh
            ramp = 0.6 + 0.4 * min(1.0, (t - a) / 2.5)
            accent = 1.0 if k % 4 == 0 else 0.75
            add(lead, pluck(m, 0.45), t, 0.34 * lv * ramp * accent, pan=0.35 if k % 2 else -0.35)
            k += step
            t = a + k * E8
    # bell motif (D F A G .. resolving to F)
    motif = [(0.0, 74), (0.36, 77), (0.72, 81), (1.25, 79)]
    for t_at, lv in ((T["pea"] + 0.1, 0.9), (T["nammatleda"] + 0.2, 0.5), (T["magic"] - 0.05, 0.7)):
        for dt, m in motif:
            add(lead, bell(m), t_at + dt, 0.24 * lv, pan=0.2)
    for dt, m in ((0.0, 74), (0.36, 77), (0.72, 81), (1.25, 79), (1.9, 77)):      # the close, resolving
        add(lead, bell(m, 3.5), T["ec"] + 0.15 + dt, 0.22, pan=0.1)
    add(lead, bell(65, 4.0, 0.6), T["ec"] + 0.15, 0.10)
    # shimmer runs on the reveals
    for t_at in (T["supermoon"] - 0.1, T["mayam2"], T["bright30"]):
        for k, m in enumerate([81, 86, 89, 93, 98]):
            add(lead, bell(m, 1.6, 0.4), t_at + 0.05 + k * 0.06, 0.05, pan=-0.6 + k * 0.3)
    # heartbeat drums for the suspense, a soft pulse under the facts
    for a, b in ((T["endukante"] + 0.4, T["supermoon"] - 0.3), (T["kannu"], T["mayam2"] - 0.2)):
        t = a
        while t < b:
            add(drums, thump(0.55, 62), t, 0.32)
            add(drums, thump(0.35, 58), t + 0.22, 0.32)
            t += 4 * E8
    t = T["entha"] + 0.1
    while t < silent[0] - 0.1:
        add(drums, thump(0.4, 55), t, 0.28)
        t += 4 * E8
    # risers and hits
    for a, b in ((T["supermoon"] - 1.6, T["supermoon"] - 0.1), (T["bright30"] + 1.2, silent[0]),
                 (T["addam"] - 0.3, T["mayam2"] - 0.1), (T["y2028"] - 1.2, T["ippudu"] - 0.1)):
        add(lead, riser(b - a), a, 0.22)
    for t_at, g_ in ((T["supermoon"] - 0.1, 0.9), (T["mayam2"] - 0.1, 0.8), (T["ec"], 0.5)):
        add(drums, hit(), t_at, 0.3 * g_)

    dry = pads + lead * 1.0 + drums
    gate = np.ones(n, np.float32)                       # the silence on "Miss అయితే?"
    i0, i1 = int(silent[0] * SR), int(silent[1] * SR)
    f = int(0.04 * SR)
    gate[i0:i0 + f] = np.linspace(1, 0, f)
    gate[i0 + f:i1] = 0
    gate[i1:i1 + f] = np.linspace(0, 1, f)
    dry *= gate[:, None]
    ir = reverb_ir()
    wet = np.stack([signal.fftconvolve(dry[:, ch] + 0.3 * dry[:, 1 - ch], ir[:, ch])[:n] for ch in range(2)], 1)
    wg = np.ones(n, np.float32)                         # let the tail ring briefly, then true silence
    tail = int(0.45 * SR)
    wg[i0:i0 + tail] = np.linspace(1, 0, tail) ** 2
    wg[i0 + tail:i1] = 0
    out = dry * 0.78 + wet.astype(np.float32) * 0.42 * wg[:, None]
    out = out + np.stack([highpass(out[:, ch], 2500) for ch in range(2)], 1) * 0.6   # a little air
    fo = int(1.4 * SR)                                  # fade at the very end
    j = int(total * SR)
    out[j - fo:j] *= np.linspace(1, 0, fo)[:, None]
    out[j:] = 0
    out = out[: int(total * SR)]
    pk = np.abs(out).max() + 1e-9
    return (out / pk * 0.9).astype(np.float32)


if __name__ == "__main__":
    import sys
    import wave
    from pathlib import Path
    here = Path(__file__).resolve().parent
    sys.path.insert(0, str(here))
    sys.path.insert(0, str(here.parents[1] / "tools"))
    sys.argv = sys.argv[:1]
    import render as r
    cues = dict(r.T)
    cues.update(ec=r.EC_START, total=r.OUT_TOTAL)
    x = score(cues, r.OUT_TOTAL)
    p = r.TMP / "score_preview.wav"
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(p, x.shape)
