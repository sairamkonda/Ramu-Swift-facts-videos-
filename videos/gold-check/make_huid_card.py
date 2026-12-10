#!/usr/bin/env python3
"""Illustrated "HUID check result" card for the gold reel (a SAMPLE, not a copy of the BIS Care screen).

  python3 videos/gold-check/make_huid_card.py [seconds]

Writes sources/huid_card.mp4 (1080×1920, 30 fps, animated: card pops in, HUID types in, fields appear,
ring photo pops, weight pulses) and huid_card_preview.png (last frame). Layout keeps the top third free for the
English cards, the bottom third free for captions, and the bottom-left corner free for the avatar circle.
Fields appear as the voice names them (jeweller, purity, photo, weight); times are seconds into the shot.
"""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = HERE.parents[1] / "fonts"
W, H, FPS = 1080, 1920, 30
INK, WHITE, MUTED = (20, 24, 38), (255, 255, 255), (110, 118, 140)
GOLD, GOLD_D, GREEN, YELLOW = (226, 176, 66), (170, 120, 30), (34, 160, 90), (255, 210, 63)

HUID = "7K3P9A"
# label, value, when it appears (synced to "జ్యువెలర్ ఎవరు, ప్యూరిటీతో పాటు, నగ ఫోటో, వెయిట్ కూడా వచ్చేస్తాయి")
FIELDS = [("Jeweller", "BIS-registered  ✓", 0.35), ("Purity", "22K916", 1.45), ("Article", "Ring", 2.05),
          ("Weight", "8.24 g", 3.75)]
TYPE_START, TYPE_STEP, VERIFIED_AT, PHOTO_AT = 0.08, 0.06, 0.5, 2.75


def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def background():
    src = HERE / "sources" / "bisapp.mp4"
    png = subprocess.run(["ffmpeg", "-v", "error", "-ss", "27.6", "-i", str(src), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    from io import BytesIO
    im = Image.open(BytesIO(png)).convert("RGB")
    im = im.crop((0, 240, 1080, 2160)).filter(ImageFilter.GaussianBlur(28))
    return Image.blend(im, Image.new("RGB", (W, H), (12, 16, 30)), 0.55)


def ring_photo(size=300):
    ss = 3
    s = size * ss
    im = Image.new("RGBA", (s, s), (247, 242, 233, 255))
    d = ImageDraw.Draw(im)
    cx, cy = s // 2, int(s * 0.58)
    rx, ry = int(s * 0.30), int(s * 0.22)
    band = int(s * 0.07)
    # shadow
    d.ellipse([cx - rx, cy + ry - band // 2, cx + rx, cy + ry + band], fill=(220, 210, 195, 255))
    # gold band: several offset ellipses for a bevel look
    for k, col in enumerate([(150, 100, 20), GOLD_D, GOLD, (245, 205, 110), (255, 230, 160)]):
        o = band - k * band // 5
        d.ellipse([cx - rx - o // 2, cy - ry - o // 2, cx + rx + o // 2, cy + ry + o // 2], outline=col,
                  width=max(1, band - k * band // 6))
    d.ellipse([cx - rx + band // 2, cy - ry + band // 2, cx + rx - band // 2, cy + ry - band // 2],
              fill=(247, 242, 233, 255))
    # gem on top
    gy = cy - ry - band // 2
    gw = int(s * 0.13)
    d.polygon([(cx - gw, gy - gw // 2), (cx + gw, gy - gw // 2), (cx, gy + gw)], fill=(120, 200, 230, 255))
    d.polygon([(cx - gw, gy - gw // 2), (cx - gw // 2, gy - gw), (cx + gw // 2, gy - gw), (cx + gw, gy - gw // 2)],
              fill=(175, 230, 248, 255))
    d.line([(cx - gw // 2, gy - gw), (cx, gy + gw), (cx + gw // 2, gy - gw)], fill=(90, 170, 210, 255), width=ss * 2)
    d.rectangle([cx - gw // 3, gy - gw // 2, cx + gw // 3, gy - gw // 3 + band // 3], fill=GOLD)
    im = im.resize((size, size), Image.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, size - 1, size - 1], radius=28, fill=255)
    im.putalpha(mask)
    return im


def card_frame(t, ring, total):
    """Card as RGBA at full size for time t (seconds)."""
    cw, ch = 940, 640
    ss = 2
    card = Image.new("RGBA", (cw * ss, ch * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle([0, 0, cw * ss - 1, ch * ss - 1], radius=36 * ss, fill=(255, 255, 255, 250))
    d.rounded_rectangle([0, 0, cw * ss - 1, 118 * ss], radius=36 * ss, fill=(26, 86, 170, 255))
    d.rectangle([0, 80 * ss, cw * ss - 1, 118 * ss], fill=(26, 86, 170, 255))
    card = card.resize((cw, ch), Image.LANCZOS)
    d = ImageDraw.Draw(card)
    d.text((40, 60), "HUID check result", font=font("Inter-ExtraBold.otf", 46), fill=WHITE, anchor="lm")
    tag = font("Inter-Bold.otf", 26)
    tw = d.textlength("SAMPLE", font=tag)
    d.rounded_rectangle([cw - 40 - tw - 32, 38, cw - 40, 82], radius=22, fill=YELLOW)
    d.text((cw - 40 - tw / 2 - 16, 60), "SAMPLE", font=tag, fill=INK, anchor="mm")

    # HUID typing
    typed = HUID[: max(0, min(len(HUID), int((t - TYPE_START) / TYPE_STEP) + 1))] if t > TYPE_START else ""
    d.text((40, 168), "HUID", font=font("Inter-SemiBold.otf", 30), fill=MUTED, anchor="lm")
    d.rounded_rectangle([150, 138, 430, 198], radius=14, outline=(200, 205, 220), width=3)
    caret = "|" if (t < VERIFIED_AT and int(t * 8) % 2 == 0) else ""
    d.text((170, 168), typed + caret, font=font("Inter-ExtraBold.otf", 36), fill=INK, anchor="lm")
    if t > VERIFIED_AT:
        a = min(1.0, (t - VERIFIED_AT) / 0.25)
        col = tuple(int(255 - (255 - c) * a) for c in GREEN)
        d.text((460, 168), "✓ Verified", font=font("Inter-ExtraBold.otf", 34), fill=col, anchor="lm")

    # fields
    fy, fx = 250, 40
    for i, (k, v, st) in enumerate(FIELDS):
        if t < st:
            continue
        a = min(1.0, (t - st) / 0.2)
        dy = int((1 - a) * 18)
        y = fy + i * 92 + dy
        lab = tuple(int(255 - (255 - c) * a) for c in MUTED)
        val = tuple(int(255 - (255 - c) * a) for c in INK)
        if k == "Weight" and t > st + 0.3:
            pulse = 0.5 + 0.5 * abs(((t - st - 0.3) * 1.6) % 2 - 1)
            hl = tuple(int(255 - (255 - c) * (0.35 + 0.4 * pulse)) for c in YELLOW)
            d.rounded_rectangle([fx - 14, y - 34, fx + 520, y + 34], radius=16, fill=hl)
        d.text((fx, y), k, font=font("Inter-SemiBold.otf", 30), fill=lab, anchor="lm")
        d.text((fx + 190, y), v, font=font("Inter-ExtraBold.otf", 40), fill=val, anchor="lm")

    # ring photo
    if t > PHOTO_AT:
        p = ease_out_back((t - PHOTO_AT) / 0.45)
        sz = max(1, int(300 * p))
        r = ring.resize((sz, sz), Image.LANCZOS)
        px, py = cw - 40 - 300 + (300 - sz) // 2, 232 + (300 - sz) // 2
        card.alpha_composite(r, (px, py))
        if t > PHOTO_AT + 0.3:
            d.text((cw - 40 - 150, 556), "Photo", font=font("Inter-SemiBold.otf", 28), fill=MUTED, anchor="mm")
    d.text((cw // 2, ch - 28), "Illustration. Photo & weight appear for newly hallmarked jewellery.",
           font=font("Inter-SemiBold.otf", 22), fill=MUTED, anchor="mm")
    return card


def render(seconds=5.0):
    bg = background()
    ring = ring_photo()
    out = HERE / "sources" / "huid_card.mp4"
    n = int(seconds * FPS)
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16",
                             "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    last = None
    for i in range(n):
        t = i / FPS
        frame = bg.copy().convert("RGBA")
        card = card_frame(t, ring, seconds)
        sc = 0.6 + 0.4 * ease_out_back(t / 0.4)
        cw, ch = int(card.width * sc), int(card.height * sc)
        c = card.resize((cw, ch), Image.LANCZOS) if sc != 1 else card
        cx, cy = W // 2, 890                # card centre: below the top-third cards, above the avatar circle
        frame.alpha_composite(c, (cx - cw // 2, cy - ch // 2))
        last = frame.convert("RGB")
        proc.stdin.write(last.tobytes())
    proc.stdin.close()
    proc.wait()
    last.save(HERE / "huid_card_preview.png")
    print("wrote", out, "and huid_card_preview.png")


if __name__ == "__main__":
    render(float(sys.argv[1]) if len(sys.argv) > 1 else 5.0)
