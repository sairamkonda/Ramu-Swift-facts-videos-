#!/usr/bin/env python3
"""Fit the cloned voice (IndicF5 lines from clone_script.py) onto the finished reel's timing, lines 1-4 (first 30 s).

  WHISPER_PY videos/hangover/clone_voice.py                     # lines 1-4 -> tmp/hangover/clone/voice_30s.wav
  WHISPER_PY videos/hangover/clone_voice.py DIR LINES UNTIL NAME # e.g. clone_lively 2 9.85 voice_10s_lively

Needs Whisper (run it with the Python that has openai-whisper) and render.py's timing, which it reads by running
`python3 render.py --timing`. Each generated line is trimmed, its long pauses cut to 0.14 s, and Whisper finds its
sentence starts. Every sentence is then stretched (rubberband, pitch kept) to start and end where the HeyGen voice
did, so the existing pictures, captions and Follow pill stay in sync. Nothing else in the reel changes.
"""
import difflib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
CLONE = REPO / "tmp" / "hangover" / "clone"
SR_IN, SR = 24000, 48000
NLINES = 4
# Sentence starts used as sync points: (cue key in render.T, the script word it marks, occurrence)
SYNC = {
    1: [("nijama", "నిజమా", 1), ("chitkalu", "మన", 1), ("last", "లాస్ట్", 1)],
    2: [("tagetappudu", "తాగేటప్పుడు", 1), ("blood", "బ్లడ్", 1)],
    3: [("immune", "ఇమ్యూన్", 1), ("talanoppi", "తలనొప్పి", 1), ("scientists", "సైంటిస్ట్స్", 1)],
    4: [("prathisari1", "ప్రతిసారి", 1), ("prathisari2", "ప్రతిసారి", 2), ("confirm", "కన్ఫర్మ్", 1)],
}
PUNCT = dict.fromkeys(map(ord, ".,!?;:\"'\u200c\u200d"), None)
FRAME = 0.01


def norm(s):
    return s.translate(PUNCT).replace(" ", "")


def decode(path, sr):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def stretch(x, ratio):
    """Play x `ratio` times faster (pitch kept)."""
    if abs(ratio - 1) < 0.005:
        return x
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af",
                        f"rubberband=tempo={ratio:.4f}:transients=mixed:formant=preserved", "-f", "f32le", "-"],
                       input=x.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def frames_db(x):
    n = int(FRAME * SR)
    m = len(x) // n
    rms = np.sqrt(np.mean(x[: m * n].reshape(m, n) ** 2, axis=1) + 1e-12)
    return 20 * np.log10(rms)


def pauses(x, thr=-42.0, min_len=0.12):
    """(start, end) seconds of quiet runs inside x."""
    q = frames_db(x) < thr
    out, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]:
                j += 1
            if (j - i) * FRAME >= min_len:
                out.append((i * FRAME, j * FRAME))
            i = j
        else:
            i += 1
    return out


def tidy(x):
    """Trim the edges, cut pauses longer than 0.22 s to 0.14 s, level the speech."""
    db = frames_db(x)
    loud = np.where(db > -40)[0]
    a, b = max(0, loud[0] - 3), min(len(db), loud[-1] + 6)
    x = x[int(a * FRAME * SR):int(b * FRAME * SR)]
    pieces, last = [], 0.0
    for ps, pe in pauses(x):
        if ps <= 0.02 or pe >= len(x) / SR - 0.02 or pe - ps <= 0.22:
            continue
        pieces.append(x[int(last * SR):int((ps + 0.07) * SR)])
        last = pe - 0.07
    pieces.append(x[int(last * SR):])
    x = np.concatenate(pieces)
    mask = np.repeat(frames_db(x) > -40, int(FRAME * SR))
    speech = x[: len(mask)][mask]
    return x * (10 ** (-18 / 20) / (np.sqrt(np.mean(speech ** 2)) + 1e-9))


def word_times(script, words):
    """Start time of every script word, from Whisper's words, matched character by character."""
    sw = [norm(w) for w in script.split()]
    S = "".join(sw)
    owner, offs, Wt = [], [], ""
    for k, w in enumerate(words):
        t = norm(w["word"])
        Wt += t
        owner += [k] * len(t)
        offs += list(range(len(t)))
    pos = [None] * len(S)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, S, Wt, autojunk=False).get_opcodes():
        for i in range(i1, i2):
            if tag == "equal":
                pos[i] = j1 + (i - i1)
            elif tag == "replace":
                pos[i] = min(j2 - 1, j1 + int((i - i1) * (j2 - j1) / (i2 - i1)))
            elif tag == "delete":
                pos[i] = min(j1, len(Wt) - 1)
    out, ci = [], 0
    for w in sw:
        j = next((p for p in pos[ci:] if p is not None), len(Wt) - 1)
        wd = words[owner[j]]
        n = len(norm(wd["word"])) or 1
        out.append(wd["start"] + (wd["end"] - wd["start"]) * offs[j] / n)
        ci += len(w)
    return [norm(w) for w in script.split()], out


def main():
    timing = json.loads(subprocess.run(["python3", str(HERE / "render.py"), "--timing"],
                                       capture_output=True, text=True, check=True).stdout.splitlines()[-1])
    T, spans = timing["T"], timing["spans"]
    sys.path.insert(0, str(HERE))
    import clone_script as cs
    import whisper
    model = whisper.load_model("large-v3")
    args = sys.argv[1:] + [None] * 4
    src_dir = REPO / "tmp" / "hangover" / args[0] if args[0] else CLONE
    nlines = int(args[1] or NLINES)
    end_cap = float(args[2] or 30.10)
    name = args[3] or "voice_30s"
    total = int((end_cap + 0.5) * SR)
    out = np.zeros(total, np.float32)
    report = []
    for ln in range(1, nlines + 1):
        src = sorted(src_dir.glob(f"l{ln:02d}_s*.wav"))
        pick = src_dir / f"l{ln:02d}.pick"
        path = Path(pick.read_text().strip()) if pick.exists() else src[0]
        x = tidy(decode(path, SR))
        tmp = src_dir / f"l{ln:02d}_tidy.wav"
        said = path.with_suffix(".txt")
        text = said.read_text().strip() if said.exists() else cs.LINES[ln - 1]
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        str(tmp)], input=x.astype(np.float32).tobytes(), check=True)
        r = model.transcribe(str(tmp), language="te", fp16=False, temperature=0.0, word_timestamps=True,
                             condition_on_previous_text=False)
        words = [w for s in r["segments"] for w in s["words"]]
        heard = "".join(norm(w["word"]) for w in words)
        sim = difflib.SequenceMatcher(None, norm(text), heard, autojunk=False).ratio()
        sw, wt = word_times(text, words)
        # sync points: (clone cut time, reel time of that cut)
        dur = len(x) / SR
        a_out, b_out = spans[ln - 1]
        b_out = min(b_out, end_cap)
        cuts = [(0.0, a_out)]
        pz = pauses(x, min_len=0.08)
        for key, word, occ in SYNC[ln]:
            idx = [k for k, w in enumerate(sw) if w == norm(word)]
            if len(idx) < occ:
                continue
            t_clone = wt[idx[occ - 1]] + 0.12
            near = [p for p in pz if t_clone - 0.65 <= p[1] <= t_clone + 0.05]
            if not near:
                continue
            ps, pe = max(near, key=lambda p: p[1])
            cut = (ps + pe) / 2
            tgt = T[key] - (t_clone - cut)
            if cut > cuts[-1][0] + 0.3 and tgt > cuts[-1][1] + 0.3:
                cuts.append((cut, tgt))
        cuts.append((dur, b_out))
        segs = []
        for (c0, t0), (c1, t1) in zip(cuts, cuts[1:]):
            ratio = (c1 - c0) / max(0.05, t1 - t0)
            y = stretch(x[int(c0 * SR):int(c1 * SR)], ratio)
            f = min(len(y) // 2, int(0.006 * SR))
            if f:
                y[:f] *= np.linspace(0, 1, f)
                y[-f:] *= np.linspace(1, 0, f)
            i0 = int(t0 * SR)
            y = y[: max(0, min(len(y), total - i0))]
            out[i0:i0 + len(y)] += y
            segs.append(round(ratio, 2))
        report.append(dict(line=ln, file=path.name, similarity=round(sim, 3), clone_s=round(dur, 2),
                           reel_s=round(b_out - a_out, 2), speedups=segs, heard=r["text"].strip()))
        print(json.dumps(report[-1], ensure_ascii=False), flush=True)
    pcm = (np.clip(out, -1, 1) * 32767).astype("<i2")
    dst = src_dir / f"{name}.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", str(dst)],
                   input=pcm.tobytes(), check=True)
    (src_dir / f"{name}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print("wrote", dst)


if __name__ == "__main__":
    main()
