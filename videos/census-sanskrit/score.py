"""Original score for the census / Sanskrit reel (synthesised here; no samples, no borrowed melodies).

D minor with a heritage colour, 92 BPM. Under everything, a tanpura-like drone (Pa, Sa, Sa, low Sa on D, with the
buzzing shimmer of its harmonics). The hook is drone and a soft pad; a temple bell rings as the words turn into
Sanskrit. The house front (02 Lead) and the study room (03 Body 1) add a gentle frame-drum pulse, a low bass and a
veena-like pluck figure (Dm Bb F C). The open loop "ఎక్కడ రాయాలి?" strips back to one questioning bell. The tablet
(05 Body 2) brings the pulse back lighter, with a bright bell as "సంస్కృతం" is typed. A riser leads into the twist
(06) and a low hit lands on it; Body 3 starts dark (drone, heartbeat, a minor pad) for the 2011 number, then swells
as the diyas light (Bb F C, up to D major on "అసలు బలం"). The CTA keeps a light pulse; the end card resolves to
D add9 with bells. One stereo reverb on everything.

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
SR, add, lowpass, highpass, env, mtof = sm.SR, sm.add, sm.lowpass, sm.highpass, sm.env, sm.mtof
pad_chord, bass, bell, thump, hit, riser, reverb_ir = (sm.pad_chord, sm.bass, sm.bell, sm.thump, sm.hit, sm.riser,
                                                       sm.reverb_ir)

BPM = 92.0
BEAT = 60.0 / BPM
E8 = BEAT / 2
BAR = BEAT * 4
CH = {   # (pad notes, bass note)
    "Dm": ([50, 57, 62, 65], 38), "Bb": ([50, 53, 58, 62], 34), "F": ([48, 53, 57, 60], 41),
    "C": ([48, 52, 55, 60], 36), "Gm": ([50, 55, 58, 62], 43), "A": ([49, 52, 57, 64], 45),
    "Asus": ([50, 52, 57, 64], 45), "D": ([50, 54, 57, 62], 38), "Dadd9": ([50, 57, 62, 64, 66, 69], 38),
}
FIG = {  # veena-like pluck figures, eighth notes
    "Dm": [62, 65, 69, 65, 74, 69, 65, 69], "Bb": [62, 65, 70, 65, 74, 70, 65, 70],
    "F": [60, 65, 69, 65, 72, 69, 65, 69], "C": [60, 64, 67, 64, 72, 67, 64, 67],
    "Gm": [62, 67, 70, 67, 74, 70, 67, 70], "D": [62, 66, 69, 66, 74, 69, 66, 69],
}


def noise(n, seed):
    return np.random.default_rng(seed).normal(0, 1, n).astype(np.float32)


def tanpura(m, dur=3.2, seed=1):
    """A drone string: many harmonics, the upper ones swelling after the pluck (the jawari buzz)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    rng = np.random.default_rng(seed + m)
    x = np.zeros(n, np.float32)
    for k in range(1, 18):
        if f * k > 9000:
            break
        rise = 0.05 + 0.04 * k
        amp = 1.0 / k ** 0.9
        e = (1 - np.exp(-t / rise)) * np.exp(-t / (2.6 - 0.08 * k))
        x += (amp * e * np.sin(2 * np.pi * f * k * t * (1 + rng.uniform(-3, 3) * 1e-4) + rng.uniform(0, 6))).astype(
            np.float32)
    x[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    return lowpass(x, 5200) * 0.16


def veena(m, dur=0.9):
    """A plucked string with a slight pitch bend into the note (a gamaka)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m) * (1 - 0.012 * np.exp(-t * 18))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.zeros(n, np.float32)
    for k in range(1, 8):
        x += (np.sin(ph * k) / k ** 1.2 * np.exp(-t * (3.5 + 3.0 * k))).astype(np.float32)
    x[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    return x * 0.45


def temple_bell(m, dur=3.0):
    """A brass bell: a hum, a strike tone and inharmonic partials that beat against each other."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.zeros(n, np.float32)
    for ratio, amp, dec in ((0.5, 0.35, 2.2), (1.0, 1.0, 1.5), (1.19, 0.5, 1.0), (1.5, 0.35, 0.9), (2.0, 0.4, 0.7),
                            (2.52, 0.25, 0.45), (3.01, 0.15, 0.3)):
        x += (amp * np.sin(2 * np.pi * f * ratio * t) * (1 + 0.2 * np.sin(2 * np.pi * 3.1 * t * ratio)) *
              np.exp(-t / dec)).astype(np.float32)
    x[: int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    return x * 0.3


def frame_drum(gain=1.0, high=False, seed=6):
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    f = (190 if high else 105) * (1 + 0.45 * np.exp(-t * 35))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * (20 if high else 12))
    x += highpass(lowpass(noise(n, seed), 2600), 500) * np.exp(-t * 50) * (0.5 if high else 0.25)
    return (x * gain * 0.38).astype(np.float32)


def shaker(gain=1.0, seed=9):
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    x = highpass(noise(n, seed), 6000, 4) * np.sin(np.pi * t / t[-1]) ** 2
    return (x * gain * 0.08).astype(np.float32)


def score(cues, total):
    T = cues
    S = cues["shots"]
    n = int((total + 1.0) * SR)
    rng = np.random.default_rng(23)
    pads = np.zeros((n, 2), np.float32)
    lead = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    drone = np.zeros((n, 2), np.float32)
    end = total + 0.6
    ec = T["ec"]

    # ---- tanpura all the way (Pa, Sa', Sa', Sa), quieter while the count is dark, then full
    cyc = [(45, -0.3), (50, 0.2), (50, 0.3), (38, -0.1)]
    t, j = 0.0, 0
    while t < end - 1.0:
        m, pan = cyc[j % 4]
        lvl = 0.75 if S["count"] <= t < T["roju2"] else 1.0
        add(drone, tanpura(m, 3.2, j), t, lvl, pan)
        t += BEAT * (1.5 if j % 4 == 3 else 1.0)
        j += 1

    def pad(t0, t1, ch, lvl, bright=0.5, bassl=0.3):
        if t1 - t0 < 0.2:
            return
        notes, b = CH[ch]
        add(pads, pad_chord(notes, t1 - t0 + 0.6, rng, bright), t0, lvl)
        if bassl:
            add(pads, sm.bass(b, t1 - t0 + 0.4, rng), t0, bassl)

    def groove(t0, t1, chords, lvl=1.0, figure=True, drums_on=True):
        """Bars of chords from t0 to t1: pad, bass, pluck figure, frame drum (dha . ta dha . ta . .)."""
        bt, j = t0, 0
        while bt < t1 - 0.2:
            ch = chords[j % len(chords)]
            be = min(t1, bt + BAR)
            pad(bt, be, ch, 0.34 * lvl, 0.45, 0.26 * lvl)
            for q in range(8):
                tq = bt + q * E8
                if tq >= t1:
                    break
                if figure and ch in FIG:
                    add(lead, veena(FIG[ch][q], 0.9), tq, 0.2 * lvl, 0.35 * (-1) ** q)
                if drums_on:
                    if q in (0, 3):
                        add(drums, frame_drum(0.9 * lvl), tq, 1.0)
                    if q in (2, 5, 7):
                        add(drums, frame_drum(0.6 * lvl, high=True, seed=q), tq, 1.0)
                    add(drums, shaker(0.8 * lvl, q), tq, 1.0, 0.4 * (-1) ** q)
            bt += BAR
            j += 1

    # ---- 01 hook: drone and a soft Dm pad; a temple bell as the words turn Sanskrit
    pad(0.0, S["door"], "Dm", 0.3, 0.3, 0.2)
    add(lead, temple_bell(74, 3.0), T["skt0"] - 0.1, 0.45, 0.2)
    add(lead, bell(81, 2.0, 0.6), T["telusa"] - 0.1, 0.16, -0.4)

    # ---- 02 lead and 03 body 1: the pulse, bass and veena figures
    groove(S["door"], S["words"], ["Dm", "Bb", "C", "Dm"], 0.75, figure=False)
    groove(S["words"], S["loop"] - 0.05, ["Dm", "Bb", "F", "C"], 0.95)
    add(lead, bell(86, 2.4, 0.7), T["anni"] - 0.1, 0.22, 0.3)

    # ---- 04 open loop: strip back, one questioning bell over Gm
    pad(S["loop"], S["tablet"], "Gm", 0.3, 0.35, 0.22)
    add(lead, temple_bell(69, 2.6), S["loop"] + 0.05, 0.3, -0.2)
    add(lead, bell(76, 1.8, 0.6), T["l4"] + 0.75, 0.18, 0.3)

    # ---- 05 body 2: lighter pulse; a bright bell as సంస్కృతం is typed
    groove(S["tablet"], S["twist"] - 0.9, ["F", "C", "Dm", "Bb"], 0.7)
    add(lead, bell(81, 2.2, 0.7), T["telugu"] - 0.05, 0.18, -0.3)
    add(lead, bell(86, 2.6, 0.9), T["sanskritam"] - 0.02, 0.26, 0.3)
    add(lead, bell(93, 2.2, 0.9), T["sanskritam"] + 0.15, 0.14, -0.3)

    # ---- 06 twist: riser in, a low hit, tension on A
    add(lead, riser(1.6), S["twist"] - 1.6, 0.5)
    add(drums, hit(3.0), S["twist"], 0.55)
    add(drums, thump(0.9, 55), S["twist"], 0.6)
    pad(S["twist"], S["count"], "Asus", 0.36, 0.4, 0.3)

    # ---- 07 body 3: dark for the 2011 number (heartbeat, minor pad), then the diyas swell to D major
    dark_end = T["roju2"] - 0.15
    pad(S["count"], dark_end, "Dm", 0.28, 0.25, 0.3)
    bt = S["count"] + 0.2
    while bt < dark_end - 0.3:
        add(drums, thump(0.55, 62), bt, 0.55)
        add(drums, thump(0.35, 62), bt + 0.24, 0.55)
        bt += BEAT * 1.5
    add(drums, hit(2.6), T["lakh"] - 0.1, 0.45)
    add(lead, riser(1.0), dark_end - 1.0, 0.25)
    rise = [("Bb", T["roju2"] - 0.1), ("F", T["roju2"] + 1.4), ("C", T["roju2"] + 2.6), ("D", T["balam"] - 0.1)]
    for k, (ch, t0) in enumerate(rise):
        t1 = rise[k + 1][1] if k + 1 < len(rise) else S["cta"]
        pad(t0, t1, ch, 0.34 + 0.06 * k, 0.5 + 0.15 * k, 0.3)
        q, tq = 0, t0
        while tq < t1 - 0.05:
            add(lead, veena(FIG[ch][q % 8], 0.9), tq, 0.14 + 0.03 * k, 0.35 * (-1) ** q)
            q += 1
            tq += E8
    for j, m in enumerate((74, 78, 81, 86)):
        add(lead, bell(m, 2.4, 0.8), T["balam"] - 0.08 + 0.09 * j, 0.2, 0.3 * (j - 1.5))
    add(drums, hit(2.6), T["balam"] - 0.1, 0.4)
    add(lead, temple_bell(62, 3.2), T["balam"] - 0.1, 0.32)

    # ---- 08 CTA: a light pulse; the end card resolves to D add9 with bells
    groove(S["cta"], ec, ["Dm", "Bb", "F", "C"], 0.6)
    add(pads, pad_chord(CH["Dadd9"][0], end - ec + 0.5, rng, 0.7), ec, 0.4)
    add(pads, sm.bass(38, end - ec, rng), ec, 0.3)
    for j, m in enumerate((74, 78, 81, 86)):
        add(lead, bell(m, 2.6, 0.7), ec + 0.12 * j, 0.24, 0.3 * (j - 1.5))
    add(lead, temple_bell(74, 3.2), ec + 0.05, 0.35)

    dry = pads + lead + drums + drone * 0.8
    ir = reverb_ir(2.2, 19)
    wet = np.stack([signal.fftconvolve(dry[:, ch] + 0.3 * dry[:, 1 - ch], ir[:, ch])[:n] for ch in range(2)], 1)
    out = dry * 0.85 + wet.astype(np.float32) * 0.3
    fo = int(1.4 * SR)
    j = int(total * SR)
    out[j - fo:j] *= np.linspace(1, 0, fo)[:, None]
    out[j:] = 0
    out = out[: int(total * SR)]
    pk = np.abs(out).max() + 1e-9
    return (out / pk * 0.9).astype(np.float32)
