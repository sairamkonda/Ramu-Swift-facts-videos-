#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the census / Sanskrit reel ("జనగణనలో సంస్కృతం").

  python3 videos/census-sanskrit/make_thumbnail.py [--face hook|smile]

Reads the HeyGen avatar from sources/, the reel's own 3D renders from tmp/census/3d/ (the lit diyas and the census
tablet with "సంస్కృతం" typed in) and the logo from brand/; writes thumbnail.png (the asking face of the hook) or
thumbnail_smile.png (the smile of the CTA) next to this file.

The look: the presenter in his studio, warmed with a saffron light; below him the study room's rows of lit diyas and
a tilted card of the tablet's Q14 with సంస్కృతం glowing gold; the hook "మీరు మాట్లాడేది / సంస్కృతం / అని తెలుసా?"
(the creator's line), the banner "జనగణన 2027 - ప్రశ్న 14" and the hook's words "అన్నం · నిద్ర · సంతోషం · రాత్రి". All key text sits inside the centre
3:4 area (y 240-1680), so Instagram's profile-grid crop keeps it.
"""
import argparse
import importlib.util
import io
import sys
from pathlib import Path

import cairosvg
import numpy as np
from PIL import Image, ImageFilter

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
# time in heygen.mp4 -> face centre in the 624x1112 frame
FACES = {"hook": (5.90, (292, 372)), "smile": (58.20, (330, 362))}
TILT = -3.0
CLIPS = REPO / "tmp" / "census" / "3d"


def saffron_light(face):
    """Warm the studio: a soft saffron key from the upper left and a gold glow behind the head."""
    a = np.asarray(face, np.float32)
    hh, ww = a.shape[:2]
    xx = np.linspace(0, 1, ww)[None, :, None]
    yy = np.linspace(0, 1, hh)[:, None, None]
    glow = 0.35 * np.exp(-(((xx - 0.12) / 0.35) ** 2 + ((yy - 0.12) / 0.2) ** 2))
    tint = np.array([1.08, 0.98, 0.86], np.float32)
    out = a * tint + np.array([255, 150, 50], np.float32) * glow
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def last_frame(name):
    frames = sorted((CLIPS / name).glob("f_*.png"))
    return Image.open(frames[-1]).convert("RGB")


def background(face, centre):
    z = W / 520
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=120, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, max(0, cy - 600)
    canvas = Image.new("RGB", (W, H), (8, 6, 16))
    crop = big.crop((max(0, x0), y0, max(0, x0) + W, y0 + H))
    canvas.paste(crop, (max(0, -x0), 0))
    canvas = saffron_light(canvas)
    low = Image.new("RGB", (W, H), (6, 4, 4))
    low.paste(last_frame("diyas").resize((W, int(W * 1280 / 720)), Image.LANCZOS), (0, 560))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 118) * 3.2))))
    out = Image.composite(low, canvas, shade)
    dark = Image.new("RGB", (W, H), (0, 0, 0))
    vign = Image.linear_gradient("L").resize((W, H)).point(lambda v: int(max(0, min(150, (v - 120) * 1.6))))
    return Image.composite(dark, out, vign)


def tablet_card(width=380):
    """The tablet's Q14 from the reel's 3D shot, cropped to the screen, as a tilted photo card."""
    im = last_frame("tablet")
    im = im.crop((30, 100, 560, 830)).resize((width, int(width * 730 / 530)), Image.LANCZOS)
    card = Image.new("RGBA", (im.width + 16, im.height + 16), (250, 248, 240, 255))
    card.paste(im, (8, 8))
    return g.soft_shadow(card, 16, 0.7, 12)


def sticker(name, size):
    png = cairosvg.svg2png(url=str(HERE / "assets" / "icons" / f"{name}.svg"), output_width=size, output_height=size)
    return g.soft_shadow(Image.open(io.BytesIO(png)).convert("RGBA"), 10, 0.6, 8)


def make(face_name="hook"):
    t, centre = FACES[face_name]
    im = background(sm.grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    im.alpha_composite(sm.logo_badge(300), (40, 262))
    paste_rot(im, tablet_card(250), 920, 770, 7)
    paste_rot(im, sticker("speech-balloon", 140), 125, 905, -10)
    l1 = hot_text("మీరు మాట్లాడేది", font(TE, 104), (255, 255, 255), (240, 232, 220), 10, (0, 0, 0), 16)
    paste_rot(im, l1, 540, 930, -TILT)
    size = 230
    while size > 120 and font(TE, size).getlength("సంస్కృతం") > 900:
        size -= 4
    big = hot_text("సంస్కృతం", font(TE, size), (255, 226, 140), (255, 150, 40), 14, (255, 120, 20), 28)
    paste_rot(im, big, 540, 1115, -TILT)
    l3 = hot_text("అని తెలుసా?", font(TE, 124), (255, 255, 255), (240, 232, 220), 12, (0, 0, 0), 18)
    paste_rot(im, l3, 540, 1300, -TILT)
    paste_rot(im, banner("జనగణన 2027 - ప్రశ్న 14", 58), 540, 1460, -TILT)
    words = g.surface_to_pil(h.chip("అన్నం · నిద్ర · సంతోషం · రాత్రి", 50, (255, 196, 90)))
    im.alpha_composite(words, (int(540 - words.width / 2), int(1600 - words.height / 2)))
    out = HERE / ("thumbnail.png" if face_name == "hook" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="hook", choices=sorted(FACES))
    print(make(ap.parse_args().face))
