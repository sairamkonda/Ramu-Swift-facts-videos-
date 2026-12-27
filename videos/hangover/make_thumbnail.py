#!/usr/bin/env python3
"""Make the 9:16 cover / thumbnail for the hangover reel.

  python3 videos/hangover/make_thumbnail.py [--face shock|laugh]

Reads the HeyGen avatar from sources/ and the logo from brand/; writes thumbnail.png (the doubtful "నిజమా?" face) or
thumbnail_laugh.png (the laugh on "అబద్ధం!") next to this file.

The look: the dark backdrop relit as red and blue police lights (the reel's morning-after payoff), a tilted
"DEC 31" sticker, the hook as the headline: "ఒక్క పెగ్ వేస్తే / HANGOVER / దిగుతదా?" (a huge English HANGOVER in
hot gradient with a red glow), stamped అబద్ధం!, and a red banner "అసలు కారణం నీళ్లు కాదు!". Below, the reel's art: the throbbing head and a crossed-out water
drop over the skyline. No drinks anywhere. All key text sits inside the centre 3:4 area (y 240-1680), so Instagram's
profile-grid crop keeps it.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "videos" / "supermoon"))
sys.path.insert(0, str(HERE))
import gfx as g  # noqa: E402
import cine as cn  # noqa: E402
import hkit as h  # noqa: E402

_spec = importlib.util.spec_from_file_location("sm_thumb", REPO / "videos" / "supermoon" / "make_thumbnail.py")
sm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sm)

W, H = 1080, 1920
TE = REPO / "fonts" / "Ramabhadra-Regular.ttf"
EN = REPO / "fonts" / "InterDisplay-Black.otf"
INK = (12, 8, 18)
# time in heygen.mp4 -> face centre in the 534x952 frame
FACES = {"shock": (1.00, (262, 250)), "laugh": (78.00, (252, 255))}
TILT = -4.0


def font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def art():
    """The lower part: a red morning-after sky, the skyline, the throbbing head and a crossed-out water drop."""
    s, c = g.new_surface(W, H)
    h.sky_night_to_morning(c, 0.45, 0.0)
    cn.add_blit(c, cn.halo(700, (255, 40, 60)), 230, 1560, 1.0, 0.55)
    cn.add_blit(c, cn.halo(600, (40, 110, 255)), 900, 1560, 1.0, 0.45)
    h.city_skyline(c, 1900, (6, 6, 16), 1.0, 3, 0.4, 0.0)
    cn.add_blit(c, cn.halo(420, (255, 60, 50)), 290, 1690, 1.0, 0.7)
    h.throbbing_head(c, 290, 1710, 470, 0.25, 1.0)
    g.blit(c, h.icon("collision", 190), 175, 1515, 1.0, 1.0, -0.2)
    g.blit(c, h.icon("droplet", 240), 860, 1700)
    g.draw_cross(c, 860, 1710, 140, h.RED, 1.0, 24)
    return g.surface_to_pil(s).convert("RGB")


def police_light(face):
    """Relight the blue HeyGen backdrop (and the blue rim light) as red on the left, blue on the right."""
    a = np.asarray(face, np.float32)
    m = np.clip((a[..., 2] - np.maximum(a[..., 0], a[..., 1]) - 8) / 26, 0, 1)
    m = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)),
                   np.float32)[..., None] / 255
    hh, ww = a.shape[:2]
    xx = np.linspace(0, 1, ww)[None, :, None]
    yy = np.linspace(0, 1, hh)[:, None, None]
    # keep the light off the face and glasses (lens reflections are blue too)
    px, py = np.arange(ww)[None, :, None], np.arange(hh)[:, None, None]
    face = np.clip((1.25 - np.sqrt(((px - ww / 2) / 360.0) ** 2 + ((py - 560) / 380.0) ** 2)) * 2.5, 0, 1)
    m = m * (1 - face)
    k = np.clip((xx - 0.38) / 0.24, 0, 1)
    k = k * k * (3 - 2 * k)
    col = np.array([255, 36, 64], np.float32) * (1 - k) + np.array([40, 120, 255], np.float32) * k
    lum = a.mean(axis=2, keepdims=True)
    flare = 0.55 * np.exp(-(((xx - 0.05) / 0.35) ** 2 + ((yy - 0.18) / 0.22) ** 2)) * (1 - k) \
        + 0.50 * np.exp(-(((xx - 0.95) / 0.35) ** 2 + ((yy - 0.18) / 0.22) ** 2)) * k
    lit = col * np.clip(lum / 255 * 2.6 + flare, 0, 1.4)
    out = a * (1 - m) + lit * m
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def background(face, centre):
    z = W / 400
    big = face.resize((int(face.width * z), int(face.height * z)), Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=2.2, percent=120, threshold=2))
    cx, cy = int(centre[0] * z), int(centre[1] * z)
    x0, y0 = cx - W // 2, cy - 600
    canvas = Image.new("RGB", (W, H), (6, 8, 18))
    pad_top = max(0, -y0)
    crop = big.crop((max(0, x0), max(0, y0), max(0, x0) + W, max(0, y0) + H - pad_top))
    canvas.paste(crop, (max(0, -x0), pad_top))
    canvas = police_light(canvas)
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: max(0, min(255, int((v - 140) * 3.2))))
    return Image.composite(art(), canvas, shade)


def hot_text(text, f, top, bottom, stroke=14, glow=(255, 50, 40), glow_r=22):
    """Big gradient text with a dark outline and a coloured glow, on its own transparent layer."""
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    bb = probe.textbbox((0, 0), text, font=f, stroke_width=stroke)
    pad = glow_r * 3
    w, hh = bb[2] - bb[0] + 2 * pad, bb[3] - bb[1] + 2 * pad
    xy = (pad - bb[0], pad - bb[1])
    outline = Image.new("L", (w, hh), 0)
    ImageDraw.Draw(outline).text(xy, text, font=f, fill=255, stroke_width=stroke)
    fill_m = Image.new("L", (w, hh), 0)
    ImageDraw.Draw(fill_m).text(xy, text, font=f, fill=255)
    halo = outline.filter(ImageFilter.GaussianBlur(glow_r)).point(lambda v: min(255, int(v * 1.6)))
    ink = Image.new("RGBA", (w, hh), INK + (255,))
    ink.putalpha(outline)
    glow_l = Image.new("RGBA", (w, hh), glow + (255,))
    glow_l.putalpha(halo)
    out = Image.new("RGBA", (w, hh))
    out.alpha_composite(glow_l)
    out.alpha_composite(ink)
    ys = bb[1] + xy[1] - stroke, bb[3] + xy[1] - stroke
    grad = np.zeros((hh, 1, 3), np.float32)
    for y in range(hh):
        u = min(1.0, max(0.0, (y - ys[0]) / max(1, ys[1] - ys[0])))
        grad[y, 0] = np.array(top) * (1 - u) + np.array(bottom) * u
    fill = Image.fromarray(np.repeat(grad, w, axis=1).astype(np.uint8)).convert("RGBA")
    fill.putalpha(fill_m)
    out.alpha_composite(fill)
    # a thin highlight along the top of the letters
    hi = Image.new("RGBA", (w, hh), (255, 255, 255, 0))
    hi.putalpha(Image.fromarray((np.asarray(fill_m, np.float32) * np.clip(
        1 - (np.arange(hh)[:, None] - ys[0]) / ((ys[1] - ys[0]) * 0.18), 0, 1) * 0.35).astype(np.uint8)))
    out.alpha_composite(hi)
    return out


def banner(text, size, fill=(225, 28, 48)):
    """White Telugu text on a slanted red ribbon."""
    f = font(TE, size)
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    bb = probe.textbbox((0, 0), text, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    padx, pady, slant = 56, 26, 34
    w, hh = tw + 2 * padx + slant, th + 2 * pady
    ss = 3
    rib = Image.new("RGBA", (w * ss, hh * ss))
    ImageDraw.Draw(rib).polygon([(slant * ss, 0), (w * ss, 0), ((w - slant) * ss, hh * ss), (0, hh * ss)],
                                fill=fill + (255,))
    rib = rib.resize((w, hh), Image.LANCZOS)
    d = ImageDraw.Draw(rib)
    d.text((slant // 2 + padx - bb[0], pady - bb[1]), text, font=f, fill=(255, 255, 255), stroke_width=3,
           stroke_fill=(110, 0, 16))
    out = Image.new("RGBA", (w + 60, hh + 60))
    sh = Image.new("RGBA", rib.size, (0, 0, 0, 255))
    sh.putalpha(rib.getchannel("A").point(lambda v: v * 0.7))
    out.alpha_composite(sh, (36, 40))
    out = out.filter(ImageFilter.GaussianBlur(10))
    out.alpha_composite(rib, (30, 30))
    return out


def dec31(width=200):
    """A tear-off calendar page sticker: DEC / 31."""
    ss = 3
    w, hh = width * ss, int(width * 1.15) * ss
    im = Image.new("RGBA", (w + 60 * ss, hh + 60 * ss))
    d = ImageDraw.Draw(im)
    o = 30 * ss
    d.rounded_rectangle([o, o, o + w, o + hh], radius=26 * ss, fill=(250, 248, 240, 255))
    d.rounded_rectangle([o, o, o + w, o + int(hh * 0.30)], radius=26 * ss, fill=(225, 28, 48, 255))
    d.rectangle([o, o + int(hh * 0.16), o + w, o + int(hh * 0.30)], fill=(225, 28, 48, 255))
    d.text((o + w // 2, o + int(hh * 0.15)), "DEC", font=font(EN, int(w * 0.20)), fill=(255, 255, 255), anchor="mm")
    d.text((o + w // 2, o + int(hh * 0.66)), "31", font=font(EN, int(w * 0.50)), fill=(28, 28, 40), anchor="mm")
    im = im.resize((im.width // ss, im.height // ss), Image.LANCZOS)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 255))
    sh.putalpha(im.getchannel("A").point(lambda v: v * 0.6))
    out = sh.filter(ImageFilter.GaussianBlur(12))
    out.alpha_composite(im, (-6, -8))
    return out


def paste_rot(im, layer, cx, cy, deg):
    r = layer.rotate(deg, resample=Image.BICUBIC, expand=True)
    im.alpha_composite(r, (int(cx - r.width / 2), int(cy - r.height / 2)))
    return r


def make(face_name="shock"):
    t, centre = FACES[face_name]
    im = background(sm.grab(HERE / "sources" / "heygen.mp4", t), centre).convert("RGBA")
    im.alpha_composite(sm.logo_badge(300), (40, 262))
    paste_rot(im, dec31(190), 915, 390, -8)
    # headline, the hook itself: ఒక్క పెగ్ వేస్తే / HANGOVER / దిగుతదా? (stamped అబద్ధం!), then the red banner
    l1 = hot_text("ఒక్క పెగ్ వేస్తే", font(TE, 104), (255, 255, 255), (232, 236, 248), 10, (0, 0, 0), 16)
    paste_rot(im, l1, 540, 868, -TILT)
    size = 250
    while size > 120 and font(EN, size).getlength("HANGOVER") > 1000:
        size -= 4
    hot = hot_text("HANGOVER", font(EN, size), (255, 250, 170), (255, 110, 30), 14, (255, 40, 40), 24)
    paste_rot(im, hot, 540, 1012, -TILT)
    l3 = hot_text("దిగుతదా?", font(TE, 132), (225, 250, 255), (90, 190, 255), 11, (30, 90, 255), 20)
    paste_rot(im, l3, 430, 1182, -TILT)
    st = g.surface_to_pil(h.stamp("అబద్ధం!", (240, 34, 50), 92, -0.18))
    im.alpha_composite(st, (int(430 + l3.width / 2 - 90), int(1182 - st.height / 2 + 22)))
    paste_rot(im, banner("అసలు కారణం నీళ్లు కాదు!", 66), 540, 1378, -TILT)
    out = HERE / ("thumbnail.png" if face_name == "shock" else f"thumbnail_{face_name}.png")
    im.convert("RGB").save(out, optimize=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--face", default="shock", choices=sorted(FACES))
    print(make(ap.parse_args().face))
