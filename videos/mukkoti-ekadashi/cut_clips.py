#!/usr/bin/env python3
"""Cut the usable shots out of the ABN news report on Dharmapuri (sources/abn_dharmapuri.mp4).

  python3 videos/mukkoti-ekadashi/cut_clips.py

The report shows its footage in a window (x 52-1228, y 114-554 of the 1280x720 frame) under a red ticker, with
the ABN logo and social handles around it. Each clip keeps only that window: no ticker, no handles, no news audio
(anchor voice-over). The faint ABN watermark burned into the footage itself is left as it is.

Writes sources/clips/NN_name.mp4 (1176x440, 29.97 fps, no audio), plus a 9:16 review reel and a contact sheet in
out/mukkoti-ekadashi/.
"""
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SRC = HERE / "sources" / "abn_dharmapuri.mp4"
CLIPS_DIR = HERE / "sources" / "clips"
OUT = REPO / "out" / "mukkoti-ekadashi"
TMP = REPO / "tmp" / "mukkoti"
WINDOW = "crop=1176:440:52:114"
FONT = REPO / "fonts" / "Inter-Bold.otf"

# (name, start, end, what it shows), source times in seconds, a few frames inside each cut
CLIPS = [
    ("gopuram_night", 6.05, 7.17, "Rajagopuram in colour lights, night"),
    ("facade_lights", 7.26, 10.24, "Decorated gate facade, deity panels, night"),
    ("led_swami", 10.32, 12.70, "Swami in LED light art, night"),
    ("vimanam_gold", 12.88, 15.64, "Golden-lit vimanams at dusk"),
    ("entrance_board", 15.72, 18.28, "Main entrance board, devotees, day"),
    ("shrine_queue", 18.36, 20.62, "Small shrine with queue barricades, day"),
    ("queue_lane", 20.70, 24.18, "Queue lane lined with barricades"),
    ("lights_worker", 27.57, 30.48, "Worker fixing lights on the temple wall"),
    ("decorated_door", 87.40, 90.45, "Decorated doorway (uttara dwaram? check)"),
    ("idols_prep", 98.68, 102.58, "Priest readying the brass utsava idols"),
    ("godavari_crowd", 102.70, 105.28, "Devotees at the Godavari bank"),
]


def run(cmd):
    subprocess.run(cmd, check=True)


def cut():
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, (name, t0, t1, _) in enumerate(CLIPS, 1):
        out = CLIPS_DIR / f"{i:02d}_{name}.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0:.3f}", "-i", str(SRC), "-t", f"{t1 - t0:.3f}",
             "-vf", WINDOW, "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(out)])
        paths.append(out)
    return paths


def review_reel(paths):
    """All clips back to back in a 9:16 frame: the clip as a full-width band over a blurred copy, with a label."""
    TMP.mkdir(parents=True, exist_ok=True)
    parts = []
    for i, (p, (name, t0, t1, desc)) in enumerate(zip(paths, CLIPS), 1):
        label = f"{i:02d}  {name}  ({t1 - t0:.1f} s)".replace(":", r"\:")
        vf = ("split[a][b];[a]scale=-2:1920,crop=1080:1920,boxblur=24:2,eq=brightness=-0.25[bg];"
              "[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2,fps=30,"
              f"drawtext=fontfile={FONT}:text='{label}':fontsize=46:fontcolor=white:box=1:boxcolor=black@0.6:"
              "boxborderw=16:x=(w-tw)/2:y=560")
        part = TMP / f"review_{i:02d}.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-i", str(p), "-vf", vf, "-c:v", "libx264", "-crf", "20",
             "-pix_fmt", "yuv420p", str(part)])
        parts.append(part)
    lst = TMP / "review_list.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in parts))
    OUT.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
         "-movflags", "+faststart", str(OUT / "clips_review.mp4")])


def contact_sheet(paths):
    f = ImageFont.truetype(str(FONT), 26)
    tiles = []
    for i, (p, (name, t0, t1, desc)) in enumerate(zip(paths, CLIPS), 1):
        mid = (t1 - t0) / 2
        png = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{mid:.2f}", "-i", str(p), "-frames:v", "1",
                              "-vf", "scale=588:-2", "-f", "image2pipe", "-vcodec", "png", "-"],
                             capture_output=True, check=True).stdout
        tile = Image.new("RGB", (588, 220 + 70), (16, 18, 30))
        tile.paste(Image.open(BytesIO(png)).convert("RGB"), (0, 0))
        d = ImageDraw.Draw(tile)
        d.text((10, 226), f"{i:02d} {name}  {t1 - t0:.1f} s", fill=(255, 210, 63), font=f)
        d.text((10, 258), desc[:44], fill=(220, 224, 235), font=ImageFont.truetype(str(FONT), 20))
        tiles.append(tile)
    cols = 3
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 588 + (cols + 1) * 10, rows * 290 + (rows + 1) * 10), (6, 8, 14))
    for k, t in enumerate(tiles):
        sheet.paste(t, (10 + (k % cols) * 598, 10 + (k // cols) * 300))
    sheet.save(OUT / "clips_contact_sheet.jpg", quality=88)


if __name__ == "__main__":
    paths = cut()
    review_reel(paths)
    contact_sheet(paths)
    for p in paths:
        print(p.relative_to(REPO))
