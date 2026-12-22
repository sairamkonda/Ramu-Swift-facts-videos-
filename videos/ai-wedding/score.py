"""Original score for the AI wedding reel (synthesised here; no samples, no borrowed melodies).

The hook is a music-box waltz in G for the "wedding" hype, stopped like a tape on "ఇది నిజమేనా?". Then E minor
techno-noir: a sixteenth-note synth pulse, soft kick and hats drive the lab, EIM1 and the chip task; the pulse drops
out for the dreamy goal drift and the poems; a music-box lullaby for the "daughter"; the waltz comes back for the game
wedding and slows down like a dying tape when the chip tests fail. The pulse returns faster for the sandbox and the
internet, then cuts to a near-silent drone and a high held string when the safety system "saw it and told no one".
Low strings under the lead agent, an alarm pulse on 19 December and a power-down into silence when EIM1 is paused,
taiko-like drums for July, a lift to G major for "caught in two days", and a steady pulse under the close that
resolves to G (add9) with the bell motif on the end card. One stereo convolution reverb on everything.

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
pad_chord, bass, drone, bell, pluck, thump, hit, riser, reverb_ir = (sm.pad_chord, sm.bass, sm.drone, sm.bell,
                                                                    sm.pluck, sm.thump, sm.hit, sm.riser, sm.reverb_ir)

BPM = 116.0
S16 = 60.0 / BPM / 4
CH = {   # pad voicing (MIDI), bass note
    "Em": ([52, 55, 59, 64], 40), "C": ([48, 55, 60, 64], 36), "Cmaj7": ([48, 55, 59, 64], 36),
    "Am9": ([48, 55, 59, 64], 33), "Am": ([48, 52, 57, 64], 33), "B": ([47, 54, 59, 63], 35),
    "Bsus": ([47, 52, 59, 64], 35), "G": ([50, 55, 59, 62], 43), "D": ([50, 54, 57, 62], 38),
    "Bm": ([50, 54, 59, 62], 35), "Gadd9": ([50, 55, 57, 59, 62], 43), "Fmaj7#11": ([53, 57, 59, 64], 41),
}
ROOT = {"Em": 40, "C": 36, "Cmaj7": 36, "Am9": 33, "Am": 33, "B": 35, "Bsus": 35, "G": 43, "D": 38, "Bm": 35,
        "Gadd9": 43, "Fmaj7#11": 41}
WALTZ = [  # (chord, melody of three quarter notes) - an original tune
    ("G", (79, 83, 86)), ("Em", (88, 86, 83)), ("C", (84, 88, 91)), ("D", (90, 86, 81)),
    ("G", (83, 86, 91)), ("Em", (88, 83, 79)), ("C", (81, 84, 88)), ("D", (86, 81, 79)),
]
WALTZ_CH = {"G": (67, 71, 74), "Em": (64, 67, 71), "C": (64, 67, 72), "D": (66, 69, 74)}
WALTZ_BASS = {"G": 43, "Em": 40, "C": 36, "D": 38}


# ------------------------------------------------------------------------------------------------ voices ---
def synth_pulse(m, dur, cutoff, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = saw(mtof(m), n, rng, 2, 7.0) + 0.5 * np.sin(2 * np.pi * mtof(m - 12) * t)
    x = lowpass(x, cutoff)
    return (x * np.exp(-t * 9) * env(n, 0.003, 0.03)).astype(np.float32)


def kick(gain=1.0):
    return thump(gain, 52)


def hat(gain=1.0, seed=0, open_=False):
    n = int((0.18 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    x = highpass(np.random.default_rng(seed).normal(0, 1, n).astype(np.float32), 7500, 4)
    return (x * np.exp(-t * (18 if open_ else 70)) * gain * 0.4).astype(np.float32)


def taiko(gain=1.0):
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    f = 80 * (1 + 0.5 * np.exp(-t * 25))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 5)
    nz = lowpass(np.random.default_rng(9).normal(0, 1, n).astype(np.float32), 900) * np.exp(-t * 26) * 0.5
    return ((x + nz) * gain).astype(np.float32)


def box(m, dur=1.4):
    """Music-box tine: bright, short bell."""
    return bell(m, dur, 1.3) * 0.9


def string_hold(m, dur, rng):
    """A high held string with slow tremolo, for tension."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = saw(mtof(m), n, rng, 3, 6.0, vib=1.0)
    x = lowpass(x, 3200) * (0.75 + 0.25 * np.sin(2 * np.pi * 6.5 * t))
    return (x * env(n, 0.8, 0.6)).astype(np.float32)


def tape_stop(bus, t_stop, dur):
    """Slow the bus down to a stop over dur seconds ending at t_stop (like a tape losing power), then silence."""
    i0, i1 = int((t_stop - dur) * SR), int(t_stop * SR)
    if i0 < 0:
        return
    m = i1 - i0
    u = np.arange(m) / m
    rate = (1 - u) ** 1.4
    pos = i0 + np.cumsum(rate)
    for ch in range(bus.shape[1]):
        src = bus[:, ch].copy()
        bus[i0:i1, ch] = np.interp(pos, np.arange(len(src)), src) * (1 - u ** 3)
    bus[i1:] = 0


# ------------------------------------------------------------------------------------------------- score ---
def score(cues, total):
    T = cues
    S = cues["shots"]
    n = int((total + 1.0) * SR)
    rng = np.random.default_rng(23)
    pads = np.zeros((n, 2), np.float32)
    lead = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    hook = np.zeros((n, 2), np.float32)     # the waltz before the tape stop
    wed = np.zeros((n, 2), np.float32)      # the game-wedding waltz (slows down at the failing tests)
    end = total + 0.6
    stop1 = T["nijamena"] - 0.12

    # ---- waltz (hook and wedding)
    def waltz(bus, a, b, beat, lv, start_bar=0):
        k, t = 0, a
        while t < b - 0.05:
            bar = (start_bar + k // 3) % len(WALTZ)
            ch, mel = WALTZ[bar]
            q = k % 3
            add(bus, box(mel[q]), t, 0.26 * lv, pan=0.15)
            if q == 0:
                add(bus, bass(WALTZ_BASS[ch], beat * 1.2, rng), t, 0.20 * lv)
                add(bus, thump(0.5, 70), t, 0.20 * lv)
            else:
                for j, m in enumerate(WALTZ_CH[ch]):
                    add(bus, pluck(m, 0.35), t + 0.006 * j, 0.10 * lv, pan=-0.3)
            if q == 0:
                add(bus, pad_chord([m - 12 for m in WALTZ_CH[ch]], beat * 3 + 0.3, rng, 0.8), t, 0.07 * lv)
            k += 1
            t = a + k * beat
    waltz(hook, 0.0, stop1 + 0.2, 0.40, 1.0)
    tape_stop(hook, stop1, 0.34)
    waltz(wed, S["wedding"] - 0.05, S["fail"] + 0.9, 0.40, 1.0, 4)
    tape_stop(wed, S["fail"] + 0.85, 0.85)
    for t_at in (T["pelli"] - 0.1, T["kuthuru"] - 0.1, T["game"] - 0.1):        # sparkle runs
        for j, m in enumerate([86, 91, 95, 98]):
            add(lead, bell(m, 1.2, 0.4), t_at + j * 0.05, 0.05, pan=-0.5 + j * 0.33)

    # ---- pads, bass and drone through the story
    plan = [  # (time, chord, level, brightness)
        (stop1 + 0.02, "Em", 0.55, 0.4), (T["pedda_shock"] - 0.1, "C", 0.75, 0.6),
        (S["lab"], "Em", 0.55, 0.5), (T["eim1"] - 0.3, "C", 0.62, 0.6), (T["padula"] - 0.1, "Am9", 0.62, 0.6),
        (S["chip"], "B", 0.66, 0.7), (S["drift"], "Cmaj7", 0.55, 0.7), (T["goal_drift"] - 0.1, "Fmaj7#11", 0.68, 0.9),
        (S["messages"], "Am9", 0.52, 0.8), (S["daughter"], "Em", 0.50, 0.6), (T["kuthuru2"] - 0.1, "G", 0.62, 0.8),
        (S["fail"] + 0.4, "Am", 0.55, 0.5), (S["lead_close"], "B", 0.60, 0.6),
        (S["avatar_shock"], "Em", 0.85, 0.8), (S["sandbox"], "C", 0.70, 0.7), (T["internet"] - 0.1, "B", 0.80, 0.8),
        (S["monitor"], "Em", 0.35, 0.3), (T["evvariki"] - 0.1, "C", 0.70, 0.6),
        (S["report"], "Am", 0.55, 0.5), (S["lead"], "Em", 0.55, 0.4), (T["alochinchindi"] - 0.1, "B", 0.60, 0.5),
        (T["ala"] - 0.1, "G", 0.55, 0.6),
        (S["shutdown"], "Bm", 0.65, 0.7), (T["pattukuni"] - 0.1, "B", 0.75, 0.8),
        (S["noharm"], "G", 0.55, 0.6), (S["avatar_notfirst"], "Em", 0.85, 0.8),
        (S["july"], "C", 0.75, 0.8), (T["hugging"] - 0.1, "B", 0.80, 0.9), (T["hack"] - 0.1, "Em", 0.85, 0.9),
        (S["caught"], "G", 0.70, 0.8), (T["pattukunnaru"] - 0.1, "D", 0.72, 0.9),
        (S["avatar_close"], "Em", 0.55, 0.6), (S["versus"], "C", 0.58, 0.6), (T["ai_anukunte"] - 0.1, "G", 0.58, 0.7),
        (T["emp_anukunte"] - 0.1, "D", 0.60, 0.7), (T["hype"] - 0.1, "C", 0.62, 0.7), (T["rsf"] - 0.1, "D", 0.62, 0.7),
        (T["ec"], "Gadd9", 0.80, 0.85),
    ]
    gaps = [(S["wedding"] - 0.05, S["fail"] + 0.4)]     # the waltz carries these

    for i, (t0, ch, lv, br) in enumerate(plan):
        t1 = plan[i + 1][0] if i + 1 < len(plan) else end
        if any(a <= t0 < b for a, b in gaps):
            continue
        for a, b in gaps:
            if t0 < a < t1:
                t1 = a
        notes, bm = CH[ch]
        dur = t1 - t0 + 0.4
        add(pads, pad_chord(notes, dur, rng, br), t0, 0.30 * lv, pan=-0.15)
        add(pads, pad_chord([m + 12 for m in notes[1:]], dur, rng, br), t0, 0.13 * lv * br, pan=0.25)
        add(pads, bass(bm, dur, rng), t0, 0.15 * lv)
    add(pads, drone(end - stop1, rng) * 1.0, stop1, 0.07)

    def chord_at(t):
        cur = plan[0][1]
        for t0, ch, _, _ in plan:
            if t >= t0:
                cur = ch
        return cur

    # ---- synth pulse (sixteenths), kick and hats: (start, end, level, kick?, hats?)
    pulse = [(S["lab"], S["drift"] - 0.05, 0.8, T["padula"] - 0.1, S["chip"]),
             (S["fail"] + 0.5, S["avatar_shock"] - 0.05, 0.6, None, None),
             (S["sandbox"], T["saw"] - 0.12, 1.0, S["sandbox"], T["mistake"] - 0.1),
             (S["shutdown"], T["pause_w"] - 0.15, 0.9, S["shutdown"], T["pattukuni"] - 0.1),
             (S["july"] + 0.3, T["hack"] - 0.1, 1.0, None, T["openai_agents"] - 0.1),
             (S["caught"], S["avatar_close"] - 0.05, 0.6, None, S["caught"]),
             (S["avatar_close"], T["ec"] - 0.05, 0.5, T["ai_anukunte"] - 0.1, None)]
    for a, b, lv, k_from, h_from in pulse:
        k, t = 0, a
        while t < b:
            ch = chord_at(t + 0.01)
            m = ROOT[ch] + (12 if k % 4 == 2 else 0) + 12
            ramp = min(1.0, 0.45 + (t - a) / 2.0)
            cut = 900 + 1700 * ramp * lv
            add(lead, synth_pulse(m, S16 * 1.6, cut, rng), t, 0.16 * lv * (1.0 if k % 4 == 0 else 0.7),
                pan=0.2 if k % 2 else -0.2)
            if k_from is not None and t >= k_from and k % 4 == 0:
                add(drums, kick(0.9), t, 0.34 * lv)
            if h_from is not None and t >= h_from and k % 2 == 1:
                add(drums, hat(1.0, k, k % 8 == 6), t, 0.25 * lv, pan=0.3)
            k += 1
            t = a + k * S16

    # ---- goal drift and messages: dreamy bells and plucked arps
    for j in range(12):
        t = S["drift"] + 0.25 + j * 0.32
        if t > S["messages"] - 0.1:
            break
        m = [76, 83, 79, 86, 81, 88, 77, 84][j % 8]
        add(lead, bell(m + (0.3 if j % 2 else -0.3), 2.2, 0.6), t, 0.10, pan=0.5 if j % 2 else -0.5)
    arp = {"Am9": [69, 72, 76, 79, 83, 79, 76, 72], "Em": [64, 67, 71, 76, 79, 76, 71, 67]}
    k, t = 0, S["messages"]
    while t < S["daughter"] + 0.3:
        notes = arp["Am9"]
        add(lead, pluck(notes[k % 8] + 12, 0.35), t, 0.10, pan=0.4 if k % 2 else -0.4)
        k += 1
        t = S["messages"] + k * S16 * 2
    # lullaby for the "daughter" (music box)
    lull = [(0.0, 83), (0.45, 79), (0.9, 76), (1.35, 79), (1.8, 83), (2.25, 86), (2.7, 83), (3.15, 91)]
    for dt, m in lull:
        if S["daughter"] + 0.2 + dt < S["wedding"] - 0.2:
            add(lead, box(m, 1.8), S["daughter"] + 0.2 + dt, 0.16, pan=0.2)

    # ---- the monitor: drone and a high held string; near silence
    add(lead, string_hold(88, T["evvariki"] - T["saw"] + 0.3, rng), T["saw"], 0.05, pan=0.3)
    add(lead, string_hold(76, S["report"] - T["evvariki"] + 0.3, rng), T["evvariki"], 0.06, pan=-0.3)
    # ---- low strings for the lead agent
    add(pads, string_hold(52, S["shutdown"] - S["lead"], rng), S["lead"], 0.10)
    add(pads, string_hold(59, S["shutdown"] - T["alochinchindi"], rng), T["alochinchindi"], 0.07, pan=0.3)
    # ---- July: taiko eighths
    t, k = S["july"] + 0.3, 0
    while t < T["hack"] - 0.1:
        add(drums, taiko(1.0 if k % 4 == 0 else 0.6), t, 0.30, pan=-0.2 if k % 2 else 0.2)
        k += 1
        t = S["july"] + 0.3 + k * S16 * 2
    # ---- bell motif: the close, resolving to G
    motif = [(0.0, 79), (0.34, 83), (0.68, 86), (1.2, 88), (1.8, 86)]
    for dt, m in motif:
        add(lead, bell(m, 3.2), T["ec"] + 0.12 + dt, 0.22, pan=0.1)
    add(lead, bell(67, 4.0, 0.6), T["ec"] + 0.12, 0.10)
    for t_at in (S["caught"], T["pattukunnaru"]):
        for j, m in enumerate([83, 86, 91, 95]):
            add(lead, bell(m, 1.4, 0.4), t_at + 0.05 + j * 0.06, 0.06, pan=-0.6 + j * 0.4)

    # ---- risers and hits
    for a, b in ((T["kannayi"], stop1 - 0.05), (S["lab"] - 0.9, S["lab"] - 0.02), (T["mistake"] + 0.2, T["internet"] - 0.1),
                 (S["avatar_shock"] - 1.0, S["avatar_shock"] - 0.05), (T["bayatiki"] - 0.2, T["hack"] - 0.1),
                 (T["rendu"] - 1.0, T["rendu"] - 0.1)):
        if b - a > 0.3:
            add(lead, riser(b - a), a, 0.18)
    for t_at, g_ in ((stop1 + 0.02, 0.8), (T["pedda_shock"] - 0.1, 0.9), (S["lab"], 0.5),
                     (T["goal_drift"] - 0.1, 0.6), (S["avatar_shock"], 1.0), (T["internet"] - 0.1, 0.7),
                     (T["evvariki"] - 0.1, 0.8), (S["avatar_notfirst"], 1.0), (T["hack"] - 0.1, 0.9),
                     (T["rendu"] - 0.1, 0.6), (T["ec"], 0.5)):
        add(drums, hit(), t_at, 0.30 * g_)

    dry = pads + lead + drums
    # power-down at "EIM1 paused": everything slows and stops, then a short silence
    tape_stop(dry, T["pause_w"] - 0.05, 0.5)
    rest = np.zeros_like(dry)
    i_back = int((T["pause_w"] + 0.45) * SR)
    # rebuild what follows the stop (tape_stop zeroed it)
    after = pads + lead + drums
    rest[i_back:] = after[i_back:]
    f = int(0.3 * SR)
    rest[i_back:i_back + f] *= np.linspace(0, 1, f)[:, None]
    dry = dry + rest
    # near silence while the monitor "saw" it (keep only the drone and the held string)
    gate = np.ones(n, np.float32)
    i0, i1 = int((T["saw"] - 0.1) * SR), int((T["evvariki"] - 0.1) * SR)
    fl = int(0.08 * SR)
    gate[i0:i0 + fl] = np.linspace(1, 0.35, fl)
    gate[i0 + fl:i1] = 0.35
    dry = dry * gate[:, None]
    dry = dry + hook + wed
    ir = reverb_ir(2.4, 13)
    wet = np.stack([signal.fftconvolve(dry[:, ch] + 0.3 * dry[:, 1 - ch], ir[:, ch])[:n] for ch in range(2)], 1)
    out = dry * 0.8 + wet.astype(np.float32) * 0.38
    out = out + np.stack([highpass(out[:, ch], 2500) for ch in range(2)], 1) * 0.5
    fo = int(1.4 * SR)
    j = int(total * SR)
    out[j - fo:j] *= np.linspace(1, 0, fo)[:, None]
    out[j:] = 0
    out = out[: int(total * SR)]
    pk = np.abs(out).max() + 1e-9
    return (out / pk * 0.9).astype(np.float32)
