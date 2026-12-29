#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the Kashi-Ayodhya train reel.

  python3 videos/kashi-train/make_thumbnail.py [--face wish|smile]

Reads the HeyGen avatar from sources/, the 3D platform shot from tmp/kashi-train/3d/platform/ and the logo from brand/;
writes thumbnail.png (the hook face: "మీ అమ్మ ఎప్పుడైనా అన్నదా…") or thumbnail_smile.png (the smile of the close)
next to this file.

The look: the blue HeyGen backdrop relit as diya saffron and gold, the reel's 3D train pulling into the Secunderabad
platform below, a tilted "జనవరి 20" calendar sticker, the headline "అమ్మ కోరిక తీర్చే / కాశీ యాత్ర" (gold gradient,
saffron glow), the red banner "పావు తులం బంగారం కన్నా తక్కువ!" and a chip "10 రోజులు · 6 క్షేత్రాలు". All key text
sits inside the centre 3:4 area (y 240-1680), so Instagram's profile-grid crop keeps it.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "videos" / "supermoon"))
sys.path.insert(0, str(REPO / "videos" / "hangover"))
import gfx as g  # noqa: E402
import hkit as h  # noqa: E402

_spec = importlib.util.spec_from_file_location("hg_thumb", REPO / "videos" / "hangover" / "make_thumbnail.py")
ht = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ht)
sm, font, hot_text, banner, paste_rot = ht.sm, ht.font, ht.hot_text, ht.banner, ht.paste_rot

W, H = 1080, 1920
TE = REPO / "fonts" / "Ramabhadra-Regular.ttf"
EN = REPO / "fonts" / "InterDisplay-Black.otf"
TEB = REPO / "fonts" / "NotoSansTelugu-Bold.ttf"
# time in heygen.mp4 -> face centre in the 624x1112 frame
FACES = {"wish": (1.20, (275, 254)), "smile": (55.60, (275, 254))}
TILT = -3.0
PLATFORM = REPO / "tmp" / "kashi-train" / "3d" / "platform"


def diya_light(face):
    """Relight the blue HeyGen backdrop (and its blue rim light) as saffron on the left, gold on the right."""
    a = np.asarray(face, np.float32)
    m = np.clip((a[..., 2] - np.maximum(a[..., 0], a[..., 1]) - 8) / 26, 0, 1)
    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)),
                   np.float32)[..., None] / 255
    hh, ww = a.shape[:2]
    xx = np.linspace(0, 1, ww)[None, :, None]
    yy = np.linspace(0, 1, hh)[:, None, None]
    px, py = np.arange(ww)[None, :, None], np.arange(hh)[:, None, None]
    face_k = np.clip((1.25 - np.sqrt(((px - ww / 2) / 360.0) ** 2 + ((py - 560) / 380.0) ** 2)) * 2.5, 0, 1)
    m = m * (1 - face_k)
    k = np.clip((xx - 0.3) / 0.4, 0, 1)
    col = np.array([255, 110, 30], np.float32) * (1 - k) + np.array([255, 196, 90], np.float32) * k
    lum = np.asarray(Image.fromarray(a.mean(axis=2).astype(np.uint8)).filter(ImageFilter.GaussianBlur(9)),
                     np.float32)[..., None]
    flare = 0.6 * np.exp(-(((xx - 0.1) / 0.35) ** 2 + ((yy - 0.15) / 0.22) ** 2)) \
        + 0.45 * np.exp(-(((xx - 0.92) / 0.3) ** 2 + ((yy - 0.25) / 0.25) ** 2))
    lit = col * np.clip(lum / 255 * 2.2 + flare, 0, 1.3)
    out = a * (1 - m) + lit * m
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def art():
    """The lower part: the 3D train at the Secunderabad platform (the reel's own render)."""
    frames = sorted(PLATFORM.glob("f_*.png"))
    return Image.open(frames[-1]).convert("RGB").resize((W, H), Image.LANCZOS)


def background(face, centre):
    z = W / 520
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=120, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, max(0, cy - 640)
    canvas = Image.new("RGB", (W, H), (14, 8, 4))
    pad_top = max(0, -y0)
    crop = big.crop((max(0, x0), max(0, y0), max(0, x0) + W, max(0, y0) + H - pad_top))
    canvas.paste(crop, (max(0, -x0), pad_top))
    canvas = diya_light(canvas)
    low = Image.new("RGB", (W, H), (8, 5, 3))
    low.paste(art(), (0, 640))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 135) * 3.0))))
    return Image.composite(low, canvas, shade)


def calendar_sticker(width=200):
    ss = 3
    w, hh = width * ss, int(width * 1.15) * ss
    im = Image.new("RGBA", (w + 60 * ss, hh + 60 * ss))
    d = ImageDraw.Draw(im)
    o = 30 * ss
    d.rounded_rectangle([o, o, o + w, o + hh], radius=26 * ss, fill=(250, 248, 240, 255))
    d.rounded_rectangle([o, o, o + w, o + int(hh * 0.30)], radius=26 * ss, fill=(200, 40, 40, 255))
    d.rectangle([o, o + int(hh * 0.16), o + w, o + int(hh * 0.30)], fill=(200, 40, 40, 255))
    d.text((o + w // 2, o + int(hh * 0.15)), "జనవరి", font=font(TEB, int(w * 0.17)), fill=(255, 255, 255),
           anchor="mm")
    d.text((o + w // 2, o + int(hh * 0.66)), "20", font=font(EN, int(w * 0.50)), fill=(28, 28, 40), anchor="mm")
    im = im.resize((im.width // ss, im.height // ss), Image.LANCZOS)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 255))
    sh.putalpha(im.getchannel("A").point(lambda v: v * 0.6))
    out = sh.filter(ImageFilter.GaussianBlur(12))
    out.alpha_composite(im, (-6, -8))
    return out


def make(face_name="wish"):
    t, centre = FACES[face_name]
    im = background(sm.grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    im.alpha_composite(sm.logo_badge(300), (40, 262))
    paste_rot(im, calendar_sticker(190), 915, 400, -8)
    l1 = hot_text("అమ్మ కోరిక తీర్చే", font(TE, 100), (255, 255, 255), (240, 232, 220), 10, (0, 0, 0), 16)
    paste_rot(im, l1, 540, 900, -TILT)
    size = 230
    while size > 120 and font(TE, size).getlength("కాశీ యాత్ర") > 980:
        size -= 4
    big = hot_text("కాశీ యాత్ర", font(TE, size), (255, 244, 170), (255, 150, 30), 14, (255, 110, 20), 26)
    paste_rot(im, big, 540, 1075, -TILT)
    paste_rot(im, banner("పావు తులం బంగారం కన్నా తక్కువ!", 62), 540, 1270, -TILT)
    chip = g.surface_to_pil(h.chip("10 రోజులు · 6 క్షేత్రాలు · అయోధ్య", 50, (255, 196, 90)))
    im.alpha_composite(chip, (int(540 - chip.width / 2), int(1420 - chip.height / 2)))
    out = HERE / ("thumbnail.png" if face_name == "wish" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="wish", choices=sorted(FACES))
    print(make(ap.parse_args().face))
