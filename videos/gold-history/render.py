#!/usr/bin/env python3
"""Render the gold-history reel ("ఇప్పుడు Gold కొనాలా, Wait చేయాలా?") from the HeyGen avatar.

  python3 videos/gold-history/render.py               # everything -> out/gold-history/final_gold_video.mp4
  python3 videos/gold-history/render.py --preview     # ~10 s preview of the section 8 reveal only
  python3 videos/gold-history/render.py --reuse       # keep rendered shots + cards, redo captions, audio, mix
  python3 videos/gold-history/render.py --still 21.5  # one layout test frame (scene + cards + safe zones)

Same series look as videos/gold-check: lowered full-screen avatar, avatar in a gold ring during graphics, navy
cards with a gold border in the top third, Ramabhadra captions (English words in yellow), corner badge, logo end
card, original upbeat music ducked under the voice, whoosh on cuts, pops on cards, chime on the end card.

The voice is played 1.05x from 0.75 s (so the reel stays under 75 s); every time below is output time.
Section starts come from the pauses in the voice (each pause lands on a sentence end of the script); cue words
inside a sentence are placed by syllable count.
"""
import math
import shutil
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
PREV_THUMB = REPO / "videos" / "gold-check" / "thumbnail.jpg"
OUT = REPO / "out" / "gold-history"
TMP = REPO / "tmp" / "gold-history"
AVATAR = TMP / "avatar_fast.mov"
FONTS = REPO / "fonts"
BRAND = REPO / "brand"
EMOJI_FONT = "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf"
W, H, FPS = 1080, 1920, 30
SPEED, TRIM = 1.05, 0.75

GOLD, YELLOW, WHITE = (255, 200, 60), (255, 210, 63), (255, 255, 255)
RED, GREY, NAVY = (255, 92, 84), (182, 188, 204), (14, 16, 30)
AVATAR_Y = 380                 # full-screen avatar is lowered so the top band is free for the cards
FACE = (467, 502)              # face centre in the avatar scaled to 1080 wide (zooms keep it in place)
CARD_TOP = 292                 # cards sit below the top 10 % (Shorts / Reels buttons)
LAYER_Y, LAYER_H = 180, 520    # cards + corner label are rendered into this band
LABEL_TOP = 200                # "America vs మన ఇళ్లు 👀" corner label
CIRCLE = dict(x=34, y=1121, disc=230, box=254)   # avatar circle during graphics (bottom-left, above captions)
CIRCLE_CROP = (360, 360, 90, 110)                  # face square in the 624x1112 avatar
CAP_MARGIN_V = 390             # captions end at y 1530, above the bottom 20 % UI zone (y 1536)
FOOTER_Y = 1334
EC_START, OUT_TOTAL = 70.05, 73.0
PREVIEW = (49.9, 60.9)         # section 8: the 25,000 t reveal and the stacked bars

# ------------------------------------------------------------------------------------------------ timeline ---
# Cue words (output time). Sentence starts are pause ends; the rest are placed by syllables inside the sentence.
T = dict(
    america=1.61, label=4.85, callback=6.31, check=8.65, fact=9.35,
    mom=11.18, salary=12.74, every_month=14.17, support=16.36,
    price=18.59, y1964=19.24, rs63=21.19, today=23.06, lakh=23.76,
    dips=25.49, january=27.52, percent=28.47,
    outlook=30.18, y2027=31.45, banks=34.31, longrun=35.55, history=37.16,
    twist=38.33, usa=39.38, usa_value=40.84, rbi=42.87, rbi880=43.44,
    homes=44.84, temples=46.33, wgc=47.86, k25=50.17,
    c_usa=52.28, c_ger=53.05, c_ita=53.94, c_fra=54.74, c_chn=55.46, c_rus=56.21,
    combined=57.01, kalipina=58.73, more=59.77,
    close=61.25, mom2=61.88, little=62.86, longterm=63.94, chance=65.40,
    story=66.99, comment=69.10, follow=70.10,
)
GROW_B = 0.55                                  # households bar grows over this long from T["more"]
CROSS = T["more"] + GROW_B * (1 - (1 - 21045.3 / 25000) ** (1 / 3))   # the moment it passes the 6 countries

SHOTS = [
    ("avatar", 0.0, 1.61, dict(z=(1.0, 1.05))),
    ("avatar", 1.61, 4.85, dict(z=(1.16, 1.22))),        # punch in on "America"
    ("avatar", 4.85, 6.31, dict(z=(1.0, 1.03))),
    ("scene", 6.31, 9.35, dict(scene="callback", pop=True)),
    ("avatar", 9.35, 11.18, dict(z=(1.04, 1.14))),
    ("scene", 11.18, 16.36, dict(scene="coins1", pop=True)),
    ("avatar", 16.36, 18.59, dict(z=(1.18, 1.24))),
    ("scene", 18.59, 30.18, dict(scene="chart", pop=True)),
    ("scene", 30.18, 38.33, dict(scene="tiles")),
    ("avatar", 38.33, 39.38, dict(z=(1.0, 1.32), punch=0.18, flash=True)),   # "ఇప్పుడు twist!"
    ("scene", 39.38, 44.84, dict(scene="reserves", pop=True)),
    ("scene", 44.84, 52.28, dict(scene="homes")),
    ("scene", 52.28, 61.25, dict(scene="stack")),
    ("scene", 61.25, 66.99, dict(scene="coins2")),
    ("avatar", 66.99, 69.10, dict(z=(1.0, 1.06))),
    ("avatar", 69.10, OUT_TOTAL, dict(z=(1.14, 1.2))),
]

# Captions: (first speech segment, last speech segment, [(on-screen text, spoken text for timing weights)]).
# Telugu script; English only for names (countries, RBI, World Gold Council). Numbers as digits.
UNITS = [
    (0, 0, [("మీ ఇంట్లో ఉన్న గోల్డ్,", "మీ ఇంట్లో ఉన్న గోల్డ్")]),
    (1, 1, [("America గవర్నమెంట్ దగ్గర ఉన్న", "America government దగ్గర ఉన్న"),
            ("గోల్డ్ కంటే ఎక్కువ అని", "గోల్డ్ కంటే ఎక్కువ అని"), ("చెప్తే నమ్ముతారా?", "చెప్తే నమ్ముతారా")]),
    (2, 2, [("అయితే చివరి వరకు చూడండి!", "అయితే చివరి వరకు చూడండి")]),
    (3, 3, [("లాస్ట్ వీడియో లో", "లాస్ట్ వీడియో లో"), ("మీ గోల్డ్ 22K ఏనా అని", "మీ గోల్డ్ ట్వంటీటూకే ఏనా అని"),
            ("చెక్ చేశాం.", "చెక్ చేశాం")]),
    (4, 4, [("ఈ రోజు అంతకంటే పెద్ద ఫ్యాక్ట్.", "ఈ రోజు అంతకంటే పెద్ద ఫ్యాక్ట్")]),
    (5, 5, [("10 సంవత్సరాల క్రితం", "పది సంవత్సరాల క్రితం"), ("మా అమ్మ సాలరీ లో", "మా అమ్మ సాలరీ లో"),
            ("మిగిలిన మనీ తో", "మిగిలిన మనీ తో"), ("ప్రతి నెలా ఒక చిన్న", "ప్రతి నెలా ఒక చిన్న"),
            ("గోల్డ్ పీస్ కొనేది.", "గోల్డ్ పీస్ కొనేది")]),
    (6, 6, [("ఈ రోజు అదే", "ఈ రోజు అదే"), ("మా ఫ్యామిలీ కి పెద్ద సపోర్ట్.", "మా ఫ్యామిలీ కి పెద్ద సపోర్ట్")]),
    (7, 7, [("ఎందుకంటే 1964 లో", "ఎందుకంటే నైంటీన్ సిక్స్టీఫోర్ లో"), ("10 గ్రాముల గోల్డ్", "పది గ్రాముల గోల్డ్"),
            ("63 రూపాయలు.", "అరవై మూడు రూపాయలు")]),
    (8, 8, [("ఈ రోజు సుమారు", "ఈ రోజు సుమారు"), ("1 లక్ష 28 వేలు!", "ఒక లక్ష ఇరవై ఎనిమిది వేలు")]),
    (9, 9, [("కానీ డిప్స్ కూడా ఉన్నాయి.", "కానీ డిప్స్ కూడా ఉన్నాయి")]),
    (10, 10, [("ఈ సంవత్సరమే", "ఈ సంవత్సరమే"), ("జనవరి రికార్డ్ నుంచి", "జనవరి రికార్డ్ నుంచి"),
              ("20% పైగా తగ్గింది.", "ఇరవై శాతం పైగా తగ్గింది")]),
    (11, 12, [("నెక్స్ట్ 3 మంత్స్ లో", "నెక్స్ట్ మూడు మంత్స్ లో"), ("కొంచెం తగ్గొచ్చు,", "కొంచెం తగ్గొచ్చు"),
              ("2027 చివరికి", "ట్వంటీట్వంటీసెవెన్ చివరికి"), ("మళ్లీ పెరగొచ్చు అని", "మళ్లీ పెరగొచ్చు అని"),
              ("పెద్ద బ్యాంక్స్ అంటున్నాయి.", "పెద్ద బ్యాంక్స్ అంటున్నాయి")]),
    (13, 13, [("లాంగ్ రన్ లో పెరిగే", "లాంగ్ రన్ లో పెరిగే"), ("ఛాన్స్ ఎక్కువ అని", "ఛాన్స్ ఎక్కువ అని"),
              ("హిస్టరీ చెప్తోంది.", "హిస్టరీ చెప్తోంది")]),
    (14, 14, [("ఇప్పుడు ట్విస్ట్!", "ఇప్పుడు ట్విస్ట్")]),
    (15, 15, [("America దగ్గర దాదాపు", "అమెరికా దగ్గర దాదాపు"), ("8,100 టన్నుల గోల్డ్.", "ఎనిమిది వేల వంద టన్స్ గోల్డ్")]),
    (16, 16, [("మన RBI దగ్గర 880.", "మన ఆర్ బి ఐ దగ్గర ఎనిమిది వందల ఎనభై")]),
    (17, 18, [("కానీ మన ఇళ్లలో,", "కానీ మన ఇళ్లలో"), ("గుడుల్లో ఉన్న గోల్డ్,", "గుడుల్లో ఉన్న గోల్డ్")]),
    (19, 19, [("World Gold Council", "వరల్డ్ గోల్డ్ కౌన్సిల్"), ("అంచనా ప్రకారం సుమారు", "అంచనా ప్రకారం సుమారు"),
              ("25,000 టన్నులు!", "ఇరవై ఐదు వేల టన్స్")]),
    (20, 24, [("America, Germany,", "అమెరికా జర్మనీ"), ("Italy, France,", "ఇటలీ ఫ్రాన్స్"), ("China, Russia,", "చైనా రష్యా")]),
    (25, 25, [("ఈ 6 దేశాల", "ఈ ఆరు దేశాల"), ("గవర్నమెంట్ గోల్డ్ కలిపినా,", "గవర్నమెంట్ గోల్డ్ కలిపినా")]),
    (26, 26, [("మన ఇళ్లలోనే ఎక్కువ!", "మన ఇళ్లలోనే ఎక్కువ")]),
    (27, 30, [("అందుకే మా అమ్మ లాగా", "అందుకే మా అమ్మ లాగా"), ("కొంచెం కొంచెం,", "కొంచెం కొంచెం"),
              ("లాంగ్ టర్మ్ కోసం కొంటే", "లాంగ్ టర్మ్ కోసం కొంటే"), ("పెరిగే ఛాన్స్ ఎక్కువ.", "పెరిగే ఛాన్స్ ఎక్కువ")]),
    (31, 31, [("మీ ఇంట్లో మొదటి గోల్డ్ పీస్", "మీ ఇంట్లో మొదటి గోల్డ్ పీస్"), ("వెనుక స్టోరీ ఏంటి?", "వెనుక స్టోరీ ఏంటి")]),
    (32, 32, [("కామెంట్ లో చెప్పండి!", "కామెంట్ లో చెప్పండి")]),
    (33, 33, [("Ramu Swift Facts ని", "రాము స్విఫ్ట్ ఫ్యాక్ట్స్ ని"), ("ఫాలో చేయండి!", "ఫాలో చేయండి")]),
]
N_SEGMENTS = 34

# ---------------------------------------------------------------------------------------------------- data ---
# Gold price in India, 24K, Rs per 10 g: the creator's verified yearly averages (BankBazaar). Missing years are left
# out and the line joins the known points. 2026: Jan record and today's rate (market rates, not yearly averages).
GOLD_YEARS = [(1964, 63.25), (1965, 71.75), (1966, 83.75), (1967, 102.5), (1968, 162), (1969, 176), (1970, 184),
              (1971, 193), (1972, 202), (1973, 278.5), (1980, 1330), (1981, 1670), (1982, 1645), (1983, 1800),
              (1984, 1970), (1985, 2130), (1989, 3140), (1990, 3200), (1991, 3466), (1992, 4334), (1993, 4140),
              (1994, 4598), (1995, 4680), (1996, 5160), (1997, 4725), (1998, 4045), (1999, 4234), (2000, 4400),
              (2001, 4300), (2002, 4990), (2003, 5600), (2004, 5850), (2005, 7000), (2006, 8400), (2007, 10800),
              (2010, 18500), (2016, 28623.5), (2017, 29667.5), (2018, 31438), (2019, 35220), (2020, 48651),
              (2021, 48720), (2022, 52670), (2023, 65330), (2024, 77913)]
JAN26, NOW26 = (2026.04, 176000), (2026.94, 128000)
SERIES = GOLD_YEARS + [JAN26, NOW26]

# Official gold reserves, tonnes (World Gold Council / IMF, Sep 2026). Switzerland (#7) is not in the list, so a
# gap row sits above India (#8).
RESERVES = [("🇺🇸", "USA", 8133.5), ("🇩🇪", "Germany", 3349.1), ("🇮🇹", "Italy", 2451.8),
            ("🇫🇷", "France", 2437.0), ("🇨🇳", "China", 2409.6), ("🇷🇺", "Russia", 2264.3)]
INDIA = ("🇮🇳", "India (RBI)", 880.5)
HOUSEHOLDS = 25000
SIX = sum(v for _, _, v in RESERVES)          # 21,045.3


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
    return ord(ch) >= 0x1F000 or ch in "⬆⬇✅"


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


# --------------------------------------------------------------------------------------------- sprites ---
@lru_cache(maxsize=None)
def coin(w=104):
    ss, fh, edge = 3, int(w * 0.38), int(w * 0.12)
    im = Image.new("RGBA", (w * ss, (fh + edge) * ss + 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dark, rim, face = (168, 108, 14, 255), (206, 140, 22, 255), (252, 198, 60, 255)
    d.ellipse([0, edge * ss, w * ss - 1, (fh + edge) * ss - 1], fill=dark)
    d.rectangle([0, fh * ss // 2, w * ss - 1, (fh // 2 + edge) * ss], fill=dark)
    for k in range(1, 16):
        x = int(w * ss * k / 16)
        d.line([(x, fh * ss // 2 + 6), (x, (fh // 2 + edge) * ss + 8)], fill=(140, 88, 8, 255), width=ss)
    d.ellipse([0, 0, w * ss - 1, fh * ss - 1], fill=face, outline=rim, width=3 * ss)
    d.ellipse([w * 0.17 * ss, fh * 0.18 * ss, w * 0.83 * ss, fh * 0.82 * ss], outline=(222, 158, 34, 255),
              width=2 * ss)
    d.ellipse([w * 0.22 * ss, fh * 0.16 * ss, w * 0.48 * ss, fh * 0.40 * ss], fill=(255, 246, 200, 150))
    return im.resize((w, fh + edge), Image.LANCZOS)


@lru_cache(maxsize=None)
def gold_bar(w=124, h=52):
    ss = 3
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    W_, H_ = w * ss, h * ss
    top = [(0.15 * W_, 0), (0.85 * W_, 0), (0.95 * W_, 0.40 * H_), (0.05 * W_, 0.40 * H_)]
    front = [(0.05 * W_, 0.40 * H_), (0.95 * W_, 0.40 * H_), (W_ - 1, H_ - 1), (0, H_ - 1)]
    d.polygon(front, fill=(226, 160, 34, 255), outline=(150, 96, 10, 255), width=2 * ss)
    d.polygon(top, fill=(255, 216, 96, 255), outline=(170, 110, 14, 255), width=2 * ss)
    d.line([(0.22 * W_, 0.10 * H_), (0.60 * W_, 0.10 * H_)], fill=(255, 248, 210, 200), width=3 * ss)
    return im.resize((w, h), Image.LANCZOS)


# ------------------------------------------------------------------------------------------------- scenes ---
class Scene:
    def __init__(self, a, b):
        self.a, self.b = a, b

    @staticmethod
    def canvas():
        return Image.new("RGBA", (W, H), (0, 0, 0, 0))


class Callback(Scene):
    """Last video's thumbnail slides in; a big ✅ stamps on it at 'check చేశాం'."""

    def __init__(self, a, b):
        super().__init__(a, b)
        tw, th = 360, 640
        th_img = Image.open(PREV_THUMB).convert("RGBA").resize((tw, th), Image.LANCZOS)
        M = 30
        sp = Image.new("RGBA", (tw + 2 * M, th + 2 * M), (0, 0, 0, 0))
        sh = Image.new("RGBA", sp.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([M, M + 12, M + tw, M + th + 12], radius=30, fill=(0, 0, 0, 170))
        sp.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
        mask = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw - 1, th - 1], radius=28, fill=255)
        th_img.putalpha(mask)
        sp.alpha_composite(th_img, (M, M))
        d = ImageDraw.Draw(sp)
        d.rounded_rectangle([M - 3, M - 3, M + tw + 3, M + th + 3], radius=31, outline=GOLD, width=6)
        cx, cy = M + tw // 2, M + th // 2 + 40          # a play button: it is a video
        d.ellipse([cx - 52, cy - 52, cx + 52, cy + 52], fill=(0, 0, 0, 120), outline=(255, 255, 255, 220), width=4)
        d.polygon([(cx - 16, cy - 26), (cx - 16, cy + 26), (cx + 28, cy)], fill=(255, 255, 255, 235))
        self.sprite = sp
        self.check = emoji_img("✅", 170)
        self.settled = None

    def frame(self, t):
        im = self.canvas()
        u = (t - self.a) / 0.45
        if u >= 1 and self.settled is None:
            self.settled = self.sprite.rotate(-3, resample=Image.BICUBIC, expand=True)
        if u >= 1:
            spr = self.settled
            cx = 560
        else:
            e = ease_out_back(u)
            spr = self.sprite.rotate(-3 + (-6) * (1 - e), resample=Image.BICUBIC, expand=True)
            cx = 1180 + (560 - 1180) * e
        put(im, spr, cx, 905)
        if t >= T["check"]:
            v = clamp((t - T["check"]) / 0.18)
            put(im, self.check, 700, 1110, 2.2 - 1.2 * ease_out(v), clamp(v * 2))
        return im


# coins: two rows of stacks; the creator's mom bought one small piece a month
STACKS = [(255, 1000), (385, 1000), (515, 1000), (645, 1000), (775, 1000),
          (190, 1075), (320, 1075), (450, 1075), (580, 1075), (710, 1075), (840, 1075)]
STACK_FINAL = [5, 8, 10, 8, 5, 4, 7, 9, 9, 7, 4]
COIN_STEP = 12


@lru_cache(maxsize=None)
def coin_plan():
    """[(landing time, stack, level)] for both coin scenes (the second one continues the same pile)."""
    n = sum(STACK_FINAL)
    n1 = 28
    times = [T["every_month"] + 2.05 * (k / (n1 - 1)) ** 0.7 for k in range(n1)]
    n_slow = 9
    times += [62.0 + 0.19 * k for k in range(n_slow)]
    n_fast = n - n1 - n_slow
    times += [T["longterm"] + 0.05 + 1.95 * (k / (n_fast - 1)) ** 0.75 for k in range(n_fast)]
    count = [0] * len(STACKS)
    rng = np.random.default_rng(3)
    plan = []
    for t in times:
        ratio = [(count[s] / STACK_FINAL[s], rng.random(), s) for s in range(len(STACKS)) if count[s] < STACK_FINAL[s]]
        s = min(ratio)[2]
        plan.append((t, s, count[s]))
        count[s] += 1
    return plan


class Coins(Scene):
    FALL = 0.32

    def __init__(self, a, b, phase):
        super().__init__(a, b)
        self.phase = phase
        self.coin = coin()
        self.plan = coin_plan()
        self.glow = glow(560, (255, 186, 60), 120)
        if phase == 1:
            self.labels = [
                (T["mom"], T["every_month"], 430, label((("10 years ago...", WHITE),), 80, stroke=5)),
                (T["salary"], T["every_month"], 535, label((("Mom's salary savings 💰", YELLOW),), 58, stroke=4)),
                (T["every_month"], 99, 430, label((("Every month:", WHITE),), 78, stroke=5)),
                (T["every_month"] + 0.15, 99, 535, label((("1 small gold piece 🪙", YELLOW),), 64, stroke=4)),
            ]
        else:
            self.labels = [
                (self.a + 0.05, T["longterm"], 430, label((("Like Mom,", WHITE),), 80, stroke=5)),
                (T["little"], T["longterm"], 535, label((("little by little 💛", YELLOW),), 64, stroke=4)),
                (T["longterm"], 99, 430, label((("Long term:", WHITE),), 80, stroke=5)),
                (T["chance"], 99, 535, label((("higher chance to grow 📈", YELLOW),), 58, stroke=4)),
            ]

    def coin_xy(self, s, level):
        x, by = STACKS[s]
        return x - self.coin.width / 2, by - level * COIN_STEP - self.coin.height

    def frame(self, t):
        im = self.canvas()
        g_al = 0.85 + (0.15 * math.sin((t - T["chance"]) * 6) if self.phase == 2 and t > T["chance"] else 0)
        put(im, self.glow, 540, 990, 1.0, clamp((t - self.a) / 0.3) * g_al)
        if self.phase == 2 and t >= T["longterm"]:      # rising arrow behind the pile
            self.arrow(im, clamp((t - T["longterm"]) / 0.7))
        landed, falling = [], []
        for tl, s, lv in self.plan:
            if t >= tl:
                landed.append((s, lv, tl))
            elif t >= tl - self.FALL:
                falling.append((s, lv, tl))
        for row in (range(0, 5), range(5, 11)):          # back row first, bottom coin first
            for s, lv, _ in sorted((c for c in landed if c[0] in row), key=lambda c: (c[0], c[1])):
                comp(im, self.coin, *self.coin_xy(s, lv))
        d = ImageDraw.Draw(im)
        for s, lv, tl in landed:                         # a short twinkle where a coin lands
            if t - tl < 0.16:
                x, y = self.coin_xy(s, lv)
                star(d, x + 76, y + 6, 14, 1 - (t - tl) / 0.16)
        for s, lv, tl in falling:
            x, y = self.coin_xy(s, lv)
            u = 1 - (tl - t) / self.FALL
            y0 = 640
            comp(im, with_alpha(self.coin, clamp(u * 4)), x, y0 + (y - y0) * u * u)
        for t0, t1, y, img in self.labels:
            put_anim(im, img, 540, y, anim(t, t0, t1, fade_out=0.12))
        if self.phase == 2:
            sparkles(im, t, T["chance"], [(260, 930, 20), (520, 880, 26), (700, 940, 18), (860, 990, 22),
                                         (400, 1010, 16), (620, 1020, 20)])
        return im

    @staticmethod
    def arrow(im, u):
        pts = [(140, 1090), (380, 930), (520, 990), (930, 620)]
        lens = [math.dist(p, q) for p, q in zip(pts, pts[1:])]
        want = sum(lens) * ease_out(u)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        acc, path = 0, [pts[0]]
        for (p, q), ln in zip(zip(pts, pts[1:]), lens):
            if acc + ln >= want:
                f = (want - acc) / ln
                path.append((p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f))
                break
            path.append(q)
            acc += ln
        d.line(path, fill=(255, 214, 90, 150), width=26, joint="curve")
        if u >= 1:
            (x0, y0), (x1, y1) = pts[-2], pts[-1]
            a = math.atan2(y1 - y0, x1 - x0)
            tip = [(x1 + 40 * math.cos(a), y1 + 40 * math.sin(a)),
                   (x1 + 46 * math.cos(a + 2.4), y1 + 46 * math.sin(a + 2.4)),
                   (x1 + 46 * math.cos(a - 2.4), y1 + 46 * math.sin(a - 2.4))]
            d.polygon(tip, fill=(255, 214, 90, 150))
        im.alpha_composite(lay)


# chart --------------------------------------------------------------------------------------------------------
PLOT = (150, 705, 985, 1040)          # x0, y0, x1, y1
Y_MAX = 190000
X_FULL, X_ZOOM = (1962.0, 2028.5), (2015.3, 2027.6)


class Chart(Scene):
    """Gold price line drawing itself from 1964 to today; then a zoom into 2016-2026 with the 2026 drop in red."""

    def __init__(self, a, b):
        super().__init__(a, b)
        self.title = label((("Gold price in India ", WHITE), ("(24K, ₹ per 10g)", GOLD)), 40)
        self.source = label((("Source: BankBazaar yearly averages (to 2024); 2026: market rate", GREY),), 22, "s",
                            shadow=False)
        self.lab64 = pill((("1964: ", WHITE), ("₹63", YELLOW)), 34)
        self.lab_now = pill((("Today: ", WHITE), ("~₹1.28 lakh", YELLOW)), 34)
        self.lab_peak = pill((("Jan 2026: ", WHITE), ("~₹1.76L", YELLOW)), 32)
        self.lab_drop = pill((("-20%+", WHITE),), 40, fill=(200, 40, 40, 240), border=(255, 170, 160))
        self.ylabels = {v: label(((s, GREY),), 26, "s", shadow=False)
                        for v, s in ((50000, "₹50K"), (100000, "₹1L"), (150000, "₹1.5L"))}
        self.xlabels = {y: label(((str(y), GREY),), 26, "s", shadow=False)
                        for y in (1964, 1980, 2000, 2016, 2020, 2024, 2026)}
        g = np.zeros((H, W), np.uint8)                      # area under the line: gold, strongest at the top
        y0, y1 = PLOT[1], PLOT[3]
        g[y0 - 40:y1 + 1] = np.linspace(120, 14, y1 - y0 + 41).astype(np.uint8)[:, None]
        self.grad = Image.fromarray(g, "L")

    def xr(self, t):
        u = ease((t - T["dips"]) / 0.8)
        return tuple(f + (z - f) * u for f, z in zip(X_FULL, X_ZOOM)), u

    @staticmethod
    def px(year, rng):
        return PLOT[0] + (year - rng[0]) / (rng[1] - rng[0]) * (PLOT[2] - PLOT[0])

    @staticmethod
    def py(v):
        return PLOT[3] - v / Y_MAX * (PLOT[3] - PLOT[1])

    @staticmethod
    def head(t):
        """Year the line has reached: 1964 -> 2024 steadily, then slower over the 2026 spike and drop."""
        keys = [(19.30, 1964.0), (23.10, 2024.0), (23.42, JAN26[0]), (23.76, NOW26[0])]
        if t <= keys[0][0]:
            return None
        for (t0, y0), (t1, y1) in zip(keys, keys[1:]):
            if t <= t1:
                return y0 + (y1 - y0) * (t - t0) / (t1 - t0)
        return NOW26[0]

    @staticmethod
    def value_at(year):
        for (y0, v0), (y1, v1) in zip(SERIES, SERIES[1:]):
            if y0 <= year <= y1:
                return v0 + (v1 - v0) * (year - y0) / (y1 - y0)
        return SERIES[-1][1]

    def frame(self, t):
        im = self.canvas()
        a_in = clamp((t - self.a) / 0.3)
        rng, z = self.xr(t)
        x0, y0, x1, y1 = PLOT
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)          # plain mode: semi-transparent fills keep their colour on the empty layer
        for v, img in self.ylabels.items():                       # grid
            y = self.py(v)
            for x in range(x0, x1, 22):
                d.line([(x, y), (min(x + 11, x1), y)], fill=(255, 255, 255, 46), width=2)
            comp(lay, img, x0 - 14 - img.width + 16, y - img.height / 2)
        d.line([(x0, y1), (x1, y1)], fill=(255, 255, 255, 120), width=3)
        for yr, img in self.xlabels.items():
            al = (1 - z) if yr in (1964, 1980, 2000) else (z if yr in (2016, 2020, 2024) else 1.0)
            x = self.px(yr + (0.94 if yr == 2026 else 0), rng)
            if al > 0.02 and x0 - 10 <= x <= x1 + 10:
                comp(lay, with_alpha(img, al), x - img.width / 2, y1 + 4)
        hy = self.head(t)
        if hy is not None:
            pts = [(self.px(y, rng), self.py(v)) for y, v in SERIES if y <= hy]
            pts.append((self.px(hy, rng), self.py(self.value_at(hy))))
            pts = self.clip_left(pts, x0)
            if len(pts) >= 2:
                mask = Image.new("L", (W, H), 0)
                ImageDraw.Draw(mask).polygon(pts + [(pts[-1][0], y1), (pts[0][0], y1)], fill=255)
                area = Image.new("RGBA", (W, H), GOLD + (0,))
                area.putalpha(ImageChops.multiply(mask, self.grad))
                lay.alpha_composite(area)
                d.line(pts, fill=(255, 200, 60, 70), width=18, joint="curve")
                d.line(pts, fill=GOLD + (255,), width=7, joint="curve")
            if t >= T["percent"]:                                  # the 2026 drop turns red
                u = ease_out((t - T["percent"]) / 0.45)
                p0 = (self.px(JAN26[0], rng), self.py(JAN26[1]))
                p1 = (self.px(NOW26[0], rng), self.py(NOW26[1]))
                pe = (p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u)
                d.line([p0, pe], fill=(255, 60, 60, 90), width=20)
                d.line([p0, pe], fill=RED + (255,), width=8)
            hx, hyy = pts[-1] if pts else (0, 0)
            red_now = t >= T["percent"] + 0.45
            d.ellipse([hx - 11, hyy - 11, hx + 11, hyy + 11], fill=(255, 255, 255, 255),
                      outline=(RED if red_now else GOLD) + (255,), width=5)
        if t >= T["y1964"]:                                        # the 1964 point
            x, y = self.px(1964, rng), self.py(63.25)
            u = (t - T["y1964"]) / 0.6
            if u < 1:
                r = 12 + 36 * u
                d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 220, 120, int(220 * (1 - u))), width=4)
            if x >= x0 - 2:
                d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=GOLD + (255,))
        if t >= T["january"] and z > 0.99:                         # peak pulse
            u = ((t - T["january"]) % 0.9) / 0.9
            x, y = self.px(JAN26[0], rng), self.py(JAN26[1])
            d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=YELLOW + (255,))
            r = 12 + 26 * u
            d.ellipse([x - r, y - r, x + r, y + r], outline=(255, 220, 120, int(200 * (1 - u))), width=3)
        im.alpha_composite(with_alpha(lay, a_in))
        put(im, self.title, 540, 652, 1.0, a_in)
        put(im, self.source, 600, 1100, 1.0, a_in)
        # labels on the chart
        out = T["dips"] + 0.25
        x, y = self.px(1964, X_FULL), self.py(63.25)
        put_anim(im, self.lab64, x + 16 + self.lab64.width / 2 - 26, y - 62, anim(t, T["rs63"], out))
        nx, ny = self.px(NOW26[0], X_FULL), self.py(NOW26[1])
        st = anim(t, T["lakh"], out)
        if st:
            d2 = ImageDraw.Draw(im)
            d2.line([(905, 800), (nx - 12, ny - 4)], fill=(255, 220, 120, int(230 * st[1])), width=3)
            put(im, self.lab_now, 905 - self.lab_now.width / 2 + 26, 800, *st)
        px_, py_ = self.px(JAN26[0], X_ZOOM), self.py(JAN26[1])
        put_anim(im, self.lab_peak, px_ - 30 - self.lab_peak.width / 2 + 26, py_ - 8, anim(t, T["january"]))
        put_anim(im, self.lab_drop, 870, 880, anim(t, T["percent"] + 0.3))
        return im

    @staticmethod
    def clip_left(pts, xmin):
        out = []
        for i, (x, y) in enumerate(pts):
            if x >= xmin:
                if out == [] and i > 0 and pts[i - 1][0] < xmin:
                    (xa, ya) = pts[i - 1]
                    f = (xmin - xa) / (x - xa)
                    out.append((xmin, ya + (y - ya) * f))
                out.append((x, y))
        return out


class Tiles(Scene):
    """Three outlook tiles: 3 months, 1 year, long run."""
    SPEC = [
        (T["outlook"] + 0.05, [("3 months:", YELLOW, 46), ("may dip ⬇️", WHITE, 60)]),
        (T["y2027"], [("1 year:", YELLOW, 46), ("banks expect recovery", WHITE, 54), ("by end-2027 ⬆️", WHITE, 54)]),
        (T["longrun"], [("Long run:", YELLOW, 46), ("history says up 📈", WHITE, 60)]),
    ]
    TOP, GAP, X0, X1 = 318, 28, 70, 1010

    def __init__(self, a, b):
        super().__init__(a, b)
        self.tiles = []
        y = self.TOP
        for t0, lines in self.SPEC:
            act, dim = self.tile(lines, True), self.tile(lines, False)
            self.tiles.append((t0, y, act, dim))
            y += act.height - 40 + self.GAP
        self.shines = {1: T["banks"], 2: T["history"]}

    def tile(self, lines, active):
        M = 20
        hh = sum(int(s * 1.28) for _, _, s in lines) + 52
        wd = self.X1 - self.X0
        im = Image.new("RGBA", (wd + 2 * M, hh + 2 * M), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([M, M + 8, M + wd, M + hh + 8], radius=30, fill=(0, 0, 0, 150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
        ss = 2
        box = Image.new("RGBA", (wd * ss, hh * ss), (0, 0, 0, 0))
        ImageDraw.Draw(box).rounded_rectangle([0, 0, wd * ss - 1, hh * ss - 1], radius=30 * ss,
                                              fill=(14, 16, 30, 232) if active else (14, 16, 30, 200),
                                              outline=(GOLD if active else (130, 104, 46)) + (255,),
                                              width=(6 if active else 3) * ss)
        im.alpha_composite(box.resize((wd, hh), Image.LANCZOS), (M, M))
        y = M + 26
        for txt, col, s in lines:
            img, asc = rich(txt, s, col if active else tuple(int(c * 0.8) for c in col))
            im.alpha_composite(img, (M + 44, int(y + s * 0.95) - asc))
            y += int(s * 1.28)
        return im

    def frame(self, t):
        im = self.canvas()
        shown = [k for k, (t0, *_) in enumerate(self.tiles) if t >= t0]
        for k in shown:
            t0, y, act, dim = self.tiles[k]
            active = k == shown[-1]
            img = act if active else dim
            u = ease_out((t - t0) / 0.35)
            if active and k in self.shines:
                img = shine(img, (t - self.shines[k]) / 0.6)
            cx = 540 + 260 * (1 - u)
            put(im, img, cx, y + img.height / 2 - 20, 1.0, u if active else 0.75)
        return im


class Reserves(Scene):
    """Official gold reserves bar chart; India (RBI) highlighted."""
    ROW_Y = [590, 655, 720, 785, 850, 915]
    GAP_Y, IND_Y = 968, 1024
    BAR_X, BAR_MAX = 330, 560

    def __init__(self, a, b):
        super().__init__(a, b)
        self.title = label((("Official gold reserves ", WHITE), ("(tonnes)", GOLD)), 50)
        self.source = label((("Source: World Gold Council / IMF, Sep 2026", GREY),), 22, "s", shadow=False)
        rows = RESERVES + [INDIA]
        self.flags = [emoji_img(f, 44) for f, _, _ in rows]
        self.names = [label(((n, YELLOW if n.startswith("India") else WHITE),), 32, "b", shadow=False)
                      for _, n, _ in rows]
        self.gap = label((("· · ·", GREY),), 34, "x", shadow=False)
        self.rank = pill((("#8", NAVY),), 30, fill=(255, 200, 60, 255), border=None, padx=14, pady=6)
        self.k = self.BAR_MAX / RESERVES[0][2]
        self.grow = [(T["usa"] + 0.08, 0.95)] + [(41.0 + 0.16 * i, 0.45) for i in range(5)] + [(T["rbi"], 0.4)]

    def frame(self, t):
        im = self.canvas()
        d = ImageDraw.Draw(im)
        hl = t >= T["rbi"]
        put(im, self.title, 540, 400, 1.0, clamp((t - self.a) / 0.25) * (1 - clamp((t - T["rbi880"] + 0.2) / 0.2)))
        rows = RESERVES + [INDIA]
        for i, ((_, name, val), flag, nm, (g0, gd)) in enumerate(zip(rows, self.flags, self.names, self.grow)):
            y = self.ROW_Y[i] if i < 6 else self.IND_Y
            al = clamp((t - self.a - 0.04 * i) / 0.25)
            if hl and i < 6:
                al *= 0.5
            if i == 6 and hl:
                u = ease_out((t - T["rbi"]) / 0.3)
                d.rounded_rectangle([46, y - 34, 1000, y + 34], radius=18, fill=(255, 200, 60, int(46 * u)),
                                    outline=(255, 200, 60, int(255 * u)), width=4)
            comp(im, with_alpha(flag, al), 62, y - flag.height / 2)
            comp(im, with_alpha(nm, al), 122, y - nm.height / 2)
            p = ease_out((t - g0) / gd)
            if p > 0:
                ln = max(6, val * self.k * p)
                col = GOLD if i == 6 else (88, 140, 220)
                d.rounded_rectangle([self.BAR_X, y - 20, self.BAR_X + ln, y + 20], radius=10,
                                    fill=col + (int(255 * al),))
                txt = f"{val * p:,.1f}" if p < 1 else f"{val:,.1f}"
                v = label(((txt, YELLOW if i == 6 else WHITE),), 30, "b", shadow=False)
                comp(im, with_alpha(v, al), self.BAR_X + ln + 4, y - v.height / 2)
        put(im, self.gap, 330, self.GAP_Y, 1.0, clamp((t - self.a - 0.3) / 0.3) * (0.5 if hl else 1))
        put_anim(im, self.rank, 600, self.IND_Y, anim(t, T["rbi"] + 0.35))
        put(im, self.source, 600, 1092, 1.0, clamp((t - self.a) / 0.3))
        return im


class Homes(Scene):
    """Homes + temples, gold bars piling up, then the 25,000 t reveal (flash, rays, shimmer, punch-in)."""
    BARS = [(-1.5, 0), (-0.5, 0), (0.5, 0), (1.5, 0), (-1, 1), (0, 1), (1, 1), (-0.5, 2), (0.5, 2), (0, 3)]

    def __init__(self, a, b):
        super().__init__(a, b)
        self.house, self.temple = emoji_img("🏠", 210), emoji_img("🛕", 210)
        self.plus = label((("+", GOLD),), 110)
        self.l_home = label((("Homes", WHITE),), 44, stroke=3)
        self.l_temple = label((("Temples", WHITE),), 44, stroke=3)
        self.wgc1 = label((("World Gold Council", YELLOW),), 60, stroke=4)
        self.wgc2 = label((("estimate:", WHITE),), 52, stroke=4)
        self.bar = gold_bar()
        self.glow = glow(520, (255, 186, 60), 90)
        self.bar_t = [T["wgc"] + 0.12 + 0.2 * k for k in range(len(self.BARS))]

    def frame(self, t):
        im = self.canvas()
        boom = t >= T["k25"]
        put(im, self.glow, 540, 860, 1.0 + (0.25 * ease_out((t - T["k25"]) / 0.4) if boom else 0),
            clamp((t - self.a) / 0.3) * (1.0 if boom else 0.75))
        if boom:
            ang = (t - T["k25"]) * 14
            r = rays().rotate(ang, resample=Image.BILINEAR)
            put(im, r, 540, 860, 1.0, ease((t - T["k25"]) / 0.3))
        put_anim(im, self.house, 320, 730, anim(t, T["homes"] + 0.04))
        put_anim(im, self.l_home, 320, 880, anim(t, T["homes"] + 0.12))
        put_anim(im, self.plus, 540, 720, anim(t, T["temples"]))
        put_anim(im, self.temple, 760, 730, anim(t, T["temples"] + 0.03))
        put_anim(im, self.l_temple, 760, 880, anim(t, T["temples"] + 0.12))
        put_anim(im, self.wgc1, 540, 420, anim(t, T["wgc"], T["k25"] - 0.02, fade_out=0.15))
        put_anim(im, self.wgc2, 540, 505, anim(t, T["wgc"] + 0.12, T["k25"] - 0.02, fade_out=0.15))
        pile = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for (cx, row), tb in zip(self.BARS, self.bar_t):
            if t < tb - 0.22:
                continue
            u = clamp(1 - (tb - t) / 0.22)
            x = 540 + cx * 126 - self.bar.width / 2
            y = 1102 - self.bar.height - row * 44 - 50 * (1 - u * u)
            comp(pile, with_alpha(self.bar, clamp(u * 3)), x, y)
        if boom:
            pile = shine(pile, (t - T["k25"] - 0.05) / 0.7, width=120, alpha=150)
        im.alpha_composite(pile)
        if boom:
            sparkles(im, t, T["k25"] + 0.1, [(170, 660, 28), (920, 640, 34), (880, 1000, 24), (200, 990, 30),
                                             (540, 610, 22), (650, 900, 18), (420, 905, 20)])
            flash(im, t, T["k25"], 0.2, 210)
            s = 1 + 0.06 * ease_out((t - T["k25"]) / 0.2) + 0.02 * clamp((t - T["k25"] - 0.2) / 1.8)
            im = camera(im, s, cy=860)
        return im


class Stack(Scene):
    """The six countries' official gold stacks into one bar; the households bar then grows past it."""
    CHIP_POS = [(190, 395), (540, 395), (890, 395), (190, 520), (540, 520), (890, 520)]
    COLORS = [(74, 128, 214), (122, 104, 206), (58, 164, 176), (150, 120, 226), (80, 172, 214), (118, 142, 178)]
    BAR_X, BAR_W = 70, 880
    A_Y, B_Y, BAR_H = 760, 948, 92

    def __init__(self, a, b):
        super().__init__(a, b)
        self.k = self.BAR_W / HOUSEHOLDS
        self.times = [T[k] for k in ("c_usa", "c_ger", "c_ita", "c_fra", "c_chn", "c_rus")]
        self.chips = [self.chip(f, n, v, c) for (f, n, v), c in zip(RESERVES, self.COLORS)]
        self.l_a = label((("6 countries' government gold", WHITE),), 36, "b", stroke=0)
        self.l_a2 = label((("6 countries: ", WHITE), ("21,045 tonnes", YELLOW)), 44, stroke=3)
        self.l_b = label((("Indian households & temples", YELLOW),), 38, "x", stroke=2)
        self.v_b = label((("~25,000 t", (70, 40, 0)),), 54, shadow=False)
        self.wgc = label((("(WGC estimate)", GREY),), 26, "s", shadow=False)
        self.cum = np.cumsum([v for _, _, v in RESERVES])

    def chip(self, flag, name, val, col):
        w, h, M = 318, 104, 18
        im = Image.new("RGBA", (w + 2 * M, h + 2 * M), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([M, M + 6, M + w, M + h + 6], radius=22, fill=(0, 0, 0, 150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([M, M, M + w, M + h], radius=22, fill=(14, 16, 30, 235), outline=col + (255,), width=4)
        d.rounded_rectangle([M + 10, M + 14, M + 20, M + h - 14], radius=5, fill=col + (255,))
        fl = emoji_img(flag, 46)
        im.alpha_composite(fl, (M + 34, M + (h - fl.height) // 2))
        n_img, a1 = rich(name, 34, WHITE, "x")
        v_img, a2 = rich(f"{val:,.1f} t", 28, GREY, "s")
        tx = M + 34 + fl.width + 16
        im.alpha_composite(n_img, (tx, M + 44 - a1))
        im.alpha_composite(v_img, (tx, M + 84 - a2))
        return im

    def frame(self, t):
        im = self.canvas()
        d = ImageDraw.Draw(im)
        a_in = clamp((t - self.a) / 0.25)
        chips_out = T["more"] - 0.25
        for (cx, cy), chip, t0 in zip(self.CHIP_POS, self.chips, self.times):
            put_anim(im, chip, cx, cy, anim(t, t0, chips_out))
        # row A: six countries stacked
        put(im, self.l_a, 540, self.A_Y - 86, 1.0, a_in * (1 - clamp((t - T["combined"]) / 0.15)))
        put_anim(im, self.l_a2, 540, self.A_Y - 86, anim(t, T["combined"]))
        y0, y1 = self.A_Y - self.BAR_H / 2, self.A_Y + self.BAR_H / 2
        d.rounded_rectangle([self.BAR_X, y0, self.BAR_X + self.BAR_W, y1], radius=14,
                            outline=(255, 255, 255, int(60 * a_in)), width=2)
        start = 0.0
        reached = 0.0
        for i, (t0, col) in enumerate(zip(self.times, self.COLORS)):
            p = ease_out((t - t0) / 0.35)
            if p <= 0:
                break
            v = RESERVES[i][2]
            xa = self.BAR_X + start * self.k
            xb = xa + v * self.k * p
            d.rectangle([xa, y0, xb, y1], fill=col + (255,))
            if p >= 1:
                d.line([(xb, y0), (xb, y1)], fill=(14, 16, 30, 255), width=3)
            start += v
            reached = self.cum[i - 1] + v * p if i else v * p
        if reached > 0:
            tot = label(((f"{reached:,.0f}", WHITE),), 34, "x", shadow=True)
            comp(im, tot, self.BAR_X + reached * self.k + 4, self.A_Y - tot.height / 2)
        six_x = self.BAR_X + SIX * self.k
        if t >= T["combined"]:                        # the line to beat
            al = clamp((t - T["combined"]) / 0.3)
            for ya, yb in ((y0 - 18, y1 + 12), (self.B_Y - self.BAR_H / 2 - 12, self.B_Y + self.BAR_H / 2 + 18)):
                for y in range(int(ya), int(yb), 18):
                    d.line([(six_x, y), (six_x, min(y + 9, yb))], fill=(255, 255, 255, int(200 * al)), width=3)
        # row B: households
        lb_al = a_in * (0.55 + 0.45 * clamp((t - T["more"]) / 0.2))
        put(im, self.l_b, 540, self.B_Y - 86, 1.0, lb_al)
        b0, b1 = self.B_Y - self.BAR_H / 2, self.B_Y + self.BAR_H / 2
        for x in range(self.BAR_X, self.BAR_X + self.BAR_W, 24):
            d.line([(x, b0), (min(x + 12, self.BAR_X + self.BAR_W), b0)], fill=(255, 200, 60, int(110 * a_in)), width=3)
            d.line([(x, b1), (min(x + 12, self.BAR_X + self.BAR_W), b1)], fill=(255, 200, 60, int(110 * a_in)), width=3)
        if t >= T["more"]:
            p = ease_out((t - T["more"]) / GROW_B)
            bar = Image.new("RGBA", (int(self.BAR_W * p) + 2, self.BAR_H), (0, 0, 0, 0))
            ImageDraw.Draw(bar).rounded_rectangle([0, 0, bar.width - 1, self.BAR_H - 1], radius=14, fill=GOLD + (255,))
            grad = np.linspace(1.12, 0.82, self.BAR_H)[:, None, None]
            arr = np.array(bar).astype(np.float32)
            arr[..., :3] = np.clip(arr[..., :3] * grad, 0, 255)
            bar = Image.fromarray(arr.astype(np.uint8), "RGBA")
            if t >= CROSS:
                bar = shine(bar, (t - CROSS - 0.05) / 0.6, width=110, alpha=170)
            comp(im, bar, self.BAR_X, b0)
            if t >= CROSS + 0.12:
                put(im, self.v_b, self.BAR_X + self.BAR_W - self.v_b.width / 2 - 14, self.B_Y, 1.0,
                    clamp((t - CROSS - 0.12) / 0.15))
                comp(im, with_alpha(self.wgc, clamp((t - CROSS - 0.2) / 0.2)), self.BAR_X, b1 + 10)
        if t >= CROSS:
            sparkles(im, t, CROSS, [(940, 905, 30), (880, 1000, 22), (760, 900, 18), (620, 1005, 20),
                                    (400, 900, 16), (980, 980, 18)], period=0.45)
            flash(im, t, CROSS, 0.16, 170)
            u = (t - CROSS) / 0.28
            shake = 7 * math.sin(u * 30) * (1 - u) if u < 1 else 0
            s = 1 + 0.07 * ease_out((t - CROSS) / 0.15) - 0.03 * ease((t - CROSS - 0.15) / 0.6)
            im = camera(im, s, dx=shake, cy=self.B_Y)
        return im


def make_scene(name, a, b):
    return {"callback": lambda: Callback(a, b), "coins1": lambda: Coins(a, b, 1), "chart": lambda: Chart(a, b),
            "tiles": lambda: Tiles(a, b), "reserves": lambda: Reserves(a, b), "homes": lambda: Homes(a, b),
            "stack": lambda: Stack(a, b), "coins2": lambda: Coins(a, b, 2)}[name]()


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


class CornerLabel:
    """'America vs మన ఇళ్లు 👀' in the top-right corner until the twist."""

    def __init__(self, t0, t1):
        self.t0, self.t1 = t0, t1
        self.img = pill((("America vs ", WHITE), ("మన ఇళ్లు 👀", YELLOW)), 32, padx=20, pady=12)
        self.steps = [t0]

    def state(self, t):
        st = anim(t, self.t0, self.t1)
        if not st:
            return None
        return ((id(self), 0) if st == (1.0, 1.0) else None), self.img, st[0], st[1]

    def geometry(self, img):
        top = (1052 + 26 - img.width, LABEL_TOP - LAYER_Y - 26)
        return top, (top[0] + img.width / 2, top[1] + img.height / 2)


def overlays():
    w, y, r = WHITE, YELLOW, (255, 120, 108)
    return [
        Card([0.15], T["label"] - 0.05, [[("America 🇺🇸", w, 0), (" vs", y, 0)], [("మన ఇళ్లు 🏠", y, 0), (" ?", w, 0)]],
             size=104),
        CornerLabel(T["label"] + 0.03, T["twist"] + 0.05),
        Card([T["callback"] + 0.12, T["check"]], T["fact"] - 0.07,
             [[("Last video:", w, 0)], [("మీ Gold 22K ఏనా?", y, 0), (" ✅", w, 1)]]),
        Card([T["rs63"], T["lakh"]], T["dips"] - 0.07,
             [[("1964: ", w, 0), ("₹63", y, 0)], [("→ Today: ", w, 1), ("~₹1.28 lakh", y, 1)],
              [("per 10g (24K)", w, 1)]], scales=[1.0, 1.0, 0.72]),
        Card([T["january"], T["percent"]], T["outlook"] - 0.08,
             [[("Jan 2026 record ", w, 0), ("~₹1.76 lakh", y, 0)],
              [("→ now ", w, 1), ("~₹1.28 lakh", y, 1), (" (-20%+)", r, 1)]]),
        Card([T["rbi880"]], T["homes"] - 0.06, [[("RBI gold: ", w, 0), ("~880 tonnes", y, 0)], [("(World #8)", w, 0)]],
             scales=[1.0, 0.8]),
        Card([T["k25"]], T["c_usa"] - 0.06,
             [[("Indian households:", w, 0)], [("~25,000 tonnes", y, 0)], [("(WGC estimate)", w, 0)]],
             scales=[0.9, 1.15, 0.7]),
        Card([T["more"] + 0.1], T["close"] - 0.06,
             [[("More than ", w, 0), ("US + Germany", y, 0)], [("+ Italy + France + China", y, 0)],
              [("+ Russia ", y, 0), ("combined", w, 0)]]),
        Card([T["story"] + 0.12, T["comment"]], EC_START - 0.02,
             [[("Comment your family's", w, 0)], [("gold story ", y, 0), ("👇", w, 1)]]),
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
    # end card: brand card + "Follow Ramu Swift Facts"
    ec = Image.open(BRAND / "end-card-1080x1920.png").convert("RGBA").resize((W, H))
    fol = pill((("Follow ", NAVY), ("Ramu Swift Facts", NAVY)), 50, fill=(46, 222, 140, 255), border=None,
               padx=40, pady=22)
    put(ec, fol, 540, 1240)
    ec.save(TMP / "end_card.png")


def circle_graph(src, base, mk, rg, pop):
    """Avatar face in a gold ring over [base]; [src] is the avatar at its own 624x1112 size."""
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

    def avatar(self, a, b, z=(1.0, 1.0), punch=None, flash=False):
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
        if flash:
            g += (f"[v0];color=c=white:s={W}x{H}:r={FPS}:d=0.4,format=rgba,fade=t=out:st=0:d=0.22:alpha=1[fl];"
                  f"[v0][fl]overlay=eof_action=pass,format=yuv420p")
        g += f",tpad=stop_mode=clone:stop_duration=1,trim=end_frame={frames},setpts=PTS-STARTPTS[v]"
        out = self.path()
        run(["ffmpeg", "-y", "-v", "error", "-ss", f"{frame_of(a) / FPS:.3f}", "-t", f"{dur + 0.5:.3f}", "-i", AVATAR,
             "-loop", "1", "-i", TMP / "avatar_feather.png", "-filter_complex", g, "-map", "[v]", "-an",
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
            pcs.avatar(a, b, o["z"], o.get("punch"), o.get("flash", False))
        else:
            pcs.scene(a, b, make_scene(o["scene"], a, b), o.get("pop", False))
    lst = TMP / "pieces.txt"
    lst.write_text("".join(f"file '{p}'\n" for p in pcs.list))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", base])
    nb = int(br.probe(base, "stream=nb_frames")[0])
    assert nb == frame_of(shots[-1][2]) - frame_of(shots[0][1]), f"base has {nb} frames"


def prepare_avatar():
    """The voice 1.05x from 0.75 s (pitch kept), video retimed to match, at 30 fps."""
    if AVATAR.exists():
        return
    run(["ffmpeg", "-y", "-v", "error", "-ss", str(TRIM), "-i", AVATAR_RAW,
         "-vf", f"setpts=(PTS-STARTPTS)/{SPEED},fps={FPS}", "-af", f"asetpts=PTS-STARTPTS,atempo={SPEED}",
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
    total, s0, e0, pauses = br.speech_layout(AVATAR)
    pauses = [p for p in br.detect_silences(AVATAR, "-35dB", 0.2) if p[0] > s0 + 0.05 and p[1] < e0 - 0.05]
    segs = speech_segments(s0, e0, pauses)
    if len(segs) != N_SEGMENTS:
        raise SystemExit(f"expected {N_SEGMENTS} speech segments, found {len(segs)}: check the pause settings")
    return segs, pauses, e0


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
                punct = chunks[k - 1][0].rstrip()[-1] in ",.?!…"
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
            ev.append((max(0.0, s - 0.06), e - 0.06, cap.rstrip(",.")))
    # never overlap the next caption
    return [(a, min(b, ev[k + 1][0]) if k + 1 < len(ev) else b, c) for k, (a, b, c) in enumerate(ev)]


CAP_EM = 72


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
        wdt = f.getlength(cap)
        rows.append(f"Dialogue: 0,{br.Builder.ts_ass(max(0, a - t0))},{br.Builder.ts_ass(b - t0)},Cap,,0,0,0,,"
                    + ass_text(cap, min(1.0, 940 / wdt), fs))
    ass_path.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
    if srt_path:
        srt_path.write_text("\n".join(f"{i}\n{br.Builder.ts_srt(a)} --> {br.Builder.ts_srt(b)}\n{t}\n"
                                      for i, (a, b, t) in enumerate(events, 1)), encoding="utf-8")


# -------------------------------------------------------------------------------------------------- audio ---
def music_and_sfx(items, total):
    music = mm.write_wav(TMP / "music.wav", mm.music("upbeat", total + 0.5))
    track = np.zeros(int((total + 0.5) * mm.SR))
    whoosh, riser, boom, chime, shimmer = mm.whoosh(), mm.riser(), mm.boom(), mm.chime(), mm.shimmer()
    pop1, pop2 = mm.pop(), mm.pop(dur=0.12, low=420.0, high=1300.0)
    ding = mm.pop(dur=0.3, low=900.0, high=2200.0)
    drop = mm.pop(dur=0.35, low=160.0, high=700.0)

    def at(clip, t, g):
        mm.place(track, clip, t, g)
    for kind, a, _, o in SHOTS[1:]:
        if a == T["twist"]:
            continue
        same = kind == "avatar" and a in (1.61, 4.85, 69.10)           # zoom changes inside a section
        at(whoosh, max(0.0, a - 0.28), 0.45 if same else 0.85)
    for it in items:
        for k, s in enumerate(it.steps):
            at(pop1 if k == 0 else pop2, s, 0.5 if k == 0 else 0.38)
    at(ding, T["check"], 0.5)                                            # ✅ stamp
    for k, (tl, _, _) in enumerate(coin_plan()):                         # coins landing
        at(mm.clink(1.0 + 0.06 * (k % 4)), tl, 0.22 if k % 2 else 0.15)
    at(pop2, T["y1964"], 0.35)
    at(whoosh, T["dips"], 0.4)                                           # chart zooms in
    at(drop, T["percent"] + 0.05, 0.55)                                  # the 2026 drop
    at(riser, T["twist"] - len(riser) / mm.SR, 0.5)
    at(boom, T["twist"], 0.95)                                           # "ఇప్పుడు twist!"
    at(pop1, T["usa"] + 0.1, 0.35)
    for i in range(5):
        at(pop2, 41.0 + 0.16 * i, 0.22)
    at(ding, T["rbi"], 0.45)
    at(pop1, T["homes"] + 0.04, 0.45)
    at(pop1, T["temples"], 0.45)
    for k in range(10):
        at(mm.clink(0.8), T["wgc"] + 0.12 + 0.2 * k, 0.3)
    at(riser, T["k25"] - len(riser) / mm.SR, 0.45)
    at(boom, T["k25"], 0.9)
    at(shimmer, T["k25"] + 0.05, 0.6)
    for k in ("c_usa", "c_ger", "c_ita", "c_fra", "c_chn", "c_rus"):
        at(pop1, T[k], 0.4)
    at(ding, T["combined"], 0.4)
    at(riser, CROSS - len(riser) / mm.SR, 0.5)
    at(boom, CROSS, 1.0)                                                 # households pass the six countries
    at(shimmer, CROSS + 0.03, 0.7)
    at(shimmer, T["chance"], 0.35)
    at(chime, EC_START, 1.0)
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
           f"[1:a]{fmt},atrim=0:{D},volume=-10dB,afade=t=in:d=1.0,afade=t=out:st={t1 - t0 - 1.5:.3f}:d=1.5[mu];"
           f"[mu][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350,asplit=2[mud][mout];"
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
    foot = (f"drawtext=fontfile='{FONTS / 'Inter-SemiBold.otf'}':text='Not financial advice - do your own research':"
            f"fontsize=28:fontcolor=white@0.9:box=1:boxcolor=0x0E101E@0.6:boxborderw=12:"
            f"x=675-text_w/2:y={FOOTER_Y}:enable='between(t,{T['outlook'] - t0:.3f},{T['story'] - t0:.3f})'")
    vfc = (f"[0:v]setpts=PTS-STARTPTS[v0];[v0][1:v]overlay=0:{LAYER_Y}:eof_action=pass[v1];"
           f"[2:v]format=rgba,scale=iw*0.72:-1,colorchannelmixer=aa=0.92[wm];"
           f"[v1][wm]overlay=28:150:enable='lt(t,{ec:.3f})':shortest=1,{foot}[v2];"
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
    if T["outlook"] <= t < T["story"]:
        d.text((675, FOOTER_Y + 18), "Not financial advice - do your own research", anchor="mm",
               fill=(255, 255, 255), font=font("Inter-SemiBold.otf", 28))
    im.convert("RGB").save(path)


# --------------------------------------------------------------------------------------------------- main ---
def main():
    if not AVATAR_RAW.exists():
        raise SystemExit(f"missing {AVATAR_RAW}")
    if "--still" in sys.argv:
        t = float(sys.argv[sys.argv.index("--still") + 1])
        TMP.mkdir(parents=True, exist_ok=True)
        p = TMP / f"still_{t:05.2f}.png"
        still(t, p)
        print(p)
        return
    preview = "--preview" in sys.argv
    tag = "preview" if preview else "full"
    base, layer = TMP / f"base_{tag}.mp4", TMP / f"cards_{tag}.mov"
    reuse = "--reuse" in sys.argv and base.exists() and layer.exists()
    TMP.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if not reuse:
        for p in TMP.glob("p[0-9]*.mp4"):
            p.unlink()
    prepare_avatar()

    segs, pauses, e0 = voice_segments()
    print(f"voice: {len(segs)} sentences, speech ends {e0:.2f}s; end card {EC_START:.2f}, total {OUT_TOTAL:.2f}s")
    for name, want in (("america", 1), ("callback", 3), ("mom", 5), ("price", 7), ("dips", 9), ("outlook", 11),
                       ("twist", 14), ("usa", 15), ("homes", 17), ("wgc", 19), ("c_usa", 20), ("combined", 25),
                       ("more", 26), ("close", 27), ("story", 31), ("comment", 32), ("follow", 33)):
        if abs(T[name] - segs[want][0]) > 0.08:
            print(f"  ! {name} planned {T[name]:.2f}, speech starts {segs[want][0]:.2f}")

    if preview:
        shots = [s for s in SHOTS if s[2] > PREVIEW[0] and s[1] < PREVIEW[1]]
    else:
        shots = SHOTS
    t0, t1 = shots[0][1], shots[-1][2]
    items = overlays()
    if not reuse:
        render_pieces(base, shots)
        print("  cards: " + ", ".join(f"{c.size}px" for c in items if isinstance(c, Card)), flush=True)
        cards_layer(items, t0, t1, layer)

    events = [(a, min(b, EC_START), c) for a, b, c in caption_events(segs, pauses) if a < EC_START - 0.1]
    for a, b, c in events:
        print(f"    {a:6.2f} {b:6.2f}  {c}")
    ass = TMP / f"captions_{tag}.ass"
    write_captions(events, t0, ass, None if preview else OUT / "final_gold_video.srt")
    music, sfx = music_and_sfx(items, OUT_TOTAL)
    mix, gain, gap = mix_audio(t0, t1, music, sfx, segs)
    print(f"  mix gain to -14 LUFS: {gain:+.1f} dB; voice is {gap:.1f} dB above the music while speaking")
    final = OUT / ("preview_section8.mp4" if preview else "final_gold_video.mp4")
    mix_final(base, t0, t1, layer, ass, mix, gain, final, PREVIEW if preview else None)
    li, pk = loudness(final)
    dur = br.duration(final)
    print(f"\nwrote {final} ({dur:.2f}s, {li:.1f} LUFS, peak {pk:.1f} dBFS)")
    if not preview:
        contact_sheet(final, [0.6, 7.6, 14.9, 22.0, 28.9, 33.5, 38.5, 43.8, 50.5, 57.4, 60.4, 66.0, 67.8, 71.5,
                              45.5], OUT / "contact_sheet.jpg")
        print(f"wrote {OUT / 'contact_sheet.jpg'}")


if __name__ == "__main__":
    main()
