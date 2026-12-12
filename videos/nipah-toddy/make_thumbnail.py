#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the Nipah + toddy reel.

  python3 videos/nipah-toddy/make_thumbnail.py [--face curious|surprised]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (curious) or
thumbnail_surprised.png next to this file. Same layout as the 22K gold-check cover: the face on top, a drawn clay
కల్లు pot ("2000 ఏళ్లు") and a bat ("5 కోట్ల ఏళ్లు") side by side, then the question. All key text sits inside the
centre 3:4 area (y 240-1680), so Instagram's profile-grid crop keeps it. No skulls, DANGER text or hospital photos.
"""
import argparse
import subprocess
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gfx as g  # noqa: E402

REPO = HERE.parents[1]
FONTS = REPO / "fonts"
HEAD = FONTS / "Ramabhadra-Regular.ttf"
TELUGU = FONTS / "NotoSansTelugu-Bold.ttf"
W, H = 1080, 1920
WHITE, INK, AMBER, TEAL = (255, 255, 255), (8, 10, 20), (255, 176, 60), (46, 222, 160)
# time in avatar.mp4 -> face centre in the 550x978 frame
FACES = {"curious": (7.10, (300, 272)), "surprised": (92.60, (292, 262))}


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


def background(face, centre):
    z = W / 370   # a 370 px wide slice of the 550 px frame fills the cover: the face fills the top half
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 540
    canvas = Image.new("RGB", (W, H), (6, 12, 34))
    pad_top = max(0, -y0)
    top = big.crop((0, 0, big.width, 1)).resize((big.width, pad_top + 2))
    canvas.paste(top.crop((x0, 0, x0 + W, top.height)), (0, 0))
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - pad_top)), (0, pad_top))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 100) * 2.4))))
    return Image.composite(Image.new("RGB", (W, H), INK), canvas, shade)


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


def sprite(surf):
    return g.surface_to_pil(surf).convert("RGBA")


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


def paste_c(im, spr, cx, cy):
    im.alpha_composite(spr, (int(cx - spr.width / 2), int(cy - spr.height / 2)))


def side(im, cx, art, label, sub, col):
    """One half of the comparison: the drawing, a big number line and a small caption under it."""
    d = ImageDraw.Draw(im)
    paste_c(im, with_shadow(art), cx, 1095)
    f = fit_font(d, label, HEAD, 84, 440)
    d.text((cx, 1250), label, font=f, fill=WHITE, anchor="mt", stroke_width=6, stroke_fill=INK)
    d.text((cx, 1352), sub, font=font(TELUGU, 40), fill=col, anchor="mt", stroke_width=4, stroke_fill=INK)


def make(face_name="curious"):
    t, centre = FACES[face_name]
    im = background(grab(HERE / "sources" / "avatar.mp4", t), centre).convert("RGBA")

    lb = logo_badge(300)
    im.alpha_composite(lb, (40, 262))

    d = ImageDraw.Draw(im)
    pill(d, W // 2, 850, "Nipah  +  కల్లు", font(HEAD, 60), INK, AMBER, pad=(48, 12))

    side(im, 290, sprite(g.pot_sprite(230, 0.9)), "2000 ఏళ్లు", "కల్లు తాగుతున్నాం", AMBER)
    side(im, 790, sprite(g.icon("bat", 270)), "5 కోట్ల ఏళ్లు", "గబ్బిలాలు ఉన్నాయి", TEAL)

    d = ImageDraw.Draw(im)
    head = "ఇప్పుడే ఎందుకు?"
    f2 = fit_font(d, head, HEAD, 170, 820)
    bb = gold_text(im, (W // 2 - 70, 1430), head, f2, 10)
    think = with_shadow(sprite(g.icon("thinking-face", 150)), blur=10, alpha=0.5, off=(0, 8))
    im.alpha_composite(think, (bb[2] - 20, (bb[1] + bb[3]) // 2 - think.height // 2))

    out = HERE / ("thumbnail.png" if face_name == "curious" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out)
    print("wrote", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", choices=sorted(FACES), default="curious")
    make(ap.parse_args().face)
