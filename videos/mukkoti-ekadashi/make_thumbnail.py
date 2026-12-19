#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the Mukkoti Ekadashi / Dharmapuri reel.

  python3 videos/mukkoti-ekadashi/make_thumbnail.py [--face shock|excited|smile | --all]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (shocked face, the default)
or thumbnail_<face>.png next to this file. The avatar's face sits on the right; on the left the glowing Vaikuntha
gate from the video. The big text is the title hook ("యముడికి కూడా గుడి ఉందా?") with "ముక్కోటి ఏకాదశి స్పెషల్"
above it and "ధర్మపురి రహస్యం" below. Key text sits inside the centre 3:4 area (y 240-1680), so Instagram's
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
    """Import a script by path (every video folder has a render.py and a make_thumbnail.py)."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


R = load("mukkoti_render", HERE / "render.py")                                         # gate, rays, titles, emoji
prev = load("gold_check_thumbnail", REPO / "videos" / "gold-check" / "make_thumbnail.py")   # logo, gold text

FONTS = REPO / "fonts"
HEAD = FONTS / "Ramabhadra-Regular.ttf"
W, H = 1080, 1920
RED, WHITE, INK = (206, 30, 36), (255, 255, 255), (8, 10, 20)
# time in the original avatar.mp4 -> face centre in the 1080x1920 frame
FACES = {"shock": (65.80, (483, 512)), "excited": (83.00, (494, 520)), "smile": (23.00, (484, 516))}
DEFAULT_FACE = "shock"
FACE_AT, ZOOM = (720, 600), 1.22


def grab(video, t):
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    return Image.open(BytesIO(out)).convert("RGB")


def background(face, centre):
    """Night-temple backdrop with a turning-mandala glow; the zoomed avatar on the right fades into it."""
    bg = R.gradient("night").convert("RGB")
    halo = R.glow(700, (255, 170, 60), 70)
    bg.paste(halo, (300 - 700, 700 - 700), halo)
    m = R.mandala()
    bg.paste(m, (300 - m.width // 2, 700 - m.height // 2), m)
    big = face.resize((int(face.width * ZOOM), int(face.height * ZOOM)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.0, percent=90, threshold=2))
    x, y = FACE_AT[0] - int(centre[0] * ZOOM), FACE_AT[1] - int(centre[1] * ZOOM)
    feather = np.full((big.height, big.width), 255, np.float32)
    left = max(0, 360 - x)                         # fade the avatar's left edge into the backdrop
    ramp = np.linspace(0, 1, 260)
    feather[:, left:left + 260] *= ramp[None, :]
    feather[:, :left] = 0
    feather[:160, :] *= np.linspace(0, 1, 160)[:, None]
    bg.paste(big, (x, y), Image.fromarray(feather.astype(np.uint8), "L"))
    # dark band behind the title so the text reads
    shade = np.zeros((H, W), np.float32)
    shade[900:] = np.clip((np.arange(900, H) - 900) / 220, 0, 1)[:, None] * 225
    return Image.composite(Image.new("RGB", (W, H), INK), bg, Image.fromarray(shade.astype(np.uint8), "L"))


def gate(im):
    """The open Vaikuntha gate with light pouring out, on the left; a Dharmapuri pin under it."""
    cx, cy, sc = 255, 670, 0.6
    r = R.rays()
    rr = r.resize((int(r.width * 0.8), int(r.height * 0.8)))
    im.paste(rr, (cx - rr.width // 2, int(cy + 0.2 * R.GATE_H * sc) - rr.height // 2), rr)
    g = R.glow(380, (255, 214, 120), 150)
    im.paste(g, (cx - 380, int(cy + 0.2 * R.GATE_H * sc) - 380), g)
    gi = R.gate_img(1.0, 1.0)
    gi = gi.resize((int(gi.width * sc), int(gi.height * sc)), Image.LANCZOS)
    im.paste(gi, (cx - gi.width // 2, cy - gi.height // 2), gi)
    pin = R.pill((("📍 ", WHITE), ("ధర్మపురి", R.YELLOW)), 44)
    im.paste(pin, (cx - pin.width // 2, cy + gi.height // 2 - 10), pin)
    sp = ImageDraw.Draw(im, "RGBA")
    for x, y, s in ((90, 420, 20), (430, 470, 26), (400, 810, 16)):
        R.star(sp, x, y, s, 1.0)


def mixed_pill(im, cx, y, text, size, fg, bg, pad=(40, 16)):
    """Rounded pill with Telugu text (Noto Sans Telugu Bold); returns its bottom y."""
    img, asc = R.rich(text, size, fg)
    tw = img.width
    w, h = tw + 2 * pad[0], int(size * 1.15) + 2 * pad[1]
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([cx - w // 2, y, cx + w // 2, y + h], radius=h // 2, fill=bg, outline=(255, 210, 90),
                        width=4)
    im.paste(img, (cx - tw // 2, int(y + pad[1] + size * 0.95) - asc), img)
    return y + h


def make(face_name=DEFAULT_FACE):
    t, centre = FACES[face_name]
    im = background(grab(HERE / "sources" / "avatar.mp4", t), centre)
    gate(im)
    lb = prev.logo_badge(300)
    im.paste(lb, (40, 262), lb)
    d = ImageDraw.Draw(im)

    # line 1, white: ముక్కోటి ఏకాదశి స్పెషల్ 🙏
    y = 1040
    text1 = "ముక్కోటి ఏకాదశి స్పెషల్"
    f1 = prev.fit_font(d, text1, HEAD, 92, 860)
    em1 = R.emoji_img("🙏", int(f1.size * 0.8))
    tw = d.textlength(text1, font=f1)
    x = int(W / 2 - (tw + 16 + em1.width) / 2)
    d.text((x, y), text1, font=f1, fill=WHITE, anchor="lt", stroke_width=7, stroke_fill=INK)
    b1 = d.textbbox((x, y), text1, font=f1, anchor="lt", stroke_width=7)
    im.paste(em1, (int(x + tw + 16), (b1[1] + b1[3]) // 2 - em1.height // 2), em1)

    # lines 2-3, big gold: యముడికి కూడా / గుడి ఉందా? 😮
    f2 = prev.fit_font(d, "యముడికి కూడా", HEAD, 190, 980)
    gb = prev.gold_text(im, (W // 2, b1[3] + 6), "యముడికి కూడా", f2, 10)
    text3 = "గుడి ఉందా?"
    f3 = prev.fit_font(d, text3, HEAD, 200, 800)
    em = R.emoji_img("😮", int(f3.size * 0.62))
    tw3 = ImageDraw.Draw(im).textlength(text3, font=f3)
    cx = int(W / 2 - (em.width + 22) / 2)
    gb3 = prev.gold_text(im, (cx, gb[3] - 10), text3, f3, 10)
    im.paste(em, (int(cx + tw3 / 2 + 22), (gb3[1] + gb3[3]) // 2 - em.height // 2 + 6), em)
    bottom = mixed_pill(im, W // 2, gb3[3] + 26, "ధర్మపురి రహస్యం 🤫", 56, WHITE, RED, pad=(38, 16))
    print(f"text block y {y}-{bottom} (3:4 safe area 240-1680)")
    if bottom > 1680:
        raise SystemExit("title runs below the 3:4 safe area")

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
