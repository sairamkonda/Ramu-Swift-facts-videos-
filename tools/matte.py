#!/usr/bin/env python3
"""Cut a presenter out of a video with Robust Video Matting (RVM, MobileNetV3, ONNX), frame by frame on the CPU.

  python3 tools/matte.py SOURCE.mp4 OUT_DIR [--ratio 0.4] [--frames N] [--start S]

Writes OUT_DIR/alpha.mkv (grey alpha, FFV1, lossless) and OUT_DIR/fgr.mkv (the foreground colour with the old
background's spill removed, FFV1), both at the source's displayed size and frame rate, one frame per source frame.
RVM is recurrent: it carries state from frame to frame, so edges stay steady (no flicker) and hair is soft.
The model (tmp/models/rvm_mobilenetv3_fp32.onnx, about 15 MB) comes from Hugging Face
(Vivek2259/rvm-mobilenetv3-onnx, an ONNX export of PeterL1n's RVM). --ratio is RVM's downsample ratio: 0.4 to 0.5
for a 624x1112 talking head.
"""
import argparse
import json
import subprocess
import time

import numpy as np
import onnxruntime as ort

MODEL = "tmp/models/rvm_mobilenetv3_fp32.onnx"


def probe(src):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries",
                          "stream=width,height,r_frame_rate:stream_side_data=rotation", "-of", "json", src],
                         capture_output=True, text=True).stdout
    st = json.loads(out)["streams"][0]
    w, h = st["width"], st["height"]
    rot = 0
    for sd in st.get("side_data_list", []):
        rot = int(sd.get("rotation", 0))
    if abs(rot) in (90, 270):
        w, h = h, w
    num, den = st["r_frame_rate"].split("/")
    return w, h, f"{num}/{den}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source")
    ap.add_argument("out_dir")
    ap.add_argument("--ratio", type=float, default=0.45)
    ap.add_argument("--frames", type=int, default=0)
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    w, h, fps = probe(a.source)
    so = ort.SessionOptions()
    so.intra_op_num_threads = a.threads
    sess = ort.InferenceSession(MODEL, so, providers=["CPUExecutionProvider"])
    dec = ["ffmpeg", "-v", "error", "-ss", str(a.start), "-i", a.source]
    if a.frames:
        dec += ["-frames:v", str(a.frames)]
    dec += ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    rd = subprocess.Popen(dec, stdout=subprocess.PIPE)
    enc = lambda name, pix: subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pix, "-s", f"{w}x{h}", "-r", fps, "-i", "-",
         "-c:v", "ffv1", "-level", "3", f"{a.out_dir}/{name}.mkv"], stdin=subprocess.PIPE)
    ea, ef = enc("alpha", "gray"), enc("fgr", "rgb24")
    rec = [np.zeros((1, 1, 1, 1), np.float32)] * 4
    ratio = np.array([a.ratio], np.float32)
    n, t0 = 0, time.time()
    while True:
        buf = rd.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        src = np.frombuffer(buf, np.uint8).reshape(h, w, 3).transpose(2, 0, 1)[None].astype(np.float32) / 255
        fgr, pha, *rec = sess.run(None, {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3],
                                         "downsample_ratio": ratio})
        ea.stdin.write((np.clip(pha[0, 0], 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
        ef.stdin.write((np.clip(fgr[0].transpose(1, 2, 0), 0, 1) * 255 + 0.5).astype(np.uint8).tobytes())
        n += 1
        if n % 100 == 0:
            print(f"{n} frames, {(time.time() - t0) / n:.3f} s/frame", flush=True)
    for e in (ea, ef):
        e.stdin.close()
        e.wait()
    print(f"done: {n} frames in {time.time() - t0:.0f} s ({w}x{h} @ {fps})")


if __name__ == "__main__":
    main()
