#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the Geminids reel.

  python3 videos/geminids/make_thumbnail.py [--face wow|smile|shock|shout|grin|laugh|neutral|calm]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (wow) or thumbnail_smile.png
next to this file. Same build as the Nipah cover: the face on top (the HeyGen backdrop is already night blue), then a
night sky with one big glowing meteor and a horizon, "Dec 14 రాత్రి" in gold, a "మిస్ అవ్వకండి!" pill and a small
"Geminids" tag. All key text sits inside the centre 3:4 area (y 240-1680), so Instagram's profile-grid crop keeps it.
"""
import argparse
import math
import subprocess
import sys
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gfx as g  # noqa: E402

REPO = HERE.parents[1]
FONTS = REPO / "fonts"
HEAD = FONTS / "Ramabhadra-Regular.ttf"
TELUGU = FONTS / "NotoSansTelugu-Bold.ttf"
INTER = FONTS / "InterDisplay-Black.otf"
W, H = 1080, 1920
WHITE, INK, GOLD, CORAL, ICE = (255, 255, 255), (6, 8, 22), (255, 200, 60), (255, 96, 80), (140, 210, 255)
# time in avatar.mp4 -> face centre in the 538x956 frame
FACES = {"wow": (100.00, (232, 232)), "smile": (51.50, (250, 222)),
         "shock": (35.65, (236, 240)), "shout": (84.70, (229, 241)), "grin": (2.40, (250, 246)),
         "laugh": (104.40, (234, 241)), "neutral": (0.00, (250, 246)), "calm": (61.30, (239, 241))}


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


def sky(seed=4):
    """Night sky for the lower half: gradient, stars, a horizon of trees and huts."""
    im = Image.new("RGB", (W, H), (0, 0, 0))
    grad = np.linspace(0, 1, H)[:, None]
    top, bot = np.array([4, 8, 26]), np.array([18, 22, 56])
    arr = (top + (bot - top) * grad[..., None]).repeat(W, axis=1).astype(np.uint8)
    im = Image.fromarray(arr.reshape(H, W, 3), "RGB")
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    for _ in range(260):
        x, y = rng.uniform(0, W), rng.uniform(700, 1800)
        r = rng.choice([1, 1, 2, 2, 3])
        a = int(rng.uniform(120, 255))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(a, a, min(255, a + 20)))
    land = g.surface_to_pil(g_land(W, 260))
    im.paste(land, (0, 1660), land)
    return im


def g_land(w, h):
    sys.path.insert(0, str(HERE))
    import render
    return render.land_sprite(w, h, 3)


def background(face, centre):
    z = W / 390
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 560
    canvas = Image.new("RGB", (W, H), (6, 12, 34))
    pad_top = max(0, -y0)
    top = big.crop((0, 0, big.width, 1)).resize((big.width, pad_top + 2))
    canvas.paste(top.crop((x0, 0, x0 + W, top.height)), (0, 0))
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - pad_top)), (0, pad_top))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 96) * 2.6))))
    return Image.composite(sky(), canvas, shade)


def meteor_layer(x0, y0, x1, y1, width=26):
    """One big streak: a soft glow, a tapered tail and a white-hot head at (x1, y1)."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ss = 2
    big = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    n = 90
    for k in range(n):
        u = k / n
        x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        r = (2 + width * u ** 1.6) * ss / 2
        col = (int(150 + 105 * u), int(200 + 50 * u), 255, int(255 * u ** 1.3))
        d.ellipse([x * ss - r, y * ss - r, x * ss + r, y * ss + r], fill=col)
    lay = big.resize((W, H), Image.LANCZOS)
    glow = lay.filter(ImageFilter.GaussianBlur(22))
    out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(glow)
    out.alpha_composite(lay)
    hd = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(hd).ellipse([x1 - 60, y1 - 60, x1 + 60, y1 + 60], fill=(220, 236, 255, 255))
    out.alpha_composite(hd.filter(ImageFilter.GaussianBlur(28)))
    ImageDraw.Draw(out).ellipse([x1 - 15, y1 - 15, x1 + 15, y1 + 15], fill=(255, 255, 255, 255))
    return out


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


def pill(d, cx, y, text, f, fg, bg, pad=(36, 14), radius=44, outline=None):
    bb = d.textbbox((0, 0), text, font=f)
    w, h = bb[2] - bb[0] + 2 * pad[0], bb[3] - bb[1] + 2 * pad[1]
    d.rounded_rectangle([cx - w // 2, y, cx + w // 2, y + h], radius=radius, fill=bg, outline=outline,
                        width=4 if outline else 0)
    d.text((cx, y + h // 2), text, font=f, fill=fg, anchor="mm")
    return y + h


def gold_text(im, xy, text, f, stroke):
    """Text filled with a vertical gold gradient, dark outline and soft shadow; returns its bbox."""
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
    fill = Image.composite(Image.new("RGB", (W, h), (236, 158, 20)), Image.new("RGB", (W, h), (255, 236, 150)),
                           grad)
    layer = Image.new("RGB", im.size)
    layer.paste(fill, (0, bb[1]))
    im.paste(layer, (0, 0), mask)
    return bb


def with_shadow(im, blur=14, alpha=0.6, off=(0, 12)):
    pad = blur * 3
    out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    a = Image.new("L", out.size, 0)
    a.paste(im.getchannel("A"), (pad + off[0], pad + off[1]))
    sh.putalpha(a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha)))
    out.alpha_composite(sh)
    out.alpha_composite(im, (pad, pad))
    return out


def make(face_name="wow"):
    t, centre = FACES[face_name]
    im = background(grab(HERE / "sources" / "avatar.mp4", t), centre).convert("RGBA")
    # small meteors behind, one big one across the middle
    for (a, b, c_, d_), w in (((80, 1010, 300, 1120), 8), ((760, 1500, 930, 1590), 7), ((120, 1580, 260, 1650), 6)):
        im.alpha_composite(meteor_layer(a, b, c_, d_, w))
    im.alpha_composite(meteor_layer(1080, 820, 700, 1040, 30))

    im.alpha_composite(logo_badge(300), (40, 262))
    d = ImageDraw.Draw(im)
    pill(d, W // 2, 1010, "Geminids meteor shower", font(INTER, 40), INK, (140, 210, 255), pad=(30, 12))

    head = "Dec 14 రాత్రి"
    f2 = fit_font(d, head, HEAD, 190, 820)
    bb = gold_text(im, (W // 2 - 80, 1120), head, f2, 10)
    star = with_shadow(g.surface_to_pil(g.icon("shooting-star", 150)).convert("RGBA"), blur=10, alpha=0.5)
    im.alpha_composite(star, (bb[2] - 8, (bb[1] + bb[3]) // 2 - star.height // 2))

    d = ImageDraw.Draw(im)
    pill(d, W // 2, 1400, "మిస్ అవ్వకండి!", font(HEAD, 92), WHITE, CORAL, pad=(56, 18), radius=60)

    out = HERE / ("thumbnail.png" if face_name == "wow" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out)
    print("wrote", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", choices=sorted(FACES), default="wow")
    make(ap.parse_args().face)
