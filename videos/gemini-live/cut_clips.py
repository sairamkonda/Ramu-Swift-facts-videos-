#!/usr/bin/env python3
"""Cut the useful parts of the creator's Gemini recording into short clips, waits removed, private rows blurred.

  python3 videos/gemini-live/cut_clips.py            # all clips → out/gemini-live/clips/
  python3 videos/gemini-live/cut_clips.py --sheet    # also a contact sheet per clip
  python3 videos/gemini-live/cut_clips.py clip4      # only the clips whose name contains "clip4"

Sources (creator's screen recordings, variable frame rate, rotated to portrait):
  screen1.mp4  418x928, no sound: Gemini sending WhatsApp messages in Telugu.
  screen2.mp4  560x1242, Maps voice only: Gemini opening Google Maps and starting navigation.
  screen3.mp4  560x1242, no sound: Gemini Live finding Google Docs files and asking before deleting a Drive file.
  screen4.mp4  560x1242, no sound: Gemini Live switching Bluetooth, flashlight and Do Not Disturb.
Segments are (in, out, speed) in source seconds; the last frame of each clip holds for HOLD seconds so the final line
can be read.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
OUT = REPO / "out" / "gemini-live" / "clips"
FPS = 30
HOLD = 1.2

# Blur boxes per source: ((x, y, w, h), from, to, radius) in source pixels and seconds.
# screen1: the "Multiple contacts match" list shows other people's names and phone numbers; its header stays readable.
# screen2: the map shows the creator's live location (village names, the position dot); a lighter blur keeps the
# route line and colours but no readable place names. The turn banner and the ETA bar stay sharp.
# screen3: the Google Docs result cards show the creator's document titles (work files); "Google Docs" and "Open"
# stay readable. The cards pop up at 21.2 s without animation.
BLUR = {"screen1": [
    ((14, 465, 390, 340, 14), 17.3, 26.75),
    ((14, 330, 390, 470, 14), 26.75, 27.05),
    ((14, 318, 390, 325, 14), 27.05, 36.85),
    ((14, 410, 390, 360, 14), 125.2, 129.7),
    ((14, 318, 390, 345, 14), 129.7, 133.0),
], "screen2": [
    ((0, 0, 560, 68, 10), 22.25, 23.15),       # satellite view: city labels behind the status bar
    ((0, 125, 560, 1051, 10), 22.25, 23.15),   # satellite view: the whole map, down to the nav bar
    ((0, 0, 560, 252, 10), 25.45, 26.00),      # navigation: the turn banner slides in (map shows around it)
    ((0, 0, 560, 64, 10), 26.00, 33.60),       # navigation: labels and road numbers behind the status bar
    ((0, 64, 24, 180, 10), 26.00, 33.60),      # navigation: map at the left edge of the banner and "Then" chip
    ((536, 64, 24, 116, 10), 26.00, 33.60),    # navigation: map at the right edge of the banner
    ((172, 176, 388, 76, 10), 26.00, 33.60),   # navigation: beside the "Then" chip
    ((0, 244, 560, 836, 10), 25.45, 33.60),    # navigation: the map, down to the ETA bar
], "screen3": [
    ((100, 928, 212, 46, 10), 21.22, 49.60),   # first Docs card: the document title
    ((500, 928, 60, 46, 10), 21.22, 49.60),    # second Docs card, cut off at the edge: its title
]}

CLIPS = {
    # Run 2: a Telugu message composed and sent by voice, no contact list.
    "clip1_telugu_message_sent": ("screen1", False, [
        (87.20, 93.70, 4.0),    # "తిన్నావా ఏం చేస్తున్నావ్ అని మెసేజ్ పెట్టు." → "ఒక్క నిమిషం, దీన్ని సిద్ధం చేస్తున్నాను…"
        (98.90, 100.20, 1.0),   # the "Send message to Prabhu?" card with the Telugu message
        (101.90, 102.60, 1.0),  # "ప్రభుకు ఈ మెసేజ్ పంపమంటారా?"
        (104.50, 105.50, 1.0),  # "పంపించేసేయ్."
        (105.50, 107.60, 1.0),  # "ఆ మెసేజ్ కూడా ప్రభుకి వెళ్లిపోయింది."
    ]),
    # Run 1: several contacts called Prabhu; "the last one in the list"; "Hi from Google Gemini" sent.
    "clip2_pick_contact_and_send": ("screen1", False, [
        (11.60, 12.70, 1.0),    # "WhatsApp open చేసి ప్రభు ki hi from Google Gemini అని మెసేజ్ పెట్టు."
        (17.90, 19.20, 1.0),    # "Multiple contacts match "Prabhu". Select one:" (rows blurred)
        (26.60, 28.30, 1.0),    # "ఈ లిస్ట్ లో లాస్ట్ నెంబర్."
        (37.00, 37.90, 1.0),    # "అది చూస్తున్నాను,"
        (47.20, 48.40, 1.0),    # card: Message: Hi from Google Gemini
        (73.10, 74.80, 1.0),    # "ప్రభుకి ఆ మెసేజ్ విజయవంతంగా వెళ్ళింది."
    ]),
    # Run 1: Gemini explains it can't press Send itself.
    "clip3_you_tap_send": ("screen1", False, [
        (58.40, 59.30, 1.0),    # "లేదు నువ్వు పంపించేసేయ్ నేను చెప్తున్న కదా."
        (59.30, 68.80, 3.0),    # "ఆండ్రాయిడ్ సెక్యూరిటీ రూల్స్ ప్రకారం… మీరే స్వయంగా ట్యాప్ చేయాల్సి ఉంటుంది…"
    ]),
    # Recording 2: from the Gemini overlay on the home screen, Maps opens and navigation starts by itself.
    "clip4_maps_navigation": ("screen2", True, [
        (18.60, 20.25, 1.0),    # Gemini listening on the home screen
        (20.25, 20.60, 1.0),    # Maps opens
        (22.30, 22.90, 1.0),    # map loading (blurred)
        (23.15, 23.85, 1.0),    # "Finding best route…"
        (25.50, 27.70, 1.0),    # navigation on: 4 hr 55 min, 220 km; Maps says "Turn left" at 25.6
                                # (starts after the turn banner settles: the slide-in shows town names)
    ]),
    # Recording 3: Gemini Live on the home screen pulls up Google Docs files (titles blurred).
    "clip5_docs_found": ("screen3", False, [
        (19.40, 23.60, 1.0),    # Gemini Live talking → the Docs result cards pop up
    ]),
    # Recording 3: asked to delete a Drive file, Gemini shows a Google Drive confirmation first.
    "clip6_drive_asks_before_delete": ("screen3", False, [
        (48.80, 50.60, 1.0),    # "Are you sure you want to proceed with this action? video_generation_0"
        (50.60, 55.10, 3.0),    # Cancel and Delete still greyed out
        (55.10, 56.80, 1.0),    # Cancel and Delete active: the choice is yours
    ]),
    # Recording 4: settings by voice. Ends on the flashlight to land on "ఫ్లాష్ లైట్ ఆన్ చెయ్ అంటే, టక్కున ఆన్!".
    "clip7_settings_by_voice": ("screen4", False, [
        (0.30, 2.00, 1.0),      # Bluetooth card: the switch flips on at 1.1
        (26.38, 27.60, 1.0),    # Do Not Disturb card, switching on at 26.5 (before 26.38: an old card, then blank)
        (6.80, 8.20, 1.0),      # Flashlight card, already on (6.8)
    ]),
}


def blur_chain(src):
    """Filter graph text: [0:v] → fps → blurred boxes; returns the parts and the last label."""
    parts = [f"[0:v]fps={FPS},setpts=PTS-STARTPTS[v0]"]
    cur = "v0"
    for k, ((x, y, w, h, r), a, b) in enumerate(BLUR.get(src, [])):
        parts.append(f"[{cur}]split[m{k}][c{k}]")
        lr = min(r, w // 2, h // 2)                  # boxblur needs radius <= half the plane size
        cr = min(lr, 8, w // 4, h // 4)              # chroma planes are half size (yuv420)
        parts.append(f"[c{k}]crop={w}:{h}:{x}:{y},boxblur=luma_radius={lr}:luma_power=3:chroma_radius={cr}[b{k}]")
        parts.append(f"[m{k}][b{k}]overlay={x}:{y}:enable='between(t,{a},{b})'[o{k}]")
        cur = f"o{k}"
    return parts, cur


def cut(name, src, audio, segs):
    n = len(segs)
    parts, cur = blur_chain(src)
    parts.append(f"[{cur}]split={n}" + "".join(f"[s{i}]" for i in range(n)))
    for i, (a, b, sp) in enumerate(segs):
        parts.append(f"[s{i}]trim=start={a}:end={b},setpts=(PTS-STARTPTS)/{sp}[t{i}]")
    parts.append("".join(f"[t{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[cat]")
    parts.append(f"[cat]tpad=stop_mode=clone:stop_duration={HOLD},format=yuv420p[out]")
    maps = ["-map", "[out]"]
    if audio:
        parts.append(f"[0:a]aresample=48000,asplit={n}" + "".join(f"[as{i}]" for i in range(n)))
        for i, (a, b, sp) in enumerate(segs):
            tempo = f",atempo={sp}" if sp != 1.0 else ""
            parts.append(f"[as{i}]atrim=start={a}:end={b},asetpts=PTS-STARTPTS{tempo},"
                         f"afade=t=in:d=0.02,afade=t=out:st={(b - a) / sp - 0.02:.3f}:d=0.02[at{i}]")
        parts.append("".join(f"[at{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1,apad=pad_dur={HOLD}[aout]")
        maps += ["-map", "[aout]", "-c:a", "aac", "-b:a", "160k", "-shortest"]
    OUT.mkdir(parents=True, exist_ok=True)
    dst = OUT / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(HERE / "sources" / f"{src}.mp4"),
                    "-filter_complex", ";".join(parts), *maps, "-r", str(FPS), "-c:v", "libx264", "-crf", "14",
                    "-preset", "slow", "-movflags", "+faststart", str(dst)], check=True)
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
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    for name, (src, audio, segs) in CLIPS.items():
        if only and not any(o in name for o in only):
            continue
        dst, dur = cut(name, src, audio, segs)
        if "--sheet" in sys.argv:
            sheet(dst, dur)
