#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the gold-history reel (same style as videos/gold-check's thumbnail).

  python3 videos/gold-history/make_thumbnail.py [--face wow|doubt]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (wow) or
thumbnail_doubt.png next to this file. The avatar sits on the right; on the left two bars tease the payoff
(America's official gold vs our homes). Key text sits inside the centre 3:4 area (y 240-1680), so Instagram's
profile-grid crop keeps it.
"""
import argparse
import importlib.util
import subprocess
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def load(name, path):
    """Import a script by path (both video folders have a render.py and a make_thumbnail.py)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = load("gold_history_render", HERE / "render.py")                                  # rich text + emoji helpers
prev = load("gold_check_thumbnail", REPO / "videos" / "gold-check" / "make_thumbnail.py")   # logo, gold text, pills

FONTS = REPO / "fonts"
HEAD = FONTS / "Ramabhadra-Regular.ttf"
TELUGU = FONTS / "NotoSansTelugu-Bold.ttf"
W, H = 1080, 1920
RED, WHITE, INK = (226, 38, 44), (255, 255, 255), (8, 10, 20)
# time in the original avatar.mp4 -> face centre in the 624x1112 frame
FACES = {"wow": (38.10, (257, 312)), "doubt": (16.50, (272, 304))}
FACE_AT, ZOOM = (712, 560), 2.05


def grab(video, t):
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    return Image.open(BytesIO(out)).convert("RGB")


def font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def background(face, centre):
    """Zoomed avatar with the face on the right; the left fades into the studio's dark blue."""
    big = face.resize((int(face.width * ZOOM), int(face.height * ZOOM)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=110, threshold=2))
    x, y = FACE_AT[0] - int(centre[0] * ZOOM), FACE_AT[1] - int(centre[1] * ZOOM)
    canvas = Image.new("RGB", (W, H), (7, 14, 34))
    feather = np.full((big.height, big.width), 255, np.uint8)
    ramp = np.linspace(0, 255, 160)
    feather[:, :160] = ramp[None, :]
    feather[:140, :] = np.minimum(feather[:140, :], np.linspace(0, 255, 140)[:, None]).astype(np.uint8)
    canvas.paste(big, (x, y), Image.fromarray(feather, "L"))
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 100) * 1.7))))
    return Image.composite(Image.new("RGB", (W, H), INK), canvas, shade)


def bars(im):
    """Left side: America's official gold (blue) vs Indian homes (gold, glowing), on one baseline."""
    base = 935
    glow = R.glow(260, (255, 190, 60), 150)
    im.paste(glow, (295 - 260, 760 - 260), glow)
    d = ImageDraw.Draw(im)
    us = (64, base - 200, 194, base)
    home = (232, base - 360, 362, base)
    for (x0, y0, x1, y1), top, bot in ((us, (96, 150, 236), (40, 82, 170)), (home, (255, 232, 140), (214, 146, 22))):
        h = y1 - y0
        grad = np.linspace(0, 1, h)[:, None, None]
        arr = (np.array(top) * (1 - grad) + np.array(bot) * grad).astype(np.uint8)
        col = Image.fromarray(np.broadcast_to(arr, (h, x1 - x0, 3)).copy(), "RGB")
        mask = Image.new("L", (x1 - x0, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, x1 - x0 - 1, h + 20], radius=18, fill=255)
        im.paste(col, (x0, y0), mask)
        d.rounded_rectangle([x0, y0, x1, y1 + 20], radius=18, outline=INK, width=5)
    d.rectangle([30, base, 400, base + 30], fill=INK)
    d.line([(30, base), (400, base)], fill=(255, 255, 255), width=4)
    for ch, (x0, y0, x1, _), hgt in (("🇺🇸", us, 88), ("🏠", home, 110)):
        em = R.emoji_img(ch, hgt)
        im.paste(em, ((x0 + x1) // 2 - em.width // 2, y0 - hgt - 14), em)
    sp = ImageDraw.Draw(im, "RGBA")
    for x, y, s in ((380, 600, 26), (210, 640, 18), (392, 760, 16)):
        R.star(sp, x, y, s, 1.0)


def mixed_pill(im, cx, y, text, size, fg, bg, pad=(40, 16)):
    """Rounded pill with Telugu + English text (Noto Sans Telugu Bold + Inter); returns its bottom y."""
    img, asc = R.rich(text, size, fg)
    tw = img.width
    w, h = tw + 2 * pad[0], int(size * 1.15) + 2 * pad[1]
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([cx - w // 2, y, cx + w // 2, y + h], radius=h // 2, fill=bg)
    im.paste(img, (cx - tw // 2, int(y + pad[1] + size * 0.95) - asc), img)
    return y + h


def make(face_name="wow"):
    t, centre = FACES[face_name]
    im = background(grab(HERE / "sources" / "avatar.mp4", t), centre)
    bars(im)
    lb = prev.logo_badge(300)
    im.paste(lb, (40, 262), lb)
    d = ImageDraw.Draw(im)

    y = 985
    y = mixed_pill(im, W // 2, y, "60 ఏళ్ల Graph చెప్పే నిజం!", 54, WHITE, RED, pad=(36, 16)) + 18   # same words as the title
    f1 = prev.fit_font(d, "America vs", HEAD, 158, 980)
    d.text((W // 2, y), "America vs", font=f1, fill=WHITE, anchor="mt", stroke_width=8, stroke_fill=INK)
    bb = d.textbbox((W // 2, y), "America vs", font=f1, anchor="mt", stroke_width=8)
    text = "మన ఇళ్లు"
    f2 = prev.fit_font(d, text, HEAD, 236, 760)
    em = R.emoji_img("🤔", int(f2.size * 0.62))
    tw = d.textlength(text, font=f2)
    gap = 26
    cx = int(W / 2 - (em.width + gap) / 2)
    gb = prev.gold_text(im, (cx, bb[3] - 6), text, f2, 10)
    im.paste(em, (int(cx + tw / 2 + gap), (gb[1] + gb[3]) // 2 - em.height // 2 + 6), em)
    mixed_pill(im, W // 2, gb[3] + 26, "ఎవరి దగ్గర ఎక్కువ Gold?", 56, INK, WHITE)

    out = HERE / ("thumbnail.png" if face_name == "wow" else f"thumbnail_{face_name}.png")
    im.save(out, optimize=True)
    print("wrote", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", choices=sorted(FACES), default="wow")
    make(ap.parse_args().face)
