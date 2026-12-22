#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the AI wedding reel.

  python3 videos/ai-wedding/make_thumbnail.py [--face shock|smile]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (shock) or thumbnail_smile.png
next to this file. The face on top (cyan circuit light added to the blue backdrop, like the reel), then the reel's
own art below: the glowing bot couple under the marigold mandap, greyed out and crossed in red with a "NOT REAL"
stamp. Headline "AI పెళ్లి నిజం కాదు! / అసలు షాక్ వేరే!" and an "OpenAI · EIM1 · డిసెంబర్ 17-19" pill. All key text
sits inside the centre 3:4 area (y 240-1680), so Instagram's profile-grid crop keeps it.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import cairocffi as cairo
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
GOLD = (255, 206, 120)
# time in heygen.mp4 -> face centre in the 558x992 frame
FACES = {"shock": (97.9, (262, 228)), "smile": (101.9, (262, 226))}


def art():
    """The lower half: the wedding set, greyed out and crossed."""
    s, c = g.new_surface(W, H)
    k.warm_bg(c, 0.0)
    cn.add_blit(c, cn.halo(560, (255, 150, 70)), 540, 1420, 1.0, 0.4)
    g.blit(c, k.mandap_sprite(780), 540, 1500)
    g.blit(c, k.bot_body_sprite(185, k.GOLD, "red", "happy"), 430, 1640)
    g.blit(c, k.bot_body_sprite(185, k.GOLD, "cream", "happy"), 680, 1640)
    k.string_lights(c, 0.3, 1120, 40, n=1)
    a = np.asarray(g.surface_to_pil(s).convert("RGB"), np.float32)
    lum = a @ np.array([0.3, 0.59, 0.11], np.float32)
    grey = np.stack([lum * 1.0, lum * 0.9, lum * 0.85], -1) * 0.85
    a = a * 0.45 + grey * 0.55
    s2 = g.pil_to_surface(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA"))
    c2 = cairo.Context(s2)
    k.big_cross(c2, 540, 1470, 520, 1.0)
    g.blit(c2, k.stamp_sprite("NOT REAL", 112), 540, 1580)
    return g.surface_to_pil(s2).convert("RGB")


def circuit_light(face):
    """Cyan circuit lines in the blue HeyGen backdrop only, as in the reel."""
    a = np.asarray(face, np.float32)
    blue = np.clip((a[..., 2] - np.maximum(a[..., 0], a[..., 1]) - 14) / 30, 0, 1)
    s, c = g.new_surface(face.width, face.height)
    r = np.random.default_rng(12)
    for _ in range(40):
        x, y = r.uniform(0, face.width), r.uniform(0, face.height)
        k.set_c(c, k.CYAN if r.uniform() > 0.3 else k.VIOLET, 0.5)
        c.set_line_width(2.5)
        c.move_to(x, y)
        for _ in range(4):
            if r.uniform() > 0.5:
                x += r.choice([-1, 1]) * r.uniform(40, 180)
            else:
                y += r.choice([-1, 1]) * r.uniform(40, 180)
            c.line_to(x, y)
        c.stroke()
        c.arc(x, y, 6, 0, 6.3)
        c.fill()
    st = np.asarray(g.surface_to_pil(s).convert("RGBA"), np.float32)
    add = st[..., :3] * (st[..., 3:4] / 255) * blue[..., None] * 0.6
    return Image.fromarray(np.clip(a + add, 0, 255).astype(np.uint8))


def background(face, centre):
    z = W / 400
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 500
    canvas = Image.new("RGB", (W, H), (6, 14, 34))
    pad_top = max(0, -y0)
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - pad_top)), (0, pad_top))
    canvas = circuit_light(canvas)
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 110) * 2.8))))
    return Image.composite(art(), canvas, shade)


def make(face_name="shock"):
    t, centre = FACES[face_name]
    im = background(sm.grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    im.alpha_composite(sm.logo_badge(300), (40, 262))
    d = ImageDraw.Draw(im)
    l1, l2 = "AI పెళ్లి నిజం కాదు!", "అసలు షాక్ వేరే!"
    f1 = sm.fit_font(d, l1, HEAD, 136, 960)
    f2 = sm.fit_font(d, l2, HEAD, 150, 960)
    rgb = im.convert("RGB")
    b1 = sm.gold_text(rgb, (W // 2, 880), l1, f1, 10, (255, 255, 255), (222, 228, 246))
    sm.gold_text(rgb, (W // 2, b1[3] + 6), l2, f2, 10, (255, 150, 140), (236, 40, 50))
    im = rgb.convert("RGBA")
    pl = g.surface_to_pil(g.pill((("OpenAI · EIM1 · డిసెంబర్ 17-19", (20, 16, 40)),), 50, fill=GOLD, border=None,
                                 padx=38, pady=16))
    bb = pl.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()
    im.alpha_composite(pl, (W // 2 - (bb[0] + bb[2]) // 2, 1225 - bb[1]))
    out = HERE / ("thumbnail.png" if face_name == "shock" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="shock", choices=sorted(FACES))
    print(make(ap.parse_args().face))
