#!/usr/bin/env python3
"""Speak Telugu text in a reference voice (the creator's own) with IndicF5, for voice-over lines.

  tools/.venv-voice/bin/python tools/voice_say.py REF.wav "REF TEXT" "TEXT TO SAY" OUT.wav

REF.wav: 5-12 s of clean speech in the voice to copy; REF TEXT: exactly what is said in it. Long text is split at
sentence ends (about 15-25 words a piece) and joined with 0.18 s pauses. Output is 24 kHz mono.

Only clone the creator's own voice, with their consent. The reference recording and every generated line stay out of
git (keep them under videos/*/sources/ or tmp/). The model (ai4bharat/IndicF5, gated) needs the Hugging Face token
saved on the environment; install steps are in tools/TOOLS.md. On CPU a sentence takes about 30-90 s.
"""
import re
import sys
import time

import numpy as np
import soundfile as sf
import torch
import torchaudio
from transformers import AutoModel


def _load(path, *args, **kwargs):
    """torchaudio.load without torchcodec (newer torchaudio needs it; soundfile reads WAV fine)."""
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return torch.from_numpy(data.T.copy()), sr


torchaudio.load = _load
SR = 24000


def sentences(text):
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text.strip()) if p.strip()]
    out, cur = [], ""
    for p in parts:
        if cur and len((cur + " " + p).split()) > 22:
            out.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        out.append(cur)
    return out


def main():
    ref, ref_text, text, out = sys.argv[1:5]
    t0 = time.time()
    model = AutoModel.from_pretrained("ai4bharat/IndicF5", trust_remote_code=True)
    print(f"model loaded in {time.time() - t0:.0f}s", flush=True)
    pieces = []
    for s in sentences(text):
        t1 = time.time()
        a = np.asarray(model(s, ref_audio_path=ref, ref_text=ref_text))
        if a.dtype == np.int16:
            a = a.astype(np.float32) / 32768.0
        pieces += [a.astype(np.float32), np.zeros(int(0.18 * SR), np.float32)]
        print(f"  {len(a) / SR:5.2f}s audio in {time.time() - t1:5.1f}s  {s}", flush=True)
    sf.write(out, np.concatenate(pieces), SR)
    print("wrote", out)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        print(__doc__)
        sys.exit(1)
    main()
