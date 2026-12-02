#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the Sanchar Saathi reel.

  python3 videos/sanchar-saathi/make_thumbnail.py [--face shock|excited]

Reads the HeyGen render from sources/ and the logo from brand/; writes thumbnail.jpg next to this file.
Key text sits inside the centre 3:4 area, so Instagram's profile-grid crop keeps it.
The app name stays off the thumbnail on purpose (the video reveals it).
"""
import argparse
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FONTS = REPO / "fonts"
TELUGU = FONTS / "NotoSansTelugu-Bold.ttf"
BLACK = FONTS / "InterDisplay-Black.otf"
W, H = 1080, 1920
YELLOW, RED, WHITE, INK = (255, 210, 63), (230, 40, 45), (255, 255, 255), (8, 10, 20)
GOLD = (222, 178, 74)
FACE_FRAMES = {"shock": 283, "excited": 293}   # frame numbers in heygen.mp4
FACE_CENTER = (285, 250)                      # face centre in the 624×1112 HeyGen frame


def grab(video, frame):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"select=eq(n\\,{frame})",
                          "-vsync", "0", "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                         capture_output=True, check=True).stdout
    return Image.open(BytesIO(out)).convert("RGB")


def font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def fit_font(d, text, path, size, max_w):
    while size > 40 and d.textlength(text, font=font(path, size)) > max_w:
        size -= 4
    return font(path, size)


def background(face):
    z = 2.3
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(FACE_CENTER[0] * z), int(FACE_CENTER[1] * z)
    x0, y0 = cx - W // 2, cy - 560
    canvas = Image.new("RGB", (W, H), (6, 12, 34))
    pad_top = max(0, -y0)
    top = big.crop((0, 0, big.width, 1)).resize((big.width, pad_top + 2))
    canvas.paste(top.crop((x0, 0, x0 + W, top.height)), (0, 0))
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - pad_top)), (0, pad_top))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, int((v - 95) * 1.6)))
    return Image.composite(Image.new("RGB", (W, H), INK), canvas, shade)


def sim_badge(size=250):
    """A SIM card with a red question mark, slightly tilted."""
    ss = 3
    s = size * ss
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w, h = int(s * 0.62), int(s * 0.80)
    x0, y0 = (s - w) // 2, (s - h) // 2
    cut = int(w * 0.28)
    card = [(x0, y0), (x0 + w - cut, y0), (x0 + w, y0 + cut), (x0 + w, y0 + h), (x0, y0 + h)]
    d.polygon(card, fill=WHITE, outline=INK)
    d.line(card + [card[0]], fill=INK, width=8 * ss)
    cw, ch = int(w * 0.46), int(h * 0.30)
    cx0, cy0 = x0 + (w - cw) // 2, y0 + int(h * 0.42)
    d.rounded_rectangle([cx0, cy0, cx0 + cw, cy0 + ch], radius=10 * ss, fill=GOLD, outline=(150, 112, 30),
                        width=3 * ss)
    for k in (1, 2):
        yy = cy0 + ch * k // 3
        d.line([(cx0, yy), (cx0 + cw, yy)], fill=(150, 112, 30), width=3 * ss)
    d.line([(cx0 + cw // 2, cy0), (cx0 + cw // 2, cy0 + ch)], fill=(150, 112, 30), width=3 * ss)
    r = int(s * 0.21)
    qx, qy = x0 + w - r // 3, y0 + r // 3
    d.ellipse([qx - r, qy - r, qx + r, qy + r], fill=RED, outline=WHITE, width=6 * ss)
    d.text((qx, qy + 4 * ss), "?", font=font(BLACK, int(r * 1.45)), fill=WHITE, anchor="mm")
    im = im.resize((size, size), Image.LANCZOS)
    return im.rotate(-12, resample=Image.BICUBIC, expand=True)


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


def pill(d, cx, y, text, f, fg, bg, pad=(36, 14), radius=44):
    bb = d.textbbox((0, 0), text, font=f)
    w, h = bb[2] - bb[0] + 2 * pad[0], bb[3] - bb[1] + 2 * pad[1]
    d.rounded_rectangle([cx - w // 2, y, cx + w // 2, y + h], radius=radius, fill=bg)
    d.text((cx, y + h // 2), text, font=f, fill=fg, anchor="mm")
    return y + h


def make(face_name="shock"):
    face = grab(HERE / "sources" / "heygen.mp4", FACE_FRAMES[face_name])
    im = background(face)
    d = ImageDraw.Draw(im)

    badge = sim_badge(270)
    im.paste(badge, (W - badge.width - 20, 300), badge)
    lb = logo_badge(300)
    im.paste(lb, (40, 262), lb)

    y = 930
    y = pill(d, W // 2, y, "ఫోన్ పోయినా తిరిగి వస్తుంది!", font(TELUGU, 52), WHITE, RED) + 18
    f1 = fit_font(d, "మీ పేరు మీద", TELUGU, 128, 960)
    d.text((W // 2, y), "మీ పేరు మీద", font=f1, fill=WHITE, anchor="mt", stroke_width=6, stroke_fill=INK)
    bb = d.textbbox((W // 2, y), "మీ పేరు మీద", font=f1, anchor="mt", stroke_width=6)
    f2 = fit_font(d, "ఎన్ని సిమ్‌లు?", TELUGU, 190, 1000)
    y2 = bb[3] - 4
    d.text((W // 2, y2), "ఎన్ని సిమ్‌లు?", font=f2, fill=YELLOW, anchor="mt", stroke_width=9, stroke_fill=INK)
    bb = d.textbbox((W // 2, y2), "ఎన్ని సిమ్‌లు?", font=f2, anchor="mt", stroke_width=9)
    pill(d, W // 2, bb[3] + 18, "గవర్నమెంట్ ఫ్రీ యాప్‌తో చెక్ చేయండి!", font(TELUGU, 50), INK, WHITE,
         pad=(40, 16), radius=60)

    out = HERE / ("thumbnail.jpg" if face_name == "shock" else f"thumbnail_{face_name}.jpg")
    im.save(out, quality=92)
    print("wrote", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", choices=sorted(FACE_FRAMES), default="shock")
    make(ap.parse_args().face)
