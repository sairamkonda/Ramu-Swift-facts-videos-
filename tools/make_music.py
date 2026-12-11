#!/usr/bin/env python3
"""Original background music and sound effects for reels, synthesised from scratch (no samples,
no copyright issues). Needs only numpy.

  python3 tools/make_music.py upbeat 80 out/music.wav        # mood, seconds, output
  python3 tools/make_music.py sfx out/sfx/                   # whoosh.wav, chime.wav, riser.wav

Moods:
  upbeat    bright pop progression, claps, 104 BPM (fun tech tips)
  awareness minor-key, steady pulse, 94 BPM (safety / government / scam topics)
  chill     soft lo-fi pad and pluck, 84 BPM (calm explainers)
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
            (("whoosh", whoosh), ("chime", chime), ("riser", riser))}


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "sfx":
        for k, v in make_sfx(sys.argv[2]).items():
            print("wrote", v)
    elif len(sys.argv) == 4 and sys.argv[1] in MOODS:
        print("wrote", write_wav(sys.argv[3], music(sys.argv[1], float(sys.argv[2]))))
    else:
        print(__doc__)
        sys.exit(1)
