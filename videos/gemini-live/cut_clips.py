#!/usr/bin/env python3
"""Cut the useful parts of the creator's Gemini recording into short clips, waits removed, private rows blurred.

  python3 videos/gemini-live/cut_clips.py            # all clips → out/gemini-live/clips/
  python3 videos/gemini-live/cut_clips.py --sheet    # also a contact sheet per clip

Source: sources/screen1.mp4 (screen recording, 418x928 after rotation, variable frame rate, no sound). Segments are
(in, out, speed) in source seconds; the last frame of each clip holds for HOLD seconds so the final line can be read.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SRC = HERE / "sources" / "screen1.mp4"
OUT = REPO / "out" / "gemini-live" / "clips"
FPS = 30
HOLD = 1.2

# Blur boxes (x, y, w, h) in the 418x928 frame and the source seconds they cover: the "Multiple contacts match"
# list shows other people's names and phone numbers. Its header stays readable.
BLUR = [
    ((14, 465, 390, 340), 17.3, 26.75),
    ((14, 330, 390, 470), 26.75, 27.05),
    ((14, 318, 390, 325), 27.05, 36.85),
    ((14, 410, 390, 360), 125.2, 129.7),
    ((14, 318, 390, 345), 129.7, 133.0),
]

CLIPS = {
    # Run 2: a Telugu message composed and sent by voice, no contact list.
    "clip1_telugu_message_sent": [
        (87.20, 93.70, 4.0),    # "తిన్నావా ఏం చేస్తున్నావ్ అని మెసేజ్ పెట్టు." → "ఒక్క నిమిషం, దీన్ని సిద్ధం చేస్తున్నాను…"
        (98.90, 100.20, 1.0),   # the "Send message to Prabhu?" card with the Telugu message
        (101.90, 102.60, 1.0),  # "ప్రభుకు ఈ మెసేజ్ పంపమంటారా?"
        (104.50, 105.50, 1.0),  # "పంపించేసేయ్."
        (105.50, 107.60, 1.0),  # "ఆ మెసేజ్ కూడా ప్రభుకి వెళ్లిపోయింది."
    ],
    # Run 1: several contacts called Prabhu; "the last one in the list"; "Hi from Google Gemini" sent.
    "clip2_pick_contact_and_send": [
        (11.60, 12.70, 1.0),    # "WhatsApp open చేసి ప్రభు ki hi from Google Gemini అని మెసేజ్ పెట్టు."
        (17.90, 19.20, 1.0),    # "Multiple contacts match "Prabhu". Select one:" (rows blurred)
        (26.60, 28.30, 1.0),    # "ఈ లిస్ట్ లో లాస్ట్ నెంబర్."
        (37.00, 37.90, 1.0),    # "అది చూస్తున్నాను,"
        (47.20, 48.40, 1.0),    # card: Message: Hi from Google Gemini
        (73.10, 74.80, 1.0),    # "ప్రభుకి ఆ మెసేజ్ విజయవంతంగా వెళ్ళింది."
    ],
    # Run 1: Gemini explains it can't press Send itself.
    "clip3_you_tap_send": [
        (58.40, 59.30, 1.0),    # "లేదు నువ్వు పంపించేసేయ్ నేను చెప్తున్న కదా."
        (59.30, 68.80, 3.0),    # "ఆండ్రాయిడ్ సెక్యూరిటీ రూల్స్ ప్రకారం… మీరే స్వయంగా ట్యాప్ చేయాల్సి ఉంటుంది…"
    ],
}


def blur_chain():
    """Filter graph text: [v0] → fps → blurred boxes → [vb]."""
    parts = [f"[0:v]fps={FPS},setpts=PTS-STARTPTS[v0]"]
    cur = "v0"
    for k, ((x, y, w, h), a, b) in enumerate(BLUR):
        parts.append(f"[{cur}]split[m{k}][c{k}]")
        parts.append(f"[c{k}]crop={w}:{h}:{x}:{y},boxblur=luma_radius=14:luma_power=3:chroma_radius=8[b{k}]")
        parts.append(f"[m{k}][b{k}]overlay={x}:{y}:enable='between(t,{a},{b})'[o{k}]")
        cur = f"o{k}"
    return parts, cur


def cut(name, segs):
    parts, cur = blur_chain()
    parts.append(f"[{cur}]split={len(segs)}" + "".join(f"[s{i}]" for i in range(len(segs))))
    for i, (a, b, sp) in enumerate(segs):
        parts.append(f"[s{i}]trim=start={a}:end={b},setpts=(PTS-STARTPTS)/{sp}[t{i}]")
    parts.append("".join(f"[t{i}]" for i in range(len(segs))) + f"concat=n={len(segs)}:v=1:a=0[cat]")
    parts.append(f"[cat]tpad=stop_mode=clone:stop_duration={HOLD},format=yuv420p[out]")
    OUT.mkdir(parents=True, exist_ok=True)
    dst = OUT / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(SRC), "-filter_complex", ";".join(parts),
                    "-map", "[out]", "-r", str(FPS), "-c:v", "libx264", "-crf", "14", "-preset", "slow",
                    "-movflags", "+faststart", str(dst)], check=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(dst)], capture_output=True, text=True).stdout)
    print(f"{dst.relative_to(REPO)}  {dur:.1f}s")
    return dst, dur


def sheet(path, dur, n=8):
    from io import BytesIO
    from PIL import Image
    tiles = []
    for k in range(n):
        t = min(dur - 0.05, dur * (k + 0.5) / n)
        png = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(path), "-frames:v", "1",
                              "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        tiles.append(Image.open(BytesIO(png)).convert("RGB"))
    w, h = tiles[0].size
    s = Image.new("RGB", (n * (w + 6), h), (230, 40, 40))
    for k, im in enumerate(tiles):
        s.paste(im, (k * (w + 6), 0))
    out = path.with_suffix(".jpg")
    s.save(out, quality=88)
    return out


if __name__ == "__main__":
    for name, segs in CLIPS.items():
        dst, dur = cut(name, segs)
        if "--sheet" in sys.argv:
            sheet(dst, dur)
