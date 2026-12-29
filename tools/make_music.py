#!/usr/bin/env python3
"""Original background music and sound effects for reels, synthesised from scratch (no samples,
no copyright issues). Needs only numpy.

  python3 tools/make_music.py upbeat 80 out/music.wav        # mood, seconds, output
  python3 tools/make_music.py sfx out/sfx/                   # whoosh.wav, chime.wav, riser.wav

Moods:
  upbeat    bright pop progression, claps, 104 BPM (fun tech tips)
  awareness minor-key, steady pulse, 94 BPM (safety / government / scam topics)
  chill     soft lo-fi pad and pluck, 84 BPM (calm explainers)
  divine    temple mood: tanpura drone, bansuri-style flute in Mohanam, mridangam, manjira, 88 BPM
            (devotional topics; divine(seconds, plan) takes an energy plan [(t, level 0..3)])

Temple SFX for devotional reels: temple_bell, hand_bell, conch, gong.
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
RNG = np.random.default_rng(7)

MOODS = {
    #            BPM  progression (semitones above A2 = 110 Hz; chord tones)          drums
    "upbeat":   (104, [[3, 7, 10], [10, 14, 17], [0, 3, 7], [8, 12, 15]], "full"),     # C  G  Am F
    "awareness": (94, [[0, 3, 7], [8, 12, 15], [3, 7, 10], [10, 14, 17]], "pulse"),   # Am F  C  G
    "chill":     (84, [[3, 7, 10, 14], [0, 3, 7, 10], [8, 12, 15, 19], [10, 14, 17, 21]], "soft"),
}


def hz(semi, base=110.0):
    return base * 2 ** (semi / 12)


def env_ar(n, attack, release):
    e = np.ones(n)
    a, r = int(attack * SR), int(release * SR)
    if a:
        e[:a] = np.linspace(0, 1, a)
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def tone(freq, dur, harmonics=(1.0, 0.35, 0.12), detune=0.0):
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for k, amp in enumerate(harmonics, 1):
        for d in ((-detune, detune) if detune else (0.0,)):
            out += amp * np.sin(2 * np.pi * freq * k * (1 + d) * t + RNG.uniform(0, 6.28))
    return out


def smooth(x, k):
    """Cheap low-pass: moving average with a k-sample window."""
    if k <= 1:
        return x
    c = np.cumsum(np.concatenate([[0.0], x]))
    y = (c[k:] - c[:-k]) / k
    return np.concatenate([y, np.full(k - 1, y[-1])])


def kick():
    n = int(0.28 * SR)
    t = np.arange(n) / SR
    f = 45 + 85 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)


def hat():
    n = int(0.06 * SR)
    x = RNG.standard_normal(n)
    x = x - smooth(x, 6)
    return x * np.exp(-np.arange(n) / SR * 70) * 0.35


def clap():
    n = int(0.18 * SR)
    x = RNG.standard_normal(n)
    x = smooth(x, 3) - smooth(x, 40)
    return x * np.exp(-np.arange(n) / SR * 22) * 0.6


def place(buf, clip, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf):
        return
    j = min(len(buf), i + len(clip))
    buf[i:j] += gain * clip[: j - i]


def music(mood, seconds):
    bpm, prog, drums = MOODS[mood]
    beat = 60 / bpm
    bar = 4 * beat
    n = int(seconds * SR) + SR
    pad, arp, bass, drum = (np.zeros(n) for _ in range(4))
    pump = np.ones(n)
    bars = int(np.ceil(seconds / bar)) + 1
    for b in range(bars):
        t0 = b * bar
        chord = prog[b % len(prog)]
        # pad: warm detuned chord, one bar with overlap
        for s in chord:
            p = tone(hz(s + 12), bar + 0.6, harmonics=(1.0, 0.25, 0.08), detune=0.003)
            place(pad, p * env_ar(len(p), 0.35, 0.6), t0, 0.16)
        # bass: root on beats 1 and 3
        for q in (0, 2):
            bn = tone(hz(chord[0] - 12), beat * 1.8, harmonics=(1.0, 0.5, 0.15))
            bn *= np.exp(-np.arange(len(bn)) / SR * 2.2) * env_ar(len(bn), 0.01, 0.1)
            place(bass, bn, t0 + q * beat, 0.5)
        # arpeggio: 8th-note pluck through chord tones, up an octave
        if mood != "awareness" or b >= 2:
            pattern = [0, 1, 2, 1, 0, 2, 1, 2] if mood != "chill" else [0, 2, 1, 3, 2, 1, 0, 2]
            for k, idx in enumerate(pattern):
                s = chord[idx % len(chord)] + 24
                pl = tone(hz(s), 0.45, harmonics=(1.0, 0.3, 0.1))
                pl *= np.exp(-np.arange(len(pl)) / SR * (9 if mood != "chill" else 6))
                place(arp, pl, t0 + k * beat / 2, 0.11 if mood != "chill" else 0.09)
        # drums (start after a 1-bar intro)
        if b >= 1:
            for q in range(4):
                tb = t0 + q * beat
                if drums == "full":
                    place(drum, kick(), tb, 0.55)
                    if q in (1, 3):
                        place(drum, clap(), tb, 0.30)
                    place(drum, hat(), tb + beat / 2, 0.9)
                elif drums == "pulse":
                    if q in (0, 2):
                        place(drum, kick(), tb, 0.5)
                    place(drum, hat(), tb + beat / 2, 0.6)
                else:  # soft
                    if q == 0:
                        place(drum, kick(), tb, 0.35)
                    place(drum, hat(), tb + beat / 2, 0.45)
                # sidechain pump on the pad
                i = int(tb * SR)
                m = min(n - i, int(beat * SR))
                if m > 0:
                    pump[i:i + m] = np.minimum(pump[i:i + m], 1 - 0.35 * np.exp(-np.arange(m) / SR / 0.12))
    mix = pad * pump + arp + bass + drum
    mix = mix[: int(seconds * SR)]
    mix *= env_ar(len(mix), 1.2, 2.5)
    mix = np.tanh(mix * 1.2)                  # gentle glue / soft clip
    return mix / (np.sqrt(np.mean(mix ** 2)) + 1e-9) * 10 ** (-18 / 20)   # -18 dBFS RMS


def whoosh(dur=0.55):
    n = int(dur * SR)
    x = RNG.standard_normal(n)
    t = np.linspace(0, 1, n)
    out = np.zeros(n)
    # sweep a band-pass by blending smoothings of changing width
    for k_lo, k_hi, w in ((3, 30, 1.0),):
        lo, hi = smooth(x, k_lo), smooth(x, k_hi)
        band = lo - hi
        out += w * band
    env = np.sin(np.pi * np.clip(t * 1.15, 0, 1)) ** 2
    out = out * env
    out = smooth(out, 2)
    return out / np.max(np.abs(out)) * 0.5


def chime():
    out = np.zeros(int(1.6 * SR))
    for f, g, d in ((1318.5, 0.5, 0.0), (1975.5, 0.35, 0.09), (2637.0, 0.2, 0.18)):
        tn = tone(f, 1.4, harmonics=(1.0, 0.2))
        tn *= np.exp(-np.arange(len(tn)) / SR * 3.2)
        place(out, tn, d, g)
    return out / np.max(np.abs(out)) * 0.45


def pop(dur=0.16, low=260.0, high=980.0):
    """Short 'bloop' for cards popping in."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = low + (high - low) * np.exp(-t * 38)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 26)
    click = RNG.standard_normal(n) * np.exp(-t * 400) * 0.25
    out = x + click
    return out / np.max(np.abs(out)) * 0.5


def boom(dur=0.7):
    """Bigger impact for a title reveal: low thump + bright pop."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 40 + 90 * np.exp(-t * 18)
    thump = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6)
    out = thump
    out[: len(pop())] += pop() * 1.2
    return out / np.max(np.abs(out)) * 0.6


def clink(pitch=1.0):
    """Small metallic tick for a coin or gold bar landing (pitch scales the partials)."""
    dur = 0.22
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f, a, d in ((2950, 1.0, 38), (4410, 0.6, 52), (6230, 0.35, 70), (1780, 0.4, 30)):
        out += a * np.sin(2 * np.pi * f * pitch * t + RNG.uniform(0, 6.28)) * np.exp(-t * d)
    out += RNG.standard_normal(n) * np.exp(-t * 600) * 0.3
    return out / np.max(np.abs(out)) * 0.4


def shimmer(dur=1.3, notes=16):
    """Gold shimmer: a quick upward cascade of bright bell tinkles that rings out."""
    out = np.zeros(int((dur + 0.6) * SR))
    for k in range(notes):
        f = hz(36 + [0, 4, 7, 12, 16, 19, 24][k % 7] + 12 * (k // 7 % 2), 110.0)
        tn = tone(f, 0.6, harmonics=(1.0, 0.25, 0.08))
        tn *= np.exp(-np.arange(len(tn)) / SR * 9)
        place(out, tn, k * dur * 0.55 / notes + RNG.uniform(0, 0.015), 1.0 - 0.4 * k / notes)
    out *= np.linspace(1, 0, len(out)) ** 0.5
    return out / np.max(np.abs(out)) * 0.35


def riser(dur=1.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 300 * 2 ** (t / dur * 2)
    tonal = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.25
    x = RNG.standard_normal(n)
    noise = (smooth(x, 3) - smooth(x, 25)) * 0.6
    out = (tonal + noise) * (t / dur) ** 2
    out[-int(0.04 * SR):] *= np.linspace(1, 0, int(0.04 * SR))
    return out / np.max(np.abs(out)) * 0.4


# ----------------------------------------------------------------------------- divine (temple) mood ---
SA = 146.83                      # D3: tonic of the drone; the flute plays two octaves up
DIVINE_BPM = 88
MOHANAM = [0, 2, 4, 7, 9]        # S R2 G3 P D2 (pentatonic, bright and devotional)
# Melody motifs in semitones above Sa (D4), with note lengths in beats. Plain scale runs, written here.
MOTIFS = [
    ([0, 2, 4, 7, 4, 2, 0], [1, 0.5, 0.5, 1, 0.5, 0.5, 3]),
    ([4, 7, 9, 12, 9, 7, 4], [0.5, 0.5, 1, 2, 0.5, 0.5, 3]),
    ([7, 9, 12, 14, 12, 9, 7], [1, 0.5, 0.5, 1.5, 0.5, 1, 2]),
    ([4, 2, 0, 2, 4, 7, 4], [0.5, 0.5, 1, 0.5, 0.5, 1, 4]),
    ([12, 9, 7, 4, 7, 9, 7], [1, 0.5, 0.5, 1, 0.5, 0.5, 4]),
    ([9, 7, 4, 2, 0, -3, 0], [0.5, 0.5, 1, 0.5, 0.5, 1, 4]),
]
# (drone, pad, flute, light percussion, full percussion, manjira) per energy level 0..3
LEVELS = np.array([[1.0, 0.35, 0.0, 0.0, 0.0, 0.0],
                   [1.0, 0.75, 0.55, 0.0, 0.0, 0.0],
                   [0.9, 0.85, 0.85, 0.85, 0.0, 0.35],
                   [0.8, 1.0, 1.0, 0.0, 1.0, 0.8]])


def tanpura_pluck(f, dur=3.6):
    """One tanpura string: harmonics that swell after the pluck (the jawari buzz), slow decay."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k in range(1, 18):
        swell = 1 + 1.4 * (1 - np.exp(-t * 2.5)) * (k > 3) * np.exp(-((k - 8) / 5) ** 2)
        out += (1 / k ** 0.85) * swell * np.exp(-t * (0.5 + 0.09 * k)) * np.sin(2 * np.pi * f * k * t + RNG.uniform(0, 6.28))
    return out * env_ar(n, 0.006, 0.4)


def mridangam(stroke):
    """Mridangam-like strokes: tha (bass), nam (ringing, tuned to Sa), dhin (both), ki / ta (dry taps)."""
    if stroke in ("ki", "ta"):
        n = int(0.07 * SR)
        t = np.arange(n) / SR
        x = RNG.standard_normal(n)
        x = smooth(x, 2) - smooth(x, 14)
        tn = np.sin(2 * np.pi * SA * 4 * (1.0 if stroke == "ta" else 1.12) * t)
        return (x * 0.6 + tn * 0.5) * np.exp(-t * 70) * 0.55
    n = int(0.9 * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    if stroke in ("tha", "dhin", "thom"):
        f = 70 + 45 * np.exp(-t * 20)
        out += np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * (9 if stroke == "tha" else 5)) * 1.1
    if stroke in ("nam", "dhin"):
        for k, a in ((1, 1.0), (2, 0.55), (3, 0.3), (4, 0.18)):
            out += a * np.sin(2 * np.pi * SA * 2 * k * t + RNG.uniform(0, 6.28)) * np.exp(-t * (3.2 + 1.5 * k))
        x = RNG.standard_normal(n)
        out += (smooth(x, 2) - smooth(x, 10)) * np.exp(-t * 90) * 0.5
    return out * 0.5


PATTERNS = {   # 16 sixteenth-note slots per two beats; '.' is a rest
    "light": ["tha", ".", "ki", "ta", "nam", ".", ".", ".", "dhin", ".", "ki", "ta", "nam", ".", "tha", "."],
    "full": ["thom", "ki", "ta", "ki", "nam", "ki", "dhin", "ta", "thom", "ta", "nam", "ki", "dhin", "ki", "ta", "ki"],
}


def manjira(open_=True):
    n = int((0.9 if open_ else 0.12) * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f, a in ((2380, 1.0), (3710, 0.8), (5120, 0.6), (6890, 0.45), (8230, 0.3)):
        out += a * np.sin(2 * np.pi * f * t + RNG.uniform(0, 6.28)) * np.exp(-t * (4.5 if open_ else 40))
    x = RNG.standard_normal(n)
    out += (x - smooth(x, 4)) * np.exp(-t * 60) * 0.6
    return out / np.max(np.abs(out)) * 0.3


def flute_phrase(notes, beats, beat):
    """Bansuri-like line: sine + soft 2nd/3rd harmonics, breath noise, glides and delayed vibrato."""
    lens = [int(b * beat * SR) for b in beats]
    n = sum(lens) + int(0.6 * SR)
    f = np.zeros(n)
    amp = np.zeros(n)
    i = 0
    base = SA * 2
    vib = np.zeros(n)
    for k, (s, ln) in enumerate(zip(notes, lens)):
        fr = base * 2 ** (s / 12)
        f[i:i + ln] = fr
        tt = np.arange(ln) / SR
        vib[i:i + ln] = np.clip((tt - 0.18) / 0.3, 0, 1) * 0.006 * np.sin(2 * np.pi * 5.2 * tt)
        a = np.minimum(1, tt / 0.05) * (0.85 + 0.15 * np.exp(-tt * 3))
        amp[i:i + ln] = a
        i += ln
    f[i:] = f[i - 1] if i else base
    amp[i:] = np.linspace(amp[i - 1] if i else 0, 0, n - i)
    f = smooth(f, int(0.045 * SR))                       # glides between notes
    f *= 1 + vib
    amp[:i] *= np.minimum(1, np.arange(i) / (0.08 * SR))
    amp[max(0, i - int(0.5 * SR)):i] *= np.linspace(1, 0.35, min(i, int(0.5 * SR)))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.06 * np.sin(3 * ph)
    br = RNG.standard_normal(n)
    br = (smooth(br, 6) - smooth(br, 16)) * 0.045
    return (x + br) * smooth(amp, 200)


def divine(seconds, plan=None):
    """Temple-mood music. plan: [(t, level)] with level 0..3 (fractions blend); levels change smoothly."""
    plan = plan or [(0, 1), (8, 2), (seconds * 0.6, 3), (seconds - 6, 1)]
    beat = 60 / DIVINE_BPM
    n = int(seconds * SR) + SR
    drone, pad, flute, light, full, cym = (np.zeros(n) for _ in range(6))
    # drone: Pa(low) Sa Sa Sa(low), one pluck every 0.45 s
    for k in range(int(seconds / 0.45) + 2):
        f = [SA * 0.75, SA, SA, SA / 2][k % 4]
        place(drone, tanpura_pluck(f), k * 0.45 + RNG.uniform(0, 0.012), 0.052)
    # pad: Sa / Pa / Sa' breathing slowly (a soft string section)
    t = np.arange(n) / SR
    for fr, g in ((SA, 0.5), (SA * 1.5, 0.35), (SA * 2, 0.3), (SA * 3, 0.12)):
        for d in (-0.002, 0.002):
            pad += g * np.sin(2 * np.pi * fr * (1 + d) * t + RNG.uniform(0, 6.28))
    pad *= 0.09 * (0.75 + 0.25 * np.sin(2 * np.pi * t / 9.0))
    # flute: motifs back to back with a short breath between
    tt, m = 1.0, 0
    order = [0, 1, 3, 5, 2, 4, 1, 5]
    while tt < seconds:
        notes, beats = MOTIFS[order[m % len(order)]]
        ph = flute_phrase(notes, beats, beat)
        place(flute, ph, tt, 0.2)
        tt += sum(beats) * beat + beat
        m += 1
    # percussion on the beat grid
    strokes = {s: mridangam(s) for s in ("tha", "thom", "nam", "dhin", "ki", "ta")}
    six = beat / 4
    for k in range(int(seconds / six) + 1):
        for buf, name in ((light, "light"), (full, "full")):
            s = PATTERNS[name][k % 16]
            if s != ".":
                g = (0.34 if s in ("ki", "ta") else 0.44) * (0.8 if name == "light" else 0.85)
                place(buf, strokes[s], k * six, g)
        if k % 4 == 0:
            place(cym, manjira(k % 8 == 0), k * six, 1.5 if k % 8 == 0 else 0.9)
    # energy plan -> one gain curve per layer
    pts = sorted(plan)
    lv = np.interp(t, [p[0] for p in pts], [p[1] for p in pts])
    lv = smooth(lv, int(0.35 * SR))
    lo = np.clip(np.floor(lv).astype(int), 0, 2)
    fr_ = (lv - lo)[:, None]
    gains = LEVELS[lo] * (1 - fr_) + LEVELS[lo + 1] * fr_
    mix = (drone * gains[:, 0] + pad * gains[:, 1] + flute * gains[:, 2] + light * gains[:, 3]
           + full * gains[:, 4] + cym * gains[:, 5])
    mix = mix[: int(seconds * SR)]
    mix *= env_ar(len(mix), 0.6, 2.5)
    mix = np.tanh(mix * 1.3)
    return mix / (np.sqrt(np.mean(mix ** 2)) + 1e-9) * 10 ** (-18 / 20)


def temple_bell(pitch=1.0, dur=4.0):
    """Brass temple bell (ghanta): inharmonic partials with slow beating, a bright strike."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for r, a, d in ((1.0, 1.0, 0.9), (2.32, 0.7, 1.4), (4.25, 0.45, 2.2), (6.63, 0.3, 3.0), (9.38, 0.2, 4.0),
                    (0.5, 0.35, 0.6)):
        f = 620 * pitch * r
        beat = 0.6 + 0.8 * r / 9
        out += a * np.exp(-t * d) * np.sin(2 * np.pi * f * t + RNG.uniform(0, 6.28)) * (0.8 + 0.2 * np.cos(2 * np.pi * beat * t))
    x = RNG.standard_normal(n)
    out += (x - smooth(x, 3)) * np.exp(-t * 120) * 0.4
    return out / np.max(np.abs(out)) * 0.5


def hand_bell(dur=1.6, rate=9.0):
    """A small puja bell rung quickly (gantalu): rapid strikes of a bright bell, ringing out."""
    out = np.zeros(int((dur + 1.2) * SR))
    one = temple_bell(2.1, 1.2)
    for k in range(int(dur * rate)):
        place(out, one, k / rate + RNG.uniform(0, 0.01), 0.5 + 0.2 * (k % 2))
    out *= np.concatenate([np.ones(int(dur * SR)), np.linspace(1, 0, len(out) - int(dur * SR)) ** 1.5])
    return out / np.max(np.abs(out)) * 0.45


def conch(dur=2.2, f0=330.0):
    """Shankha: a horn tone that rises into pitch, swells, holds and bends down at the end, with breath."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    bend = 1 - 0.06 * np.exp(-t * 9) - 0.07 * np.clip((t - (dur - 0.35)) / 0.35, 0, 1) ** 2
    f = f0 * bend * (1 + 0.004 * np.sin(2 * np.pi * 4.8 * t))
    ph = 2 * np.pi * np.cumsum(f) / SR
    out = np.zeros(n)
    for k in range(1, 14):
        form = 1.0 + 1.6 * np.exp(-((f0 * k - 1250) / 500) ** 2)      # a brassy formant near 1.2 kHz
        out += (1 / k ** 0.7) * form * np.sin(k * ph)
    x = RNG.standard_normal(n)
    out += (smooth(x, 2) - smooth(x, 8)) * 0.35
    env = np.minimum(1, t / 0.28) ** 1.5 * np.clip((dur - t) / 0.45, 0, 1) ** 0.8 * (0.85 + 0.15 * np.minimum(1, t / 1.0))
    out = np.tanh(out * env * 0.6)
    return out / np.max(np.abs(out)) * 0.5


def gong(dur=3.5):
    """Dark low hit for a reveal: a sub thump plus a low metallic gong that swells and rings."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 38 + 60 * np.exp(-t * 14)
    out = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2) * 1.2
    for r, a, d in ((1.0, 0.5, 1.1), (1.48, 0.4, 1.4), (2.11, 0.35, 1.8), (2.66, 0.25, 2.3), (3.9, 0.15, 3.0)):
        sw = np.minimum(1, t / 0.12)
        out += a * sw * np.exp(-t * d) * np.sin(2 * np.pi * 98 * r * (1 - 0.01 * np.minimum(1, t)) * t)
    x = RNG.standard_normal(n)
    out += (smooth(x, 4) - smooth(x, 30)) * np.exp(-t * 25) * 0.5
    return out / np.max(np.abs(out)) * 0.6


def write_wav(path, x):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    stereo = np.stack([x, x], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


def make_sfx(folder):
    folder = Path(folder)
    return {name: write_wav(folder / f"{name}.wav", fn()) for name, fn in
            (("whoosh", whoosh), ("chime", chime), ("riser", riser), ("temple_bell", temple_bell),
             ("hand_bell", hand_bell), ("conch", conch), ("gong", gong))}


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "sfx":
        for k, v in make_sfx(sys.argv[2]).items():
            print("wrote", v)
    elif len(sys.argv) == 4 and sys.argv[1] == "divine":
        print("wrote", write_wav(sys.argv[3], divine(float(sys.argv[2]))))
    elif len(sys.argv) == 4 and sys.argv[1] in MOODS:
        print("wrote", write_wav(sys.argv[3], music(sys.argv[1], float(sys.argv[2]))))
    else:
        print(__doc__)
        sys.exit(1)
