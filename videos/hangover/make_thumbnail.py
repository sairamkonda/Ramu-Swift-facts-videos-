#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the hangover reel.

  python3 videos/hangover/make_thumbnail.py [--face shock|smile]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (questioning "నిజమా?" face) or
thumbnail_smile.png (knowing smile) next to this file. The face on top, then the reel's own art below: the
morning-after sky over the city, the throbbing head and a crossed-out water drop. Headline "హ్యాంగోవర్ కి / నీళ్లు
కాదు కారణం!" (the doc's thumbnail text) and a pill with the hook's question. No drinks anywhere. All key text sits
inside the centre 3:4 area (y 240-1680), so Instagram's profile-grid crop keeps it.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "videos" / "supermoon"))
sys.path.insert(0, str(HERE))
import gfx as g  # noqa: E402
import hkit as h  # noqa: E402

_spec = importlib.util.spec_from_file_location("sm_thumb", REPO / "videos" / "supermoon" / "make_thumbnail.py")
sm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sm)

W, H = 1080, 1920
HEAD = REPO / "fonts" / "Ramabhadra-Regular.ttf"
# time in heygen.mp4 -> face centre in the 534x952 frame
FACES = {"shock": (1.20, (236, 255)), "smile": (39.50, (236, 255))}


def art():
    """The lower part: morning-after sky and skyline, the throbbing head, a crossed-out water drop."""
    s, c = g.new_surface(W, H)
    h.sky_night_to_morning(c, 0.55, 0.0)
    h.city_skyline(c, 1880, (6, 6, 16), 1.0, 3, 0.4, 0.0)
    h.throbbing_head(c, 290, 1600, 470, 0.25, 1.0)
    g.blit(c, h.icon("collision", 190), 170, 1390, 1.0, 1.0, -0.2)
    g.blit(c, h.icon("droplet", 230), 860, 1610)
    g.draw_cross(c, 860, 1620, 130, h.RED, 1.0, 22)
    return g.surface_to_pil(s).convert("RGB")


def background(face, centre):
    z = W / 440
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 640
    canvas = Image.new("RGB", (W, H), (6, 8, 18))
    pad_top = max(0, -y0)
    crop = big.crop((max(0, x0), max(0, y0), max(0, x0) + W, max(0, y0) + H - pad_top))
    canvas.paste(crop, (max(0, -x0), pad_top))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 135) * 3.0))))
    return Image.composite(art(), canvas, shade)


def make(face_name="shock"):
    t, centre = FACES[face_name]
    im = background(sm.grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    im.alpha_composite(sm.logo_badge(300), (40, 262))
    d = ImageDraw.Draw(im)
    l1, l2 = "హ్యాంగోవర్ కి", "నీళ్లు కాదు కారణం!"
    f1 = sm.fit_font(d, l1, HEAD, 150, 960)
    f2 = sm.fit_font(d, l2, HEAD, 150, 1000)
    rgb = im.convert("RGB")
    b1 = sm.gold_text(rgb, (W // 2, 930), l1, f1, 10, (255, 255, 255), (230, 236, 250))
    sm.gold_text(rgb, (W // 2, b1[3] + 6), l2, f2, 10, (255, 220, 120), (255, 120, 80))
    im = rgb.convert("RGBA")
    pl = g.surface_to_pil(g.pill((("ఒక్క పెగ్ విరుగుడా?", (10, 12, 30)),), 56, fill=(90, 210, 255),
                                 border=None, padx=44, pady=18))
    bb = pl.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()
    im.alpha_composite(pl, (W // 2 - (bb[0] + bb[2]) // 2, 1340 - bb[1]))
    out = HERE / ("thumbnail.png" if face_name == "shock" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="shock", choices=sorted(FACES))
    print(make(ap.parse_args().face))
