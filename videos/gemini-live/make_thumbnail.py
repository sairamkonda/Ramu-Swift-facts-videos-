#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the Gemini Live reel.

  python3 videos/gemini-live/make_thumbnail.py [--face smile|wow|excited]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (smile) or
thumbnail_<face>.png next to this file. Same build as the Nipah and Geminids covers: the face on top (the HeyGen
backdrop is already dark blue), then the reel's night-tech background with a Gemini-style phone, a coral
"ChatGPT Skydive ₹10,000+" pill, the gold headline "మాటతోనే పనులు!" and an "Android లో Gemini" pill. All key text
sits inside the centre 3:4 area (y 240-1680), so Instagram's profile-grid crop keeps it. No OpenAI or Google logos.
"""
import argparse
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
INTER = FONTS / "InterDisplay-Black.otf"
W, H = 1080, 1920
WHITE, INK, GOLD, CORAL, VIOLET = (255, 255, 255), (6, 8, 22), (255, 200, 60), (232, 72, 72), (120, 88, 240)
# time in heygen.mp4 -> face centre in the 546x972 frame
FACES = {"smile": (40.90, (240, 232)), "wow": (19.60, (234, 222)), "excited": (4.10, (238, 222))}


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


def tech():
    """The reel's background for the lower half: navy-violet gradient, glows and a faint dot grid."""
    grad = np.linspace(0, 1, H)[:, None]
    top, bot = np.array([14, 16, 44]), np.array([4, 5, 16])
    arr = (top + (bot - top) * grad[..., None]).repeat(W, axis=1).astype(np.uint8)
    im = Image.fromarray(arr.reshape(H, W, 3), "RGB").convert("RGBA")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(glow)
    d.ellipse([-200, 1000, 700, 1800], fill=(60, 80, 200, 110))
    d.ellipse([500, 1250, 1300, 2000], fill=(130, 70, 200, 100))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(im)
    for y in range(30, H, 54):
        for x in range(27, W, 54):
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 255, 255, 11))
    return im.convert("RGB")


def background(face, centre):
    z = W / 390
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 560
    canvas = Image.new("RGB", (W, H), (8, 14, 36))
    pad_top = max(0, -y0)
    top = big.crop((0, 0, big.width, 1)).resize((big.width, pad_top + 2))
    canvas.paste(top.crop((x0, 0, x0 + W, top.height)), (0, 0))
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - pad_top)), (0, pad_top))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 96) * 2.6))))
    return Image.composite(tech(), canvas, shade)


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
    return (cx - w // 2, y, cx + w // 2, y + h)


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


def phone_sprite(h=420):
    """The reel's drawn Android phone with the Gemini-style sparkle on screen."""
    import render as r
    w = int(h * 0.48)
    s, c = g.new_surface(w + 60, h + 60)
    r.draw_phone(c, (w + 60) / 2, (h + 60) / 2, h, 1.0, r.phone_screen_gemini(0.4, 1.0, True))
    return g.surface_to_pil(s)


def make(face_name="smile"):
    t, centre = FACES[face_name]
    im = background(grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([700, 1380, 1120, 1840], fill=(150, 110, 255, 150))
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(70)))
    ph = with_shadow(phone_sprite(400).rotate(-8, resample=Image.BICUBIC, expand=True), 16, 0.6)
    im.alpha_composite(ph, (W - ph.width + 40, 1330))

    im.alpha_composite(logo_badge(300), (40, 262))
    d = ImageDraw.Draw(im)
    sk = g.surface_to_pil(g.pill((("ChatGPT Skydive = ₹10,000+/నెల", WHITE),), 50, fill=CORAL, border=None,
                                 padx=36, pady=14))
    bb = sk.getchannel("A").point(lambda v: 255 if v > 200 else 0).getbbox()
    px, py = W // 2 - (bb[0] + bb[2]) // 2, 990 - bb[1]
    im.alpha_composite(sk, (px, py))
    box = (px + bb[0], py + bb[1], px + bb[2], py + bb[3])
    scream = with_shadow(g.surface_to_pil(g.icon("face-screaming-in-fear", 96)).convert("RGBA"), 8, 0.5, (0, 6))
    im.alpha_composite(scream, (box[2] - 70, box[1] - 60))

    head = "మాటతోనే పనులు!"
    f2 = fit_font(d, head, HEAD, 176, 940)
    gold_text(im, (W // 2, 1110), head, f2, 10)

    d = ImageDraw.Draw(im)
    box = pill(d, W // 2 - 60, 1420, "మన Android లో Gemini Live", font(HEAD, 56), WHITE, VIOLET, pad=(40, 16),
               radius=52)
    spk = with_shadow(g.surface_to_pil(g.icon("sparkles", 84)).convert("RGBA"), 8, 0.5, (0, 6))
    im.alpha_composite(spk, (box[0] - 74, box[1] - 30))
    out = HERE / ("thumbnail.png" if face_name == "smile" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="smile", choices=sorted(FACES))
    print(make(ap.parse_args().face))
