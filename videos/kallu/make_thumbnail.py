#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the kallu reel.

  python3 videos/kallu/make_thumbnail.py [--face wow|smile]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (wow) or thumbnail_smile.png
next to this file. The face on top (warm amber light and palm silhouettes in the blue backdrop, like the reel), then
the reel's own art below: a dawn palm grove with the tapper climbing to his pot. Headline "కల్లుకు కూడా /
క్యాలెండర్!" (the doc's thumbnail text) and a pill with the three names. All key text sits inside the centre 3:4 area (y 240-1680), so
Instagram's profile-grid crop keeps it.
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
sys.path.insert(0, str(HERE))
import gfx as g  # noqa: E402
import cine as cn  # noqa: E402
import kit as k  # noqa: E402

_spec = importlib.util.spec_from_file_location("sm_thumb", REPO / "videos" / "supermoon" / "make_thumbnail.py")
sm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sm)

W, H = 1080, 1920
HEAD = REPO / "fonts" / "Ramabhadra-Regular.ttf"
# time in heygen.mp4 -> face centre in the 612x1088 frame
FACES = {"wow": (0.05, (300, 250)), "smile": (78.47, (296, 250))}


def art():
    """The lower half: a golden dawn grove, a tall palmyra with its pot and the tapper on the way up."""
    s, c = g.new_surface(W, H)
    k.sky(c, "dawn", 0.0, 1800, (300, 1700, 80), 0.0)
    cn.add_blit(c, cn.halo(620, (255, 160, 80)), 300, 1700, 1.0, 0.55)
    k.palm_row(c, 0.0, 1820, ((40, 380, 21), (180, 300, 22), (330, 430, 23), (480, 330, 24), (650, 390, 25),
                              (800, 300, 26), (940, 410, 27), (1080, 340, 28)), True, 0.0, 1.0, 0.85)
    spr = k.palmyra_sprite(1250, 41, True, None, 0.0, 0.0, True)
    g.blit(c, spr, 880, 2040 - spr.get_height() / 2)
    k.tapper(c, 880 - 20, 1560, 200, 0.3, True, 1, trunk_w=40)
    k.ground(c, 1850, (12, 8, 6))
    return g.surface_to_pil(s).convert("RGB")


def warm_light(face):
    """Amber light and faint palm silhouettes in the blue HeyGen backdrop only, as in the reel."""
    a = np.asarray(face, np.float32)
    blue = np.clip((a[..., 2] - np.maximum(a[..., 0], a[..., 1]) - 14) / 30, 0, 1)
    blue = np.asarray(Image.fromarray((blue * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)),
                      np.float32) / 255
    s, c = g.new_surface(face.width, face.height)
    for x, hh, seed in ((60, 1100, 91), (1010, 1200, 92), (200, 760, 93), (900, 820, 94)):
        spr = k.palmyra_sprite(hh, seed, True)
        g.blit(c, spr, x, 1500 - spr.get_height() / 2)
    sil = np.asarray(g.surface_to_pil(s), np.float32)[..., 3:4] / 255
    yy = np.linspace(0, 1, face.height)[:, None, None]
    warm = np.array([255, 140, 56], np.float32)[None, None, :] * (0.25 + 0.45 * yy) * (1 - sil) * 0.55
    out = a * (1 - 0.35 * blue[..., None]) + warm * blue[..., None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def background(face, centre):
    z = W / 500
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 600
    canvas = Image.new("RGB", (W, H), (10, 8, 12))
    pad_top = max(0, -y0)
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - pad_top)), (0, pad_top))
    canvas = warm_light(canvas)
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 125) * 2.8))))
    return Image.composite(art(), canvas, shade)


def make(face_name="wow"):
    t, centre = FACES[face_name]
    im = background(sm.grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    im.alpha_composite(sm.logo_badge(300), (40, 262))
    d = ImageDraw.Draw(im)
    l1, l2 = "కల్లుకు కూడా", "క్యాలెండర్!"
    f1 = sm.fit_font(d, l1, HEAD, 150, 960)
    f2 = sm.fit_font(d, l2, HEAD, 176, 960)
    rgb = im.convert("RGB")
    b1 = sm.gold_text(rgb, (W // 2, 990), l1, f1, 10, (255, 255, 255), (236, 228, 214))
    sm.gold_text(rgb, (W // 2, b1[3] + 6), l2, f2, 10, (255, 214, 120), (255, 150, 50))
    im = rgb.convert("RGBA")
    pl = g.surface_to_pil(g.pill((("పొద్దాడు · పరుపు · పండు తాడు", (30, 16, 8)),), 54, fill=(255, 200, 90),
                                 border=None, padx=40, pady=18))
    bb = pl.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()
    im.alpha_composite(pl, (W // 2 - (bb[0] + bb[2]) // 2, 1390 - bb[1]))
    out = HERE / ("thumbnail.png" if face_name == "wow" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="wow", choices=sorted(FACES))
    print(make(ap.parse_args().face))
