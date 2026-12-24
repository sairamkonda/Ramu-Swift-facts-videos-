"""Original score for the kallu reel (synthesised here; no samples, no borrowed melodies).

Telangana-folk colour in D (the major pentatonic D E F# A B): a tanpura-like drone, a bansuri-like flute, dappu
frame drums with a 3-3-2 groove, ghungroo shakers, a plucked bass and bells. Dawn opens on the drone and a flute call;
three dappu strokes land on the three names, the music stops for "తెలవదా?", and the groove starts with the tapper's
climb. The calendar runs on the full groove with a fill at every season; the winter (ఈత) drops to drone, bells and a
slow flute; the rain and the festival bring the drums back harder; the "interesting fact" stops the groove for a
heartbeat and a riser, lands with a hit on "పాతికేళ్లు", and the close plays the full groove and resolves to D on the
end card with the flute call and a bell. One stereo convolution reverb on everything.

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
pad_chord, bell, pluck, hit, riser, reverb_ir, thump = (sm.pad_chord, sm.bell, sm.pluck, sm.hit, sm.riser,
                                                         sm.reverb_ir, sm.thump)

BPM = 100.0
S16 = 60.0 / BPM / 4
BAR = 16 * S16


def bandpass(x, lo, hi, order=2):
    sos = signal.butter(order, [lo / (SR / 2), min(0.99, hi / (SR / 2))], "band", output="sos")
    return signal.sosfilt(sos, x).astype(np.float32)


# ------------------------------------------------------------------------------------------------ voices ---
def flute(m, dur, rng, scoop=True, vib=1.0):
    """Bansuri-like: soft sine with a little 2nd/3rd harmonic, delayed vibrato, breath noise, a scoop into the note."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f0 = mtof(m)
    bend = (1 - 0.025 * np.exp(-t * 22)) if scoop else 1.0
    vd = vib * 0.006 * np.clip((t - 0.18) / 0.3, 0, 1)
    f = f0 * bend * (1 + vd * np.sin(2 * np.pi * 5.4 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.18 * np.sin(2 * ph + 0.4) + 0.06 * np.sin(3 * ph)
    br = bandpass(rng.normal(0, 1, n).astype(np.float32), f0 * 1.2, f0 * 3.5) * 0.10
    a = env(n, 0.05, min(0.25, dur * 0.4))
    return ((x + br) * a).astype(np.float32)


def dappu(kind="bass", gain=1.0, seed=0):
    """Dappu (frame drum) strokes: 'bass' = the open dhan, 'slap' = the rim crack, 'ghost' = a soft tap."""
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    nz = rng.normal(0, 1, n).astype(np.float32)
    if kind == "bass":
        f = 105 * (1 + 0.6 * np.exp(-t * 40))
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)
        skin = bandpass(nz, 600, 2600) * np.exp(-t * 55) * 0.55
        x = body + skin
    elif kind == "slap":
        f = 230 * (1 + 0.3 * np.exp(-t * 60))
        body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 28) * 0.5
        crack = bandpass(nz, 1500, 6500) * np.exp(-t * 70)
        x = body + crack
    else:
        x = bandpass(nz, 900, 4000) * np.exp(-t * 90) * 0.35
    return (x * gain).astype(np.float32)


def ghungroo(gain=1.0, seed=0, long=False):
    """Ankle-bell shaker: a burst of bright noise with a few metallic partials."""
    n = int((0.22 if long else 0.08) * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    x = highpass(rng.normal(0, 1, n).astype(np.float32), 6000, 3) * 0.5
    for fr in rng.uniform(5200, 9000, 4):
        x += 0.12 * np.sin(2 * np.pi * fr * t + rng.uniform(0, 6))
    return (x * np.exp(-t * (18 if long else 55)) * gain).astype(np.float32)


def tanpura(dur, rng, root=50):
    """A tanpura-like drone: Pa Sa Sa Sa plucks (A, D, D, low D) every 0.6 s, buzzy and ringing."""
    n = int(dur * SR)
    out = np.zeros(n, np.float32)
    notes = [root - 5, root, root, root - 12]
    k, t = 0, 0.0
    while t < dur:
        m = notes[k % 4]
        ln = min(3.2, dur - t + 0.5)
        nn = int(ln * SR)
        tt = np.arange(nn) / SR
        f = mtof(m)
        x = np.zeros(nn, np.float32)
        for h in range(1, 12):
            amp = (1 / h ** 0.9) * (1 + 0.6 * np.sin(2 * np.pi * (0.7 + h * 0.13) * tt))   # jawari shimmer
            x += (amp * np.sin(2 * np.pi * f * h * tt + rng.uniform(0, 6))).astype(np.float32)
        x *= np.exp(-tt * 0.9) * 0.08
        i = int(t * SR)
        m_ = min(nn, n - i)
        if m_ > 0:
            out[i:i + m_] += x[:m_]
        k += 1
        t += 0.6
    return lowpass(out * env(n, 1.0, 1.5), 4500)


def pbass(m, dur=0.4):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) * np.exp(-t * 10)
    return (x * np.exp(-t * 5) * env(n, 0.004, 0.05)).astype(np.float32)


def heartbeat(gain=1.0):
    return thump(gain, 55)


# ---------------------------------------------------------------------------------------------- material ---
D4, E4, Fs4, G4, A4, B4 = 62, 64, 66, 67, 69, 71
D5, E5, Fs5, G5, A5, B5, D6 = 74, 76, 78, 79, 81, 83, 86
CALL = [(D5, 0.5), (E5, 0.25), (Fs5, 0.25), (A5, 1.0), (Fs5, 0.5), (E5, 0.5), (D5, 1.5)]   # in beats
TUNE = [   # an original 8-bar folk tune (16ths: note, length in 16ths)
    [(A4, 2), (D5, 2), (E5, 2), (Fs5, 4), (E5, 2), (D5, 4)],
    [(E5, 4), (D5, 2), (B4, 2), (A4, 8)],
    [(A4, 2), (D5, 2), (E5, 2), (Fs5, 2), (A5, 2), (Fs5, 2), (E5, 4)],
    [(D5, 12), (None, 4)],
    [(Fs5, 2), (A5, 2), (B5, 4), (A5, 2), (Fs5, 2), (E5, 4)],
    [(D5, 2), (E5, 2), (Fs5, 4), (E5, 4), (D5, 4)],
    [(B4, 2), (D5, 2), (E5, 4), (Fs5, 2), (E5, 2), (D5, 2), (B4, 2)],
    [(A4, 4), (B4, 2), (D5, 10)],
]
CHORDS = ["D", "D", "G", "A", "D", "G", "Bm", "A"]
ROOTS = {"D": 38, "G": 43, "A": 45, "Bm": 47}
PADS = {"D": [62, 66, 69, 74], "G": [62, 67, 71, 74], "A": [61, 64, 69, 73], "Bm": [62, 66, 71, 74]}
GROOVE = {0: "bass", 2: "ghost", 3: "bass", 4: "slap", 6: "bass", 7: "ghost", 8: "slap", 10: "slap",
          11: "ghost", 12: "slap", 14: "slap", 15: "ghost"}
LIGHT = {0: "bass", 6: "bass", 8: "slap", 12: "slap", 14: "ghost"}


# ------------------------------------------------------------------------------------------------- score ---
def score(cues, total):
    T = cues
    n = int((total + 1.5) * SR)
    rng = np.random.default_rng(31)
    drone_b = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    mel = np.zeros((n, 2), np.float32)
    harm = np.zeros((n, 2), np.float32)
    fx = np.zeros((n, 2), np.float32)
    end = total + 0.8

    def groove(a, b, pattern=GROOVE, lv=1.0, shaker=True, bassline=True, chords=None):
        bar = int((a - T["grid0"]) // BAR) if a > T["grid0"] else 0
        t = T["grid0"] + bar * BAR
        while t < b:
            ch = (chords or CHORDS)[bar % len(chords or CHORDS)]
            for st in range(16):
                ts = t + st * S16
                if ts < a - 1e-3 or ts >= b:
                    continue
                kind = pattern.get(st)
                if kind:
                    gn = {"bass": 0.9, "slap": 0.55, "ghost": 0.35}[kind] * lv
                    add(drums, dappu(kind, gn, st + bar * 16), ts, 1.0, -0.15 if kind == "slap" else 0.05)
                if shaker:
                    acc = 0.55 if st % 4 == 2 else 0.3
                    add(drums, ghungroo(acc * lv, st + bar), ts, 0.5, 0.35)
                if bassline and st in (0, 6, 10):
                    m = ROOTS[ch] + (7 if st == 6 else 0)
                    add(harm, pbass(m, 0.5), ts, 0.55 * lv)
            bar += 1
            t += BAR

    def play_tune(a, b, lv=1.0, bars=None, start=0):
        bars = bars or TUNE
        t = T["grid0"] + max(0, int(np.ceil((a - T["grid0"]) / BAR - 1e-6))) * BAR
        k = start
        while t + 0.1 < b:
            pos = t
            for m, ln in bars[k % len(bars)]:
                d = ln * S16
                if m is not None and pos < b:
                    add(mel, flute(m, min(d * 1.05, b - pos + 0.2), rng), pos, 0.45 * lv, 0.1)
                pos += d
            k += 1
            t += BAR

    def pads(a, b, lv=0.5, chords=None):
        bar = int((a - T["grid0"]) // BAR) if a > T["grid0"] else 0
        t = max(a, T["grid0"] + bar * BAR)
        while t < b:
            nb = min(b, T["grid0"] + (bar + 1) * BAR)
            ch = (chords or CHORDS)[bar % len(chords or CHORDS)]
            if nb - t > 0.2:
                add(harm, pad_chord(PADS[ch], nb - t + 0.6, rng, 0.4), t, 0.10 * lv)
            bar += 1
            t = nb

    def call(t0, lv=1.0, beat=60 / BPM):
        t = t0
        for m, b in CALL:
            add(mel, flute(m, b * beat * 1.05, rng), t, 0.5 * lv, -0.1)
            t += b * beat

    def fill(t0, lv=1.0):
        for j in range(6):
            add(drums, dappu("slap" if j % 2 else "bass", (0.4 + 0.1 * j) * lv, 90 + j), t0 + j * S16 * 0.66)

    # ---- dawn: drone and the flute call
    add(drone_b, tanpura(T["l2"] + 0.8, rng), 0.0, 0.55)
    call(0.15, 0.9)
    for key, m in (("poddadu", 74), ("parupu", 78), ("pandu_tadu", 81)):
        add(drums, dappu("bass", 1.0, 3), T[key] - 0.03, 1.0)
        add(drums, ghungroo(0.6, 4, True), T[key] - 0.03, 0.6, 0.3)
        add(mel, bell(m, 1.6), T[key], 0.25)
    # "తెలవదా?": a beat of air, then a roll into "ఒక్క నిమిషంలో"
    for j in range(8):
        add(drums, dappu("ghost" if j < 6 else "slap", 0.3 + 0.08 * j, 40 + j), T["okka"] - 0.42 + j * 0.055)
    add(fx, riser(1.2), T["last"] - 1.0, 0.18)
    add(mel, bell(86, 2.0), T["fact1"], 0.22)
    add(mel, bell(81, 2.0), T["fact1"] + 0.18, 0.18)

    # ---- the climb and the stalk (light groove), neera
    groove(T["l2"], T["l3"], LIGHT, 0.8, True, True)
    pads(T["l2"], T["l4"], 0.45)
    add(drone_b, tanpura(T["l4"] - T["l2"] + 1.0, rng), T["l2"], 0.32)
    play_tune(T["gouda"], T["l3"], 0.7, start=0)
    # neera and yeast: bubbly plucks over a lighter beat
    groove(T["l3"], T["l4"] - 0.2, LIGHT, 0.65, True, True)
    t = T["l3"]
    k = 0
    while t < T["l4"] - 0.3:
        add(mel, pluck([D5, Fs5, A5, B5, A5, Fs5][k % 6] + (12 if t > T["kani3"] else 0), 0.35), t, 0.22,
            0.4 if k % 2 else -0.4)
        k += 1
        t += S16 * 2
    add(fx, hit(2.5), T["beer"] - 0.02, 0.35)

    # ---- the calendar: full groove, a fill at every season
    fill(T["l4"] - 6 * S16 * 0.66)
    groove(T["l4"], T["l7"] - 0.25, GROOVE, 1.0)
    pads(T["l4"], T["l7"] - 0.2, 0.6)
    add(drone_b, tanpura(T["l7"] - T["l4"] + 0.5, rng), T["l4"], 0.28)
    play_tune(T["l4"], T["l7"] - 0.3, 1.0, start=0)
    for key in ("l5", "l6"):
        fill(T[key] - 6 * S16 * 0.66, 0.9)
    add(mel, bell(86, 1.6), T["litres"], 0.2)
    add(mel, bell(D6 + 2, 1.6), T["munjalu"], 0.2)
    for j in range(3):
        add(drums, dappu("ghost", 0.5, 70 + j), T["kani6"] + 0.35 + j * 0.32)
    add(mel, bell(93, 1.8), T["chukka"] + 0.1, 0.2)

    # ---- winter: drone, bells, slow flute
    add(drone_b, tanpura(T["l8"] - T["l7"] + 0.8, rng, 50), T["l7"], 0.45)
    add(harm, pad_chord([62, 66, 69, 76], T["l8"] - T["l7"] + 0.8, rng, 0.2), T["l7"], 0.12)
    for j, m in enumerate((A5, Fs5, E5, D5, B4, D5)):
        add(mel, bell(m + 12, 2.2, 0.6), T["l7"] + 0.2 + j * 0.62, 0.16, 0.5 if j % 2 else -0.5)
    tt = T["eetha"]
    for m, b in ((A4, 1.0), (B4, 0.5), (D5, 1.5), (E5, 1.0), (D5, 2.0)):
        if tt < T["l8"] - 0.3:
            add(mel, flute(m, min(b * 0.6, T["l8"] - tt), rng, vib=1.4), tt, 0.38, 0.15)
        tt += b * 0.6

    # ---- rain and the festival: the drums come back harder
    fill(T["l8"] - 6 * S16 * 0.66, 1.1)
    groove(T["l8"], T["l9"] - 0.3, GROOVE, 1.1)
    pads(T["l8"], T["l9"] - 0.2, 0.5, ["Bm", "G", "A", "D"])
    play_tune(T["anduke"], T["l9"] - 0.3, 0.9, start=4)
    for j in range(8):
        add(drums, dappu("slap", 0.7, 80 + j), T["selavu"] + j * S16, 1.0, -0.2 + 0.05 * j)

    # ---- the interesting fact: stop, heartbeat, riser, hit
    a9 = T["l9"]
    add(drone_b, tanpura(T["l10"] - a9 + 0.6, rng, 45), a9, 0.35)
    for j in range(int((T["pathikellu"] - a9) / 0.62)):
        add(drums, heartbeat(0.55), a9 + 0.15 + j * 0.62, 1.0)
    add(fx, riser(T["pathikellu"] - a9 + 0.1), a9, 0.32)
    add(fx, hit(3.0), T["pathikellu"] - 0.02, 0.7)
    add(mel, bell(74, 2.6), T["pathikellu"], 0.3)
    add(mel, bell(81, 2.6), T["pathikellu"] + 0.02, 0.25)
    add(harm, pad_chord([50, 57, 62, 66, 69], T["l10"] - T["pathikellu"] + 0.6, rng, 0.5), T["pathikellu"], 0.16)
    tt = T["mee_ooru"]
    for m, b in ((D5, 0.5), (E5, 0.5), (Fs5, 0.5), (A5, 1.5)):
        add(mel, flute(m, b * 0.55, rng), tt, 0.4)
        tt += b * 0.55

    # ---- the close: full groove, resolve on the end card
    fill(T["l10"] - 6 * S16 * 0.66, 1.0)
    groove(T["l10"], T["ec"], GROOVE, 0.9)
    pads(T["l10"], T["ec"] + 0.2, 0.55)
    add(drone_b, tanpura(end - T["l10"], rng), T["l10"], 0.3)
    play_tune(T["l10"], T["ec"] - 0.2, 0.85, start=4)
    add(harm, pad_chord([50, 57, 62, 66, 69, 74], end - T["ec"] + 0.5, rng, 0.6), T["ec"], 0.22)
    add(harm, pbass(38, 2.5), T["ec"], 0.8)
    add(drums, dappu("bass", 1.0, 99), T["ec"], 1.0)
    add(drums, ghungroo(0.8, 98, True), T["ec"], 0.8)
    call(T["ec"] + 0.05, 0.8, beat=0.32)
    add(mel, bell(86, 3.0), T["ec"] + 0.02, 0.3)

    # ---- mix
    out = drone_b * 0.9 + drums * 0.85 + mel + harm + fx
    ir = reverb_ir(2.2, 11)
    wet = np.stack([signal.fftconvolve(out[:, ch], ir[:, ch])[:n] for ch in range(2)], 1).astype(np.float32)
    out = out + 0.22 * wet
    fo = int(1.2 * SR)
    j = int(total * SR)
    out[j - fo:j] *= np.linspace(1, 0, fo)[:, None]
    out[j:] = 0
    out = out[: int(total * SR)]
    pk = np.abs(out).max() + 1e-9
    return (out / pk * 0.9).astype(np.float32)
