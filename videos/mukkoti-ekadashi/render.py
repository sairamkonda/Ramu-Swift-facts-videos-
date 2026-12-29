#!/usr/bin/env python3
"""Render the Mukkoti Ekadashi / Dharmapuri reel from the HeyGen avatar.

  python3 videos/mukkoti-ekadashi/render.py                # everything -> out/mukkoti-ekadashi/final_mukkoti_video.mp4
  python3 videos/mukkoti-ekadashi/render.py --preview gate # a short preview (gate | yama | padyam)
  python3 videos/mukkoti-ekadashi/render.py --reuse        # keep rendered shots + cards, redo captions, audio, mix
  python3 videos/mukkoti-ekadashi/render.py --reuse --cards  # same, but also redo the card layer
  python3 videos/mukkoti-ekadashi/render.py --still 21.5   # one layout test frame (scene + cards + safe zones)

Divine look: the avatar full screen for the hook, the Yama reveal and the "Om Namo Narayanaya" close; everywhere
else animated temple graphics (Vaikuntha gate opening, 3 crore devatas, the legend, the Dharmapuri map, the
padyam on palm leaves) with the creator's face in a floating gold ring. Real Dharmapuri shots come from the clips
cut by cut_clips.py. Original temple music (tanpura drone, flute, mridangam, manjira; tools/make_music.py
"divine") follows the story's energy and ducks under the voice; temple bells, conch, gong and whooshes on cuts,
chime on the end card.

The voice is played 1.1x from 0.75 s; every time below is output time. Speech segments are the pauses in the
voice (aligned to the script once, see notes.md); cue words inside a segment are placed by syllable count.
"""
import math
import re
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "tools"))
import build_reel as br  # noqa: E402
import make_music as mm  # noqa: E402

SRC = HERE / "sources"
AVATAR_RAW = SRC / "avatar.mp4"
CLIPS = SRC / "clips"
OUT = REPO / "out" / "mukkoti-ekadashi"
TMP = REPO / "tmp" / "mukkoti-ekadashi"
AVATAR = TMP / "avatar_fast.mov"
FONTS = REPO / "fonts"
BRAND = REPO / "brand"
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
W, H, FPS = 1080, 1920, 30
SPEED, TRIM = 1.1, 0.75

GOLD, YELLOW, WHITE = (255, 200, 60), (255, 210, 63), (255, 255, 255)
RED, GREY, NAVY = (255, 92, 84), (182, 188, 204), (14, 16, 30)
SAFFRON, CREAM, BROWN = (255, 150, 50), (255, 236, 190), (74, 40, 12)
AVATAR_Y = 380                 # full-screen avatar is lowered so the top band is free for the cards
FACE = (476, 512)              # face centre in the 1080x1920 avatar (zooms keep it in place)
CARD_TOP = 292                 # cards sit below the top 10 % (Shorts / Reels buttons)
LAYER_Y, LAYER_H = 180, 520    # cards are rendered into this band
CIRCLE = dict(x=34, y=1121, disc=230, box=254)   # avatar circle during graphics (bottom-left, above captions)
CIRCLE_CROP = (600, 600, 176, 212)                 # face square in the 1080x1920 avatar
CAP_MARGIN_V = 390             # captions end at y 1530, above the bottom 20 % UI zone (y 1536)
EC_START, OUT_TOTAL = 110.95, 113.95
PREVIEWS = {"gate": (0.0, 10.41), "yama": (56.25, 69.11), "padyam": (67.94, 81.86)}
CREDIT = "Video: ABN Andhra Jyothy"
MUSIC_DB = -14                 # music bed level before ducking (the temple music is denser than the pop beds)

# ------------------------------------------------------------------------------------------------ timeline ---
# Speech segments in output time with the words spoken in each (pauses of the HeyGen voice, aligned once).
SEGS = [
    (0.123, 2.101, "ఏడాది మొత్తం మూసి ఉండే వైకుంఠ ద్వారం"),
    (2.532, 3.474, "ఈ రోజే తెరుచుకుంటుంది!"),
    (3.881, 4.538, "దాంతో పాటు"),
    (4.883, 6.359, "యముడికి మొక్కే ఒక గుడి కథ!"),
    (6.694, 8.678, "మీరు స్కూల్ లో చదివిన ఒక పద్యం రహస్యం!"),
    (9.102, 9.824, "చివరి వరకు చూడండి!"),
    (10.413, 12.386, "ఈ వైకుంఠ ద్వారాన్నే ఉత్తర ద్వారం అంటారు."),
    (12.855, 16.913, "ఈ ద్వారం గుండానే మూడు కోట్ల దేవతలు స్వామిని దర్శించుకుంటారని భక్తుల నమ్మకం!"),
    (17.300, 19.418, "అందుకే దీన్ని ముక్కోటి ఏకాదశి అంటారు!"),
    (19.815, 21.686, "కానీ ఈ ద్వారం ఎందుకు ఇంత పవిత్రం?"),
    (22.019, 23.717, "దీని వెనుక ఒక పురాణ గాథ ఉంది."),
    (24.079, 26.130, "పూర్వం ఇద్దరు అసురులు స్వామిని వేడుకున్నారు"),
    (26.580, 28.664, "స్వామి వాళ్ళ కోసం ఈ ఉత్తర ద్వారం తెరిచాడు!"),
    (29.027, 30.225, "అప్పుడు వాళ్ళు ఒక వరం అడిగారు"),
    (30.642, 31.978, "ఈ ద్వారం కథ విన్నవాళ్ళకి"),
    (32.230, 35.612, "ఈ ద్వారం నుంచి స్వామిని చూసినవాళ్ళకి కూడా వైకుంఠం దక్కాలి అని!"),
    (36.017, 37.629, "అదే ఈ రోజుకి భక్తుల నమ్మకం."),
    (37.986, 38.401, "అందుకే"),
    (38.591, 43.014, "తిరుమల నుంచి భద్రాచలం వరకు ఈ రోజు ప్రతి విష్ణు ఆలయంలో ఉత్తర ద్వారం తెరుచుకుంటుంది!"),
    (43.486, 45.359, "ఇప్పుడు మొదట్లో చెప్పిన ఆ యముడి గుడి"),
    (45.631, 46.268, "ఎక్కడుందో తెలుసా?"),
    (46.594, 49.309, "జగిత్యాల దగ్గర గోదావరి ఒడ్డున ఉన్న ధర్మపురి లో!"),
    (49.665, 51.056, "దీన్ని దక్షిణ కాశీ అంటారు!"),
    (51.444, 55.900, "ఇక్కడ శ్రీ లక్ష్మీ నరసింహ స్వామికి తెల్లవారుజామున మూడు గంటలకే మహా క్షీరాభిషేకం!"),
    (56.252, 58.602, "సరిగ్గా ఐదు గంటలకి వైకుంఠ ద్వార దర్శనం!"),
    (58.916, 60.971, "ఈ స్వామి పక్కనే యమధర్మరాజు గుడి ఉంది!"),
    (61.263, 62.863, "భక్తులు ముందు యముడికి మొక్కి"),
    (63.098, 64.363, "తర్వాతే స్వామి దగ్గరికి వెళ్తారు."),
    (64.725, 65.773, "మోక్షం ఇచ్చే స్వామి"),
    (66.024, 66.748, "పక్కనే యముడు"),
    (67.046, 67.560, "ఒకే చోట!"),
    (67.939, 68.764, "ఇప్పుడు ఆ పద్యం"),
    (69.110, 71.020, "భూషణ వికాస!"),
    (71.334, 73.663, "శ్రీ ధర్మపుర నివాస!"),
    (73.955, 76.791, "దుష్టసంహార! నరసింహ!"),
    (76.989, 78.711, "దురితదూర!"),
    (79.161, 79.585, "గుర్తుందా?"),
    (79.861, 81.545, "ఇది నరసింహ శతకం లోని పద్యం"),
    (81.863, 84.531, "ఆ శతకం మొత్తం ఈ ధర్మపురి నరసింహ స్వామి మీదే!"),
    (84.851, 86.723, "రాసిన శేషప్ప కవి కూడా ఈ ఊరి వారే!"),
    (87.099, 88.999, "మీది ధర్మపురి అయితే ఒక లైక్ వేసుకోండి!"),
    (89.493, 91.363, "ఇప్పుడు మీరు కూడా ఈ ద్వారం కథ విన్నారు."),
    (91.680, 93.780, "ఈ పవిత్రమైన రోజు మీరు ఎక్కడ ఉన్నా"),
    (93.981, 95.209, "ఒక్కసారి కళ్ళు మూసుకుని"),
    (95.463, 97.307, "ఓం నమో నారాయణాయ అనండి."),
    (97.657, 99.281, "ఈ క్షేత్ర విశిష్టత మీకు నచ్చితే"),
    (99.464, 101.045, "మీ ఫ్యామిలీ కి, ఫ్రెండ్స్ కి పంపండి!"),
    (101.392, 104.506, "మీ వల్ల వాళ్ళు కూడా ఈ రోజు ఈ ద్వారం గొప్పతనం తెలుసుకుంటారు!"),
    (104.883, 107.674, "మీ ఊరి పేరు మీరు వెళ్ళిన గుడి పేరు"),
    (107.906, 108.565, "కామెంట్ చేయండి!"),
    (108.882, 110.591, "ఎన్ని ఊళ్ళు వస్తాయో చూద్దాం!"),
]


def cue(i, word=None, frac=0.0):
    """Output time of a word inside speech segment i (syllable-proportional); the segment start without one."""
    a, b, text = SEGS[i]
    if word is None:
        return a + frac * (b - a)
    words = text.split()
    j = next(n for n, w in enumerate(words) if w.startswith(word))
    syl = [br.syllables(w) for w in words]
    return a + (b - a) * sum(syl[:j]) / sum(syl)


S = [s[0] for s in SEGS]          # segment starts
T = dict(
    open1=cue(1, "తెరుచుకుంటుంది"), yama1=cue(3), padyam1=cue(4, "ఒక"),
    uttara=cue(6, "ఉత్తర"), crore=cue(7, "మూడు"), belief=cue(7, "భక్తుల"), mukkoti=cue(8, "ముక్కోటి"),
    gatha=cue(10, "ఒక"), asura=cue(11, "ఇద్దరు"), open2=cue(12, "తెరిచాడు"), varam=cue(13, "ఒక"),
    heard=S[14], seen=S[15], vaikuntham=cue(15, "వైకుంఠం"),
    tirumala=cue(18), bhadra=cue(18, "భద్రాచలం"), every=cue(18, "ప్రతి"), uttara2=cue(18, "ఉత్తర"),
    godavari=cue(21, "గోదావరి"), dharmapuri=cue(21, "ధర్మపురి"), kashi=cue(22, "దక్షిణ"),
    clock3=cue(23, "తెల్లవారుజామున"), ksheera=cue(23, "మహా"), clock5=S[24], open3=cue(24, "వైకుంఠ"),
    yama2=cue(25, "యమధర్మరాజు"), step1=S[26], step2=S[27], moksha=S[28], yamudu=S[29], oke=S[30],
    p1=S[32], p2=S[33], p3=S[34], p4=cue(34, "నరసింహ"), p5=S[35],
    satakam=cue(37, "నరసింహ"), kavi=cue(39, "శేషప్ప"), ooru=cue(39, "ఈ"), like=cue(40, "లైక్"),
    eyes=cue(43, "కళ్ళు"), om=S[44], namo=cue(44, "నమో"), narayana=cue(44, "నారాయణాయ"),
    family=cue(46, "ఫ్యామిలీ"), friends=cue(46, "ఫ్రెండ్స్"), comment=S[49], villages=S[50],
)

SHOTS = [
    ("avatar", 0.0, S[1], dict(z=(1.0, 1.1))),                                  # hook, full screen
    ("scene", S[1], S[3], dict(scene="gate_open", pop=True)),                   # the gate opens today
    ("avatar", S[3], S[4], dict(z=(1.0, 1.16), punch=0.2, flash="red")),        # Yama temple tease
    ("scene", S[4], S[5], dict(scene="tease", pop=True)),                       # the padyam secret
    ("avatar", S[5], S[6], dict(z=(1.12, 1.24), punch=0.18)),                   # watch till the end
    ("scene", S[6], S[7], dict(scene="uttara", pop=True)),
    ("scene", S[7], S[8], dict(scene="devatas")),
    ("scene", S[8], S[9], dict(scene="mukkoti")),
    ("avatar", S[9], S[10], dict(z=(1.02, 1.12))),                              # why so sacred?
    ("scene", S[10], S[11], dict(scene="legend", pop=True)),
    ("scene", S[11], S[13], dict(scene="asuras")),
    ("scene", S[13], S[16], dict(scene="boon")),
    ("avatar", S[16], S[18], dict(z=(1.0, 1.08))),
    ("scene", S[18], S[19], dict(scene="temples", pop=True)),
    ("avatar", S[19], S[21], dict(z=(1.0, 1.12))),                              # where is it?
    ("scene", S[21], S[22], dict(scene="map", pop=True)),
    ("scene", S[22], S[23], dict(scene="clip_godavari")),
    ("scene", S[23], T["clock3"] - 0.1, dict(scene="clip_entrance")),
    ("scene", T["clock3"] - 0.1, S[24], dict(scene="abhishekam")),
    ("scene", S[24], S[25], dict(scene="darshan")),
    ("avatar", S[25], S[26], dict(z=(1.0, 1.14), punch=0.22, flash="red")),     # Yama reveal, full screen
    ("scene", S[26], S[28], dict(scene="order", pop=True)),
    ("scene", S[28], S[31], dict(scene="split")),
    ("avatar", S[31], S[32], dict(z=(1.06, 1.14))),                              # now that padyam
    ("scene", S[32], S[36], dict(scene="padyam", pop=True)),
    ("avatar", S[36], S[37], dict(z=(1.14, 1.3), punch=0.2)),                    # remember?
    ("scene", S[37], S[38], dict(scene="book", pop=True)),
    ("scene", S[38], S[39], dict(scene="clip_swami")),
    ("scene", S[39], S[40], dict(scene="kavi")),
    ("scene", S[40], S[41], dict(scene="like")),
    ("avatar", S[41], S[42], dict(z=(1.0, 1.08))),
    ("scene", S[42], S[44], dict(scene="diya")),
    ("avatar", S[44], S[45], dict(z=(1.04, 1.16), glow=True)),                  # Om Namo Narayanaya, full screen
    ("scene", S[45], S[47], dict(scene="share", pop=True)),
    ("scene", S[47], S[48], dict(scene="clip_facade")),
    ("avatar", S[48], S[50], dict(z=(1.0, 1.1))),                               # comment your town
    ("scene", S[50], OUT_TOTAL, dict(scene="pins")),
]


def U(i0, i1, text):
    """Caption unit: chunks split on '|'; *word* is shown in yellow; the spoken text drops the marks."""
    chunks = [c.strip() for c in text.split("|")]
    return (i0, i1, [(c, c.replace("*", "")) for c in chunks])


# Captions in Telugu script; key words in yellow; numbers as digits. The padyam lines (segments 32-35) are shown
# on the palm leaves instead of as captions.
UNITS = [
    U(0, 0, "ఏడాది మొత్తం | మూసి ఉండే | *వైకుంఠ ద్వారం*"),
    U(1, 1, "ఈ రోజే | *తెరుచుకుంటుంది!*"),
    U(2, 2, "దాంతో పాటు"),
    U(3, 3, "*యముడికి* మొక్కే | ఒక గుడి కథ!"),
    U(4, 4, "మీరు స్కూల్ లో చదివిన | ఒక *పద్యం* రహస్యం!"),
    U(5, 5, "చివరి వరకు చూడండి!"),
    U(6, 6, "ఈ వైకుంఠ ద్వారాన్నే | *ఉత్తర ద్వారం* అంటారు."),
    U(7, 7, "ఈ ద్వారం గుండానే | *3 కోట్ల* దేవతలు | స్వామిని దర్శించుకుంటారని | *భక్తుల నమ్మకం!*"),
    U(8, 8, "అందుకే దీన్ని | *ముక్కోటి ఏకాదశి* అంటారు!"),
    U(9, 9, "కానీ ఈ ద్వారం | ఎందుకు ఇంత *పవిత్రం?*"),
    U(10, 10, "దీని వెనుక | ఒక *పురాణ గాథ* ఉంది."),
    U(11, 11, "పూర్వం ఇద్దరు అసురులు | స్వామిని వేడుకున్నారు"),
    U(12, 12, "స్వామి వాళ్ళ కోసం | ఈ *ఉత్తర ద్వారం* తెరిచాడు!"),
    U(13, 13, "అప్పుడు వాళ్ళు | ఒక *వరం* అడిగారు"),
    U(14, 14, "ఈ ద్వారం కథ | *విన్నవాళ్ళకి*"),
    U(15, 15, "ఈ ద్వారం నుంచి | స్వామిని *చూసినవాళ్ళకి* | కూడా *వైకుంఠం* | దక్కాలి అని!"),
    U(16, 16, "అదే ఈ రోజుకి | *భక్తుల నమ్మకం.*"),
    U(17, 18, "అందుకే *తిరుమల* నుంచి | *భద్రాచలం* వరకు | ఈ రోజు ప్రతి | విష్ణు ఆలయంలో | *ఉత్తర ద్వారం* | తెరుచుకుంటుంది!"),
    U(19, 20, "ఇప్పుడు మొదట్లో చెప్పిన | ఆ *యముడి గుడి* | ఎక్కడుందో తెలుసా?"),
    U(21, 21, "జగిత్యాల దగ్గర | గోదావరి ఒడ్డున ఉన్న | *ధర్మపురి* లో!"),
    U(22, 22, "దీన్ని | *దక్షిణ కాశీ* అంటారు!"),
    U(23, 23, "ఇక్కడ శ్రీ లక్ష్మీ | నరసింహ స్వామికి | తెల్లవారుజామున | *3 గంటలకే* | మహా క్షీరాభిషేకం!"),
    U(24, 24, "సరిగ్గా *5 గంటలకి* | వైకుంఠ ద్వార దర్శనం!"),
    U(25, 25, "ఈ స్వామి పక్కనే | *యమధర్మరాజు* గుడి ఉంది!"),
    U(26, 26, "భక్తులు ముందు | *యముడికి* మొక్కి"),
    U(27, 27, "తర్వాతే | స్వామి దగ్గరికి వెళ్తారు."),
    U(28, 28, "*మోక్షం* ఇచ్చే స్వామి"),
    U(29, 29, "పక్కనే *యముడు*"),
    U(30, 30, "*ఒకే చోట!*"),
    U(31, 31, "ఇప్పుడు ఆ పద్యం"),
    U(36, 36, "*గుర్తుందా?*"),
    U(37, 37, "ఇది *నరసింహ శతకం* | లోని పద్యం"),
    U(38, 38, "ఆ శతకం మొత్తం | ఈ *ధర్మపురి* నరసింహ | స్వామి మీదే!"),
    U(39, 39, "రాసిన *శేషప్ప కవి* కూడా | ఈ ఊరి వారే!"),
    U(40, 40, "మీది *ధర్మపురి* అయితే | ఒక లైక్ వేసుకోండి!"),
    U(41, 41, "ఇప్పుడు మీరు కూడా | ఈ ద్వారం కథ విన్నారు."),
    U(42, 42, "ఈ పవిత్రమైన రోజు | మీరు ఎక్కడ ఉన్నా"),
    U(43, 43, "ఒక్కసారి | కళ్ళు మూసుకుని"),
    U(44, 44, "*ఓం నమో నారాయణాయ* | అనండి."),
    U(45, 45, "ఈ క్షేత్ర విశిష్టత | మీకు నచ్చితే"),
    U(46, 46, "మీ ఫ్యామిలీ కి, | ఫ్రెండ్స్ కి పంపండి!"),
    U(47, 47, "మీ వల్ల వాళ్ళు కూడా | ఈ రోజు ఈ ద్వారం | గొప్పతనం తెలుసుకుంటారు!"),
    U(48, 48, "మీ ఊరి పేరు | మీరు వెళ్ళిన గుడి పేరు"),
    U(49, 49, "*కామెంట్* చేయండి!"),
    U(50, 50, "ఎన్ని ఊళ్ళు | వస్తాయో చూద్దాం!"),
]

# Music energy (0 drone only .. 3 full percussion), following the story.
MUSIC_PLAN = [(0, 1), (T["open1"] - 0.3, 1), (T["open1"], 3), (S[6] - 0.4, 3), (S[6], 2), (S[9] - 0.3, 2),
              (S[9], 1), (S[11] - 0.2, 1), (S[11] + 0.3, 2), (S[18] - 0.3, 2), (S[18], 3), (S[19] - 0.4, 3),
              (S[19], 1), (S[21] - 0.2, 1), (S[21] + 0.2, 2), (S[24] - 0.3, 2), (S[24], 3), (S[25] - 0.35, 3),
              (S[25], 0), (S[28] - 0.3, 0.5), (S[28], 2), (S[31] - 0.2, 2), (S[31] + 0.2, 0.6), (S[36] - 0.2, 0.6),
              (S[36], 2), (S[41] - 0.2, 2), (S[41] + 0.2, 1), (S[42], 0.6), (S[45] - 0.4, 0.6), (S[45], 3),
              (EC_START, 3), (OUT_TOTAL, 2)]


# ------------------------------------------------------------------------------------------------- helpers ---
def run(cmd):
    return br.run([str(c) for c in cmd])


def frame_of(t):
    return int(round(t * FPS))


def clamp(u):
    return max(0.0, min(1.0, u))


def ease(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def ease_out(u):
    return 1 - (1 - clamp(u)) ** 3


def ease_out_back(u):
    u = clamp(u)
    return 1 + 2.70158 * (u - 1) ** 3 + 1.70158 * (u - 1) ** 2


def anim(t, t0, t1=1e9, pop=True, fade_out=0.2, dur=0.3):
    """(scale, alpha) of an element that pops in at t0 and fades out at t1, or None while hidden."""
    if t < t0 or t >= t1:
        return None
    if pop:
        sc, al = 0.5 + 0.5 * ease_out_back((t - t0) / dur), clamp((t - t0) / 0.1)
    else:
        sc, al = 1.0, clamp((t - t0) / 0.25)
    if t1 - t < fade_out:
        k = (t1 - t) / fade_out
        al *= k
        sc *= 0.93 + 0.07 * k
    return sc, al


@lru_cache(maxsize=None)
def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.RAQM)


EMO = ImageFont.truetype(EMOJI_FONT, 109)   # the colour-bitmap emoji font only renders at 109 px
WEIGHTS = {"x": "Inter-ExtraBold.otf", "b": "Inter-Bold.otf", "s": "Inter-SemiBold.otf"}


def is_emoji(ch):
    return ord(ch) >= 0x1F000 or ch in "⬆⬇✅✨❤✍⏰⭐"


@lru_cache(maxsize=None)
def emoji_img(ch, height):
    im = Image.new("RGBA", (300, 180), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((20, 20), ch, font=EMO, embedded_color=True)
    im = im.crop(im.getbbox())
    s = height / im.height
    return im.resize((max(1, round(im.width * s)), int(height)), Image.LANCZOS)


def runs_of(text):
    """Split text into ['emoji'|'te'|'lat', str] runs; a flag (two regional indicators) stays one emoji."""
    text = text.replace("\ufe0f", "")
    out, i = [], 0
    while i < len(text):
        ch = text[i]
        if 0x1F1E6 <= ord(ch) <= 0x1F1FF and i + 1 < len(text):
            out.append(["emoji", text[i:i + 2]])
            i += 2
            continue
        if is_emoji(ch):
            out.append(["emoji", ch])
        else:
            kind = "te" if 0x0C00 <= ord(ch) <= 0x0C7F else "lat"
            if out and out[-1][0] != "emoji" and (ch in " ,.?!:\u200c\u200d" or out[-1][0] == kind):
                out[-1][1] += ch
            else:
                out.append([kind, ch])
        i += 1
    return out


@lru_cache(maxsize=None)
def rich(text, size, color, weight="x", stroke=0):
    """One line of text (Latin: Inter, Telugu: Noto Sans Telugu Bold, emoji: Noto Color Emoji).
    Returns (RGBA image, baseline y in it)."""
    lat, te = font(WEIGHTS[weight], size), font("NotoSansTelugu-Bold.ttf", int(size * 0.9))
    asc, desc = int(size * 1.08) + stroke, int(size * 0.45) + stroke
    items, x = [], stroke
    for kind, s in runs_of(text):
        if kind == "emoji":
            em = emoji_img(s, int(size * 1.02))
            items.append((em, x + 3))
            x += em.width + 6
        else:
            f = te if kind == "te" else lat
            items.append((s, f, x))
            x += f.getlength(s)
    im = Image.new("RGBA", (int(x) + 2 * stroke + 4, asc + desc), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for it in items:
        if isinstance(it[0], Image.Image):
            im.alpha_composite(it[0], (int(it[1]), int(asc - size * 0.36 - it[0].height / 2)))
        else:
            d.text((it[2], asc), it[0], font=it[1], anchor="ls", fill=color + (255,),
                   stroke_width=stroke, stroke_fill=(0, 0, 0, 255))
    return im, asc


def text_img(parts, size, weight="x", stroke=0, shadow=True):
    """Several coloured parts on one baseline, with an optional soft shadow; returns an RGBA image."""
    imgs = [rich(t, size, c, weight, stroke) for t, c in parts]
    asc = max(a for _, a in imgs)
    hh = max(i.height - a for i, a in imgs) + asc
    wd = sum(i.width for i, _ in imgs)
    pad = 16
    im = Image.new("RGBA", (wd + 2 * pad, hh + 2 * pad), (0, 0, 0, 0))
    x = pad
    for i, a in imgs:
        im.alpha_composite(i, (x, pad + asc - a))
        x += i.width
    if shadow:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(7)).point(lambda v: int(v * 0.75)))
        sh.alpha_composite(im)
        im = sh
    return im


_TEXT = {}


def label(parts, size, weight="x", stroke=0, shadow=True):
    key = (tuple(parts), size, weight, stroke, shadow)
    if key not in _TEXT:
        _TEXT[key] = text_img(list(parts), size, weight, stroke, shadow)
    return _TEXT[key]


def comp(dst, src, x, y):
    """alpha_composite that allows the source to hang off any edge."""
    x, y = int(round(x)), int(round(y))
    if x >= dst.width or y >= dst.height or x + src.width <= 0 or y + src.height <= 0:
        return
    if x < 0 or y < 0:
        src = src.crop((max(0, -x), max(0, -y), src.width, src.height))
        x, y = max(0, x), max(0, y)
    w, h = min(src.width, dst.width - x), min(src.height, dst.height - y)
    if w > 0 and h > 0:
        dst.alpha_composite(src if (w, h) == src.size else src.crop((0, 0, w, h)), (x, y))


def with_alpha(img, a):
    if a >= 0.999:
        return img
    arr = np.array(img)
    arr[..., 3] = (arr[..., 3].astype(np.float32) * max(0.0, a)).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


def put(dst, img, cx, cy, sc=1.0, al=1.0):
    """Composite img centred at (cx, cy), scaled and faded."""
    if al <= 0.003:
        return
    if abs(sc - 1.0) > 0.002:
        img = img.resize((max(1, int(img.width * sc)), max(1, int(img.height * sc))), Image.LANCZOS)
    comp(dst, with_alpha(img, al), cx - img.width / 2, cy - img.height / 2)


def put_anim(dst, img, cx, cy, st, extra_al=1.0):
    if st:
        put(dst, img, cx, cy, st[0], st[1] * extra_al)


@lru_cache(maxsize=None)
def pill(parts, size, weight="x", fill=(14, 16, 30, 232), border=GOLD, bw=3, padx=22, pady=12, radius=None):
    """Rounded box with text parts on one line, drop shadow included (centre of image = centre of box)."""
    imgs = [rich(t, size, c, weight) for t, c in parts]
    tw = sum(i.width for i, _ in imgs)
    bw_, bh = tw + 2 * padx, size + 2 * pady
    M = 26
    im = Image.new("RGBA", (bw_ + 2 * M, bh + 2 * M), (0, 0, 0, 0))
    r = radius if radius is not None else bh // 2
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([M, M + 6, M + bw_, M + bh + 6], radius=r, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    ss = 2
    box = Image.new("RGBA", (bw_ * ss, bh * ss), (0, 0, 0, 0))
    ImageDraw.Draw(box).rounded_rectangle([0, 0, bw_ * ss - 1, bh * ss - 1], radius=r * ss, fill=fill,
                                          outline=(border + (255,)) if border else None, width=bw * ss)
    im.alpha_composite(box.resize((bw_, bh), Image.LANCZOS), (M, M))
    x, base = M + padx, M + pady + int(size * 0.86)
    for i, a in imgs:
        im.alpha_composite(i, (int(x), base - a))
        x += i.width
    return im


@lru_cache(maxsize=None)
def glow(radius, color, alpha):
    yy, xx = np.mgrid[-radius:radius, -radius:radius]
    d = np.sqrt(xx ** 2 + yy ** 2) / radius
    arr = np.zeros((2 * radius, 2 * radius, 4), np.uint8)
    arr[..., :3] = color
    arr[..., 3] = (np.clip(1 - d, 0, 1) ** 2 * alpha).astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


@lru_cache(maxsize=None)
def rays(radius=900):
    R = 2 * radius
    im = Image.new("RGBA", (R, R), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(18):
        d.pieslice([0, 0, R, R], i * 20, i * 20 + 9, fill=(255, 205, 90, 40))
    fade = glow(radius, (255, 255, 255), 255).getchannel("A")
    im.putalpha(ImageChops.multiply(im.getchannel("A"), fade.point(lambda v: min(255, v * 2))))
    return im.filter(ImageFilter.GaussianBlur(3))


def star(draw, x, y, s, alpha):
    c = (255, 240, 170, int(255 * clamp(alpha)))
    draw.polygon([(x, y - s), (x + s * 0.22, y - s * 0.22), (x + s, y), (x + s * 0.22, y + s * 0.22),
                  (x, y + s), (x - s * 0.22, y + s * 0.22), (x - s, y), (x - s * 0.22, y - s * 0.22)], fill=c)


def sparkles(im, t, t0, spots, period=0.55):
    if t < t0:
        return
    d = ImageDraw.Draw(im)
    for k, (x, y, s) in enumerate(spots):
        a = math.sin((t - t0) / period * math.pi + k * 1.7)
        if a > 0:
            star(d, x, y, s * (0.6 + 0.4 * a), a)


def flash(im, t, t0, dur=0.2, peak=200):
    if t0 <= t < t0 + dur:
        im.alpha_composite(Image.new("RGBA", im.size, (255, 246, 214, int(peak * (1 - (t - t0) / dur)))))


def camera(im, s, dx=0, dy=0, cx=W / 2, cy=H / 2):
    """Zoom the whole frame about (cx, cy) by s and shift it."""
    if abs(s - 1) < 0.002 and not dx and not dy:
        return im
    big = im.resize((int(W * s), int(H * s)), Image.BILINEAR)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    comp(out, big, cx - cx * s + dx, cy - cy * s + dy)
    return out


def shine(img, u, width=90, alpha=110):
    """A diagonal light band swept across img (u: 0..1), kept inside img's own alpha."""
    if not 0 < u < 1:
        return img
    band = Image.new("L", img.size, 0)
    x = -width * 2 + (img.width + width * 4) * u
    ImageDraw.Draw(band).polygon([(x, 0), (x + width, 0), (x + width - img.height * 0.5, img.height),
                                  (x - img.height * 0.5, img.height)], fill=alpha)
    band = ImageChops.multiply(band.filter(ImageFilter.GaussianBlur(8)), img.getchannel("A"))
    out = img.copy()
    out.alpha_composite(Image.merge("RGBA", (Image.new("L", img.size, 255),) * 3 + (band,)))
    return out


# ---------------------------------------------------------------------------------------------- divine kit ---
PALETTES = {
    "divine": ((30, 12, 56), (96, 30, 8)),
    "night": ((6, 10, 34), (22, 28, 70)),
    "yama": ((18, 4, 6), (80, 10, 14)),
    "dawn": ((38, 18, 64), (176, 86, 22)),
    "calm": ((8, 5, 4), (46, 22, 6)),
}


@lru_cache(maxsize=None)
def gradient(palette):
    top, bot = (np.array(c, np.float32) for c in PALETTES[palette])
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    col = top + (bot - top) * y                                    # (H, 3)
    arr = np.empty((H, W, 4), np.uint8)
    arr[..., :3] = col[:, None, :].astype(np.uint8)
    arr[..., 3] = 255
    return Image.fromarray(arr, "RGBA")


@lru_cache(maxsize=None)
def mandala(r=720, alpha=44):
    """Lotus mandala in thin gold lines (drawn at 2x, downsampled)."""
    ss = 2
    R = r * ss
    im = Image.new("RGBA", (2 * R, 2 * R), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = (255, 206, 120, alpha)
    rings = [0.16, 0.28, 0.44, 0.6, 0.78, 0.97]
    for rr in rings:
        d.ellipse([R - rr * R, R - rr * R, R + rr * R, R + rr * R], outline=col, width=2 * ss)
    for (r0, r1), n in zip(zip(rings, rings[1:]), (12, 16, 24, 32, 48)):
        for i in range(n):
            a = 2 * math.pi * i / n
            side = [((r0 + (r1 - r0) * s) * R, math.sin(math.pi * s) ** 0.8 * math.pi / n * 0.92)
                    for s in np.linspace(0, 1, 14)]
            pts = [(R + rad * math.cos(a - w), R + rad * math.sin(a - w)) for rad, w in side]
            pts += [(R + rad * math.cos(a + w), R + rad * math.sin(a + w)) for rad, w in reversed(side)]
            d.line(pts + [pts[0]], fill=col, width=2 * ss)
    return im.resize((2 * r, 2 * r), Image.LANCZOS)


_PRNG = np.random.default_rng(3)
PARTICLES = [(float(_PRNG.uniform(0, W)), float(_PRNG.uniform(0, H)), int(_PRNG.integers(6, 15)),
              float(_PRNG.uniform(25, 70)), float(_PRNG.uniform(0, 6.28))) for _ in range(34)]


class Backdrop:
    """Gradient + warm halo + slowly turning mandala + rising specks of light."""

    def __init__(self, palette="divine", cy=860, spin=3.0, halo=(255, 170, 60), dots=True, mandala_on=True):
        self.palette, self.cy, self.spin, self.halo, self.dots, self.m_on = palette, cy, spin, halo, dots, mandala_on

    def draw(self, t):
        im = gradient(self.palette).copy()
        if self.halo:
            put(im, glow(640, self.halo, 64), 540, self.cy)
        if self.m_on:
            put(im, mandala().rotate(t * self.spin, resample=Image.BILINEAR), 540, self.cy)
        if self.dots:
            for x0, y0, r, sp, ph in PARTICLES:
                y = (y0 - sp * t) % (H + 100) - 50
                x = x0 + 18 * math.sin(t * 0.8 + ph)
                put(im, glow(r, (255, 222, 150), 230), x, y, 1.0, 0.35 + 0.35 * math.sin(t * 2.1 + ph * 3))
        return im


@lru_cache(maxsize=None)
def title(text, size, emo=None, maxw=980, colors=((255, 246, 196), (255, 198, 66), (212, 118, 18)), glow_a=150,
          fname="Ramabhadra-Regular.ttf"):
    """Gold gradient title (Ramabhadra) with a dark edge and a warm glow, plus an optional emoji."""
    while True:
        f = font(fname, size)
        stroke = max(3, size // 22)
        l, t_, r, b = f.getbbox(text, stroke_width=stroke)
        em = emoji_img(emo, int(size * 0.78)) if emo else None
        tw = r - l + (em.width + 14 if em else 0)
        if tw <= maxw or size <= 40:
            break
        size -= 4
    pad = 30
    w, h = r - l + 2 * pad, b - t_ + 2 * pad
    org = (pad - l, pad - t_)
    fill = Image.new("L", (w, h), 0)
    ImageDraw.Draw(fill).text(org, text, font=f, fill=255)
    edge = Image.new("L", (w, h), 0)
    ImageDraw.Draw(edge).text(org, text, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
    c0, c1, c2 = (np.array(c, np.float32) for c in colors)
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    col = np.where(yy < 0.5, c0 + (c1 - c0) * (yy / 0.5), c1 + (c2 - c1) * ((yy - 0.5) / 0.5))
    arr = np.zeros((h, w, 4), np.uint8)
    arr[..., :3] = col[:, None, :].astype(np.uint8)
    arr[..., 3] = np.array(fill)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    one = Image.new("L", (w, h), 255)
    if glow_a:
        g = edge.filter(ImageFilter.GaussianBlur(max(6, size // 9))).point(lambda v: int(v * glow_a / 255))
        im.alpha_composite(Image.merge("RGBA", (one, one.point(lambda v: 160), one.point(lambda v: 40), g)))
    im.alpha_composite(Image.merge("RGBA", (one.point(lambda v: 60), one.point(lambda v: 22), one.point(lambda v: 0),
                                            edge)))
    im.alpha_composite(Image.fromarray(arr, "RGBA"))
    if em:
        out = Image.new("RGBA", (w + em.width + 14, h), (0, 0, 0, 0))
        out.alpha_composite(im)
        out.alpha_composite(em, (w - pad + 14, (h - em.height) // 2))
        im = out
    return im


def red_title(text, size, emo=None):
    return title(text, size, emo, colors=((255, 190, 170), (236, 70, 52), (150, 16, 16)), glow_a=110)


@lru_cache(maxsize=None)
def tile(lines, width=900, border=GOLD, emo=None, fill=(14, 16, 30, 236), bw=5):
    """Navy box with a gold (or red) border; lines: ((text, colour, size), ...); optional emoji on the left."""
    M = 22
    hh = sum(int(s * 1.3) for _, _, s in lines) + 44
    em = emoji_img(emo, 88) if emo else None
    im = Image.new("RGBA", (width + 2 * M, hh + 2 * M), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([M, M + 8, M + width, M + hh + 8], radius=30, fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
    ss = 2
    box = Image.new("RGBA", (width * ss, hh * ss), (0, 0, 0, 0))
    ImageDraw.Draw(box).rounded_rectangle([0, 0, width * ss - 1, hh * ss - 1], radius=30 * ss, fill=fill,
                                          outline=border + (255,), width=bw * ss)
    im.alpha_composite(box.resize((width, hh), Image.LANCZOS), (M, M))
    x0 = M + 40
    if em:
        im.alpha_composite(em, (x0, M + (hh - em.height) // 2))
        x0 += em.width + 30
    tw = max(rich(t, s, c)[0].width for t, c, s in lines)
    if not em:
        x0 = M + (width - tw) // 2
    y = M + 22
    for t, c, s in lines:
        img, asc = rich(t, s, c)
        im.alpha_composite(img, (x0 if em else M + (width - img.width) // 2, int(y + s * 0.95) - asc))
        y += int(s * 1.3)
    return im


def badge_num(n, r=46, col=GOLD):
    im = Image.new("RGBA", (2 * r + 8, 2 * r + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([4, 4, 2 * r + 4, 2 * r + 4], fill=col + (255,), outline=(255, 255, 255, 255), width=4)
    d.text((r + 4, r + 6), str(n), font=font("Inter-ExtraBold.otf", int(r * 1.2)), fill=NAVY + (255,), anchor="mm")
    return im


# ---------------------------------------------------------------------------------------------- the gate ---
GATE_W, GATE_H = 600, 820


@lru_cache(maxsize=None)
def gate_parts():
    """Temple gate: (frame with symbols, aperture mask, left leaf, right leaf, aperture box), sprite pixels."""
    ss = 2
    w, h = GATE_W * ss, GATE_H * ss
    fr = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(fr)
    dark, light, mid = (150, 96, 18, 255), (246, 192, 80, 255), (218, 154, 46, 255)
    tiers = [(0.06, 0.94, 0.27, 0.37), (0.14, 0.86, 0.19, 0.27), (0.22, 0.78, 0.12, 0.19), (0.30, 0.70, 0.06, 0.12)]
    for x0, x1, y0, y1 in tiers:
        d.polygon([(x0 * w, y1 * h), (x1 * w, y1 * h), ((x1 - 0.03) * w, y0 * h), ((x0 + 0.03) * w, y0 * h)],
                  fill=light, outline=dark, width=4 * ss)
        for k in range(1, 7):
            x = (x0 + (x1 - x0) * k / 7) * w
            d.rounded_rectangle([x - 7 * ss, (y0 + 0.28 * (y1 - y0)) * h, x + 7 * ss, (y1 - 0.18 * (y1 - y0)) * h],
                                radius=6 * ss, fill=dark)
    for kx in (0.40, 0.5, 0.60):
        cx = kx * w
        d.ellipse([cx - 17 * ss, 0.022 * h, cx + 17 * ss, 0.062 * h], fill=light, outline=dark, width=3 * ss)
        d.polygon([(cx - 6 * ss, 0.028 * h), (cx + 6 * ss, 0.028 * h), (cx, 0.0)], fill=light)
    d.rectangle([0.08 * w, 0.37 * h, 0.92 * w, h - 1], fill=light, outline=dark, width=5 * ss)
    d.rectangle([0.12 * w, 0.39 * h, 0.88 * w, h - 1], fill=mid)
    ax0, ax1, ay0, ay1 = int(0.22 * w), int(0.78 * w), int(0.42 * h), int(h - 1)
    for yy in np.linspace(0.45, 0.97, 10):
        d.line([(0.12 * w, yy * h), (ax0 - 10 * ss, yy * h)], fill=dark, width=3 * ss)
        d.line([(ax1 + 10 * ss, yy * h), (0.88 * w, yy * h)], fill=dark, width=3 * ss)
    rad = (ax1 - ax0) // 2
    d.rounded_rectangle([ax0 - 12 * ss, ay0 - 12 * ss, ax1 + 12 * ss, ay1], radius=rad + 12 * ss, fill=dark,
                        corners=(True, True, False, False))
    ap = Image.new("L", (w, h), 0)
    ImageDraw.Draw(ap).rounded_rectangle([ax0, ay0, ax1, ay1], radius=rad, fill=255,
                                         corners=(True, True, False, False))
    fr.putalpha(ImageChops.subtract(fr.getchannel("A"), ap))
    d = ImageDraw.Draw(fr)
    # namam above the arch: white U with a red line
    nx, ny = 0.5 * w, 0.325 * h
    d.line([(nx - 22 * ss, ny - 30 * ss), (nx - 22 * ss, ny + 14 * ss)], fill=(255, 255, 255, 255), width=9 * ss)
    d.line([(nx + 22 * ss, ny - 30 * ss), (nx + 22 * ss, ny + 14 * ss)], fill=(255, 255, 255, 255), width=9 * ss)
    d.arc([nx - 26 * ss, ny - 4 * ss, nx + 26 * ss, ny + 30 * ss], 0, 180, fill=(255, 255, 255, 255), width=9 * ss)
    d.line([(nx, ny - 30 * ss), (nx, ny + 18 * ss)], fill=(220, 30, 30, 255), width=7 * ss)
    # door leaves: carved wood with gold panels and brass studs
    dw, dh = ax1 - ax0, ay1 - ay0
    door = Image.new("RGBA", (dw, dh), (120, 52, 16, 255))
    dd = ImageDraw.Draw(door)
    for side in (0, 1):
        x0 = side * dw // 2
        for py0, py1 in ((0.30, 0.58), (0.64, 0.95)):
            dd.rectangle([x0 + 22 * ss, py0 * dh, x0 + dw // 2 - 22 * ss, py1 * dh], outline=(236, 176, 64, 255),
                         width=5 * ss)
        for gy in np.linspace(0.33, 0.93, 7):
            for gx in np.linspace(0.2, 0.8, 4):
                cx, cy = x0 + gx * dw / 2, gy * dh
                dd.ellipse([cx - 7 * ss, cy - 7 * ss, cx + 7 * ss, cy + 7 * ss], fill=(250, 200, 90, 255))
                dd.ellipse([cx - 3 * ss, cy - 5 * ss, cx + 1 * ss, cy - 1 * ss], fill=(255, 246, 210, 255))
    dd.line([(dw // 2, 0), (dw // 2, dh)], fill=(60, 24, 6, 255), width=4 * ss)
    dmask = ap.crop((ax0, ay0, ax1, ay1))
    door.putalpha(dmask)
    S_ = 1 / ss
    fr = fr.resize((GATE_W, GATE_H), Image.LANCZOS)
    ap = ap.resize((GATE_W, GATE_H), Image.LANCZOS)
    door = door.resize((int(dw * S_), int(dh * S_)), Image.LANCZOS)
    half = door.width // 2
    box = (int(ax0 * S_), int(ay0 * S_), int(ax0 * S_) + door.width, int(ay0 * S_) + door.height)
    return fr, ap, door.crop((0, 0, half, door.height)), door.crop((half, 0, door.width, door.height)), box


@lru_cache(maxsize=128)
def gate_img(u, light):
    """Gate with the doors opened by u (0..1) and the light behind them (0..1)."""
    fr, ap, left, right, (x0, y0, x1, y1) = gate_parts()
    im = Image.new("RGBA", (GATE_W, GATE_H), (0, 0, 0, 0))
    inner = Image.new("RGBA", (GATE_W, GATE_H), (40, 18, 8, 255))
    if light > 0:
        hot = Image.new("RGBA", (GATE_W, GATE_H), (255, 236, 186, 255))
        inner = Image.blend(inner, hot, light)
        put(inner, glow(260, (255, 255, 255), 255), (x0 + x1) / 2, (y0 + y1) / 2 + 30, 1.0, light)
    inner.putalpha(ap)
    im.alpha_composite(inner)
    vis = int(left.width * math.cos(u * math.radians(82)))
    if vis > 2:
        shade = 1 - 0.45 * u
        for leaf, x in ((left, x0), (right, x1 - vis)):
            lf = leaf.resize((vis, leaf.height), Image.BILINEAR)
            if shade < 1:
                lf = Image.merge("RGBA", [c.point(lambda v: int(v * shade)) for c in lf.split()[:3]] + [lf.getchannel("A")])
            im.alpha_composite(lf, (x, y0))
    im.alpha_composite(fr)
    return im


@lru_cache(maxsize=None)
def chakra(r=62):
    ss = 3
    R = r * ss
    im = Image.new("RGBA", (2 * R + 40, 2 * R + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = R + 20
    for i in range(16):
        a = 2 * math.pi * i / 16
        p = [(c + (R + 18) * math.cos(a), c + (R + 18) * math.sin(a)),
             (c + R * 0.92 * math.cos(a - 0.12), c + R * 0.92 * math.sin(a - 0.12)),
             (c + R * 0.92 * math.cos(a + 0.12), c + R * 0.92 * math.sin(a + 0.12))]
        d.polygon(p, fill=(255, 214, 96, 255))
    d.ellipse([c - R, c - R, c + R, c + R], outline=(255, 200, 60, 255), width=7 * ss)
    for i in range(12):
        a = 2 * math.pi * i / 12
        d.line([(c + R * 0.25 * math.cos(a), c + R * 0.25 * math.sin(a)),
                (c + R * 0.9 * math.cos(a), c + R * 0.9 * math.sin(a))], fill=(255, 200, 60, 255), width=4 * ss)
    d.ellipse([c - R * 0.28, c - R * 0.28, c + R * 0.28, c + R * 0.28], fill=(255, 226, 130, 255))
    im = im.resize((im.width // ss, im.height // ss), Image.LANCZOS)
    out = glow(im.width // 2 + 20, (255, 190, 60), 120).copy()
    comp(out, im, 20, 20)
    return out


def draw_gate(im, cx, cy, u, light, t, scale=1.0, t_open=0.0, symbols=True):
    """Gate centred at (cx, cy); light rays and glow pour out of the opening."""
    gh = GATE_H * scale
    ay = cy + 0.2 * gh
    if light > 0.01:
        put(im, rays().rotate((t - t_open) * 12, resample=Image.BILINEAR), cx, ay, 1.15 * scale, light)
        put(im, glow(560, (255, 214, 120), 150), cx, ay, scale, light)
    put(im, gate_img(round(u, 2), round(light, 2)), cx, cy, scale)
    if symbols:
        ch = chakra().rotate(-t * (25 + 60 * light), resample=Image.BILINEAR)
        put(im, ch, cx + 0.56 * GATE_W * scale, cy - 0.36 * gh, scale * 0.9)
        put(im, emoji_img("🐚", 96), cx - 0.56 * GATE_W * scale, cy - 0.36 * gh, scale * 0.9)


# ------------------------------------------------------------------------------------------------ props ---
@lru_cache(maxsize=None)
def orb(r):
    """A devata as a point of light: wide warm glow, bright core."""
    im = glow(r * 3, (255, 214, 130), 200).copy()
    put(im, glow(r, (255, 250, 230), 255), r * 3, r * 3)
    d = ImageDraw.Draw(im)
    c = r * 3
    d.ellipse([c - r * 0.35, c - r * 0.35, c + r * 0.35, c + r * 0.35], fill=(255, 255, 255, 255))
    return im

@lru_cache(maxsize=None)
def leaf(w=900, h=104, text=None, size=58, blur=0, col=BROWN):
    """Palm leaf (తాళపత్రం) strip with optional text written on it."""
    ss = 2
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=h * ss // 2, fill=(226, 192, 122, 255),
                        outline=(150, 108, 46, 255), width=3 * ss)
    rng = np.random.default_rng(w + h)
    for k in range(9):
        y = (0.15 + 0.7 * k / 8) * h * ss
        d.line([(h * ss * 0.4, y + rng.uniform(-2, 2)), (w * ss - h * ss * 0.4, y + rng.uniform(-2, 2))],
               fill=(196, 156, 88, 255), width=2 * ss)
    for hx in (0.09, 0.91):
        d.ellipse([hx * w * ss - 9 * ss, h * ss / 2 - 9 * ss, hx * w * ss + 9 * ss, h * ss / 2 + 9 * ss],
                  fill=(90, 56, 20, 255))
    im = im.resize((w, h), Image.LANCZOS)
    sh = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([20, 26, w + 20, h + 26], radius=h // 2, fill=(0, 0, 0, 140))
    sh = sh.filter(ImageFilter.GaussianBlur(9))
    sh.alpha_composite(im, (20, 20))
    if text:
        f = font("Ramabhadra-Regular.ttf", size)
        txt = Image.new("RGBA", sh.size, (0, 0, 0, 0))
        ImageDraw.Draw(txt).text((sh.width / 2, 20 + h / 2), text, font=f, fill=col + (255,), anchor="mm")
        if blur:
            txt = txt.filter(ImageFilter.GaussianBlur(blur))
        sh.alpha_composite(txt)
    return sh


@lru_cache(maxsize=None)
def clock_face(r=130):
    im = Image.new("RGBA", (2 * r + 20, 2 * r + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = r + 10
    d.ellipse([c - r, c - r, c + r, c + r], fill=(255, 244, 214, 255), outline=GOLD + (255,), width=10)
    for k in range(12):
        a = 2 * math.pi * k / 12
        r0 = r * (0.78 if k % 3 == 0 else 0.84)
        d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)), (c + r * 0.9 * math.sin(a), c - r * 0.9 * math.cos(a))],
               fill=(60, 40, 20, 255), width=6 if k % 3 == 0 else 3)
    return im


def clock(hours, r=130):
    im = clock_face(r).copy()
    d = ImageDraw.Draw(im)
    c = r + 10
    for ang, ln, wd in ((hours / 12 * 2 * math.pi, 0.5, 12), ((hours % 1) * 2 * math.pi, 0.75, 7)):
        d.line([(c, c), (c + r * ln * math.sin(ang), c - r * ln * math.cos(ang))], fill=(40, 24, 10, 255), width=wd)
    d.ellipse([c - 12, c - 12, c + 12, c + 12], fill=(200, 60, 40, 255))
    return im


@lru_cache(maxsize=None)
def kalasham(w=230):
    """Brass pot (side view), mouth to the upper left."""
    ss = 2
    W_ = w * ss
    im = Image.new("RGBA", (W_, int(W_ * 1.1)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    body, rim, hi = (222, 160, 52, 255), (168, 108, 20, 255), (255, 232, 160, 255)
    d.ellipse([0.08 * W_, 0.32 * W_, 0.92 * W_, 1.06 * W_], fill=body, outline=rim, width=5 * ss)
    d.rectangle([0.32 * W_, 0.14 * W_, 0.68 * W_, 0.4 * W_], fill=body, outline=rim, width=5 * ss)
    d.ellipse([0.22 * W_, 0.06 * W_, 0.78 * W_, 0.2 * W_], fill=(238, 184, 70, 255), outline=rim, width=5 * ss)
    d.ellipse([0.3 * W_, 0.09 * W_, 0.7 * W_, 0.17 * W_], fill=(246, 246, 240, 255))
    d.arc([0.18 * W_, 0.45 * W_, 0.6 * W_, 0.95 * W_], 150, 230, fill=hi, width=8 * ss)
    return im.resize((w, int(w * 1.1)), Image.LANCZOS)


def flame(t, h=150):
    """Diya flame that flickers: outer orange, inner yellow, white core."""
    k = 1 + 0.07 * math.sin(t * 13.0) + 0.05 * math.sin(t * 7.3 + 1)
    sway = 6 * math.sin(t * 3.1)
    hh = h * k
    im = Image.new("RGBA", (int(h * 0.8), int(h * 1.3)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, base = im.width / 2, im.height - 6
    for sc, col in ((1.0, (255, 120, 20, 230)), (0.72, (255, 206, 60, 245)), (0.4, (255, 250, 220, 255))):
        pts = []
        for s in np.linspace(0, 1, 30):
            y = base - s * hh * sc
            wdt = h * 0.26 * sc * math.sin(math.pi * min(1.0, s * 1.15)) ** 0.9 * (1 - s) ** 0.35
            pts.append((cx + wdt + sway * s * s, y))
        pts += [(cx - (x - cx - sway * ((base - y) / (hh * sc)) ** 2) + sway * ((base - y) / (hh * sc)) ** 2, y)
                for x, y in reversed(pts)]
        d.polygon(pts, fill=col)
    return im.filter(ImageFilter.GaussianBlur(1.2))


@lru_cache(maxsize=None)
def diya_bowl(w=380):
    ss = 2
    W_ = w * ss
    im = Image.new("RGBA", (W_, int(W_ * 0.42)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.chord([0, -0.5 * W_ * 0.42, W_ - 1, W_ * 0.42 - 1], 0, 180, fill=(170, 74, 30, 255), outline=(255, 190, 70, 255),
            width=6 * ss)
    d.ellipse([0.04 * W_, 0.02 * W_ * 0.42, 0.96 * W_, 0.34 * W_ * 0.42], fill=(120, 50, 18, 255),
              outline=(255, 200, 80, 255), width=5 * ss)
    for k in range(7):
        x = (0.18 + 0.64 * k / 6) * W_
        d.ellipse([x - 8 * ss, 0.55 * W_ * 0.42, x + 8 * ss, 0.55 * W_ * 0.42 + 16 * ss], fill=(255, 196, 80, 255))
    return im.resize((w, int(w * 0.42)), Image.LANCZOS)


@lru_cache(maxsize=None)
def bowing(w=240, flip=False, lit=0.0):
    """A kneeling devotee as a plain silhouette (no face), facing left; flip faces right."""
    m = emoji_img("🧎", int(w * 1.1)).getchannel("A").point(lambda v: 255 if v > 90 else 0)
    m = m.filter(ImageFilter.GaussianBlur(1))
    if flip:
        m = m.transpose(Image.FLIP_LEFT_RIGHT)
    body = Image.new("RGBA", m.size, tuple(int(a + (b - a) * lit) for a, b in zip((26, 12, 36), (120, 76, 20))) + (255,))
    body.putalpha(m)
    rim = m.filter(ImageFilter.GaussianBlur(5))
    out = Image.new("RGBA", (m.width + 20, m.height + 20), (0, 0, 0, 0))
    out.alpha_composite(Image.merge("RGBA", (Image.new("L", m.size, 255), Image.new("L", m.size, 190),
                                             Image.new("L", m.size, 80), rim.point(lambda v: int(v * (0.6 + 0.4 * lit))))),
                        (10, 6))
    out.alpha_composite(body, (10, 10))
    return out


# ------------------------------------------------------------------------------------------------- scenes ---
class Scene:
    def __init__(self, a, b):
        self.a, self.b = a, b

    @staticmethod
    def canvas():
        return Image.new("RGBA", (W, H), (0, 0, 0, 0))

    def u(self, t):
        return clamp((t - self.a) / (self.b - self.a))


class GateOpen(Scene):
    """Hook: the closed gate (with a lock) opens on 'తెరుచుకుంటుంది!'; light floods out."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=920)
        self.lock = emoji_img("🔒", 120)
        self.today = title("ఈ రోజే!", 170, "✨")

    def frame(self, t):
        im = self.bd.draw(t)
        to = T["open1"]
        u, light = ease((t - to) / 0.8), clamp((t - to + 0.05) / 0.45)
        draw_gate(im, 540, 900, u, light, t, 1.08, to)
        if t < to + 0.3:
            k = clamp((t - to) / 0.3)
            put(im, self.lock, 540, 1010, 1 + 0.8 * k, 1 - k)
        put_anim(im, self.today, 540, 330, anim(t, to + 0.05, dur=0.35))
        if t > to:
            sparkles(im, t, to + 0.2, [(200, 560, 26), (880, 540, 32), (840, 1080, 22), (230, 1020, 28),
                                       (540, 470, 20)])
        flash(im, t, to, 0.25, 230)
        return camera(im, 1.0 + 0.05 * ease(self.u(t)), cy=900)


class Tease(Scene):
    """'ఒక పద్యం రహస్యం!': blurred palm-leaf lines and a big question mark."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=760)
        self.head = title("స్కూల్ పద్యం", 120, "📜")
        self.leaves = [leaf(820, 100, txt, 56, blur=9) for txt in ("భూషణ వికాస", "శ్రీ ధర్మపుర నివాస", "దురితదూర")]
        self.q = title("?", 300)
        self.secret = pill((("రహస్యం ", YELLOW), ("🤫", WHITE)), 60)

    def frame(self, t):
        im = self.bd.draw(t)
        put_anim(im, self.head, 540, 340, anim(t, self.a + 0.05))
        for k, lf in enumerate(self.leaves):
            v = ease_out((t - self.a - 0.15 - 0.12 * k) / 0.35)
            put(im, lf, 520 + 500 * (1 - v), 600 + 150 * k, 1.0, v)
        st = anim(t, T["padyam1"] - 0.1, dur=0.35)
        if st:
            q = self.q.rotate(8 * math.sin(t * 3), resample=Image.BICUBIC, expand=True)
            put(im, q, 830, 760, st[0], st[1])
        put_anim(im, self.secret, 540, 1050, anim(t, T["padyam1"] + 0.3))
        return camera(im, 1.0 + 0.04 * self.u(t), cy=760)


class Uttara(Scene):
    """'ఈ వైకుంఠ ద్వారాన్నే ఉత్తర ద్వారం అంటారు': the gate, its two names, an arrow to the north."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("night", cy=900, halo=(110, 150, 255))
        self.t1 = title("వైకుంఠ ద్వారం", 116)
        self.t2 = title("= ఉత్తర ద్వారం", 104)
        self.north = pill((("⬆ ", YELLOW), ("ఉత్తరం ", WHITE), ("(North)", YELLOW)), 42)

    def frame(self, t):
        im = self.bd.draw(t)
        put(im, glow(430, (255, 200, 90), 70 + int(30 * math.sin(t * 4))), 540, 1010)
        draw_gate(im, 540, 990, 0.0, 0.0, t, 0.86)
        put_anim(im, self.t1, 540, 330, anim(t, self.a + 0.05))
        put_anim(im, self.t2, 540, 460, anim(t, T["uttara"]))
        st = anim(t, T["uttara"] + 0.25)
        if st:
            put(im, self.north, 860, 600 - 10 * math.sin(t * 5), st[0], st[1])
        return im


class Devatas(Scene):
    """Light orbs (the 3 crore devatas) stream into the open gate; '3 కోట్ల దేవతలు'; devotees' belief."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=760)
        rng = np.random.default_rng(11)
        self.orbs = [(a - 1.4 + (b - a + 1.4) * k / 90 + rng.uniform(0, 0.05), rng.uniform(0, 2 * math.pi),
                      int(rng.integers(14, 28)), rng.uniform(-0.6, 0.6)) for k in range(110)]
        self.count = title("3 కోట్ల దేవతలు", 112, "✨")
        self.belief = pill((("🙏 ", WHITE), ("భక్తుల నమ్మకం", YELLOW)), 54)

    def frame(self, t):
        im = self.bd.draw(t)
        draw_gate(im, 540, 800, 1.0, 1.0, t, 0.62, self.a - 3)
        gx, gy = 540, 800 + 0.2 * GATE_H * 0.62
        for t0, ang, r, bend in self.orbs:
            p = (t - t0) / 1.6
            if not 0 <= p < 1:
                continue
            e = ease(p)
            sx, sy = gx + 820 * math.cos(ang), gy + 980 * math.sin(ang)
            x = sx + (gx - sx) * e + bend * 260 * math.sin(math.pi * e)
            y = sy + (gy - sy) * e
            put(im, orb(r), x, y, 1.0 - 0.55 * e, min(1.0, p * 4, (1 - p) * 3))
        put_anim(im, self.count, 540, 330, anim(t, T["crore"], dur=0.35))
        put_anim(im, self.belief, 540, 1070, anim(t, T["belief"]))
        return im


class Mukkoti(Scene):
    """'ముక్కోటి ఏకాదశి' title reveal with rays."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("dawn", cy=780, spin=6)
        self.l1, self.l2 = title("ముక్కోటి", 200), title("ఏకాదశి", 180)
        self.sub = pill((("ముక్కోటి = ", WHITE), ("3 కోట్ల దేవతలు ✨", YELLOW)), 50)
        self.om = title("ॐ", 150, fname="NotoSansDevanagari-Bold.ttf")

    def frame(self, t):
        im = self.bd.draw(t)
        tm = T["mukkoti"]
        put(im, rays().rotate(t * 10, resample=Image.BILINEAR), 540, 780, 1.1, 0.4 + 0.6 * clamp((t - tm) / 0.3))
        put_anim(im, self.om, 540, 440, anim(t, self.a + 0.05))
        st = anim(t, tm, dur=0.35)
        if st:
            put(im, shine(self.l1, (t - tm - 0.3) / 0.7, 120, 150), 540, 690, st[0], st[1])
        put_anim(im, self.l2, 540, 900, anim(t, tm + 0.22, dur=0.35))
        put_anim(im, self.sub, 540, 1070, anim(t, tm + 0.6))
        sparkles(im, t, tm + 0.1, [(170, 620, 30), (910, 600, 36), (880, 1000, 24), (190, 960, 28)])
        flash(im, t, tm, 0.2, 200)
        return camera(im, 1.0 + 0.05 * ease(self.u(t)), cy=780)


class Legend(Scene):
    """'ఒక పురాణ గాథ ఉంది': a bundle of palm leaves fans open, glowing."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=820)
        self.lf = leaf(760, 96)
        self.head = title("పురాణ గాథ", 140, "📜")

    def frame(self, t):
        im = self.bd.draw(t)
        tg = T["gatha"]
        fan = ease((t - tg) / 0.6)
        put(im, glow(520, (255, 200, 90), 90), 540, 820, 1.0, 0.4 + 0.6 * fan)
        for k in range(5):
            ang = (k - 2) * 9 * fan
            lf = self.lf.rotate(ang, resample=Image.BICUBIC, expand=True)
            put(im, lf, 540 + (k - 2) * 10 * (1 - fan), 830 + (k - 2) * (16 + 90 * fan))
        put_anim(im, self.head, 540, 360, anim(t, tg, dur=0.35))
        sparkles(im, t, tg + 0.15, [(220, 640, 26), (860, 680, 30), (820, 1040, 22), (260, 1000, 24)])
        return camera(im, 1.0 + 0.04 * self.u(t), cy=820)


class Asuras(Scene):
    """Two figures bow before the closed gate; the gate opens for them on 'తెరిచాడు!'."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("night", cy=760, halo=(150, 110, 255))
        self.who = pill((("ఇద్దరు ", WHITE), ("అసురులు 🙏", YELLOW)), 54)
        self.open_t = title("ఉత్తర ద్వారం", 116, "✨")

    def frame(self, t):
        im = self.bd.draw(t)
        to = T["open2"]
        u, light = ease((t - to) / 0.8), clamp((t - to + 0.05) / 0.45)
        draw_gate(im, 540, 740, u, light, t, 0.8, to)
        lit = round(light, 1)
        for x, flip, side in ((310, True, -1), (770, False, 1)):
            v = ease_out((t - T["asura"] - (0.1 if side > 0 else 0)) / 0.4)
            if v > 0:
                bob = 4 * math.sin(t * 2.2 + side)
                put(im, bowing(230, flip, lit), x + side * 80 * (1 - v), 975 + bob, 1.0, v)
        put_anim(im, self.who, 540, 330, anim(t, T["asura"], to - 0.05))
        put_anim(im, self.open_t, 540, 330, anim(t, to + 0.05, dur=0.35))
        flash(im, t, to, 0.22, 200)
        return im


class Boon(Scene):
    """The boon: those who hear the story, those who see through the gate -> Vaikuntham."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=900)
        self.head = title("వరం", 150, "🙏")
        self.t1 = tile((("ఈ ద్వారం కథ", WHITE, 50), ("విన్నవాళ్ళకి", YELLOW, 58)), 880, emo="👂")
        self.t2 = tile((("ద్వారం నుంచి స్వామిని", WHITE, 50), ("చూసినవాళ్ళకి", YELLOW, 58)), 880, emo="👁")
        self.res = title("= వైకుంఠం", 140, "✨")

    def frame(self, t):
        im = self.bd.draw(t)
        tv = T["vaikuntham"]
        if t >= tv:
            put(im, rays().rotate((t - tv) * 14, resample=Image.BILINEAR), 540, 1000, 0.9, ease((t - tv) / 0.3))
        put_anim(im, self.head, 540, 330, anim(t, T["varam"] - 0.1, dur=0.35))
        for img, t0, y in ((self.t1, T["heard"], 560), (self.t2, T["seen"], 770)):
            v = ease_out((t - t0) / 0.35)
            if v > 0:
                put(im, img, 540 + 300 * (1 - v), y, 1.0, v)
        st = anim(t, tv, dur=0.35)
        if st:
            put(im, shine(self.res, (t - tv - 0.3) / 0.7, 110, 150), 540, 1000, st[0], st[1])
            sparkles(im, t, tv + 0.1, [(200, 960, 26), (880, 940, 32), (540, 1110, 18)])
        flash(im, t, tv, 0.18, 170)
        return im


class Temples(Scene):
    """From Tirumala to Bhadrachalam, every Vishnu temple opens its north gate today."""
    SPOTS = [(170, 640), (420, 600), (660, 640), (900, 700), (250, 800), (520, 790), (780, 860), (160, 960),
             (420, 980), (640, 1010), (900, 1040), (300, 1100), (560, 1130), (840, 1160)]

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=880)
        self.a_chip = pill((("🛕 ", WHITE), ("తిరుమల", YELLOW)), 56)
        self.b_chip = pill((("🛕 ", WHITE), ("భద్రాచలం", YELLOW)), 56)
        self.head = title("ప్రతి విష్ణు ఆలయంలో", 104, "✨")
        self.tmp = emoji_img("🛕", 78)
        self.halo = glow(70, (255, 220, 120), 200)

    def frame(self, t):
        im = self.bd.draw(t)
        d = ImageDraw.Draw(im)
        p0, p1 = (290, 470), (790, 1270)
        g = ease((t - T["tirumala"] - 0.1) / max(0.3, T["bhadra"] - T["tirumala"]))
        for k in range(int(40 * g)):
            s = k / 40
            x = p0[0] + (p1[0] - p0[0]) * s + 160 * math.sin(math.pi * s)
            y = p0[1] + (p1[1] - p0[1]) * s
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(255, 210, 90, 220))
        lit = t >= T["uttara2"]
        for k, (x, y) in enumerate(self.SPOTS):
            st = anim(t, T["every"] + 0.06 * k)
            if st:
                if lit:
                    put(im, self.halo, x, y, 1.0 + 0.15 * math.sin(t * 6 + k), clamp((t - T["uttara2"]) / 0.3))
                put(im, self.tmp, x, y, st[0], st[1])
        if T["every"] <= t:
            pass
        put_anim(im, self.a_chip, p0[0], p0[1], anim(t, T["tirumala"]))
        put_anim(im, self.b_chip, p1[0] - 60, p1[1] - 180, anim(t, T["bhadra"]))
        put_anim(im, self.head, 540, 330, anim(t, T["every"] - 0.05))
        if lit:
            sparkles(im, t, T["uttara2"], [(x + 30, y - 40, 18) for x, y in self.SPOTS[::2]])
        return im


class MapScene(Scene):
    """Jagtial district, the Godavari, and a pin dropping on Dharmapuri."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("night", cy=860, mandala_on=False)
        self.dist = pill((("జగిత్యాల జిల్లా", YELLOW), (", Telangana", WHITE)), 48)
        self.riv = pill((("గోదావరి ", WHITE), ("🌊", WHITE)), 46, fill=(20, 60, 120, 230), border=(120, 190, 255))
        self.pin = emoji_img("📍", 150)
        self.name = title("ధర్మపురి", 150)
        self.pts = [(x, 900 + 120 * math.sin(x / 260) + 0.18 * (x - 540)) for x in range(-60, 1150, 20)]

    def frame(self, t):
        im = self.bd.draw(t)
        d = ImageDraw.Draw(im)
        for gx in range(0, W, 90):
            d.line([(gx, 420), (gx, 1300)], fill=(80, 110, 190, 40), width=1)
        for gy in range(420, 1300, 90):
            d.line([(0, gy), (W, gy)], fill=(80, 110, 190, 40), width=1)
        v = ease((t - self.a) / 0.6)
        n = max(2, int(len(self.pts) * v))
        d.line(self.pts[:n], fill=(60, 130, 230, 255), width=92, joint="curve")
        d.line(self.pts[:n], fill=(110, 180, 255, 255), width=56, joint="curve")
        for k in range(0, n - 1, 3):
            x, y = self.pts[k]
            ph = (t * 1.6 + k * 0.13) % 1
            d.line([(x - 18 + 40 * ph, y - 6), (x + 6 + 40 * ph, y - 6)], fill=(220, 240, 255, 160), width=4)
        put_anim(im, self.dist, 540, 340, anim(t, self.a + 0.05))
        put_anim(im, self.riv, 300, 760, anim(t, T["godavari"]))
        tp = T["dharmapuri"]
        px, py = 660, 820
        if t >= tp - 0.35:
            k = clamp((t - tp + 0.35) / 0.35)
            drop = (1 - k) ** 2 * 500
            bounce = 0 if k < 1 else 18 * math.exp(-(t - tp) * 9) * abs(math.sin((t - tp) * 16))
            for r_i in range(3):
                q = (t - tp - r_i * 0.25) / 0.9
                if 0 < q < 1:
                    d.ellipse([px - 160 * q, py + 70 - 50 * q, px + 160 * q, py + 70 + 50 * q],
                              outline=(255, 220, 120, int(220 * (1 - q))), width=5)
            put(im, self.pin, px, py - drop - bounce)
        put_anim(im, self.name, px, 600, anim(t, tp + 0.08, dur=0.35))
        return im


class ClipFeed:
    """Frames of a cut clip scaled to height hh (slowed by speed), streamed in order."""

    def __init__(self, name, hh, speed=1.0):
        self.path, self.hh, self.speed = CLIPS / f"{name}.mp4", hh, speed
        w0, h0 = (int(v) for v in br.probe(self.path, "stream=width,height")[:2])
        self.ww = int(round(w0 * hh / h0 / 2)) * 2
        self.proc, self.idx, self.last = None, -1, None

    def _start(self, k):
        if self.proc:
            self.proc.kill()
        self.proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-ss", f"{k / FPS * self.speed:.3f}", "-i", str(self.path), "-vf",
             f"setpts=(PTS-STARTPTS)/{self.speed},fps={FPS},scale={self.ww}:{self.hh}:flags=lanczos,"
             f"unsharp=5:5:0.5,tpad=stop_mode=clone:stop_duration=12", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
            stdout=subprocess.PIPE)
        self.idx = k - 1

    def frame(self, k):
        if self.proc is None or k < self.idx:
            self._start(k)
        n = self.ww * self.hh * 3
        while self.idx < k:
            buf = self.proc.stdout.read(n)
            if len(buf) < n:
                break
            self.last = Image.frombytes("RGB", (self.ww, self.hh), buf)
            self.idx += 1
        return self.last

    def __del__(self):
        if self.proc:
            self.proc.kill()


class ClipScene(Scene):
    """A real Dharmapuri shot in a gold-framed window with a slow push-in and pan, plus a name pill."""
    WIN = (1000, 640)

    def __init__(self, a, b, name, parts, speed=1.0, pan=(0.4, 0.6), cy=770, at=None):
        super().__init__(a, b)
        self.feed = ClipFeed(name, int(self.WIN[1] * 1.08), speed)
        self.pan, self.cy, self.t_label = pan, cy, at if at is not None else a + 0.15
        self.bd = Backdrop("night", cy=cy, halo=(255, 170, 60))
        self.label = pill(parts, 56)
        ww, wh = self.WIN
        M = 30
        self.mask = Image.new("L", (ww, wh), 0)
        ImageDraw.Draw(self.mask).rounded_rectangle([0, 0, ww - 1, wh - 1], radius=34, fill=255)
        self.under = Image.new("RGBA", (ww + 2 * M, wh + 2 * M), (0, 0, 0, 0))
        ImageDraw.Draw(self.under).rounded_rectangle([M, M + 14, M + ww, M + wh + 14], radius=34, fill=(0, 0, 0, 170))
        self.under = self.under.filter(ImageFilter.GaussianBlur(14))
        self.border = Image.new("RGBA", (ww + 2 * M, wh + 2 * M), (0, 0, 0, 0))
        ImageDraw.Draw(self.border).rounded_rectangle([M - 4, M - 4, M + ww + 4, M + wh + 4], radius=38,
                                                      outline=GOLD + (255,), width=7)
        self.credit = label(((CREDIT, (235, 235, 235)),), 22, "s")

    def frame(self, t):
        im = self.bd.draw(t)
        k = frame_of(t) - frame_of(self.a)
        fr = self.feed.frame(k)
        u = self.u(t)
        z = 1.0 + 0.07 * u
        cw, ch = self.WIN[0] / z, self.WIN[1] / z
        px = (fr.width - cw) * (self.pan[0] + (self.pan[1] - self.pan[0]) * ease(u))
        py = (fr.height - ch) * 0.5
        win = fr.resize(self.WIN, Image.BILINEAR, box=(px, py, px + cw, py + ch)).convert("RGBA")
        win.putalpha(self.mask)
        e = ease_out((t - self.a) / 0.3)
        card = self.under.copy()
        card.alpha_composite(win, (30, 30))
        card.alpha_composite(self.border)
        comp(card, self.credit, 30 + self.WIN[0] - self.credit.width - 8, 30 + self.WIN[1] - self.credit.height - 2)
        put(im, card, 540, self.cy, 0.9 + 0.1 * e, e)
        put_anim(im, self.label, 540, self.cy - self.WIN[1] / 2 - 80, anim(t, self.t_label))
        return im


class Abhishekam(Scene):
    """3 AM: the clock, and milk pouring from a brass pot onto a lotus (మహా క్షీరాభిషేకం)."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("night", cy=900, halo=(255, 200, 120))
        self.am = label((("3:00 AM", YELLOW),), 72, "x", stroke=0)
        self.early = pill((("తెల్లవారుజామున ", WHITE), ("⏰", WHITE)), 44)
        self.pot = kalasham(230).rotate(-38, resample=Image.BICUBIC, expand=True)
        self.lotus = emoji_img("🪷", 150)
        self.name = pill((("మహా క్షీరాభిషేకం ", YELLOW), ("🥛", WHITE)), 54)

    def frame(self, t):
        im = self.bd.draw(t)
        e = ease_out((t - self.a) / 0.35)
        put(im, clock(3.0, 120), 330, 470, 0.85 + 0.15 * e, e)
        put(im, self.am, 690, 440, 1.0, e)
        put(im, self.early, 690, 545, 1.0, clamp((t - self.a - 0.15) / 0.3))
        tk = T["ksheera"] - 0.5
        pv = ease_out((t - tk + 0.4) / 0.4)
        put(im, self.pot, 760, 760 - 40 * (1 - pv), 1.0, pv)
        put(im, glow(200, (255, 236, 190), 150), 540, 1040)
        put(im, self.lotus, 540, 1040)
        if t > tk:
            d = ImageDraw.Draw(im)
            g = clamp((t - tk) / 0.35)
            x0, y0, x1, y1 = 668, 712, 548, 1000
            pts = []
            for s in np.linspace(0, g, 30):
                x = x0 + (x1 - x0) * s + 10 * math.sin(s * 9 + t * 14) * s
                y = y0 + (y1 - y0) * s ** 1.4
                pts.append((x, y))
            d.line(pts, fill=(250, 250, 244, 255), width=16, joint="curve")
            if g >= 1:
                for k in range(8):
                    q = ((t - tk) * 2.2 + k / 8) % 1
                    ang = math.pi * (0.15 + 0.7 * k / 7)
                    xx, yy = 548 - math.cos(ang) * 90 * q, 1000 - math.sin(ang) * 80 * q + 140 * q * q
                    d.ellipse([xx - 6, yy - 6, xx + 6, yy + 6], fill=(255, 255, 250, int(230 * (1 - q))))
        put_anim(im, self.name, 540, 1180 - 120, anim(t, T["ksheera"]))
        return im


class Darshan(Scene):
    """'సరిగ్గా 5 గంటలకి వైకుంఠ ద్వార దర్శనం!': clock sweeps 3 -> 5, the gate opens."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("dawn", cy=880)
        self.am = label((("5:00 AM", YELLOW),), 64, "x")
        self.head = title("వైకుంఠ ద్వార దర్శనం", 100, "✨")

    def frame(self, t):
        im = self.bd.draw(t)
        to = T["open3"]
        u, light = ease((t - to) / 0.8), clamp((t - to + 0.05) / 0.45)
        draw_gate(im, 560, 980, u, light, t, 0.8, to)
        hrs = 3 + 2 * ease((t - self.a) / 0.6)
        e = ease_out((t - self.a) / 0.3)
        put(im, clock(hrs, 100), 330, 530, 0.8 + 0.1 * e, e)
        put(im, self.am, 600, 525, 1.0, clamp((t - self.a - 0.55) / 0.2))
        put_anim(im, self.head, 540, 330, anim(t, to + 0.05, dur=0.35))
        flash(im, t, to, 0.22, 220)
        return camera(im, 1.0 + 0.05 * ease(self.u(t)), cy=900)


class Order(Scene):
    """Devotees pray to Yama first, then go to Swamy."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("yama", cy=800, halo=(200, 60, 40))
        self.head = title("ముందు ఎవరికి?", 116, "🤔")
        self.t1 = tile((("యముడికి మొక్కు", WHITE, 70),), 780, border=(230, 70, 60), emo="🙏")
        self.t2 = tile((("స్వామి దర్శనం", YELLOW, 70),), 780, emo="✨")
        self.n1, self.n2 = badge_num(1, col=(240, 90, 70)), badge_num(2)
        ar = Image.new("RGBA", (120, 130), (0, 0, 0, 0))
        ImageDraw.Draw(ar).polygon([(40, 0), (80, 0), (80, 60), (112, 60), (60, 126), (8, 60), (40, 60)],
                                   fill=GOLD + (255,), outline=(255, 246, 200, 255), width=3)
        self.arrow = ar

    def frame(self, t):
        im = self.bd.draw(t)
        put_anim(im, self.head, 540, 330, anim(t, self.a + 0.05))
        for img, n, t0, y in ((self.t1, self.n1, T["step1"] + 0.15, 600), (self.t2, self.n2, T["step2"], 930)):
            v = ease_out((t - t0) / 0.35)
            if v > 0:
                put(im, img, 600 + 260 * (1 - v), y, 1.0, v)
                put_anim(im, n, 110, y, anim(t, t0 + 0.1))
        st = anim(t, T["step2"] - 0.15)
        if st:
            put(im, self.arrow, 600, 765 + 8 * math.sin(t * 8), st[0], st[1])
        return im


class Split(Scene):
    """Gold half (Swamy who gives moksha) vs dark red half (Yama), then 'ఒకే చోట!'."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.l1, self.l2 = title("మోక్షం ఇచ్చే", 92), title("స్వామి", 130, "✨")
        self.r1 = red_title("యముడు", 130)
        self.buff = emoji_img("🐃", 170)
        self.pray = emoji_img("🙏", 150)
        self.oke = pill((("ఒకే చోట! ", YELLOW), ("📍", WHITE)), 70)
        self.left = gradient("dawn").crop((0, 0, W // 2 + 60, H)).copy()
        put(self.left, glow(520, (255, 200, 80), 120), W // 4 + 60, 760)
        self.right = gradient("yama").crop((0, 0, W // 2 + 60, H)).copy()
        put(self.right, glow(520, (200, 30, 20), 110), W // 4, 760)

    def frame(self, t):
        im = self.canvas()
        to = T["oke"]
        m = ease((t - to) / 0.35) * 40
        comp(im, self.right, W // 2 - int(m), 0)
        comp(im, self.left, int(m) - 60, 0)
        d = ImageDraw.Draw(im)
        d.line([(540, 0), (540, H)], fill=(255, 220, 140, 200), width=6)
        if t >= to:
            put(im, glow(160, (255, 230, 150), 255), 540, 760, 1.0, clamp((t - to) / 0.2))
        v1 = ease_out((t - T["moksha"]) / 0.35)
        if v1 > 0:
            put(im, self.pray, 270 + int(m), 560, 1.0, v1)
            put(im, self.l1, 270 + int(m) - 200 * (1 - v1), 760, 1.0, v1)
            put(im, self.l2, 270 + int(m) - 200 * (1 - v1), 900, 1.0, v1)
        v2 = ease_out((t - T["yamudu"]) / 0.35)
        if v2 > 0:
            put(im, self.buff, 810 - int(m), 600, 1.0, v2)
            put(im, self.r1, 810 - int(m) + 200 * (1 - v2), 830, 1.0, v2)
        put_anim(im, self.oke, 540, 1080, anim(t, to + 0.05, dur=0.35))
        flash(im, t, to, 0.2, 200)
        return camera(im, 1.0 + 0.04 * ease(self.u(t)), cy=800)


class Padyam(Scene):
    """The padyam line by line on palm leaves, each lighting up as it is recited."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=760, spin=2)
        self.head = title("నరసింహ శతకం", 112, "📜")
        keys = ("p1", "p2", "p3", "p4", "p5")
        texts = ("భూషణ వికాస!", "శ్రీ ధర్మపుర నివాస!", "దుష్టసంహార!", "నరసింహ!", "దురితదూర!")
        self.lines = [(T[k], leaf(880, 112, tx, 66), leaf(880, 112, tx, 66, col=(150, 30, 10))) for k, tx in zip(keys, texts)]

    def frame(self, t):
        im = self.bd.draw(t)
        put_anim(im, self.head, 540, 330, anim(t, self.a + 0.05))
        shown = [k for k, (t0, _, _) in enumerate(self.lines) if t >= t0 - 0.1]
        for k in shown:
            t0, plain, hot = self.lines[k]
            v = ease_out((t - t0 + 0.1) / 0.4)
            active = k == shown[-1]
            y = 500 + 132 * k
            if active:
                put(im, glow(300, (255, 200, 80), 110), 540, y, 1.6, v)
            put(im, hot if active else plain, 540 + 600 * (1 - v), y, 1.04 if active else 1.0, v if active else 0.85)
        return camera(im, 1.0 + 0.03 * self.u(t), cy=760)


class Book(Scene):
    """'ఇది నరసింహ శతకం లోని పద్యం': the book cover, a leaf slides into it."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=800)
        bw, bh = 520, 640
        cover = Image.new("RGBA", (bw + 60, bh + 60), (0, 0, 0, 0))
        sh = Image.new("RGBA", cover.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([30, 44, 30 + bw, 44 + bh], radius=24, fill=(0, 0, 0, 170))
        cover.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
        d = ImageDraw.Draw(cover)
        d.rounded_rectangle([30, 30, 30 + bw, 30 + bh], radius=24, fill=(120, 20, 24, 255), outline=GOLD + (255,),
                            width=8)
        d.rounded_rectangle([56, 56, 4 + bw, 4 + bh], radius=16, outline=(240, 180, 70, 255), width=3)
        put(cover, chakra(54), 30 + bw / 2, 190)
        put(cover, title("నరసింహ", 96), 30 + bw / 2, 380)
        put(cover, title("శతకం", 110), 30 + bw / 2, 500)
        self.cover = cover
        self.lf = leaf(480, 70)
        self.tag = pill((("📜 ", WHITE), ("పద్యం ఇందులోదే", YELLOW)), 46)

    def frame(self, t):
        im = self.bd.draw(t)
        e = ease_out((t - self.a) / 0.4)
        put(im, glow(460, (255, 190, 70), 90), 540, 740, 1.0, e)
        put(im, shine(self.cover, (t - self.a - 0.4) / 0.8, 110, 120), 540, 740, 0.72 + 0.13 * e, e)
        ts = T["satakam"]
        q = clamp((t - ts) / 0.7)
        if 0 < q < 1:
            put(im, self.lf.rotate(30 * (1 - q), resample=Image.BICUBIC, expand=True), 120 + 420 * ease(q),
                420 + 320 * ease(q), 1.0 - 0.5 * q, 1 - q ** 3)
        put_anim(im, self.tag, 540, 1085, anim(t, ts + 0.6))
        return im


class Kavi(Scene):
    """'రాసిన శేషప్ప కవి కూడా ఈ ఊరి వారే!': a quill writes on a leaf; the poet's name; from this town."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=760)
        self.lf = leaf(900, 150, "నరసింహ శతకం", 88)
        self.blank = leaf(900, 150)
        self.pen = emoji_img("✍", 130)
        self.name = title("శేషప్ప కవి", 140)
        self.town = pill((("📍 ", WHITE), ("ఈ ఊరి వారే!", YELLOW), (" (ధర్మపురి)", WHITE)), 50)

    def frame(self, t):
        im = self.bd.draw(t)
        put_anim(im, self.name, 540, 400, anim(t, T["kavi"] - 0.1, dur=0.35))
        g = clamp((t - self.a - 0.1) / 1.4)
        lf = self.blank.copy()
        wipe = self.lf.crop((0, 0, int(self.lf.width * (0.1 + 0.8 * g)), self.lf.height))
        lf.alpha_composite(wipe)
        put(im, lf, 540, 720)
        if g < 1:
            put(im, self.pen, 90 + 900 * (0.1 + 0.8 * g) - 20, 640 + 6 * math.sin(t * 20))
        put_anim(im, self.town, 540, 1000, anim(t, T["ooru"]))
        return im


class Like(Scene):
    """'మీది ధర్మపురి అయితే ఒక లైక్ వేసుకోండి!': a big like button gets tapped; hearts float up."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=800)
        self.head = title("ధర్మపురి వాళ్ళు?", 112, "🙋")
        r = 190
        btn = Image.new("RGBA", (2 * r + 40, 2 * r + 40), (0, 0, 0, 0))
        dd = ImageDraw.Draw(btn)
        dd.ellipse([20, 28, 20 + 2 * r, 28 + 2 * r], fill=(0, 0, 0, 120))
        btn = btn.filter(ImageFilter.GaussianBlur(8))
        dd = ImageDraw.Draw(btn)
        dd.ellipse([20, 20, 20 + 2 * r, 20 + 2 * r], fill=(232, 52, 72, 255), outline=(255, 255, 255, 255), width=10)
        put(btn, emoji_img("👍", 200), r + 20, r + 20)
        self.btn = btn
        self.heart = emoji_img("❤", 70)
        self.tag = pill((("ఒక ", WHITE), ("లైక్ ", YELLOW), ("👍", WHITE)), 54)

    def frame(self, t):
        im = self.bd.draw(t)
        put_anim(im, self.head, 540, 340, anim(t, self.a + 0.05))
        tl = T["like"]
        e = ease_out((t - self.a) / 0.35)
        s = 0.8 + 0.2 * e
        if t >= tl:
            q = t - tl
            s *= 1 - 0.14 * math.exp(-q * 10) * math.cos(q * 20) if q > 0.08 else 1 - 0.14 * (q / 0.08)
            for k in range(12):
                p = (q - k * 0.06) / 1.3
                if 0 < p < 1:
                    x = 540 + (k % 6 - 2.5) * 70 + 40 * math.sin(p * 7 + k)
                    put(im, self.heart, x, 780 - 520 * p, 0.6 + 0.5 * p, 1 - p)
            for rr in range(2):
                p = (q - rr * 0.15) / 0.6
                if 0 < p < 1:
                    ImageDraw.Draw(im).ellipse([540 - 200 - 120 * p, 780 - 200 - 120 * p, 540 + 200 + 120 * p,
                                                780 + 200 + 120 * p], outline=(255, 120, 140, int(200 * (1 - p))),
                                               width=6)
        put(im, self.btn, 540, 780, s, e)
        put_anim(im, self.tag, 540, 1070, anim(t, tl + 0.1))
        return im


class Diya(Scene):
    """Calm: a diya; 'కళ్ళు మూసుకుని' -> the frame closes softly like eyelids."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("calm", cy=900, spin=1.5, halo=(255, 150, 40))
        self.head = title("ఈ పవిత్రమైన రోజు", 108, "✨")
        self.bowl = diya_bowl(380)
        self.pray = emoji_img("🙏", 130)

    def frame(self, t):
        im = self.bd.draw(t)
        put(im, glow(480, (255, 160, 50), 120 + int(20 * math.sin(t * 9))), 540, 860)
        put(im, flame(t, 170), 540, 815)
        put(im, self.bowl, 540, 960)
        put_anim(im, self.head, 540, 370, anim(t, self.a + 0.05, pop=False))
        te = T["eyes"]
        put_anim(im, self.pray, 540, 560, anim(t, te + 0.1, pop=False))
        lid = 0.36 * ease((t - te - 0.2) / 1.0)
        if lid > 0:
            sh = np.zeros((H, 1), np.float32)
            y = np.arange(H, dtype=np.float32)[:, None] / H
            edge = 0.06
            sh = np.clip((lid - y) / edge + 1, 0, 1) + np.clip((y - (1 - lid)) / edge + 1, 0, 1)
            a = (np.clip(sh, 0, 1) * 235).astype(np.uint8)
            m = Image.fromarray(np.repeat(a, W, axis=1), "L")
            black = Image.new("RGBA", (W, H), (0, 0, 0, 255))
            black.putalpha(m)
            im.alpha_composite(black)
        return im


class Share(Scene):
    """'మీ ఫ్యామిలీ కి, ఫ్రెండ్స్ కి పంపండి!': share from the phone to family and friends."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("divine", cy=800)
        self.head = title("నచ్చితే షేర్ చేయండి", 104, "📤")
        ph = Image.new("RGBA", (320, 540), (0, 0, 0, 0))
        d = ImageDraw.Draw(ph)
        d.rounded_rectangle([0, 0, 319, 539], radius=44, fill=(14, 16, 30, 245), outline=GOLD + (255,), width=8)
        put(ph, emoji_img("🛕", 120), 160, 210)
        put(ph, rich("ముక్కోటి", 40, YELLOW)[0], 160, 330)
        put(ph, rich("ఏకాదశి", 40, YELLOW)[0], 160, 385)
        put(ph, emoji_img("📤", 60), 160, 470)
        self.phone = ph
        self.fam = tile((("ఫ్యామిలీ", YELLOW, 50),), 340, emo="👪")
        self.fr = tile((("ఫ్రెండ్స్", YELLOW, 50),), 340, emo="👫")

    def frame(self, t):
        im = self.bd.draw(t)
        put_anim(im, self.head, 540, 330, anim(t, self.a + 0.05))
        e = ease_out((t - self.a) / 0.35)
        d = ImageDraw.Draw(im)
        for t0, (x, y) in ((T["family"], (250, 1040)), (T["friends"], (830, 1040))):
            g = clamp((t - t0 + 0.2) / 0.4)
            if g > 0:
                pts = [(540 + (x - 540) * s, 900 + (y - 110 - 900) * s) for s in np.linspace(0, g, 12)]
                d.line(pts, fill=(255, 210, 90, 230), width=8)
                put(im, emoji_img("📤", 56), pts[-1][0], pts[-1][1], 1.0, 1 - clamp((g - 0.9) / 0.1))
        put(im, self.phone, 540, 700, 0.85 + 0.15 * e, e)
        for img, t0, x in ((self.fam, T["family"], 250), (self.fr, T["friends"], 830)):
            put_anim(im, img, x, 1040, anim(t, t0 + 0.15))
        return im


class Pins(Scene):
    """'ఎన్ని ఊళ్ళు వస్తాయో చూద్దాం!': pins pop up all over."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.bd = Backdrop("night", cy=820)
        self.head = title("ఎన్ని ఊళ్ళు?", 130, "📍")
        self.tag = pill((("కామెంట్ చేయండి ", YELLOW), ("👇", WHITE)), 54)
        rng = np.random.default_rng(21)
        self.pins = [(float(rng.uniform(120, 960)), float(rng.uniform(520, 1060)), a + 0.1 + 0.09 * k)
                     for k in range(20)]
        self.pin = emoji_img("📍", 70)

    def frame(self, t):
        im = self.bd.draw(t)
        d = ImageDraw.Draw(im)
        for gx in range(60, W, 60):
            for gy in range(480, 1100, 60):
                d.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=(140, 170, 255, 70))
        for x, y, t0 in self.pins:
            st = anim(t, t0)
            if st:
                put(im, glow(40, (255, 210, 100), 150), x, y + 30, 1.0, st[1])
                put(im, self.pin, x, y, st[0], st[1])
        put_anim(im, self.head, 540, 340, anim(t, self.a + 0.02))
        put_anim(im, self.tag, 540, 1150 - 60, anim(t, self.a + 0.5))
        return im


def make_scene(name, a, b):
    return {
        "gate_open": lambda: GateOpen(a, b), "tease": lambda: Tease(a, b), "uttara": lambda: Uttara(a, b),
        "devatas": lambda: Devatas(a, b), "mukkoti": lambda: Mukkoti(a, b), "legend": lambda: Legend(a, b),
        "asuras": lambda: Asuras(a, b), "boon": lambda: Boon(a, b), "temples": lambda: Temples(a, b),
        "map": lambda: MapScene(a, b),
        "clip_godavari": lambda: ClipScene(a, b, "11_godavari_crowd", (("దక్షిణ కాశీ ", YELLOW), ("🙏", WHITE)),
                                           pan=(0.25, 0.65), at=T["kashi"]),
        "clip_entrance": lambda: ClipScene(a, b, "05_entrance_board",
                                           (("శ్రీ లక్ష్మీ నరసింహ స్వామి ", YELLOW), ("🙏", WHITE)), pan=(0.42, 0.55)),
        "abhishekam": lambda: Abhishekam(a, b), "darshan": lambda: Darshan(a, b), "order": lambda: Order(a, b),
        "split": lambda: Split(a, b), "padyam": lambda: Padyam(a, b), "book": lambda: Book(a, b),
        "clip_swami": lambda: ClipScene(a, b, "03_led_swami", (("ధర్మపురి నరసింహ స్వామి ", YELLOW), ("🙏", WHITE)),
                                        speed=0.8, pan=(0.45, 0.6)),
        "kavi": lambda: Kavi(a, b), "like": lambda: Like(a, b), "diya": lambda: Diya(a, b),
        "share": lambda: Share(a, b),
        "clip_facade": lambda: ClipScene(a, b, "02_facade_lights", (("ధర్మపురి ", YELLOW), ("🪔", WHITE)),
                                         speed=0.85, pan=(0.15, 0.85)),
        "pins": lambda: Pins(a, b),
    }[name]()


# -------------------------------------------------------------------------------------------------- cards ---
class Card:
    """Navy card with a gold border (series style). lines: [(text, colour, step)], a token shows from steps[step]."""
    PAD_X, PAD_Y, MAXW, M = 46, 24, 940, 40

    def __init__(self, steps, end, lines, scales=None, size=74):
        self.steps, self.end, self.lines = steps, end, lines
        self.scales = scales or [1.0] * len(lines)
        s = size
        while s > 34 and max(self.line_w(i, s) for i in range(len(lines))) > self.MAXW:
            s -= 2
        self.size = s
        self.fs = [int(s * k) for k in self.scales]
        self.lw = [self.line_w(i, s) for i in range(len(lines))]
        self.lh = [int(f * 1.3) for f in self.fs]
        self.bw = max(self.lw) + 2 * self.PAD_X
        self.first_step = [min(tok[2] for tok in ln) for ln in lines]
        self.full_h = self.box_h(len(steps) - 1)
        self.cache = {}

    def line_w(self, i, s):
        fs = int(s * self.scales[i])
        return sum(rich(tx, fs, c)[0].width for tx, c, _ in self.lines[i])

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
        y = M + self.PAD_Y
        for i, ln in enumerate(self.lines):
            if self.first_step[i] > step:
                break
            fs = self.fs[i]
            x = M + (self.bw - self.lw[i]) / 2
            base = y + self.lh[i] / 2 + fs * 0.36
            for text, col, st in ln:
                img, asc = rich(text, fs, col)
                a = 1.0 if st < step else (frac if st == step else 0.0)
                if a > 0:
                    comp(im, with_alpha(img, a), x, base - asc)
                x += img.width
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

    def geometry(self, img):
        """Top-left of img and the pivot it scales about, in layer coordinates."""
        top = (W / 2 - img.width / 2, CARD_TOP - LAYER_Y - self.M)
        return top, (W / 2, CARD_TOP - LAYER_Y + self.box_h(0) / 2)


def overlays():
    w, y, r = WHITE, YELLOW, (255, 120, 108)
    return [
        Card([0.12], S[1] - 0.05, [[("Vaikuntha Dwaram ", y, 0), ("🚪", w, 0)], [("closed all year ", w, 0), ("🔒", w, 0)]],
             size=84),
        Card([S[3] + 0.08], S[4] - 0.05, [[("A temple for ", w, 0), ("Yama", r, 0), ("?! 😮", w, 0)]], size=80),
        Card([S[9] + 0.1], S[10] - 0.05, [[("Why so sacred? ", w, 0), ("🤔", w, 0)]], size=84),
        Card([S[16] + 0.1], S[18] - 0.05, [[("Devotees' belief ", y, 0), ("🙏", w, 0)]], size=80),
        Card([S[19] + 0.1], S[21] - 0.05, [[("Where is the ", w, 0), ("Yama", r, 0), (" temple? 📍", w, 0)]], size=76),
        Card([S[25] + 0.1, T["yama2"]], S[26] - 0.05,
             [[("Right next to Swamy:", w, 0)], [("Yama Dharmaraju ", r, 1), ("🙏", w, 1)]], size=80),
        Card([S[41] + 0.1], S[42] - 0.05, [[("You heard the ", w, 0), ("story", y, 0), (" too ", w, 0), ("✅", w, 0)]],
             size=76),
        Card([S[44] + 0.04, T["namo"], T["narayana"]], S[45] - 0.05,
             [[("ఓం ", y, 0), ("నమో ", y, 1), ("నారాయణాయ ", y, 2), ("🙏", w, 2)]], size=92),
        Card([S[48] + 0.1, cue(48, "మీరు")], S[50] - 0.05,
             [[("Comment ", y, 0), ("💬", w, 0)], [("మీ ఊరు + మీ గుడి ", w, 1), ("👇", w, 1)]], size=80),
    ]


def cards_frame(items, t, static):
    """The overlay band at time t as raw RGBA bytes (cached while nothing moves)."""
    states = [(it, it.state(t)) for it in items]
    states = [(it, st) for it, st in states if st]
    if not states:
        return None
    if all(st[0] is not None and st[2] == 1.0 and st[3] == 1.0 for _, st in states):
        key = tuple(st[0] for _, st in states)
        if key not in static:
            static[key] = compose_band(states).tobytes()
        return static[key]
    return compose_band(states).tobytes()


def compose_band(states):
    lay = Image.new("RGBA", (W, LAYER_H), (0, 0, 0, 0))
    for it, (_, img, sc, al) in states:
        (x, y), (px, py) = it.geometry(img)
        if sc != 1.0:
            img = img.resize((max(1, int(img.width * sc)), max(1, int(img.height * sc))), Image.LANCZOS)
        comp(lay, with_alpha(img, al), px - (px - x) * sc, py - (py - y) * sc)
    return lay


def cards_layer(items, t0, t1, path):
    n = frame_of(t1) - frame_of(t0)
    f0 = frame_of(t0)
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s",
                             f"{W}x{LAYER_H}", "-r", str(FPS), "-i", "-", "-c:v", "qtrle", "-pix_fmt", "argb",
                             str(path)], stdin=subprocess.PIPE)
    blank, static = bytes(W * LAYER_H * 4), {}
    for f in range(n):
        proc.stdin.write(cards_frame(items, (f0 + f) / FPS, static) or blank)
    proc.stdin.close()
    if proc.wait() != 0:
        raise SystemExit("cards layer encode failed")
    return path


# ------------------------------------------------------------------------------------------------- pieces ---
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
    fm = np.full((1925, W), 255, np.uint8)
    ramp = np.linspace(0, 1, 170)
    fm[:170] = (255 * ramp * ramp * (3 - 2 * ramp))[:, None]
    Image.fromarray(fm, "L").save(TMP / "avatar_feather.png")
    # warm divine glow for the "Om Namo Narayanaya" shot: gold light from the top, soft dark edges
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    top = np.clip(1 - np.hypot((xx - 540) / 900, (yy - 200) / 900), 0, 1) ** 1.6
    edge = np.clip((np.hypot((xx - 540) / 620, (yy - 900) / 1150) - 0.75) / 0.5, 0, 1)
    wg = np.zeros((H, W, 4), np.uint8)
    wg[..., 0], wg[..., 1], wg[..., 2] = 255, (190 * (1 - edge) + 0).astype(np.uint8), (70 * (1 - edge)).astype(np.uint8)
    wg[..., 3] = np.clip(top * 120 + edge * 150, 0, 255).astype(np.uint8)
    wg[..., :3][edge > top] = (np.array([30, 10, 0]) * 1).astype(np.uint8)
    Image.fromarray(wg, "RGBA").save(TMP / "warm_glow.png")
    # end card: brand card + "Follow Ramu Swift Facts"
    ec = Image.open(BRAND / "end-card-1080x1920.png").convert("RGBA").resize((W, H))
    fol = pill((("Follow ", NAVY), ("Ramu Swift Facts", NAVY)), 50, fill=(46, 222, 140, 255), border=None,
               padx=40, pady=22)
    put(ec, fol, 540, 1240)
    ec.save(TMP / "end_card.png")


def circle_graph(src, base, mk, rg, pop):
    """Avatar face in a gold ring over [base]; [src] is the avatar at its own 1080x1920 size."""
    cw, chh, cx, cy = CIRCLE_CROP
    d, b = CIRCLE["disc"], CIRCLE["box"]
    pad = (b - d) // 2
    g = (f"[{src}]crop={cw}:{chh}:{cx}:{cy},scale={d}:{d}:flags=lanczos,format=rgba[av];[{mk}:v]format=gray[mk];"
         f"[av][mk]alphamerge,pad={b}:{b}:{pad}:{pad}:color=black@0[disc];[disc][{rg}:v]overlay=0:0:shortest=1[circ0];")
    if pop:
        e = "min(t/0.32,1)"
        g += (f"[circ0]scale=w='max(2,trunc({b}*(1+2.70158*pow({e}-1,3)+1.70158*pow({e}-1,2))))':h=-1:"
              f"eval=frame[circ];")
    else:
        g += "[circ0]null[circ];"
    cxo, cyo = CIRCLE["x"] + b / 2, CIRCLE["y"] + b / 2
    g += f"[{base}][circ]overlay=x='{cxo}-w/2':y='{cyo}-h/2':eval=frame:eof_action=pass,format=yuv420p,setsar=1[v]"
    return g


def check_frames(out, frames):
    got = int(br.probe(out, "stream=nb_frames")[0])
    if got != frames:   # a short piece would push every later shot out of sync with the voice
        raise SystemExit(f"{out.name}: rendered {got} frames, expected {frames}")
    return out


ENC = ["-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p"]


class Pieces:
    def __init__(self):
        self.n, self.list = 0, []

    def path(self):
        self.n += 1
        return TMP / f"p{self.n:03d}.mp4"

    def avatar(self, a, b, z=(1.0, 1.0), punch=None, flash=None, glow=False):
        frames = frame_of(b) - frame_of(a)
        dur = frames / FPS
        z0, z1 = z
        zx = (f"({z0}+{z1 - z0:.4f}*(1-pow(1-min(t/{punch},1),3)))" if punch
              else f"({z0}+{z1 - z0:.4f}*min(t/{dur:.3f},1))")
        fx, fy = FACE
        g = (f"[0:v]fps={FPS},setpts=PTS-STARTPTS,scale={W}:1925:flags=lanczos,setsar=1,unsharp=5:5:0.45,split[a][b];"
             f"[b]scale=270:481,boxblur=8:2,scale={W}:1925,crop={W}:{H}:0:0,eq=brightness=-0.05[bg];"
             f"[a]format=rgba[fa];[1:v]format=gray[m];[fa][m]alphamerge[fg0];"
             f"[fg0]scale=w='trunc({W}*{zx}/2)*2':h='trunc(1925*{zx}/2)*2':eval=frame[fg];"
             f"[bg][fg]overlay=x='{fx}-w*{fx / W:.5f}':y='{AVATAR_Y + fy}-h*{fy / 1925:.5f}':eval=frame:shortest=1,"
             f"format=yuv420p")
        extra = []
        if flash:
            col, aa = ("white", 1.0) if flash == "white" else ("0x8A1010", 0.7)
            g += (f"[v0];color=c={col}:s={W}x{H}:r={FPS}:d=0.5,format=rgba,colorchannelmixer=aa={aa},"
                  f"fade=t=out:st=0:d=0.35:alpha=1[fl];[v0][fl]overlay=eof_action=pass,format=yuv420p")
        if glow:
            g += f"[v1];[2:v]format=rgba,fade=t=in:st=0:d=0.6:alpha=1[gl];[v1][gl]overlay=0:0:shortest=1,format=yuv420p"
            extra = ["-loop", "1", "-i", TMP / "warm_glow.png"]
        g += f",tpad=stop_mode=clone:stop_duration=1,trim=end_frame={frames},setpts=PTS-STARTPTS[v]"
        out = self.path()
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{frame_of(a) / FPS:.3f}", "-t", f"{dur + 0.5:.3f}", "-i", AVATAR,
             "-loop", "1", "-i", TMP / "avatar_feather.png"] + extra + ["-filter_complex", g, "-map", "[v]", "-an",
             "-frames:v", str(frames)] + ENC + [out])
        self.list.append(check_frames(out, frames))

    def scene(self, a, b, scene, pop):
        f0, frames = frame_of(a), frame_of(b) - frame_of(a)
        out = self.path()
        g = (f"[1:v]fps={FPS},setpts=PTS-STARTPTS,split[bsrc][csrc];"
             f"[bsrc]scale=270:481,boxblur=8:2,scale={W}:1925,crop={W}:{H}:0:0,"
             f"eq=brightness=-0.20:saturation=0.8[bg];[0:v]format=rgba[sc];[bg][sc]overlay=0:0:shortest=1[s];"
             + circle_graph("csrc", "s", 2, 3, pop))
        log = open(TMP / "ffmpeg_scene.log", "w")
        proc = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-ss", f"{f0 / FPS:.3f}", "-t", f"{frames / FPS + 1:.3f}", "-i", str(AVATAR),
             "-loop", "1", "-i", str(TMP / "circle_mask.png"), "-loop", "1", "-i", str(TMP / "circle_ring.png"),
             "-filter_complex", g, "-map", "[v]", "-an", "-frames:v", str(frames)] + ENC + [str(out)],
            stdin=subprocess.PIPE, stderr=log)
        for i in range(frames):
            proc.stdin.write(scene.frame((f0 + i) / FPS).tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise SystemExit(f"scene {out.name} failed: {(TMP / 'ffmpeg_scene.log').read_text()[-2000:]}")
        self.list.append(check_frames(out, frames))


def render_pieces(base, shots):
    make_static_assets()
    pcs = Pieces()
    for kind, a, b, o in shots:
        print(f"  {kind:6s} {o.get('scene', ''):9s} {a:6.2f} -> {b:6.2f}  ({frame_of(b) - frame_of(a)} frames)",
              flush=True)
        if kind == "avatar":
            pcs.avatar(a, b, o["z"], o.get("punch"), o.get("flash"), o.get("glow", False))
        else:
            pcs.scene(a, b, make_scene(o["scene"], a, b), o.get("pop", False))
    lst = TMP / "pieces.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in pcs.list))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", base])
    nb = int(br.probe(base, "stream=nb_frames")[0])
    assert nb == frame_of(shots[-1][2]) - frame_of(shots[0][1]), f"base has {nb} frames"


def prepare_avatar():
    """The voice 1.1x from 0.75 s (pitch kept), video retimed to match, at 30 fps; the last frame is held 4 s
    (the voice ends before the end card)."""
    if AVATAR.exists():
        return
    run(["ffmpeg", "-y", "-v", "error", "-ss", str(TRIM), "-i", AVATAR_RAW,
         "-vf", f"setpts=(PTS-STARTPTS)/{SPEED},fps={FPS},tpad=stop_mode=clone:stop_duration=4",
         "-af", f"asetpts=PTS-STARTPTS,atempo={SPEED},apad=pad_dur=4",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p",
         "-c:a", "pcm_s16le", "-ar", "48000", AVATAR])


# ----------------------------------------------------------------------------------------------- captions ---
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


def voice_segments():
    """Speech segments (the aligned table) and the voice's pauses, both in output time."""
    total, s0, e0, _ = br.speech_layout(AVATAR_RAW)
    raw = [p for p in br.detect_silences(AVATAR_RAW, "-35dB", 0.2) if p[0] > s0 + 0.05 and p[1] < e0 - 0.05]
    out = lambda x: (x - TRIM) / SPEED   # noqa: E731
    pauses = [(out(a), out(b)) for a, b in raw]
    segs = [(a, b) for a, b, _ in SEGS]
    found = speech_segments(out(s0), out(e0), pauses)
    for i, (a, _) in enumerate(segs):
        if i < len(found) and abs(found[i][0] - a) > 0.06:
            print(f"  ! segment {i} starts {a:.2f} in the table, {found[i][0]:.2f} in the voice")
    return segs, pauses, segs[-1][1]


def caption_events(segs, pauses):
    """Best-fit placement of each unit's chunks on its speech (same method as videos/gold-check)."""
    ev = []
    for i0, i1, chunks in UNITS:
        a, b = segs[i0][0], segs[i1][1]
        useg = speech_segments(a, b, pauses)

        def sp(x, y):
            return sum(max(0.0, min(y, e) - max(x, s)) for s, e in useg)
        syl = [br.syllables(spoken) for _, spoken in chunks]
        rate = sum(syl) / sp(a, b)
        onsets = {round(x, 3) for x, _ in useg}
        gap_before = {round(useg[i][0], 3): useg[i][0] - useg[i - 1][1] for i in range(1, len(useg))}
        LONG = 0.36

        def inner_long(x, y):
            return sum(1 for i in range(1, len(useg)) if useg[i - 1][1] > x + 0.05 and useg[i][0] < y - 0.05
                       and useg[i][0] - useg[i - 1][1] >= LONG)
        grid = sorted(onsets | {round(x + k * 0.05, 3) for x, y in useg for k in range(1, int((y - x) / 0.05))})
        first, last = useg[0][0], useg[-1][1]
        cand = [first] + [g for g in grid if g > first + 0.2] + [last]
        n, m, INF = len(chunks), len(cand), float("inf")
        dp = [[INF] * m for _ in range(n + 1)]
        back = [[0] * m for _ in range(n + 1)]
        dp[0][0] = 0.0
        for k in range(1, n + 1):
            for j in range(1, m):
                if (k == n) != (j == m - 1):
                    continue
                punct = chunks[k - 1][1].rstrip()[-1] in ",.?!…"
                pen = 0.0
                if k < n:
                    cj = round(cand[j], 3)
                    pen = 0.0 if cj in onsets else (0.8 if punct else 0.15)
                    if gap_before.get(cj, 0) >= LONG and not punct:
                        pen += 0.7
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
                spoken_end = max((min(y, nxt) for x, y in useg if x < nxt), default=nxt)
                e = nxt if nxt - spoken_end < 0.5 else spoken_end + 0.25
            else:
                e = last + 0.3
            c = re.sub(r"[,.]\*$", "*", cap.rstrip(",."))
            ev.append((max(0.0, s - 0.06), e - 0.06, c))
    # never overlap the next caption
    return [(a, min(b, ev[k + 1][0]) if k + 1 < len(ev) else b, c) for k, (a, b, c) in enumerate(ev)]


CAP_EM = 72


def ass_caption_size():
    from fontTools.ttLib import TTFont
    f = TTFont(str(FONTS / "Ramabhadra-Regular.ttf"))
    return round(CAP_EM * (f["hhea"].ascent - f["hhea"].descent) / f["head"].unitsPerEm)


def ass_text(cap, fs_scale, fs):
    body = re.sub(r"\*(.+?)\*", lambda m: r"{\c&H3FD2FF&}" + m.group(1) + r"{\c&HFFFFFF&}", cap)
    pre = r"{\fscx92\fscy92\t(0,110,\fscx100\fscy100)}"
    if fs_scale < 1:
        pre = rf"{{\fs{int(fs * fs_scale)}}}" + pre
    return pre + body


def write_captions(events, t0, ass_path, srt_path=None):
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
Style: Cap,Ramabhadra,{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,6,2,2,60,60,{CAP_MARGIN_V},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows = []
    for a, b, cap in events:
        if b <= t0:
            continue
        wdt = f.getlength(cap.replace("*", ""))
        rows.append(f"Dialogue: 0,{br.Builder.ts_ass(max(0, a - t0))},{br.Builder.ts_ass(b - t0)},Cap,,0,0,0,,"
                    + ass_text(cap, min(1.0, 940 / wdt), fs))
    ass_path.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
    if srt_path:
        srt_path.write_text("\n".join(f"{i}\n{br.Builder.ts_srt(a)} --> {br.Builder.ts_srt(b)}\n{t}\n"
                                      for i, (a, b, t) in enumerate(((a, b, t.replace("*", ""))
                                                                     for a, b, t in events), 1)), encoding="utf-8")


# -------------------------------------------------------------------------------------------------- audio ---
def music_and_sfx(items, total):
    music = mm.write_wav(TMP / "music.wav", mm.divine(total + 0.5, MUSIC_PLAN))
    track = np.zeros(int((total + 0.5) * mm.SR))
    whoosh, riser, boom, chime, shimmer = mm.whoosh(), mm.riser(), mm.boom(), mm.chime(), mm.shimmer()
    bell, bell_hi, hbell, conch, gong = mm.temple_bell(), mm.temple_bell(1.4, 3.0), mm.hand_bell(), mm.conch(), mm.gong()
    pop1, pop2 = mm.pop(), mm.pop(dur=0.12, low=420.0, high=1300.0)
    ding = mm.pop(dur=0.3, low=900.0, high=2200.0)
    rl = len(riser) / mm.SR

    def at(clip, t, g):
        mm.place(track, clip, max(0.0, t), g)

    def gate_opens(t):
        at(riser, t - rl, 0.42)
        at(conch, t - 0.2, 0.75)
        at(bell, t, 0.55)
        at(hbell, t + 0.25, 0.3)
        at(shimmer, t + 0.1, 0.45)

    at(bell, 0.02, 0.5)                                                   # the reel opens on a temple bell
    for kind, a, _, o in SHOTS[1:]:
        at(whoosh, a - 0.28, 0.7 if kind == "scene" else 0.55)
    for it in items:
        for k, s in enumerate(it.steps):
            at(pop1 if k == 0 else pop2, s, 0.4 if k == 0 else 0.3)
    gate_opens(T["open1"])
    at(gong, T["yama1"] + 0.03, 0.8)                                      # Yama tease
    at(pop2, T["padyam1"], 0.35)
    at(bell_hi, T["uttara"], 0.4)
    at(hbell, S[7] + 0.1, 0.16)
    at(shimmer, T["crore"], 0.55)
    at(bell, T["crore"], 0.32)
    at(riser, T["mukkoti"] - rl, 0.4)
    at(boom, T["mukkoti"], 0.65)
    at(bell, T["mukkoti"], 0.5)
    at(shimmer, T["mukkoti"] + 0.1, 0.45)
    at(bell_hi, T["gatha"], 0.38)
    at(shimmer, T["gatha"] + 0.05, 0.3)
    at(pop1, T["asura"], 0.35)
    at(riser, T["open2"] - rl, 0.4)
    at(bell, T["open2"], 0.5)
    at(shimmer, T["open2"] + 0.1, 0.42)
    at(bell_hi, T["varam"], 0.32)
    at(pop1, T["heard"], 0.4)
    at(pop1, T["seen"], 0.4)
    at(boom, T["vaikuntham"], 0.5)
    at(shimmer, T["vaikuntham"], 0.5)
    at(pop1, T["tirumala"], 0.35)
    at(pop1, T["bhadra"], 0.35)
    for k in range(len(Temples.SPOTS)):
        at(pop2, T["every"] + 0.06 * k, 0.16)
    at(hbell, T["uttara2"], 0.28)
    at(shimmer, T["uttara2"], 0.38)
    at(pop2, T["godavari"], 0.3)
    at(boom, T["dharmapuri"] + 0.02, 0.4)
    at(ding, T["dharmapuri"] + 0.05, 0.4)
    at(bell_hi, T["kashi"], 0.38)
    for k in range(int((S[24] - T["clock3"]) / 0.5) + 1):                # clock ticks at 3 AM
        at(mm.clink(0.55), T["clock3"] - 0.1 + 0.5 * k, 0.14)
    at(shimmer, T["ksheera"], 0.32)
    gate_opens(T["open3"])                                                # 5 AM darshan
    at(gong, T["yama2"], 1.0)                                             # Yama reveal
    at(pop1, T["step1"] + 0.15, 0.4)
    at(bell_hi, T["step2"], 0.32)
    at(pop1, T["moksha"], 0.4)
    at(gong, T["yamudu"], 0.45)
    at(boom, T["oke"], 0.6)
    at(shimmer, T["oke"], 0.42)
    for k in ("p1", "p2", "p3", "p4", "p5"):
        at(bell_hi, T[k], 0.26)
    at(pop1, S[36], 0.35)
    at(bell_hi, T["satakam"], 0.3)
    at(pop1, T["kavi"], 0.38)
    at(pop2, T["ooru"], 0.32)
    at(pop1, T["like"], 0.5)
    at(ding, T["like"] + 0.05, 0.42)
    at(bell, S[42] + 0.05, 0.28)
    at(bell, T["om"], 0.45)
    at(hbell, T["om"] + 0.1, 0.26)
    at(bell_hi, T["narayana"], 0.3)
    at(whoosh, T["family"] - 0.1, 0.35)
    at(whoosh, T["friends"] - 0.1, 0.35)
    for k in range(20):
        at(pop2, S[50] + 0.1 + 0.09 * k, 0.14)
    at(chime, EC_START, 1.0)                                              # end card
    sfx = mm.write_wav(TMP / "sfx.wav", track[: int(total * mm.SR)])
    return music, sfx


def read_wav(path):
    with wave.open(str(path)) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
        return x.reshape(-1, w.getnchannels()).mean(axis=1), w.getframerate()


def loudness(path):
    log = run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"])
    import re
    i = float(re.findall(r"I:\s+(-?[0-9.]+) LUFS", log)[-1])
    p = float(re.findall(r"Peak:\s+(-?[0-9.]+) dBFS", log)[-1])
    return i, p


def mix_audio(t0, t1, music, sfx, segs):
    """Voice + ducked music + SFX for [t0, t1]; returns (mix.wav, gain to -14 LUFS, voice-to-music gap)."""
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    D = f"{t1 - t0:.3f}"
    afc = (f"[0:a]{fmt},volume=3dB,apad=whole_dur={D},atrim=0:{D},asplit=3[vmix][vkey][vout];"
           f"[1:a]{fmt},atrim=0:{D},volume={MUSIC_DB}dB,afade=t=in:d=0.3,afade=t=out:st={t1 - t0 - 1.5:.3f}:d=1.5[mu];"
           f"[mu][vkey]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=300,asplit=2[mud][mout];"
           f"[2:a]{fmt},atrim=0:{D},volume=-4dB[fx];"
           f"[vmix][mud][fx]amix=inputs=3:duration=first:dropout_transition=0:normalize=0[mix]")
    mix, vo, mo = TMP / "mix.wav", TMP / "voice_only.wav", TMP / "music_ducked.wav"
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.3f}", "-i", AVATAR, "-ss", f"{t0:.3f}", "-i", music,
         "-ss", f"{t0:.3f}", "-i", sfx, "-filter_complex", afc,
         "-map", "[mix]", "-c:a", "pcm_s16le", mix, "-map", "[vout]", "-c:a", "pcm_s16le", vo,
         "-map", "[mout]", "-c:a", "pcm_s16le", mo])
    li, _ = loudness(mix)
    v, sr = read_wav(vo)
    m, _ = read_wav(mo)
    n = min(len(v), len(m))
    mask = np.zeros(n, bool)
    for a, b in segs:
        if b > t0 and a < t1:
            mask[int(max(0, a - t0) * sr):int(min(t1 - t0, b - t0) * sr)] = True
    rms = lambda x: 20 * math.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)   # noqa: E731
    gap = rms(v[:n][mask]) - rms(m[:n][mask])
    return mix, -14.0 - li, gap



# --------------------------------------------------------------------------------------------- final mix ---
def mix_final(base, t0, t1, layer, ass, mix, gain, final, window=None):
    T_ = f"{t1 - t0:.3f}"
    ec = EC_START - t0
    sub = f"ass=filename='{ass}':fontsdir='{FONTS}':shaping=complex"
    vfc = (f"[0:v]setpts=PTS-STARTPTS[v0];[v0][1:v]overlay=0:{LAYER_Y}:eof_action=pass[v1];"
           f"[2:v]format=rgba,scale=iw*0.72:-1,colorchannelmixer=aa=0.92[wm];"
           f"[v1][wm]overlay=28:150:enable='lt(t,{ec:.3f})':shortest=1[v2];"
           f"[3:v]scale={W}:{H},format=rgba,fade=in:st={max(0, ec):.3f}:d=0.4:alpha=1[ec];"
           f"[v2][ec]overlay=0:0:shortest=1[v3];[v3]{sub}[v]")
    afc = f"[4:a]volume={gain:.2f}dB,alimiter=limit=0.89:level=disabled[a]"
    out_opts = ["-t", T_]
    if window:
        out_opts = ["-ss", f"{window[0] - t0:.3f}", "-t", f"{window[1] - window[0]:.3f}"]
    run(["ffmpeg", "-y", "-v", "error", "-i", base, "-i", layer, "-loop", "1", "-i", BRAND / "corner-badge.png",
         "-loop", "1", "-i", TMP / "end_card.png", "-i", mix,
         "-filter_complex", vfc + ";" + afc, "-map", "[v]", "-map", "[a]"] + out_opts +
        ["-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final])


def contact_sheet(video, times, path, offset=0.0):
    tiles = []
    for t in times:
        p = TMP / f"cs_{t:.1f}.png"
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t - offset:.2f}", "-i", video, "-frames:v", "1",
             "-vf", "scale=360:640", p])
        tiles.append((t, Image.open(p)))
    cols = 3
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 370 + 10, rows * 690 + 10), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    f = font("Inter-SemiBold.otf", 26)
    for i, (t, im) in enumerate(tiles):
        x, y = 10 + (i % cols) * 370, 10 + (i // cols) * 690
        sheet.paste(im, (x, y))
        d.text((x, y + 648), f"{int(t // 60)}:{t % 60:05.2f}", font=f, fill=YELLOW)
    sheet.save(path, quality=90)



# -------------------------------------------------------------------------------------------- still check ---
def still(t, path):
    """Layout check: scene (or a plain backdrop for avatar shots) + cards + safe-zone lines."""
    shot = next(s for s in SHOTS if s[1] <= t < s[2])
    im = Image.new("RGBA", (W, H), (12, 20, 44, 255))
    if shot[0] == "scene":
        im.alpha_composite(make_scene(shot[3]["scene"], shot[1], shot[2]).frame(t))
        b = CIRCLE["box"]
        ImageDraw.Draw(im).ellipse([CIRCLE["x"], CIRCLE["y"], CIRCLE["x"] + b, CIRCLE["y"] + b], fill=(60, 70, 110),
                                   outline=GOLD, width=12)
    band = cards_frame(overlays(), t, {})
    if band:
        im.alpha_composite(Image.frombytes("RGBA", (W, LAYER_H), band), (0, LAYER_Y))
    d = ImageDraw.Draw(im)
    d.line([(0, 192), (W, 192)], fill=(255, 0, 0), width=2)
    d.line([(0, 1536), (W, 1536)], fill=(255, 0, 0), width=2)
    d.rectangle([60, 1393, 1020, 1530], outline=(0, 255, 0), width=2)     # caption zone
    d.text((80, 1440), "caption zone", fill=(0, 255, 0), font=font("Inter-SemiBold.otf", 30))
    im.convert("RGB").save(path)


# --------------------------------------------------------------------------------------------------- main ---
def main():
    if not AVATAR_RAW.exists():
        raise SystemExit(f"missing {AVATAR_RAW}")
    if "--still" in sys.argv:
        TMP.mkdir(parents=True, exist_ok=True)
        for v in sys.argv[sys.argv.index("--still") + 1:]:
            t = float(v)
            p = TMP / f"still_{t:06.2f}.png"
            still(t, p)
            print(p)
        return
    preview = sys.argv[sys.argv.index("--preview") + 1] if "--preview" in sys.argv else None
    tag = f"preview_{preview}" if preview else "full"
    base, layer = TMP / f"base_{tag}.mp4", TMP / f"cards_{tag}.mov"
    reuse = "--reuse" in sys.argv and base.exists() and layer.exists()
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if not reuse:
        for p in TMP.glob("p[0-9]*.mp4"):
            p.unlink()
    prepare_avatar()

    segs, pauses, e0 = voice_segments()
    print(f"voice: {len(segs)} segments, speech ends {e0:.2f}s; end card {EC_START:.2f}, total {OUT_TOTAL:.2f}s")
    window = PREVIEWS[preview] if preview else None
    shots = [s for s in SHOTS if s[2] > window[0] and s[1] < window[1]] if window else SHOTS
    t0, t1 = shots[0][1], shots[-1][2]
    items = overlays()
    if not reuse:
        render_pieces(base, shots)
    if not reuse or "--cards" in sys.argv:
        print("  cards: " + ", ".join(f"{c.size}px" for c in items if isinstance(c, Card)), flush=True)
        cards_layer(items, t0, t1, layer)

    events = [(a, min(b, EC_START), c) for a, b, c in caption_events(segs, pauses) if a < EC_START - 0.1]
    for a, b, c in events:
        print(f"    {a:6.2f} {b:6.2f}  {c}")
    ass = TMP / f"captions_{tag}.ass"
    write_captions(events, t0, ass, None if preview else OUT / "final_mukkoti_video.srt")
    music, sfx = music_and_sfx(items, OUT_TOTAL)
    mix, gain, gap = mix_audio(t0, t1, music, sfx, segs)
    print(f"  mix gain to -14 LUFS: {gain:+.1f} dB; voice is {gap:.1f} dB above the music while speaking")
    final = OUT / (f"preview_{preview}.mp4" if preview else "final_mukkoti_video.mp4")
    mix_final(base, t0, t1, layer, ass, mix, gain, final, window)
    li, pk = loudness(final)
    dur = br.duration(final)
    print(f"\nwrote {final} ({dur:.2f}s, {li:.1f} LUFS, peak {pk:.1f} dBFS)")
    if not preview:
        contact_sheet(final, [0.6, 3.4, 5.6, 7.8, 11.6, 15.0, 18.6, 21.0, 23.0, 27.4, 33.0, 37.0, 41.0, 45.0, 48.0,
                              50.4, 52.4, 55.0, 57.6, 60.0, 63.5, 66.6, 70.5, 76.5, 80.8, 83.3, 85.9, 88.3, 90.5,
                              94.6, 96.6, 99.4, 103.0, 106.4, 109.8, 112.4], OUT / "contact_sheet.jpg")
        print(f"wrote {OUT / 'contact_sheet.jpg'}")


if __name__ == "__main__":
    main()
