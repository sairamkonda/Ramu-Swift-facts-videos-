#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the Dec 31 "రెండు గ్యాంగ్‌లు" reel.

  python3 videos/dec31-gangs/make_thumbnail.py [--face hook|smile]

Reads the HeyGen avatar from sources/, the 3D colony lane from tmp/dec31/3d/wide/ and the logo from brand/; writes
thumbnail.png (the hook face: "మనుషులు రెండే రకాలు!") or thumbnail_smile.png (the smile of the close) next to this file.

The look: the blue HeyGen backdrop relit party pink on the left and night blue on the right, the reel's 3D lane below
(the party house with string lights and fireworks next to the dark house with the TV), a party-popper and a
sleeping-face sticker, the headline "డిసెంబర్ 31 రాత్రి / మీరు ఏ గ్యాంగ్?" and the banner "పార్టీ గ్యాంగ్ vs దుప్పటి
గ్యాంగ్". All key text sits inside the centre 3:4 area (y 240-1680), so Instagram's profile-grid crop keeps it.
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
FACES = {"hook": (3.30, (266, 262)), "smile": (52.10, (266, 262))}
TILT = -3.0
PLATFORM = REPO / "tmp" / "dec31" / "3d" / "wide"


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
    col = np.array([255, 70, 170], np.float32) * (1 - k) + np.array([70, 120, 255], np.float32) * k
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
    return Image.open(frames[len(frames) // 2]).convert("RGB").resize((W, H), Image.LANCZOS)


def background(face, centre):
    z = W / 520
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=120, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, max(0, cy - 640)
    canvas = Image.new("RGB", (W, H), (8, 6, 16))
    pad_top = max(0, -y0)
    crop = big.crop((max(0, x0), max(0, y0), max(0, x0) + W, max(0, y0) + H - pad_top))
    canvas.paste(crop, (max(0, -x0), pad_top))
    canvas = diya_light(canvas)
    low = Image.new("RGB", (W, H), (4, 4, 10))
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


def sticker(name, size):
    import cairosvg, io
    png = cairosvg.svg2png(url=str(HERE / "assets" / "icons" / f"{name}.svg"), output_width=size, output_height=size)
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    return g.soft_shadow(im, 10, 0.6, 8)


def make(face_name="hook"):
    t, centre = FACES[face_name]
    im = background(sm.grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    im.alpha_composite(sm.logo_badge(300), (40, 262))
    paste_rot(im, sticker("party-popper", 190), 150, 820, -10)
    paste_rot(im, sticker("sleeping-face", 190), 930, 820, 8)
    l1 = hot_text("డిసెంబర్ 31 రాత్రి", font(TE, 96), (255, 255, 255), (240, 232, 220), 10, (0, 0, 0), 16)
    paste_rot(im, l1, 540, 900, -TILT)
    size = 210
    while size > 120 and font(TE, size).getlength("మీరు ఏ గ్యాంగ్?") > 980:
        size -= 4
    big = hot_text("మీరు ఏ గ్యాంగ్?", font(TE, size), (255, 236, 170), (255, 90, 180), 14, (255, 60, 160), 26)
    paste_rot(im, big, 540, 1075, -TILT)
    paste_rot(im, banner("పార్టీ గ్యాంగ్ vs దుప్పటి గ్యాంగ్", 60), 540, 1270, -TILT)
    chip = g.surface_to_pil(h.chip("ఎవరు కరెక్ట్? జవాబు జనవరి పేరులనే", 46, (255, 196, 90)))
    im.alpha_composite(chip, (int(540 - chip.width / 2), int(1420 - chip.height / 2)))
    out = HERE / ("thumbnail.png" if face_name == "hook" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="hook", choices=sorted(FACES))
    print(make(ap.parse_args().face))
