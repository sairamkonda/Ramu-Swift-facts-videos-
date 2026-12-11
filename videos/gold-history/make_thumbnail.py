#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the gold-history reel (same style as videos/gold-check's thumbnail).

  python3 videos/gold-history/make_thumbnail.py [--face shock|excited|tilt|smile | --all]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (shock face, the default) or
thumbnail_<face>.png next to this file. The avatar sits on the right; on the left a mini version of the video's
60-year price graph (1964 to the Jan 2026 record, then the red dip to today). The big text is the video title
(Gold, Wait and Graph in English, as in the title). Key text sits inside the centre 3:4 area (y 240-1680), so
Instagram's profile-grid crop keeps it.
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
FACES = {"shock": (60.85, (258, 297)), "excited": (45.70, (272, 310)), "tilt": (63.80, (252, 350)),
         "smile": (29.00, (268, 300))}
DEFAULT_FACE = "shock"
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


def graph(im):
    """Left side: the 60-year price line from the video (given yearly data, then Jan 2026 record and today's dip)."""
    x0, x1, base, top = 46, 408, 1000, 520
    v_max = R.JAN26[1]
    px = lambda yr: x0 + (yr - 1964) / (R.NOW26[0] - 1964) * (x1 - x0)
    py = lambda v: base - v / v_max * (base - top)
    pts = [(px(yr), py(v)) for yr, v in R.SERIES]
    peak = len(R.GOLD_YEARS)                                       # index of the Jan 2026 point

    glow = R.glow(250, (255, 190, 60), 120)
    im.paste(glow, (330 - 250, 690 - 250), glow)
    # gold area under the line, fading down
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).polygon(pts + [(pts[-1][0], base), (pts[0][0], base)], fill=255)
    fade = np.zeros((H, W), np.float32)
    fade[top - 20:base] = np.linspace(170, 30, base - top + 20)[:, None]
    mask = Image.fromarray((np.asarray(mask, np.float32) / 255 * fade).astype(np.uint8), "L")
    im.paste(Image.new("RGB", (W, H), (236, 168, 34)), (0, 0), mask)

    d = ImageDraw.Draw(im)
    d.rectangle([24, base, 420, base + 30], fill=INK)
    d.line([(24, base), (420, base)], fill=WHITE, width=4)
    for seg, col in ((pts[:peak + 1], (255, 206, 70)), (pts[peak:], (255, 92, 84))):
        d.line(seg, fill=INK, width=17, joint="curve")
        d.line(seg, fill=col, width=9, joint="curve")
    for (x, y), col, r in ((pts[0], (255, 206, 70), 11), (pts[peak], (255, 236, 150), 13), (pts[-1], (255, 92, 84), 15)):
        d.ellipse([x - r - 4, y - r - 4, x + r + 4, y + r + 4], fill=INK)
        d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=WHITE, width=3)

    def tag(text, color, right, cy, size=34, bg=(10, 12, 24)):
        img, _ = R.rich(text, size, color)
        w, h = img.width + 28, img.height + 18
        d.rounded_rectangle([right - w, cy - h // 2, right, cy + h // 2], radius=h // 2, fill=bg,
                            outline=color, width=3)
        im.paste(img, (right - w + 14, cy - img.height // 2), img)

    tag("Jan 2026: ₹1.76 L", (255, 236, 150), int(pts[peak][0]) - 26, int(pts[peak][1]) - 4)
    tag("Today ~₹1.28 L", (255, 120, 110), int(pts[-1][0]) - 34, int(pts[-1][1]) + 6)
    tag("1964: ₹63", WHITE, 238, base - 52)
    sp = ImageDraw.Draw(im, "RGBA")
    for x, y, s in ((392, 470, 22), (300, 590, 14)):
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


def make(face_name=DEFAULT_FACE):
    t, centre = FACES[face_name]
    im = background(grab(HERE / "sources" / "avatar.mp4", t), centre)
    graph(im)
    lb = prev.logo_badge(300)
    im.paste(lb, (40, 262), lb)
    d = ImageDraw.Draw(im)

    # line 1, white with "Gold" in gold: ఇప్పుడు Gold కొనాలా,
    y = 1052
    parts = ["ఇప్పుడు ", "Gold", " కొనాలా,"]
    f1 = prev.fit_font(d, "".join(parts), HEAD, 150, 1010)
    widths = [d.textlength(t, font=f1) for t in parts]
    x = W / 2 - sum(widths) / 2
    xs = [x + sum(widths[:i]) for i in range(len(parts))]
    prev.gold_text(im, (int(xs[1] + widths[1] / 2), y), parts[1], f1, 8)   # gold first: its shadow sits under
    d = ImageDraw.Draw(im)
    for i in (0, 2):
        d.text((xs[i], y), parts[i], font=f1, fill=WHITE, anchor="lt", stroke_width=8, stroke_fill=INK)
    bb = d.textbbox((W // 2, y), "".join(parts), font=f1, anchor="mt", stroke_width=8)

    # line 2, big gold: Wait చేయాలా? 🤔
    text = "Wait చేయాలా?"
    f2 = prev.fit_font(d, text, HEAD, 230, 870)
    em = R.emoji_img("🤔", int(f2.size * 0.62))
    tw = d.textlength(text, font=f2)
    gap = 22
    cx = int(W / 2 - (em.width + gap) / 2)
    gb = prev.gold_text(im, (cx, bb[3] - 4), text, f2, 10)
    im.paste(em, (int(cx + tw / 2 + gap), (gb[1] + gb[3]) // 2 - em.height // 2 + 6), em)
    bottom = mixed_pill(im, W // 2, gb[3] + 28, "60 ఏళ్ల Graph చెప్పే నిజం!", 56, WHITE, RED, pad=(38, 16))
    print(f"text block y {y}-{bottom} (3:4 safe area 240-1680)")

    out = HERE / ("thumbnail.png" if face_name == DEFAULT_FACE else f"thumbnail_{face_name}.png")
    im.save(out, optimize=True)
    print("wrote", out)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", choices=sorted(FACES), default=DEFAULT_FACE)
    ap.add_argument("--all", action="store_true", help="make every face option")
    args = ap.parse_args()
    for name in (FACES if args.all else [args.face]):
        make(name)
