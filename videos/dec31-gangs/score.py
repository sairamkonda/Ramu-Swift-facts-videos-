"""Original score for the Dec 31 "రెండు గ్యాంగ్‌లు" reel (synthesised here; no samples, no borrowed melodies).

A minor / C major, 124 BPM. The hook is a short teaser: claps and a pluck hook over a filtered pad. The party gang
(02 Lead, 03 Body 1) gets the full groove: four-on-the-floor kick, offbeat hats, claps on 2 and 4, a dappu-like
tom pattern, synth bass and a bright pluck arpeggio (Am F C G). The open loop "మరి రెండో గ్యాంగ్?" cuts the beat
dead (a needle-stop), and the quiet gang (05 Body 2) gets a music-box lullaby over a soft pad, with a cuckoo-clock
pair of notes on "పన్నెండు" and a sunrise swell on "పొద్దున్నే". The twist (06) rises into a gong-like hit; Body 3
(Janus) is a mystical pad with bells, then "ఇద్దరూ కరెక్టే!" brings both together: the groove and the music box. The
CTA keeps the groove light; the end card resolves to C (add9) with a chime. One stereo reverb on everything.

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
pad_chord, bass, bell, pluck, thump, hit, riser, reverb_ir = (sm.pad_chord, sm.bass, sm.bell, sm.pluck, sm.thump,
                                                             sm.hit, sm.riser, sm.reverb_ir)

BPM = 124.0
S16 = 60.0 / BPM / 4
BAR = S16 * 16
CH = {
    "Am": ([57, 60, 64, 69], 33), "F": ([53, 57, 60, 65], 29), "C": ([55, 60, 64, 67], 36),
    "G": ([55, 59, 62, 67], 31), "Cadd9": ([48, 55, 60, 62, 64, 67], 36), "Dm": ([50, 57, 62, 65], 38),
}
ARP = {
    "Am": [69, 72, 76, 72, 81, 76, 72, 76], "F": [69, 72, 77, 72, 81, 77, 72, 77],
    "C": [67, 72, 76, 72, 79, 76, 72, 76], "G": [67, 71, 74, 71, 79, 74, 71, 74],
    "Dm": [69, 74, 77, 74, 81, 77, 74, 77],
}


def noise(n, seed):
    return np.random.default_rng(seed).normal(0, 1, n).astype(np.float32)


def kick(gain=1.0):
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    f = 48 + 110 * np.exp(-t * 32)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    x += highpass(noise(n, 3), 3000) * np.exp(-t * 400) * 0.25
    return (np.tanh(x * 1.6) * gain * 0.8).astype(np.float32)


def clap(gain=1.0, seed=4):
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    e = np.zeros(n, np.float32)
    for d in (0.0, 0.011, 0.022):
        i = int(d * SR)
        e[i:] += np.exp(-(t[: n - i]) * 60)
    e += np.exp(-t * 14) * 0.5
    x = highpass(lowpass(noise(n, seed), 5200), 900) * e
    return (x * gain * 0.32).astype(np.float32)


def hat(gain=1.0, seed=5, open_=False):
    n = int((0.22 if open_ else 0.06) * SR)
    t = np.arange(n) / SR
    x = highpass(noise(n, seed), 7500, 4) * np.exp(-t * (14 if open_ else 70))
    return (x * gain * 0.18).astype(np.float32)


def dappu(gain=1.0, seed=6, high=False):
    """A frame drum slap: a short pitched thud with a skin buzz."""
    n = int(0.25 * SR)
    t = np.arange(n) / SR
    f = (210 if high else 140) * (1 + 0.5 * np.exp(-t * 40))
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 22)
    x += highpass(lowpass(noise(n, seed), 3000), 600) * np.exp(-t * 45) * 0.6
    return (x * gain * 0.4).astype(np.float32)


def synth_bass(m, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sign(np.sin(2 * np.pi * f * t)) * 0.4
    x = lowpass(x.astype(np.float32), 420)
    return (x * env(n, 0.005, min(0.08, dur * 0.3)) * 0.42).astype(np.float32)


def music_box(m, dur=1.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = mtof(m)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 3.2) + 0.35 * np.sin(2 * np.pi * 4.01 * f * t) * np.exp(-t * 7)
    x += 0.15 * np.sin(2 * np.pi * 2.0 * f * t) * np.exp(-t * 5)
    x[: int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    return (x * 0.3).astype(np.float32)


def needle_stop(dur=0.45):
    """The DJ stops the record: the last chord pitch-drops to nothing."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 220 * (1 - t / dur) ** 2 + 20
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.5 * np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR)
    return (lowpass(x.astype(np.float32), 1500) * (1 - t / dur) * 0.5).astype(np.float32)


def score(cues, total):
    T = cues
    S = cues["shots"]
    n = int((total + 1.0) * SR)
    rng = np.random.default_rng(31)
    pads = np.zeros((n, 2), np.float32)
    lead = np.zeros((n, 2), np.float32)
    drums = np.zeros((n, 2), np.float32)
    end = total + 0.6

    def groove(a, b, prog, lvl, full=True, arp=True):
        nb = max(1, int(np.ceil((b - a) / BAR)))
        for j in range(nb):
            bt = a + j * BAR
            if bt >= b:
                break
            ch = prog[j % len(prog)]
            add(pads, pad_chord(CH[ch][0], min(BAR, b - bt) + 0.4, rng, 0.55), bt, 0.22 * lvl)
            for s16 in range(16):
                ts = bt + s16 * S16
                if ts >= b - 0.02:
                    break
                if s16 % 4 == 0:
                    add(drums, kick(lvl), ts, 0.85, 0.0)
                if full and s16 in (4, 12):
                    add(drums, clap(lvl, s16), ts, 0.8, 0.1)
                if s16 % 4 == 2:
                    add(drums, hat(lvl, s16, open_=(s16 == 14 and full)), ts, 0.9, 0.3)
                elif full and s16 % 2 == 1:
                    add(drums, hat(0.5 * lvl, s16), ts, 0.9, -0.3)
                if full and s16 in (3, 6, 10, 11, 14):
                    add(drums, dappu(0.8 * lvl, s16, high=s16 in (10, 14)), ts, 0.7, -0.2 if s16 % 2 else 0.2)
                if s16 in (0, 3, 6, 8, 10, 14):
                    add(pads, synth_bass(CH[ch][1] + (12 if s16 in (6, 14) else 0), S16 * 1.6), ts, 0.55 * lvl)
                if arp and s16 % 2 == 0:
                    add(lead, pluck(ARP[ch][(s16 // 2) % 8], 0.5), ts, 0.14 * lvl, 0.3 * (1 if s16 % 4 else -1))

    # ---- hook: claps and the pluck hook over a filtered pad (a teaser of the party)
    add(pads, pad_chord(CH["Am"][0], S["wide"] + 0.3, rng, 0.3), 0.0, 0.3)
    for j in range(int(S["wide"] / (4 * S16))):
        ts = j * 4 * S16
        add(drums, clap(0.55, j), ts + 2 * S16, 0.8, 0.1 * (-1) ** j)
        add(drums, hat(0.6, j), ts, 0.7, 0.3)
    for j, m in enumerate((81, 76, 79, 76, 84, 81, 79, 76)):
        if j * 2 * S16 + 0.3 < S["wide"] - 0.1:
            add(lead, pluck(m, 0.45), 0.3 + j * 2 * S16, 0.14, 0.3 * (-1) ** j)
    add(lead, bell(88, 2.0, 0.6), T["rakalu"] - 0.05, 0.22, 0.2)

    # ---- party gang: the full groove (Lead + Body 1)
    groove(S["wide"] - 0.02, S["quiet"] - 0.25, ["Am", "F", "C", "G"], 1.0)
    add(drums, needle_stop(0.45), S["quiet"] - 0.3, 0.6)

    # ---- quiet gang: music-box lullaby over a soft pad (open loop 04, Body 2)
    a5, b5 = S["quiet"] + 0.05, T["l6"] - 0.15
    beat = 60.0 / 84
    tune = (76, 79, 84, 79, 81, 79, 76, 74, 72, 74, 76, 79, 77, 76, 74, 72)
    k = 0
    tt = a5
    while tt < b5 - 0.2:
        add(lead, music_box(tune[k % len(tune)], 1.3), tt, 0.4, 0.25 * (-1) ** k)
        if k % 4 == 0:
            ch = ("C", "Am", "F", "G")[(k // 4) % 4]
            add(pads, pad_chord(CH[ch][0], beat * 4 + 0.6, rng, 0.25), tt, 0.24)
            add(pads, bass(CH[ch][1], beat * 4 * 0.95, rng), tt, 0.14)
        tt += beat
        k += 1
    add(lead, music_box(84, 1.5), T["guraka"] - 0.05, 0.45, -0.3)       # cuckoo on "పన్నెండు"
    add(lead, music_box(79, 1.5), T["guraka"] + 0.22, 0.45, 0.3)
    add(pads, pad_chord(CH["Cadd9"][0], b5 - T["poddunne"] + 0.6, rng, 0.6), T["poddunne"] - 0.1, 0.32)

    # ---- open loop 06: the twist; riser into a gong-like hit on Body 3
    a6, b6 = T["l6"] - 0.15, T["l7"] - 0.12
    add(pads, pad_chord(CH["Dm"][0], b6 - a6 + 0.3, rng, 0.25), a6, 0.35)
    add(pads, riser(b6 - a6), a6, 0.55)
    for j in range(int((b6 - a6) / (2 * S16))):
        add(drums, dappu(0.25 + 0.6 * j / 12, j, high=True), a6 + j * 2 * S16, 0.6, 0.2 * (-1) ** j)
    add(drums, hit(), b6, 0.4)
    add(lead, bell(57, 4.0, 0.5), b6 + 0.02, 0.5, 0.0)

    # ---- Body 3 (Janus): a mystical pad and bells, a heartbeat kick; both gangs come together on "ఇద్దరూ"
    a7 = b6
    b7 = S["split"] - 0.05
    for j, ch in enumerate(("Am", "F", "C", "G", "Am")):
        bt = a7 + j * 2 * BAR / 2
        if bt >= b7:
            break
        add(pads, pad_chord(CH[ch][0], min(BAR, b7 - bt) + 0.6, rng, 0.45), bt, 0.3)
        add(pads, bass(CH[ch][1], min(BAR, b7 - bt) * 0.95, rng), bt, 0.22)
        add(lead, bell(ARP[ch][4], 2.5, 0.5), bt + 0.05, 0.18, 0.3 * (-1) ** j)
        for q in range(4):
            if bt + q * 4 * S16 < b7:
                add(drums, kick(0.45), bt + q * 4 * S16, 0.7)
    add(lead, bell(81, 2.0, 0.6), T["paata"] - 0.05, 0.2, -0.5)
    add(lead, bell(88, 2.0, 0.6), T["kotta"] - 0.05, 0.2, 0.5)
    groove(S["split"] - 0.02, S["cta"], ["F", "G", "C", "C"], 0.95)
    for j, m in enumerate((84, 79, 76, 79)):
        add(lead, music_box(m, 1.2), T["iddaru"] - 0.1 + j * 2 * S16, 0.35, 0.3 * (-1) ** j)

    # ---- CTA: the groove, lighter; the end card resolves to C add9 with a chime
    ec = T["ec"]
    groove(S["cta"], ec, ["Am", "F", "C", "G"], 0.7, full=False)
    add(pads, pad_chord(CH["Cadd9"][0], end - ec + 0.5, rng, 0.7), ec, 0.4)
    add(pads, bass(36, end - ec, rng), ec, 0.3)
    for j, m in enumerate((72, 76, 79, 84)):
        add(lead, music_box(m, 1.8), ec + 0.12 * j, 0.4, 0.3 * (j - 1.5))
    add(lead, bell(84, 3.0, 0.7), ec + 0.05, 0.4, 0.0)

    dry = pads + lead + drums
    ir = reverb_ir(1.8, 17)
    wet = np.stack([signal.fftconvolve(dry[:, ch] + 0.3 * dry[:, 1 - ch], ir[:, ch])[:n] for ch in range(2)], 1)
    out = dry * 0.85 + wet.astype(np.float32) * 0.28
    fo = int(1.4 * SR)
    j = int(total * SR)
    out[j - fo:j] *= np.linspace(1, 0, fo)[:, None]
    out[j:] = 0
    out = out[: int(total * SR)]
    pk = np.abs(out).max() + 1e-9
    return (out / pk * 0.9).astype(np.float32)
