#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the Supermoon reel.

  python3 videos/supermoon/make_thumbnail.py [--face wow|smile]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (wow) or thumbnail_smile.png
next to this file. The face on top (the HeyGen backdrop is already dark blue, with stars added like in the reel),
then the reel's own art below: the golden Supermoon with the pea sliding in front of it. Gold headline
"బఠానీ గింజతో / చంద్రుడు మాయం!" and a "Supermoon · డిసెంబర్ 23, 24" pill. All key text sits inside the centre 3:4
area (y 240-1680), so Instagram's profile-grid crop keeps it.
"""
import argparse
import subprocess
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "tools"))
import gfx as g  # noqa: E402
import cine as cn  # noqa: E402

FONTS = REPO / "fonts"
HEAD = FONTS / "Ramabhadra-Regular.ttf"
W, H = 1080, 1920
WHITE, INK, GOLD = (255, 255, 255), (6, 8, 22), (255, 206, 120)
# time in heygen.mp4 -> face centre in the 624x1112 frame
FACES = {"wow": (0.90, (272, 286)), "smile": (4.20, (284, 286))}


def grab(video, t):
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    return Image.open(BytesIO(out)).convert("RGB")


def font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def fit_font(d, text, path, size, max_w):
    while size > 40 and d.textlength(text, font=font(path, size)) > max_w:
        size -= 4
    return font(path, size)


def art():
    """The lower half: night sky, the golden Moon, the hand with the pea about to cover it."""
    s, c = g.new_surface(W, H)
    cn.grad_v(c, 0, 0, W, H, [(0, (6, 10, 30)), (0.55, (10, 14, 40)), (0.8, (20, 18, 52)), (1, (8, 6, 18))])
    cn.draw_stars(c, 0.0, 3, a=1.0, twinkle=False)
    mx, my, md = 470, 1540, 660
    cn.draw_moon(c, mx, my, md, warm=0.55, glow=1.0, streak_k=0.5, halo_r=2.1)
    rp = 165                         # the pea sliding in front of the Moon's edge
    px, py = 790, 1470
    pea = Image.fromarray(__import__("scenery").pea_sprite(1024))
    sh = cn.halo(int(rp * 1.6), (0, 0, 0))
    g.blit(c, sh, px + 10, py + 20, 1.0, 0.5)
    g.blit(c, g.pil_to_surface(pea), px, py, 2 * rp / 1024 / 0.94, 1.0)
    return g.surface_to_pil(s).convert("RGB")


def avatar_stars(face):
    """Stars in the blue HeyGen backdrop only (the reel's trick): add light where the pixel is blue."""
    a = np.asarray(face, np.float32)
    blue = np.clip((a[..., 2] - np.maximum(a[..., 0], a[..., 1]) - 14) / 30, 0, 1)
    s, c = g.new_surface(face.width, face.height)
    cn.draw_stars(c, 0.0, 2, a=1.0, twinkle=False)
    st = np.asarray(g.surface_to_pil(s).convert("RGBA"), np.float32)
    add = st[..., :3] * (st[..., 3:4] / 255) * blue[..., None]
    return Image.fromarray(np.clip(a + add, 0, 255).astype(np.uint8))


def background(face, centre):
    z = W / 446
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 520
    canvas = Image.new("RGB", (W, H), (8, 14, 36))
    pad_top = max(0, -y0)
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - pad_top)), (0, pad_top))
    canvas = avatar_stars(canvas)
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 100) * 2.8))))
    return Image.composite(art(), canvas, shade)


def logo_badge(width=300):
    logo = Image.open(REPO / "brand" / "the-ramu-swift-facts-logo.webp").convert("RGB")
    crop = logo.crop((216 - 56, 392 - 44, 819 + 56, 676 + 44))
    h = int(width * crop.height / crop.width)
    crop = crop.resize((width, h), Image.LANCZOS)
    ss = 3
    mask = Image.new("L", (width * ss, h * ss), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, width * ss - 1, h * ss - 1], radius=26 * ss, fill=255)
    mask = mask.resize((width, h), Image.LANCZOS)
    out = Image.new("RGBA", (width, h))
    out.paste(crop, (0, 0), mask)
    border = Image.new("RGBA", (width * ss, h * ss))
    ImageDraw.Draw(border).rounded_rectangle([2 * ss, 2 * ss, width * ss - 3 * ss, h * ss - 3 * ss],
                                             radius=24 * ss, outline=(255, 255, 255, 70), width=3 * ss)
    out.alpha_composite(border.resize((width, h), Image.LANCZOS))
    return out


def gold_text(im, xy, text, f, stroke, top=(255, 238, 160), bottom=(236, 150, 24)):
    """Text filled with a vertical gradient, dark outline and soft shadow; returns its bbox."""
    d = ImageDraw.Draw(im)
    bb = d.textbbox(xy, text, font=f, anchor="mt", stroke_width=stroke)
    h = bb[3] - bb[1]
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).text(xy, text, font=f, anchor="mt", fill=255)
    out = Image.new("L", im.size, 0)
    ImageDraw.Draw(out).text(xy, text, font=f, anchor="mt", fill=255, stroke_width=stroke)
    im.paste(Image.new("RGB", im.size, (0, 0, 0)), (0, 0), out.filter(ImageFilter.GaussianBlur(16)).point(
        lambda v: v * 0.8))
    im.paste(Image.new("RGB", im.size, INK), (0, 0), out)
    grad = Image.linear_gradient("L").resize((W, h))
    fill = Image.composite(Image.new("RGB", (W, h), bottom), Image.new("RGB", (W, h), top), grad)
    layer = Image.new("RGB", im.size)
    layer.paste(fill, (0, bb[1]))
    im.paste(layer, (0, 0), mask)
    return bb


def make(face_name="wow"):
    t, centre = FACES[face_name]
    im = background(grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    im.alpha_composite(logo_badge(300), (40, 262))
    d = ImageDraw.Draw(im)
    l1, l2 = "బఠానీ గింజతో", "చంద్రుడు మాయం!"
    f1 = fit_font(d, l1, HEAD, 150, 900)
    f2 = fit_font(d, l2, HEAD, 150, 960)
    rgb = im.convert("RGB")
    b1 = gold_text(rgb, (W // 2, 905), l1, f1, 10, (255, 255, 255), (222, 228, 246))
    gold_text(rgb, (W // 2, b1[3] + 6), l2, f2, 10)
    im = rgb.convert("RGBA")
    pl = g.surface_to_pil(g.pill((("Supermoon · డిసెంబర్ 23, 24", (20, 16, 40)),), 52, fill=GOLD, border=None,
                                 padx=38, pady=16))
    bb = pl.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()
    im.alpha_composite(pl, (W // 2 - (bb[0] + bb[2]) // 2, 1250 - bb[1]))
    out = HERE / ("thumbnail.png" if face_name == "wow" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="wow", choices=sorted(FACES))
    print(make(ap.parse_args().face))
