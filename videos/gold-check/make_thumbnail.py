#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the gold-check reel.

  python3 videos/gold-check/make_thumbnail.py [--face shock|doubt]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.jpg (shock) or
thumbnail_doubt.jpg next to this file. Key text sits inside the centre 3:4 area (y 240-1680), so Instagram's
profile-grid crop keeps it. The website stays off the thumbnail on purpose (the video reveals it at the end).
"""
import argparse
import math
import subprocess
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FONTS = REPO / "fonts"
HEAD = FONTS / "Ramabhadra-Regular.ttf"
TELUGU = FONTS / "NotoSansTelugu-Bold.ttf"
BLACK = FONTS / "InterDisplay-Black.otf"
W, H = 1080, 1920
YELLOW, RED, WHITE, INK = (255, 210, 63), (226, 38, 44), (255, 255, 255), (8, 10, 20)
GOLD_L, GOLD, GOLD_D = (255, 228, 140), (230, 178, 60), (150, 100, 22)
# time in avatar.mp4 -> (face centre in the 624x1112 frame)
FACES = {"shock": (18.56, (263, 327)), "doubt": (1.20, (253, 305))}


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
    z = 2.2
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 600
    canvas = Image.new("RGB", (W, H), (6, 12, 34))
    pad_top = max(0, -y0)
    top = big.crop((0, 0, big.width, 1)).resize((big.width, pad_top + 2))
    canvas.paste(top.crop((x0, 0, x0 + W, top.height)), (0, 0))
    canvas.paste(big.crop((x0, max(0, y0), x0 + W, max(0, y0) + H - pad_top)), (0, pad_top))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 100) * 1.7))))
    return Image.composite(Image.new("RGB", (W, H), INK), canvas, shade)


def hallmark_badge(size=290):
    """A gold coin stamped 22K / 916 with a red question mark, slightly tilted (no BIS logo on purpose)."""
    ss = 3
    s = size * ss
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c, r = s // 2, int(s * 0.40)
    for k in range(r, 0, -1):            # radial gold gradient
        f = k / r
        col = tuple(int(GOLD_L[i] * (1 - f) + GOLD[i] * f) for i in range(3))
        d.ellipse([c - k, c - k, c + k, c + k], fill=col)
    for a in range(0, 360, 6):           # milled edge
        x1, y1 = c + r * math.cos(math.radians(a)), c + r * math.sin(math.radians(a))
        x2, y2 = c + (r - 10 * ss) * math.cos(math.radians(a)), c + (r - 10 * ss) * math.sin(math.radians(a))
        d.line([(x1, y1), (x2, y2)], fill=GOLD_D, width=2 * ss)
    d.ellipse([c - r, c - r, c + r, c + r], outline=GOLD_D, width=4 * ss)
    ri = int(r * 0.78)
    d.ellipse([c - ri, c - ri, c + ri, c + ri], outline=GOLD_D, width=3 * ss)
    d.text((c, c - int(r * 0.30)), "22K", font=font(BLACK, int(r * 0.34)), fill=GOLD_D, anchor="mm")
    d.text((c, c + int(r * 0.14)), "916", font=font(BLACK, int(r * 0.62)), fill=(110, 70, 10), anchor="mm")
    q = int(s * 0.17)
    qx, qy = c + int(r * 0.78), c - int(r * 0.78)
    d.ellipse([qx - q, qy - q, qx + q, qy + q], fill=RED, outline=WHITE, width=6 * ss)
    d.text((qx, qy + 4 * ss), "?", font=font(BLACK, int(q * 1.45)), fill=WHITE, anchor="mm")
    im = im.resize((size, size), Image.LANCZOS)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(10)).point(lambda v: v * 0.6))
    out = Image.new("RGBA", (size + 20, size + 20), (0, 0, 0, 0))
    out.alpha_composite(sh, (14, 18))
    out.alpha_composite(im, (6, 6))
    return out.rotate(-12, resample=Image.BICUBIC, expand=True)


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


def gold_text(im, xy, text, f, stroke):
    """Text filled with a vertical gold gradient, dark outline and soft shadow; returns its bbox."""
    d = ImageDraw.Draw(im)
    bb = d.textbbox(xy, text, font=f, anchor="mt", stroke_width=stroke)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).text(xy, text, font=f, anchor="mt", fill=255)
    out = Image.new("L", im.size, 0)
    ImageDraw.Draw(out).text(xy, text, font=f, anchor="mt", fill=255, stroke_width=stroke)
    shadow = Image.new("RGB", im.size, (0, 0, 0))
    im.paste(shadow, (0, 0), out.filter(ImageFilter.GaussianBlur(16)).point(lambda v: v * 0.8))
    im.paste(Image.new("RGB", im.size, INK), (0, 0), out)
    grad = Image.linear_gradient("L").resize((W, h)).point(lambda v: v)
    fill = Image.composite(Image.new("RGB", (W, h), (236, 158, 20)), Image.new("RGB", (W, h), (255, 236, 150)),
                           grad)
    layer = Image.new("RGB", im.size)
    layer.paste(fill, (0, bb[1]))
    im.paste(layer, (0, 0), mask)
    return bb


def make(face_name="shock"):
    t, centre = FACES[face_name]
    im = background(grab(HERE / "sources" / "avatar.mp4", t), centre)
    d = ImageDraw.Draw(im)

    badge = hallmark_badge(290)
    im.paste(badge, (W - badge.width - 6, 270), badge)
    lb = logo_badge(300)
    im.paste(lb, (40, 262), lb)

    y = 930
    y = pill(d, W // 2, y, "లక్షలు పెట్టి కొనే ముందు!", font(TELUGU, 54), WHITE, RED) + 22
    f1 = fit_font(d, "మీ గోల్డ్ నిజంగా", HEAD, 132, 980)
    d.text((W // 2, y), "మీ గోల్డ్ నిజంగా", font=f1, fill=WHITE, anchor="mt", stroke_width=7, stroke_fill=INK)
    bb = d.textbbox((W // 2, y), "మీ గోల్డ్ నిజంగా", font=f1, anchor="mt", stroke_width=7)
    f2 = fit_font(d, "22K ఏనా?", HEAD, 250, 1000)
    bb = gold_text(im, (W // 2, bb[3] - 10), "22K ఏనా?", f2, 10)
    d = ImageDraw.Draw(im)
    pill(d, W // 2, bb[3] + 24, "చివరిలో ఒక వెబ్‌సైట్ చెప్తా!", font(TELUGU, 50), INK, WHITE,
         pad=(40, 16), radius=60)

    out = HERE / ("thumbnail.jpg" if face_name == "shock" else f"thumbnail_{face_name}.jpg")
    im.save(out, quality=92)
    print("wrote", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", choices=sorted(FACES), default="shock")
    make(ap.parse_args().face)
