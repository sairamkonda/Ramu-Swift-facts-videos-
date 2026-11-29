#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the JioSphere reel.

  python3 videos/jiosphere-browser/make_thumbnail.py [--face wow|laugh]

Reads the HeyGen render and screen recording from sources/, writes thumbnail.jpg next to this file.
Key text sits inside the centre 3:4 area, so Instagram's profile-grid crop keeps it.
"""
import argparse
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = HERE.parents[1] / "fonts"
BLACK = FONTS / "InterDisplay-Black.otf"
BOLD = FONTS / "Inter-ExtraBold.otf"
TELUGU = FONTS / "NotoSansTelugu-Bold.ttf"
W, H = 1080, 1920
YELLOW, RED, TEAL, WHITE, INK = (255, 210, 63), (230, 40, 45), (0, 178, 169), (255, 255, 255), (8, 10, 20)
FACE_FRAMES = {"wow": 1575, "laugh": 1560}  # frame numbers in heygen.mp4


def grab(video, frame=None, t=None):
    args = ["ffmpeg", "-v", "error"]
    if t is not None:
        args += ["-ss", str(t)]
    args += ["-i", str(video)]
    if frame is not None:
        args += ["-vf", f"select=eq(n\\,{frame})", "-vsync", "0"]
    args += ["-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"]
    out = subprocess.run(args, capture_output=True, check=True).stdout
    from io import BytesIO
    return Image.open(BytesIO(out)).convert("RGB")


def font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def text_center(d, y, s, f, fill, stroke=0, stroke_fill=INK, x=W // 2):
    d.text((x, y), s, font=f, fill=fill, anchor="mt", stroke_width=stroke, stroke_fill=stroke_fill)
    return d.textbbox((x, y), s, font=f, anchor="mt", stroke_width=stroke)


def background(face):
    # Zoom the avatar so the face is big, sitting in the upper part of the frame.
    z = 2.25
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    face_cx, face_cy = int(312 * z), int(225 * z)  # face centre in the HeyGen frame
    x0, y0 = face_cx - W // 2, face_cy - 560
    canvas = Image.new("RGB", (W, H), (6, 12, 34))
    # extend the studio background upward with the frame's own top-row colour
    top = big.crop((0, 0, big.width, 1)).resize((big.width, max(0, -y0) + 2))
    canvas.paste(top.crop((x0, 0, x0 + W, top.height)), (0, 0))
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - max(0, -y0))), (0, max(0, -y0)))
    # darken the lower half so the headline reads on any phone
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, int((v - 95) * 1.6)))
    canvas = Image.composite(Image.new("RGB", (W, H), INK), canvas, shade)
    return canvas


def no_ads_badge(size=230):
    ss = 3
    im = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = size * ss // 2
    d.ellipse([6 * ss, 6 * ss, 2 * r - 6 * ss, 2 * r - 6 * ss], fill=WHITE, outline=RED, width=22 * ss)
    f = font(BLACK, int(size * 0.36) * ss)
    d.text((r, r), "AD", font=f, fill=INK, anchor="mm")
    off = int(r * 0.62)
    d.line([(r - off, r - off), (r + off, r + off)], fill=RED, width=22 * ss)
    im = im.resize((size, size), Image.LANCZOS)
    return im.rotate(-10, resample=Image.BICUBIC, expand=True)


def app_icon(rec1, size=120):
    frame = grab(rec1, t=0.05)
    icon = frame.crop((346, 1006, 733, 1393)).resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, size - 1, size - 1], fill=255)
    out = Image.new("RGBA", (size, size))
    out.paste(icon, (0, 0), mask)
    return out


def logo_badge(width=300):
    """Crisp channel badge cut from the full-size logo (navy card, rounded, thin border)."""
    logo = Image.open(HERE.parents[1] / "brand" / "the-ramu-swift-facts-logo.webp").convert("RGB")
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


def pill(d, cx, y, text, f, fg, bg, pad=(34, 16), radius=40):
    bb = d.textbbox((0, 0), text, font=f)
    w, h = bb[2] - bb[0] + 2 * pad[0], bb[3] - bb[1] + 2 * pad[1]
    d.rounded_rectangle([cx - w // 2, y, cx + w // 2, y + h], radius=radius, fill=bg)
    d.text((cx, y + h // 2), text, font=f, fill=fg, anchor="mm")
    return y + h


def make(face_name="wow"):
    src = HERE / "sources"
    face = grab(src / "heygen.mp4", frame=FACE_FRAMES[face_name])
    im = background(face)
    d = ImageDraw.Draw(im)

    badge = no_ads_badge()
    im.paste(badge, (W - badge.width - 40, 300), badge)

    y = 935
    y = pill(d, W // 2, y, "యాడ్స్ లేవు!  మ్యూజిక్ ఆగదు!", font(TELUGU, 50), WHITE, RED, pad=(36, 14)) + 26
    bb = text_center(d, y, "YouTube Premium", font(BLACK, 112), WHITE, stroke=6)
    bb = text_center(d, bb[3] + 6, "FEATURES", font(BLACK, 112), WHITE, stroke=6)
    bb = text_center(d, bb[3] + 2, "FREE?", font(BLACK, 285), YELLOW, stroke=10)

    # app line: real JioSphere icon + name
    icon = app_icon(src / "rec1.mp4")
    f = font(BOLD, 62)
    label = "JioSphere Browser"
    tw = d.textlength(label, font=f)
    total = icon.width + 22 + tw
    x = int((W - total) / 2)
    y = bb[3] + 24
    d.rounded_rectangle([x - 26, y - 14, x + total + 30, y + icon.height + 14], radius=80, fill=(255, 255, 255))
    im.paste(icon, (x, y), icon)
    d.text((x + icon.width + 22, y + icon.height // 2), label, font=f, fill=INK, anchor="lm")

    # channel badge, top-left, inside the 3:4 safe area
    lb = logo_badge(300)
    im.paste(lb, (40, 262), lb)

    out = HERE / ("thumbnail.jpg" if face_name == "wow" else f"thumbnail_{face_name}.jpg")
    im.save(out, quality=92)
    print("wrote", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", choices=sorted(FACE_FRAMES), default="wow")
    make(ap.parse_args().face)
