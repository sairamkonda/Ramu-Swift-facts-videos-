#!/usr/bin/env python3
"""Transcribe a Telugu voice track (a HeyGen video or a voice recording) with word times, for captions and cues.

  tools/.venv-whisper/bin/python tools/transcribe.py SOURCE OUT_DIR [--prompt "topic words"] [--model large-v3]

Writes OUT_DIR/pauses.txt (every pause of 0.2 s or more: "start-end (length)") and OUT_DIR/transcript_heygen.json
(one entry per speech chunk: start, end, text and words with s/e times in source seconds). render.py scripts read
these to place cue times and caption chunks.

The audio is cut at pauses of 0.5 s or more and each chunk is transcribed on its own: long chunks made Whisper skip
whole sentences. --prompt primes the spelling of names (for example "కాశీ అయోధ్య భారత్ గౌరవ్ ట్రైన్"). Needs
openai-whisper (see tools/TOOLS.md); the large-v3 model downloads once (about 3 GB) from openaipublic.azureedge.net.
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

SR = 16000


def pauses(path, noise="-35dB", min_d=0.2):
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn", "-af",
                          f"silencedetect=noise={noise}:d={min_d}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: (-?[0-9.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
    return [(max(0.0, a), b) for a, b in zip(starts, ends)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("out_dir")
    ap.add_argument("--prompt", default="తెలుగు వీడియో.")
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--split", type=float, default=0.5, help="cut chunks at pauses at least this long (s)")
    a = ap.parse_args()
    import whisper

    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    ps = pauses(a.source)
    (out / "pauses.txt").write_text("".join(f"{s:.2f}-{e:.2f} ({e - s:.2f})\n" for s, e in ps))
    audio = whisper.load_audio(a.source)
    total = len(audio) / SR
    spans, cur = [], 0.0
    for s, e in ps:
        if e - s < a.split:
            continue
        if s - cur > 0.15:
            spans.append((cur, s))
        cur = e
    if total - cur > 0.15:
        spans.append((cur, total))
    model = whisper.load_model(a.model)
    res = []
    for s, e in spans:
        off = max(0.0, s - 0.15)
        seg = audio[int(off * SR):int(min(total, e + 0.15) * SR)]
        r = model.transcribe(seg, language="te", temperature=0.0, condition_on_previous_text=False, fp16=False,
                             initial_prompt=a.prompt, word_timestamps=True)
        words = [dict(w=w["word"], s=round(w["start"] + off, 2), e=round(w["end"] + off, 2))
                 for sg in r["segments"] for w in sg.get("words", [])]
        res.append(dict(start=round(s, 2), end=round(e, 2), text=r["text"].strip(), words=words))
        print(f"{s:7.2f}-{e:7.2f}  {r['text'].strip()}", flush=True)
    (out / "transcript_heygen.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", out / "pauses.txt", "and", out / "transcript_heygen.json")


if __name__ == "__main__":
    main()
