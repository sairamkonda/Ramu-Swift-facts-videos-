#!/usr/bin/env python3
"""Render the gold-check reel (BIS hallmark + ibjarates.com) from the HeyGen avatar and two screen recordings.

  python3 videos/gold-check/render.py            # everything
  python3 videos/gold-check/render.py --reuse    # keep rendered shots + cards, redo captions, audio, final mix

This edit needs more than tools/build_reel.py does (avatar circle over screen recordings, English cards with
emoji that build up word by word, an "ibjarates.com" reveal, a spotlight on the 916 row), so it has its own script.
It reuses build_reel's timing helpers and make_music's original music + SFX.

Writes out/gold-check/final.mp4 (1080x1920, 30 fps, H.264 + AAC), final.srt and contact_sheet.jpg.
Sources (git-ignored) in sources/: avatar.mp4, bisapp.mp4, ibjarates.mp4, huid_card.mp4 (make_huid_card.py),
heygen_edit.mp4 (HeyGen's auto-edit of the same script; its MCX and "before you buy" graphics are reused, retimed
to this voice, cropped above HeyGen's burned-in captions).
"""
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
import build_reel as br  # noqa: E402
import make_music as mm  # noqa: E402

SRC = HERE / "sources"
AVATAR, BISAPP, IBJA, HUIDCARD = (SRC / f for f in ("avatar.mp4", "bisapp.mp4", "ibjarates.mp4", "huid_card.mp4"))
HEYGEN_EDIT = SRC / "heygen_edit.mp4"   # HeyGen's own auto-edit of the script: two of its graphics are reused
OUT = REPO / "out" / "gold-check"
TMP = REPO / "tmp" / "gold-check"
FONTS = REPO / "fonts"
BRAND = REPO / "brand"
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
W, H, FPS = 1080, 1920, 30

GOLD, YELLOW, WHITE, RED = (255, 200, 60), (255, 210, 63), (255, 255, 255), (255, 132, 116)
AVATAR_Y = 380              # full-screen avatar is lowered so the top band is free for the cards
PANEL_Y = 580               # screen recordings start here; the band above holds badge + card
CARD_TOP = 262              # top edge of the English cards
LAYER_Y, LAYER_H = 200, 480  # the cards are rendered into this horizontal band
CIRCLE = dict(x=34, y=1226, disc=230, box=254)   # avatar circle over screen recordings (bottom-left)
CIRCLE_CROP = (360, 360, 90, 110)                  # face square in the 624x1112 avatar

# ---------------------------------------------------------------------------------------------- script ---
# Line breaks in the HeyGen voice (seconds): tools/build_reel.align_boundaries best fit, checked against the pauses
# (each unit's pause count matches its clauses). Captions: (on-screen text, what is spoken, for timing weights).
UNITS = [
    ("U1", 0.0, 11.867, [
        ("లక్షలు పెట్టి గోల్డ్ కొంటాం…", "లక్షలు పెట్టి గోల్డ్ కొంటాం"),
        ("కానీ అది నిజంగా 22K ఏనా?", "కానీ అది నిజంగా ట్వంటీ టూ క్యారెట్ ఏనా"),
        ("రేట్ కరెక్ట్ ఏనా?", "రేట్ కరెక్ట్ ఏనా"),
        ("చివరిలో ఒక వెబ్‌సైట్ చెప్తా…", "చివరిలో ఒక వెబ్‌సైట్ చెప్తా"),
        ("అది తెలిస్తే,", "అది తెలిస్తే"),
        ("ఇంకా ఏ షాప్ లోనూ మోసపోరు!", "ఇంకా ఏ షాప్ లోనూ మోసపోరు")]),
    ("U2", 11.867, 23.531, [
        ("మీ నగల మీద 3 మార్క్స్ చూడండి", "మీ నగల మీద త్రీ మార్క్స్ చూడండి"),
        ("BIS లోగో,", "బి ఐ ఎస్ లోగో"),
        ("22K916,", "ట్వంటీ టూ క్యారెట్ నైన్ వన్ సిక్స్"),
        ("ఇంకా 6 అక్షరాల HUID కోడ్", "ఇంకా ఆరు అక్షరాల హెచ్ యు ఐ డి కోడ్"),
        ("ఇది ప్రతి నగకి", "ఇది ప్రతి నగకి"),
        ("సొంత ఆధార్ నెంబర్ లాంటిది!", "సొంత ఆధార్ నెంబర్ లాంటిది")]),
    ("U3a", 23.531, 28.779, [
        ("BIS Care యాప్ ఇన్‌స్టాల్ చేసి,", "బి ఐ ఎస్ కేర్ యాప్ ఇన్‌స్టాల్ చేసి"),
        ("Verify HUID లో", "వెరిఫై హెచ్ యు ఐ డి లో"),
        ("ఆ కోడ్ టైప్ చేస్తే…", "ఆ కోడ్ టైప్ చేస్తే")]),
    ("U3b", 28.779, 33.727, [
        ("జ్యువెలర్ ఎవరు,", "జ్యువెలర్ ఎవరు"),
        ("ప్యూరిటీతో పాటు,", "ప్యూరిటీతో పాటు"),
        ("నగ ఫోటో,", "నగ ఫోటో"),
        ("వెయిట్ కూడా వచ్చేస్తాయి!", "వెయిట్ కూడా వచ్చేస్తాయి")]),
    ("U4", 33.727, 46.419, [
        ("లైవ్ గోల్డ్ మార్కెట్ MCX,", "లైవ్ గోల్డ్ మార్కెట్ ఎం సి ఎక్స్"),
        ("మండే నుంచి ఫ్రైడే,", "మండే నుంచి ఫ్రైడే"),
        ("ఉదయం 9 AM నుంచి", "ఉదయం నైన్ నుంచి"),
        ("రాత్రి 11:55 PM వరకు", "రాత్రి ఎలెవెన్ ఫిఫ్టీ ఫైవ్ వరకు"),
        ("ఓపెన్ ఉంటుంది.", "ఓపెన్ ఉంటుంది"),
        ("అండ్ సాటర్డే, సండే,", "అండ్ సాటర్డే సండే"),
        ("ఇంకా కొన్ని", "ఇంకా కొన్ని"),
        ("పబ్లిక్ హాలిడేస్ రోజు మాత్రం,", "పబ్లిక్ హాలిడేస్ రోజు మాత్రం"),
        ("మార్కెట్ బంద్.", "మార్కెట్ బంద్")]),
    ("U5a", 46.419, 48.169, [
        ("ఇప్పుడు ఆ వెబ్‌సైట్ గురించి చూద్దాం…", "ఇప్పుడు ఆ వెబ్‌సైట్ గురించి చూద్దాం")]),
    ("U5b", 48.169, 53.145, [
        ("ibjarates.com!", "ఐ బి జె ఏ రేట్స్ డాట్ కామ్"),
        ("ఇదే ఇండియా మొత్తానికి", "ఇదే ఇండియా మొత్తానికి"),
        ("గోల్డ్ బెంచ్‌మార్క్ రేట్ అన్నమాట!", "గోల్డ్ బెంచ్‌మార్క్ రేట్ అన్నమాట")]),
    ("U6a", 53.145, 59.096, [
        ("రోజుకి 2 సార్లు,", "రోజుకి రెండు సార్లు"),
        ("మధ్యాహ్నం 12 తర్వాత,", "మధ్యాహ్నం ట్వెల్వ్ తర్వాత"),
        ("సాయంత్రం 5 తర్వాత,", "సాయంత్రం ఫైవ్ తర్వాత"),
        ("కొత్త రేట్ వస్తుంది.", "కొత్త రేట్ వస్తుంది")]),
    ("U6b", 59.096, 62.948, [
        ("22K నగలు అయితే,", "ట్వంటీ టూ క్యారెట్ నగలు అయితే"),
        ("916 రేట్ చూడండి.", "నైన్ వన్ సిక్స్ రేట్ చూడండి")]),
    ("U6c", 62.948, 66.313, [
        ("మీరు షాప్‌కి వెళ్ళే ముందు,", "మీరు షాప్‌కి వెళ్ళే ముందు"),
        ("ఒకసారి ఇది చెక్ చేసి వెళ్ళండి.", "ఒకసారి ఇది చెక్ చేసి వెళ్ళండి")]),
    ("U6d", 66.313, 69.286, [
        ("మేకింగ్ ఛార్జెస్,", "మేకింగ్ ఛార్జెస్"),
        ("అండ్ GST ఎక్స్‌ట్రా!", "అండ్ జి ఎస్ టి ఎక్స్‌ట్రా")]),
    ("U7", 69.286, 74.312, [
        ("మీ గెస్ ప్రకారం,", "మీ గెస్ ప్రకారం"),
        ("గోల్డ్ రేట్ ఇంకా తగ్గుతుందా?", "గోల్డ్ రేట్ ఇంకా తగ్గుతుందా"),
        ("పెరుగుతుందా?", "పెరుగుతుందా"),
        ("కామెంట్స్ లో చెప్పండి!", "కామెంట్స్ లో చెప్పండి")]),
    ("U8", 74.312, 78.772, [
        ("ఇలాంటి టిప్స్ కోసం,", "ఇలాంటి టిప్స్ కోసం"),
        ("Ramu Swift Facts ని", "రాము స్విఫ్ట్ ఫ్యాక్ట్స్ ని"),
        ("ఫాలో అవ్వండి!", "ఫాలో అవ్వండి")]),
]

# Visual plan, in output time (= avatar time). Screen clips: (source in, source out, source row shown at the
# panel top). Skipped on purpose: bisapp 0:30-0:31, 0:53-0:56, 1:30-1:43 and ibjarates 0:52-0:54, 1:13 (personal
# details, contacts, location), so no blur boxes are needed; the status bar is cropped off by the panel.
SHOTS = [
    ("avatar", 0.0, 23.531, {}),
    ("screen", 23.531, 28.779, dict(src=BISAPP, circle="pop",
                                    clips=[(13.35, 14.5, 300), (15.0, 16.6, 110), (25.9, 28.25, 110)])),
    ("huid", 28.779, 33.727, dict(circle="on")),
    ("graphic", 33.727, 46.419, dict(g="mcx")),
    ("avatar", 46.419, 48.169, {}),
    ("reveal", 48.169, 49.94, {}),
    ("screen", 49.94, 53.145, dict(src=IBJA, circle="pop", clips=[(0.2, 1.4, 110), (3.2, 5.2, 110)])),
    ("screen", 53.145, 59.096, dict(src=IBJA, circle="on", clips=[(14.0, 20.2, 500)])),
    ("spot", 59.096, 62.948, dict(circle="on")),
    ("graphic", 62.948, 69.286, dict(g="buy")),
    ("avatar", 69.286, 78.772, {}),
]


def shot_start(kind):
    return next(a for k, a, _, _ in SHOTS if k == kind)


# HeyGen graphics: source rows kept (above HeyGen's captions), (output time, source time) keypoints that retime the
# graphic to this voice (equal source times = hold), and source times where an element pops in (for a pop sound).
GRAPHICS = {
    "mcx": dict(rows=(70, 906), events=[34.72, 35.52, 39.76],   # title, Mon-Fri panel, MARKET CLOSED
                keys=[(33.727, 34.62), (34.00, 34.90), (35.25, 35.45), (36.30, 36.50), (41.05, 39.70),
                      (41.80, 40.45), (46.419, 46.45)]),
    "buy": dict(rows=(20, 760), events=[65.75, 66.70, 67.92, 69.10],   # header, 916 rate, making, GST
                keys=[(62.948, 65.55), (63.60, 66.20), (64.75, 66.62), (65.00, 66.87), (66.45, 67.85),
                      (66.70, 68.10), (67.75, 69.05), (68.00, 69.30), (69.286, 69.30)]),
}
GFX_BOX = (1000, 258, 1468)   # max width, top, bottom of the framed graphic


def graphic_geometry(name):
    y0, y1 = GRAPHICS[name]["rows"]
    sc = min(GFX_BOX[0] / 624, (GFX_BOX[2] - GFX_BOX[1]) / (y1 - y0))
    gw, gh = int(624 * sc) // 2 * 2, int((y1 - y0) * sc) // 2 * 2
    return gw, gh, (W - gw) // 2, GFX_BOX[1] + (GFX_BOX[2] - GFX_BOX[1] - gh) // 2


def graphic_event_times(name):
    keys = GRAPHICS[name]["keys"]
    out = []
    for e in GRAPHICS[name]["events"]:
        for (m0, s0), (m1, s1) in zip(keys, keys[1:]):
            if s0 <= e <= s1 and s1 > s0:
                out.append(m0 + (e - s0) / (s1 - s0) * (m1 - m0))
                break
    return out
SPOT_STILL, SPOT_SRC_Y, SPOT_ROW = 77.0, 1000, (1500, 1660)   # clean table frame; Gold 916 row band (source px)


# English cards: lines of (text, colour, step); a token shows from steps[step]. Times follow the voice.
# The MCX card ("Live MCX: Mon-Fri, 9 AM - 11:55 PM | Closed Sat, Sun & select holidays") and the "+ Making charges
# + GST extra" card are carried by the HeyGen graphics shown at those lines, so they are not drawn here.
def card_specs(ec_start):
    w, y, r = WHITE, YELLOW, RED
    return [
        Card([0.15], 11.70, [[("Is your gold", w, 0)], [("REALLY 22K? 🤔", y, 0)]], scales=[0.9, 1.15]),
        Card([14.30, 15.92, 18.22], 23.40,
             [[("BIS logo", y, 0), (" + ", w, 1), ("22K916", y, 1)], [("+ 6-digit ", w, 2), ("HUID", y, 2)]]),
        Card([23.70, 25.85, 31.50], 33.62,
             [[("BIS Care", w, 0), (" → ", y, 1), ("Verify HUID", y, 1)], [("→ ", y, 2), ("photo + weight", y, 2)]]),
        Card([49.97], 53.05, [[("🔥 ", w, 0), ("ibjarates.com", y, 0)], [("India's gold benchmark", w, 0)]],
             scales=[1.0, 0.8]),
        Card([53.35, 56.40, 59.40], 62.85,
             [[("Updates ", w, 0), ("~12 PM", y, 0), (" & ", w, 1), ("~5 PM", y, 1)],
              [("22K = ", w, 2), ("“916”", y, 2), (" rate", w, 2)]]),
        Card([69.55, 73.20], ec_start - 0.05,
             [[("Gold rate: ⬆️ or ⬇️?", w, 0)], [("Comment below! 👇", y, 1)]]),
    ]


# ---------------------------------------------------------------------------------------------- helpers ---
def run(cmd):
    return br.run([str(c) for c in cmd])


def frame_of(t):
    return int(round(t * FPS))


def ease_out_back(u):
    u = max(0.0, min(1.0, u))
    return 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2


def ease(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.RAQM)


EMO = ImageFont.truetype(EMOJI_FONT, 109)   # the colour-bitmap emoji font only renders at 109 px


def is_emoji(ch):
    return ord(ch) >= 0x1F000 or ch in "⬆⬇"


def emoji_img(ch, height):
    im = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20, 20), ch, font=EMO, embedded_color=True)
    im = im.crop(im.getbbox())
    s = height / im.height
    return im.resize((max(1, round(im.width * s)), int(height)), Image.LANCZOS)


def comp(dst, src, x, y):
    """alpha_composite that allows the source to hang off the left/top edge."""
    x, y = int(x), int(y)
    if x < 0 or y < 0:
        src = src.crop((max(0, -x), max(0, -y), src.width, src.height))
        x, y = max(0, x), max(0, y)
    if src.width > 0 and src.height > 0:
        dst.alpha_composite(src.crop((0, 0, min(src.width, dst.width - x), min(src.height, dst.height - y))), (x, y))


def encode(inputs, graph, frames, out):
    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + [
        "-filter_complex", graph, "-map", "[v]", "-an", "-frames:v", str(frames), "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", str(out)]
    run(cmd)
    got = int(br.probe(out, "stream=nb_frames")[0])
    if got != frames:   # a short piece would push every later shot out of sync with the voice
        raise SystemExit(f"{out.name}: rendered {got} frames, expected {frames}")
    return out


# --------------------------------------------------------------------------------------------- graphics ---
def make_static_assets():
    ss = 4
    d = CIRCLE["disc"]
    m = Image.new("L", (d * ss, d * ss), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d * ss - 1, d * ss - 1], fill=255)
    m.resize((d, d), Image.LANCZOS).save(TMP / "circle_mask.png")

    b = CIRCLE["box"]
    c = b / 2
    ring = Image.new("RGBA", (b * ss, b * ss), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    r_out, r_in = (b / 2 - 1) * ss, (d / 2 - 1) * ss
    rd.ellipse([c * ss - r_out, c * ss - r_out, c * ss + r_out, c * ss + r_out], fill=GOLD + (255,))
    rd.ellipse([c * ss - r_in, c * ss - r_in, c * ss + r_in, c * ss + r_in], fill=(0, 0, 0, 0))
    ring.resize((b, b), Image.LANCZOS).save(TMP / "circle_ring.png")

    # full-screen avatar: soft top edge so it melts into the blurred band above it
    fm = np.full((1925, W), 255, np.uint8)
    ramp = np.linspace(0, 1, 170)
    fm[:170] = (255 * ramp * ramp * (3 - 2 * ramp))[:, None]
    Image.fromarray(fm, "L").save(TMP / "avatar_feather.png")


def circle_graph(base, first_input, pop):
    """Avatar face in a gold ring, over [base]. Inputs from first_input: avatar, mask, ring."""
    a, mk, rg = first_input, first_input + 1, first_input + 2
    cw, chh, cx, cy = CIRCLE_CROP
    d, b = CIRCLE["disc"], CIRCLE["box"]
    pad = (b - d) // 2
    g = (f"[{a}:v]fps={FPS},setpts=PTS-STARTPTS,crop={cw}:{chh}:{cx}:{cy},scale={d}:{d}:flags=lanczos,"
         f"format=rgba[av];[{mk}:v]format=gray[mk];[av][mk]alphamerge,"
         f"pad={b}:{b}:{pad}:{pad}:color=black@0[disc];[disc][{rg}:v]overlay=0:0:shortest=1[circ0];")
    if pop:
        e = "min(t/0.32,1)"
        g += (f"[circ0]scale=w='max(2,trunc({b}*(1+2.70158*pow({e}-1,3)+1.70158*pow({e}-1,2))))':h=-1:"
              f"eval=frame[circ];")
    else:
        g += "[circ0]null[circ];"
    cxo, cyo = CIRCLE["x"] + b / 2, CIRCLE["y"] + b / 2
    g += f"[{base}][circ]overlay=x='{cxo}-w/2':y='{cyo}-h/2':eof_action=pass,format=yuv420p[v]"
    return g


def circle_inputs(t0, dur):
    return ["-ss", f"{t0:.3f}", "-t", f"{dur + 1:.3f}", "-i", str(AVATAR),
            "-loop", "1", "-i", str(TMP / "circle_mask.png"), "-loop", "1", "-i", str(TMP / "circle_ring.png")]


class Pieces:
    def __init__(self):
        self.n = 0
        self.list = []

    def path(self):
        self.n += 1
        return TMP / f"p{self.n:03d}.mp4"

    def avatar(self, a, b):
        frames = frame_of(b) - frame_of(a)
        g = (f"[0:v]fps={FPS},setpts=PTS-STARTPTS,scale={W}:1925:flags=lanczos,setsar=1,unsharp=5:5:0.45,"
             f"split[a][b];[b]scale=270:481,boxblur=8:2,scale={W}:1925,crop={W}:{H}:0:0,eq=brightness=-0.05[bg];"
             f"[a]format=rgba[fa];[1:v]format=gray[m];[fa][m]alphamerge[fg];"
             f"[bg][fg]overlay=0:{AVATAR_Y}:shortest=1,format=yuv420p,"
             f"tpad=stop_mode=clone:stop_duration=1,trim=end_frame={frames},setpts=PTS-STARTPTS[v]")
        inputs = ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(AVATAR),
                  "-loop", "1", "-i", str(TMP / "avatar_feather.png")]
        self.list.append(encode(inputs, g, frames, self.path()))

    def screen(self, a, b, src, clips, circle):
        total = frame_of(b) - frame_of(a)
        lens = [o - i for i, o, _ in clips]
        alloc, acc = [], 0
        for k, ln in enumerate(lens):
            f = total - acc if k == len(lens) - 1 else int(round(total * ln / sum(lens)))
            alloc.append(f)
            acc += f
        t = a
        for k, ((t_in, t_out, src_y), frames) in enumerate(zip(clips, alloc)):
            want = frames / FPS
            speed = min(max(want / (t_out - t_in), 0.6), 1.4)   # <1 speeds the recording up
            ph = H - PANEL_Y
            g = (f"[0:v]fps={FPS},setpts=PTS-STARTPTS,setpts=PTS*{speed:.4f},fps={FPS},split[p][q];"
                 f"[q]crop={W}:{H}:0:240,scale=270:480,boxblur=6:2,scale={W}:{H},"
                 f"eq=brightness=-0.24:saturation=0.85[bg];[p]crop={W}:{ph}:0:{src_y}[pan];"
                 f"[bg][pan]overlay=0:{PANEL_Y},drawbox=x=0:y={PANEL_Y - 6}:w={W}:h=6:color=0xFFC83C@1:t=fill,"
                 f"setsar=1,tpad=stop_mode=clone:stop_duration={want + 1:.2f},trim=end_frame={frames},"
                 f"setpts=PTS-STARTPTS[s];")
            inputs = ["-ss", f"{t_in:.3f}", "-t", f"{t_out - t_in:.3f}", "-i", str(src)]
            fa = frame_of(t)
            inputs += circle_inputs(fa / FPS, frames / FPS)
            g += circle_graph("s", 1, pop=(circle == "pop" and k == 0))
            self.list.append(encode(inputs, g, frames, self.path()))
            t = (fa + frames) / FPS

    def huid(self, a, b):
        frames = frame_of(b) - frame_of(a)
        g = (f"[0:v]fps={FPS},setpts=PTS-STARTPTS,setsar=1,tpad=stop_mode=clone:stop_duration=1,"
             f"trim=end_frame={frames}[s];" + circle_graph("s", 1, pop=False))
        inputs = ["-i", str(HUIDCARD)] + circle_inputs(frame_of(a) / FPS, frames / FPS)
        self.list.append(encode(inputs, g, frames, self.path()))

    def graphic(self, name):
        """A HeyGen graphic as a gold-framed card over the blurred avatar backdrop, retimed piece by piece."""
        y0, y1 = GRAPHICS[name]["rows"]
        gw, gh, gx, gy = graphic_geometry(name)
        mask, frame = TMP / f"gfx_{name}_mask.png", TMP / f"gfx_{name}_frame.png"
        ss = 2
        m = Image.new("L", (gw * ss, gh * ss), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, gw * ss - 1, gh * ss - 1], radius=26 * ss, fill=255)
        m.resize((gw, gh), Image.LANCZOS).save(mask)
        fr = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([gx - 6, gy + 10, gx + gw + 6, gy + gh + 22], radius=34,
                                             fill=(0, 0, 0, 170))
        fr.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
        ring = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
        ImageDraw.Draw(ring).rounded_rectangle([(gx - 7) * ss, (gy - 7) * ss, (gx + gw + 7) * ss, (gy + gh + 7) * ss],
                                               radius=33 * ss, outline=GOLD + (255,), width=7 * ss)
        fr.alpha_composite(ring.resize((W, H), Image.LANCZOS))
        fr.save(frame)
        keys = GRAPHICS[name]["keys"]
        for (m0, s0), (m1, s1) in zip(keys, keys[1:]):
            frames = frame_of(m1) - frame_of(m0)
            want = frames / FPS
            hold = s1 - s0 < 0.05
            src_len = 0.2 if hold else s1 - s0
            speed = 1.0 if hold else want / src_len
            g = (f"[0:v]fps={FPS},setpts=PTS-STARTPTS,setpts=PTS*{speed:.4f},fps={FPS},"
                 f"crop=624:{y1 - y0}:0:{y0},scale={gw}:{gh}:flags=lanczos,format=rgba,"
                 f"tpad=stop_mode=clone:stop_duration={want + 1:.2f}[g0];[2:v]format=gray[gm];[g0][gm]alphamerge[g];"
                 f"[1:v]fps={FPS},setpts=PTS-STARTPTS,scale={W}:1925,scale=270:481,boxblur=8:2,scale={W}:1925,"
                 f"crop={W}:{H}:0:0,eq=brightness=-0.14[bg];[bg][3:v]overlay=0:0[bgf];"
                 f"[bgf][g]overlay={gx}:{gy},trim=end_frame={frames},setpts=PTS-STARTPTS,format=yuv420p,setsar=1[v]")
            t0 = frame_of(m0) / FPS
            inputs = ["-ss", f"{s0:.3f}", "-t", f"{src_len:.3f}", "-i", str(HEYGEN_EDIT),
                      "-ss", f"{t0:.3f}", "-t", f"{want + 1:.3f}", "-i", str(AVATAR),
                      "-loop", "1", "-i", str(mask), "-loop", "1", "-i", str(frame)]
            self.list.append(encode(inputs, g, frames, self.path()))

    def frames_piece(self, a, b, render_fn, circle):
        frames = frame_of(b) - frame_of(a)
        d = TMP / f"seq{self.n + 1:03d}"
        d.mkdir()
        for i in range(frames):
            render_fn(i, frames).save(d / f"{i:04d}.png", compress_level=1)
        inputs = ["-framerate", str(FPS), "-i", str(d / "%04d.png")]
        if circle:
            inputs += circle_inputs(frame_of(a) / FPS, frames / FPS)
            g = f"[0:v]format=yuv420p,setsar=1[s];" + circle_graph("s", 1, pop=False)
        else:
            g = "[0:v]format=yuv420p,setsar=1[v]"
        self.list.append(encode(inputs, g, frames, self.path()))


def reveal_renderer():
    """'ibjarates.com' pops in over a dark gold burst with turning rays, a flash and twinkling sparkles."""
    yy, xx = np.mgrid[0:H, 0:W]
    dist = np.sqrt((xx - 540) ** 2 + ((yy - 880) * 0.85) ** 2) / 1100
    k = np.clip(dist, 0, 1)[..., None] ** 0.8
    inner, outer = np.array([96, 64, 6]), np.array([7, 9, 22])
    bg = Image.fromarray((inner * (1 - k) + outer * k).astype(np.uint8), "RGB").convert("RGBA")
    R = 2300
    rays = Image.new("RGBA", (R, R), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for i in range(18):
        a0 = i * 20
        rd.pieslice([0, 0, R, R], a0, a0 + 9, fill=(255, 205, 90, 26))
    rays = rays.filter(ImageFilter.GaussianBlur(3))

    f = font("InterDisplay-Black.otf", 200)
    text = "ibjarates.com"
    while f.getlength(text) > 930:
        f = font("InterDisplay-Black.otf", f.size - 4)
    tw = int(f.getlength(text)) + 80
    th = int(f.size * 1.5)
    mask = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(mask).text((tw / 2, th / 2), text, font=f, anchor="mm", fill=255)
    stroke = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(stroke).text((tw / 2, th / 2), text, font=f, anchor="mm", fill=255, stroke_width=9)
    grad = np.linspace(0, 1, th)[:, None, None]
    top, bot = np.array([255, 240, 170]), np.array([236, 160, 18])
    fill = Image.fromarray(np.broadcast_to(top * (1 - grad) + bot * grad, (th, tw, 3)).astype(np.uint8), "RGB")
    sprite = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (tw, th), (0, 0, 0, 255))
    shadow.putalpha(stroke.filter(ImageFilter.GaussianBlur(14)).point(lambda v: v * 0.8))
    sprite.alpha_composite(shadow, (0, 0))
    sprite.paste(Image.new("RGB", (tw, th), (52, 30, 0)), (0, 0), stroke)
    sprite.paste(fill, (0, 0), mask)
    sparkles = [(170, 700, 26, 0.0), (930, 690, 34, 1.3), (880, 1080, 22, 2.1), (210, 1060, 30, 0.7),
                (540, 640, 20, 1.8), (560, 1130, 24, 2.6)]

    def star(draw, x, y, s, alpha):
        c = (255, 236, 160, int(255 * alpha))
        draw.polygon([(x, y - s), (x + s * 0.22, y - s * 0.22), (x + s, y), (x + s * 0.22, y + s * 0.22),
                      (x, y + s), (x - s * 0.22, y + s * 0.22), (x - s, y), (x - s * 0.22, y - s * 0.22)], fill=c)

    def render(i, n):
        im = bg.copy()
        rot = rays.rotate(i * 0.9, resample=Image.BICUBIC)
        comp(im, rot, 540 - R // 2, 880 - R // 2)
        sc = 0.25 + 0.75 * ease_out_back(i / 10) if i < 10 else 1 + 0.05 * (i - 10) / max(1, n - 10)
        sw, sh = max(1, int(tw * sc)), max(1, int(th * sc))
        s = sprite.resize((sw, sh), Image.LANCZOS)
        comp(im, s, 540 - sw // 2, 880 - sh // 2)
        d = ImageDraw.Draw(im, "RGBA")
        if i >= 6:
            for x, y, sz, ph in sparkles:
                a = max(0.0, math.sin((i - 6) / 4.5 + ph * 2.4))
                star(d, x, y, sz * (0.6 + 0.4 * a), a)
        if i < 6:
            im.alpha_composite(Image.new("RGBA", (W, H), (255, 246, 214, int(210 * (1 - i / 6)))))
        return im.convert("RGB")
    return render


def spot_renderer():
    """The live table; the Gold 916 row lifts out, the rest dims, a gold outline glows (pulses on '916')."""
    png = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(SPOT_STILL), "-i", str(IBJA), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    from io import BytesIO
    still = Image.open(BytesIO(png)).convert("RGB")
    bg = still.crop((0, 240, W, 240 + H)).resize((270, 480)).filter(ImageFilter.GaussianBlur(6)).resize((W, H))
    bg = ImageEnhance.Brightness(ImageEnhance.Color(bg).enhance(0.85)).enhance(0.72)
    base = bg.copy()
    base.paste(still.crop((0, SPOT_SRC_Y, W, SPOT_SRC_Y + H - PANEL_Y)), (0, PANEL_Y))
    bd = ImageDraw.Draw(base)
    bd.rectangle([0, PANEL_Y - 6, W, PANEL_Y - 1], fill=GOLD)
    nav_top = PANEL_Y + (2290 - SPOT_SRC_Y)            # hide the phone's navigation bar
    bd.rectangle([0, nav_top, W, H], fill=still.getpixel((540, 2280)))
    base = base.convert("RGBA")
    r0, r1 = SPOT_ROW
    x0, x1, pivot = 40, 950, 480
    row = still.crop((x0, r0, x1, r1)).convert("RGBA")
    oy = PANEL_Y + (r0 - SPOT_SRC_Y)                   # row top on screen
    pulse_at = 61.39 - shot_start("spot")              # "నైన్ వన్ సిక్స్ రేట్ చూడండి"

    def render(i, n):
        t = i / FPS
        u = ease_out_back((t - 0.3) / 0.45) if t > 0.3 else 0.0
        dim = ease((t - 0.3) / 0.35)
        im = base.copy()
        if dim > 0:
            im.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(150 * dim))))
            ImageDraw.Draw(im).rectangle([0, PANEL_Y - 6, W, PANEL_Y - 1], fill=GOLD)
        if u > 0:
            s = 1 + 0.07 * u
            lift = -60 * u
            rw, rh = int(row.width * s), int(row.height * s)
            lx = int(pivot + (x0 - pivot) * s)
            ly = int(oy + (r1 - r0) / 2 - rh / 2 + lift)
            glow_k = 0.55 + 0.45 * math.exp(-((t - pulse_at) / 0.25) ** 2) if t > 0.6 else u
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ld = ImageDraw.Draw(layer)
            ld.rounded_rectangle([lx - 8, ly + 6, lx + rw + 8, ly + rh + 22], radius=24, fill=(0, 0, 0, 150))
            ld.rounded_rectangle([lx - 14, ly - 14, lx + rw + 14, ly + rh + 14], radius=26,
                                 outline=GOLD + (int(255 * min(1, glow_k)),), width=16)
            layer = layer.filter(ImageFilter.GaussianBlur(10))
            im.alpha_composite(layer)
            im.alpha_composite(row.resize((rw, rh), Image.LANCZOS), (lx, ly))
            ImageDraw.Draw(im).rounded_rectangle([lx - 6, ly - 6, lx + rw + 6, ly + rh + 6], radius=20,
                                                 outline=GOLD, width=6)
        return im.convert("RGB")
    return render


class Card:
    PAD_X, PAD_Y, MAXW, M = 46, 28, 900, 40

    def __init__(self, steps, end, lines, scales=None):
        self.steps, self.end, self.lines = steps, end, lines
        self.scales = scales or [1.0] * len(lines)
        size = 74
        while size > 36 and max(self.line_width(i, size) for i in range(len(lines))) > self.MAXW:
            size -= 2
        self.size = size
        self.fs = [int(size * s) for s in self.scales]
        self.lw = [self.line_width(i, size) for i in range(len(lines))]
        self.lh = [int(f * 1.28) for f in self.fs]
        self.bw = max(self.lw) + 2 * self.PAD_X
        self.first_step = [min(tok[2] for tok in ln) for ln in lines]
        self.full_h = self.box_h(len(steps) - 1)
        self.cache = {}

    @staticmethod
    def runs(text):
        text = text.replace("️", "")
        out = []
        for ch in text:
            e = is_emoji(ch)
            if out and out[-1][1] == e and not e:
                out[-1][0] += ch
            else:
                out.append([ch, e])
        return out

    def line_width(self, i, size):
        fs = int(size * self.scales[i])
        f = font("Inter-ExtraBold.otf", fs)
        wdt = 0
        for text, _, _ in self.lines[i]:
            for r, e in self.runs(text):
                wdt += emoji_img(r, fs * 1.02).width + 6 if e else f.getlength(r)
        return int(wdt)

    def box_h(self, step):
        n = sum(1 for s in self.first_step if s <= step)
        return 2 * self.PAD_Y + sum(self.lh[:n])

    def render(self, step, frac=1.0, bh=None):
        bh = bh or self.box_h(step)
        M = self.M
        im = Image.new("RGBA", (self.bw + 2 * M, self.full_h + 2 * M), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([M, M + 10, M + self.bw, M + bh + 10], radius=32, fill=(0, 0, 0, 140))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
        ss = 2
        box = Image.new("RGBA", ((self.bw + 2) * ss, (bh + 2) * ss), (0, 0, 0, 0))
        ImageDraw.Draw(box).rounded_rectangle([ss, ss, (self.bw + 1) * ss - 1, (bh + 1) * ss - 1], radius=32 * ss,
                                              fill=(14, 16, 30, 226), outline=GOLD + (255,), width=5 * ss)
        im.alpha_composite(box.resize((self.bw + 2, bh + 2), Image.LANCZOS), (M - 1, M - 1))
        d = ImageDraw.Draw(im, "RGBA")
        y = M + self.PAD_Y
        for i, ln in enumerate(self.lines):
            if self.first_step[i] > step:
                break
            fs = self.fs[i]
            f = font("Inter-ExtraBold.otf", fs)
            x = M + (self.bw - self.lw[i]) / 2
            cy = y + self.lh[i] / 2
            for text, col, st in ln:
                a = 1.0 if st < step else (frac if st == step else 0.0)
                for r, e in self.runs(text):
                    if e:
                        em = emoji_img(r, fs * 1.02)
                        if a > 0:
                            em2 = em.copy()
                            em2.putalpha(em.getchannel("A").point(lambda v, a=a: int(v * a)))
                            im.alpha_composite(em2, (int(x + 3), int(cy - em.height / 2)))
                        x += em.width + 6
                    else:
                        if a > 0:
                            d.text((x, cy), r, font=f, anchor="lm", fill=col + (int(255 * a),))
                        x += f.getlength(r)
            y += self.lh[i]
        return im

    def state(self, t):
        """(cache key or None, image, scale, alpha) at time t, or None when hidden."""
        if t < self.steps[0] or t >= self.end:
            return None
        j = max(k for k, s in enumerate(self.steps) if s <= t)
        frac = 1.0 if j == 0 else min(1.0, (t - self.steps[j]) / 0.16)
        u = t - self.steps[0]
        sc, al = 1.0, 1.0
        if u < 0.32:
            sc, al = 0.5 + 0.5 * ease_out_back(u / 0.32), min(1.0, u / 0.12)
        left = self.end - t
        if left < 0.2:
            al = min(al, left / 0.2)
            sc *= 0.93 + 0.07 * left / 0.2
        if frac < 1.0:
            bh = int(self.box_h(j - 1) + (self.box_h(j) - self.box_h(j - 1)) * ease(frac))
            return None, self.render(j, frac, bh), sc, al
        if j not in self.cache:
            self.cache[j] = self.render(j)
        return (id(self), j), self.cache[j], sc, al


def cards_layer(cards, total, path):
    n = frame_of(total)
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s",
                             f"{W}x{LAYER_H}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb",
                             str(path)], stdin=subprocess.PIPE)
    blank = bytes(W * LAYER_H * 4)
    static = {}
    for f in range(n):
        t = f / FPS
        out = None
        for c in cards:
            st = c.state(t)
            if not st:
                continue
            key, img, sc, al = st
            if key and sc == 1.0 and al == 1.0:
                if key not in static:
                    lay = Image.new("RGBA", (W, LAYER_H), (0, 0, 0, 0))
                    comp(lay, img, W // 2 - img.width // 2, CARD_TOP - LAYER_Y - c.M)
                    static[key] = lay.tobytes()
                out = static[key]
                continue
            lay = Image.new("RGBA", (W, LAYER_H), (0, 0, 0, 0))
            im = img
            if al < 1.0:
                im = img.copy()
                im.putalpha(img.getchannel("A").point(lambda v, al=al: int(v * al)))
            cx, cy = W / 2, CARD_TOP - LAYER_Y + c.box_h(0) / 2   # pop from the centre of the first box
            if sc != 1.0:
                im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
            top0 = CARD_TOP - LAYER_Y - c.M
            comp(lay, im, cx - im.width / 2, cy - (cy - top0) * sc)
            out = lay.tobytes()
        proc.stdin.write(out or blank)
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("cards layer encode failed")
    return path


# --------------------------------------------------------------------------------------------- captions ---
def speech_segments(a, b, pauses):
    segs = [(a, b)]
    for ps, pe in pauses:
        nxt = []
        for x, y in segs:
            if pe <= x or ps >= y:
                nxt.append((x, y))
                continue
            if ps > x:
                nxt.append((x, ps))
            if pe < y:
                nxt.append((pe, y))
        segs = [g for g in nxt if g[1] - g[0] > 0.08]
    return segs


def caption_events(pauses):
    """Place each unit's caption chunks on its speech. A best-fit search (like build_reel's line breaks) keeps the
    speaking speed even across chunks and prefers to start a chunk where speech resumes after a pause."""
    ev = []
    for uid, a, b, chunks in UNITS:
        segs = speech_segments(a, b, pauses)

        def sp(x, y):
            return sum(max(0.0, min(y, e) - max(x, s)) for s, e in segs)
        syl = [br.syllables(spoken) for _, spoken in chunks]
        rate = sum(syl) / sp(a, b)
        onsets = {round(x, 3) for x, _ in segs}
        gap_before = {round(segs[i][0], 3): segs[i][0] - segs[i - 1][1] for i in range(1, len(segs))}
        LONG = 0.38   # a pause this long is a sentence or comma break in the script

        def inner_long(x, y):   # long pauses strictly inside a chunk
            return sum(1 for i in range(1, len(segs)) if segs[i - 1][1] > x + 0.05 and segs[i][0] < y - 0.05
                       and segs[i][0] - segs[i - 1][1] >= LONG)
        grid = sorted(onsets | {round(x + k * 0.05, 3) for x, y in segs for k in range(1, int((y - x) / 0.05))})
        first, last = segs[0][0], segs[-1][1]
        cand = [first] + [g for g in grid if g > first + 0.2] + [last]
        n, m, INF = len(chunks), len(cand), float("inf")
        dp = [[INF] * m for _ in range(n + 1)]
        back = [[0] * m for _ in range(n + 1)]
        dp[0][0] = 0.0
        for k in range(1, n + 1):
            for j in range(1, m):
                if (k == n) != (j == m - 1):
                    continue
                punct = chunks[k - 1][0].rstrip()[-1] in ",.?!…"
                pen = 0.0
                if k < n:
                    cj = round(cand[j], 3)
                    pen = 0.0 if cj in onsets else (0.8 if punct else 0.15)
                    if gap_before.get(cj, 0) >= LONG and not punct:
                        pen += 0.7      # a long pause after a chunk with no punctuation in the script
                for i in range(j):
                    if dp[k - 1][i] == INF or cand[j] - cand[i] < 0.3:
                        continue
                    d = max(sp(cand[i], cand[j]), 0.05)
                    c = (dp[k - 1][i] + math.log(d * rate / syl[k - 1]) ** 2 * syl[k - 1] / 10 + pen
                         + 0.7 * inner_long(cand[i], cand[j]))
                    if c < dp[k][j]:
                        dp[k][j], back[k][j] = c, i
        idx, j = [], m - 1
        for k in range(n, 0, -1):
            j = back[k][j]
            idx.append(j)
        starts = [cand[i] for i in reversed(idx)]
        for i, (cap, _) in enumerate(chunks):
            s = starts[i]
            if i + 1 < n:
                nxt = starts[i + 1]
                spoken_end = max((min(y, nxt) for x, y in segs if x < nxt), default=nxt)
                e = nxt if nxt - spoken_end < 0.5 else spoken_end + 0.25
            else:
                e = min(b, last + 0.3)
            ev.append((max(0.0, s - 0.06), e - 0.06, cap.rstrip(",.")))
    return ev


CAP_EM = 72      # caption size in pixels per em (libass sizes by line height, so the ASS size is scaled below)


def ass_caption_size():
    from fontTools.ttLib import TTFont
    f = TTFont(str(FONTS / "Ramabhadra-Regular.ttf"))
    return round(CAP_EM * (f["hhea"].ascent - f["hhea"].descent) / f["head"].unitsPerEm)


def ass_text(cap, fs_scale, fs):
    out = []
    for tok in cap.split(" "):
        if any(c.isascii() and c.isalnum() for c in tok):
            out.append(r"{\c&H3FD2FF&}" + tok + r"{\c&HFFFFFF&}")
        else:
            out.append(tok)
    pre = r"{\fscx92\fscy92\t(0,110,\fscx100\fscy100)}"
    if fs_scale < 1:
        pre = rf"{{\fs{int(fs * fs_scale)}}}" + pre
    return pre + " ".join(out)


def write_captions(events, total):
    f = font("Ramabhadra-Regular.ttf", CAP_EM)
    fs = ass_caption_size()
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Ramabhadra,{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,6,2,2,60,60,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows = []
    for a, b, cap in events:
        wdt = f.getlength(cap)
        rows.append(f"Dialogue: 0,{br.Builder.ts_ass(a)},{br.Builder.ts_ass(b)},Cap,,0,0,0,,"
                    + ass_text(cap, min(1.0, 940 / wdt), fs))
    ass = TMP / "captions.ass"
    ass.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
    srt = OUT / "final.srt"
    srt.write_text("\n".join(f"{i}\n{br.Builder.ts_srt(a)} --> {br.Builder.ts_srt(b)}\n{t}\n"
                             for i, (a, b, t) in enumerate(events, 1)), encoding="utf-8")
    return ass, srt


# ------------------------------------------------------------------------------------------------ audio ---
def music_and_sfx(cards, total, ec_start):
    music = mm.write_wav(TMP / "music.wav", mm.music("upbeat", total + 0.5))
    track = np.zeros(int((total + 0.5) * mm.SR))
    whoosh, riser, boom, chime = mm.whoosh(), mm.riser(), mm.boom(), mm.chime()
    pop1, pop2 = mm.pop(), mm.pop(dur=0.12, low=420.0, high=1300.0)
    ding = mm.pop(dur=0.3, low=900.0, high=2200.0)
    for kind, a, _, _ in SHOTS[1:]:
        if kind == "reveal":
            mm.place(track, riser, a - len(riser) / mm.SR, 0.55)
            mm.place(track, boom, a, 0.95)
        else:
            mm.place(track, whoosh, max(0.0, a - 0.28), 0.6 if a == 53.145 else 0.9)
    for c in cards:
        for k, s in enumerate(c.steps):
            mm.place(track, pop1 if k == 0 else pop2, s, 0.55 if k == 0 else 0.4)
    mm.place(track, ding, shot_start("spot") + 0.3, 0.45)
    for name in GRAPHICS:
        for t in graphic_event_times(name):
            mm.place(track, pop1, t, 0.5)
    mm.place(track, chime, ec_start, 1.0)
    sfx = mm.write_wav(TMP / "sfx.wav", track[: int(total * mm.SR)])
    return music, sfx


# ------------------------------------------------------------------------------------------------- main ---
def contact_sheet(video, times, path):
    tiles = []
    for t in times:
        p = TMP / f"cs_{t:.1f}.png"
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
             "-vf", "scale=360:640", p])
        tiles.append((t, Image.open(p)))
    sheet = Image.new("RGB", (3 * 370 + 10, 2 * 690 + 10), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    f = font("Inter-SemiBold.otf", 26)
    for i, (t, im) in enumerate(tiles):
        x, y = 10 + (i % 3) * 370, 10 + (i // 3) * 690
        sheet.paste(im, (x, y))
        d.text((x, y + 648), f"{int(t // 60)}:{t % 60:05.2f}", font=f, fill=YELLOW)
    sheet.save(path, quality=90)


def main():
    for p in (AVATAR, BISAPP, IBJA, HUIDCARD, HEYGEN_EDIT):
        if not p.exists():
            raise SystemExit(f"missing {p}")
    reuse = "--reuse" in sys.argv and (TMP / "base.mp4").exists() and (TMP / "cards.mov").exists()
    if TMP.exists() and not reuse:
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)

    total_v, s0, e0, _ = br.speech_layout(AVATAR)
    pauses = br.detect_silences(AVATAR, "-35dB", 0.2)
    ec_start = e0 + 0.15
    out_total = ec_start + 0.4 + 1.6
    print(f"voice {total_v:.2f}s, speech {s0:.2f}-{e0:.2f}; end card at {ec_start:.2f}, total {out_total:.2f}s")

    cards = card_specs(ec_start)
    base = TMP / "base.mp4"
    if not reuse:
        render_pieces(base)
        print("  cards: " + ", ".join(f"{c.size}px" for c in cards))
        cards_layer(cards, out_total, TMP / "cards.mov")
    layer = TMP / "cards.mov"
    base_dur = int(br.probe(base, "stream=nb_frames")[0]) / FPS

    events = [(a, min(b, ec_start), t) for a, b, t in caption_events(pauses) if a < ec_start]
    for a, b, t in events:
        print(f"    {a:6.2f} {b:6.2f}  {t}")
    ass, srt = write_captions(events, out_total)
    music, sfx = music_and_sfx(cards, out_total, ec_start)
    mix_final(base, base_dur, layer, ass, music, sfx, ec_start, out_total)


def render_pieces(base):
    make_static_assets()
    pcs = Pieces()
    for kind, a, b, o in SHOTS:
        print(f"  {kind:7s} {a:6.2f} -> {b:6.2f}  ({frame_of(b) - frame_of(a)} frames)")
        if kind == "avatar":
            pcs.avatar(a, b)
        elif kind == "screen":
            pcs.screen(a, b, o["src"], o["clips"], o["circle"])
        elif kind == "huid":
            pcs.huid(a, b)
        elif kind == "graphic":
            pcs.graphic(o["g"])
        elif kind == "reveal":
            pcs.frames_piece(a, b, reveal_renderer(), circle=False)
        elif kind == "spot":
            pcs.frames_piece(a, b, spot_renderer(), circle=True)
    lst = TMP / "pieces.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in pcs.list))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", base])
    nb = int(br.probe(base, "stream=nb_frames")[0])
    assert nb == frame_of(SHOTS[-1][2]), f"base has {nb} frames"


def mix_final(base, base_dur, layer, ass, music, sfx, ec_start, out_total):
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    T = f"{out_total:.3f}"
    afc = (f"[1:a]{fmt},volume=3dB,apad=whole_dur={T},asplit=2[vmix][vkey];"
           f"[2:a]{fmt},atrim=0:{T},volume=-8dB,afade=t=in:d=1.0,afade=t=out:st={out_total - 1.5:.3f}:d=1.5[mu];"
           f"[mu][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[mud];"
           f"[3:a]{fmt},volume=-4dB[fx];"
           f"[vmix][mud][fx]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a]")
    sub = f"ass=filename='{ass}':fontsdir='{FONTS}':shaping=complex"
    vfc = (f"[0:v]tpad=stop_mode=clone:stop_duration={out_total - base_dur + 0.1:.3f}[v0];"
           f"[v0][4:v]overlay=0:{LAYER_Y}:eof_action=pass[v1];"
           f"[5:v]format=rgba,scale=iw*0.72:-1,colorchannelmixer=aa=0.92[wm];"
           f"[v1][wm]overlay=28:150:enable='lt(t,{ec_start:.3f})':shortest=1[v2];"
           f"[6:v]scale={W}:{H},format=rgba,fade=in:st={ec_start:.3f}:d=0.4:alpha=1[ec];"
           f"[v2][ec]overlay=0:0:shortest=1[v3];[v3]{sub}[v]")
    final = OUT / "final.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", base, "-i", AVATAR, "-i", music, "-i", sfx, "-i", layer,
         "-loop", "1", "-i", BRAND / "corner-badge.png", "-loop", "1", "-i", BRAND / "end-card-1080x1920.png",
         "-filter_complex", vfc + ";" + afc, "-map", "[v]", "-map", "[a]", "-t", T, "-r", str(FPS),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final])
    contact_sheet(final, [5.0, 27.7, 42.0, 49.2, 61.2, 68.3], OUT / "contact_sheet.jpg")
    print(f"\nwrote {final} ({out_total:.2f}s)\nwrote {OUT / 'final.srt'}\nwrote {OUT / 'contact_sheet.jpg'}")


if __name__ == "__main__":
    main()
