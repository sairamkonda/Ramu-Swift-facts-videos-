#!/usr/bin/env python3
"""Build a vertical reel from an edit list (edl.json).

Each script line is either an AVATAR line (the HeyGen avatar on camera) or a
SCREEN line (screen-recording clips play while the voice continues).

  python3 tools/build_reel.py videos/jiosphere-browser/edl.json            # auto
  python3 tools/build_reel.py videos/jiosphere-browser/edl.json --draft    # placeholders, silent

Final mode (used automatically when sources/heygen.mp4 exists):
  * the voice and avatar come from the HeyGen render of the full script;
  * line boundaries are found from the pauses between paragraphs in that audio;
  * screen clips are cut in over the voice for SCREEN lines.

Draft mode: avatar lines become placeholder cards, timing is estimated from
the text, and the reel is silent. Captions are burned in both modes.

Needs: ffmpeg/ffprobe on PATH, Pillow (with raqm for Telugu shaping).
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parents[1]
FONTS = REPO / "fonts"
FONT_TELUGU = FONTS / "NotoSansTelugu-Bold.ttf"
FONT_BLACK = FONTS / "InterDisplay-Black.otf"
FONT_SEMI = FONTS / "Inter-SemiBold.otf"

VIRAMA = "్"
WORDS_PER_SEC_FALLBACK = 6.5  # Telugu syllables per second, normal reel pace
LINE_PAUSE = 0.35             # pause after each line in the draft estimate


def run(cmd, capture=False):
    res = subprocess.run(cmd, stdout=subprocess.PIPE if capture else None,
                         stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        sys.stderr.write(res.stderr[-3000:])
        raise SystemExit(f"command failed: {' '.join(map(str, cmd[:6]))} …")
    return res.stdout if capture else res.stderr


def probe(path, entry="format=duration"):
    out = run(["ffprobe", "-v", "error", "-show_entries", entry,
               "-of", "default=nw=1:nk=1", str(path)], capture=True)
    vals = [v for v in out.split() if v and v != "N/A"]
    return vals


def duration(path):
    return float(probe(path)[0])


def video_size(path):
    """Display size: phones often store portrait video as landscape plus a 90° rotation flag."""
    out = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
               "stream=width,height:stream_side_data=rotation", "-of", "json", str(path)], capture=True)
    st = json.loads(out)["streams"][0]
    w, h = int(st["width"]), int(st["height"])
    rot = next((int(float(d.get("rotation", 0))) for d in st.get("side_data_list", []) if "rotation" in d), 0)
    return (h, w) if abs(rot) % 180 == 90 else (w, h)


def syllables(text):
    """Rough syllable count: Telugu aksharas + digits + Latin vowel groups."""
    n, prev = 0, ""
    for ch in text:
        o = ord(ch)
        if (0x0C15 <= o <= 0x0C39 or 0x0C05 <= o <= 0x0C14) and prev != VIRAMA:
            n += 1
        prev = ch
    n += len(re.findall(r"[0-9]+", text))
    n += len(re.findall(r"[aeiouy]+", text.lower()))
    return max(n, 1)


# ---------------------------------------------------------------- timing ---

def estimate_boundaries(lines):
    t, b = 0.0, [0.0]
    for ln in lines:
        t += syllables(ln["text"]) / WORDS_PER_SEC_FALLBACK + LINE_PAUSE
        b.append(round(t, 3))
    return b


def detect_silences(path, noise="-35dB", min_d=0.25):
    log = run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn", "-af",
               f"silencedetect=noise={noise}:d={min_d}", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
    return list(zip(starts, ends))


def speech_layout(audio_path):
    """Total length, where speech starts/ends, and the pauses inside it."""
    total = duration(audio_path)
    sil = detect_silences(audio_path)
    s0 = sil[0][1] if sil and sil[0][0] < 0.05 else 0.0
    e0 = sil[-1][0] if sil and abs(sil[-1][1] - total) < 0.1 else total
    inner = [(s, e) for s, e in sil if s > s0 + 0.1 and e < e0 - 0.1]
    return total, s0, e0, inner


def speech_time(a, b, pauses):
    return (b - a) - sum(min(e, b) - max(s, a) for s, e in pauses if e > a and s < b)


def align_boundaries(lines, audio_path, fixed=None):
    """Find where each line starts in the HeyGen voice.

    Every pause is a candidate line break. A dynamic-programming search picks the set of
    breaks that keeps the speaking speed (syllables per second of actual speech) most even
    across lines, preferring longer pauses. `fixed` (from the edit list) overrides it.
    """
    total, s0, e0, inner = speech_layout(audio_path)
    syl = [syllables(l["text"]) for l in lines]
    if fixed:
        if len(fixed) != len(lines) - 1:
            raise SystemExit(f"heygen_breaks needs {len(lines) - 1} times, got {len(fixed)}")
        bounds = [0.0] + [float(t) for t in fixed] + [round(total, 3)]
        how = "fixed in edl"
    else:
        pts = [s0] + [(s + e) / 2 for s, e in inner] + [e0]
        plen = [0] + [e - s for s, e in inner] + [0]
        rate = sum(syl) / speech_time(s0, e0, inner)
        n, m, INF = len(lines), len(pts), float("inf")
        dp = [[INF] * m for _ in range(n + 1)]
        back = [[None] * m for _ in range(n + 1)]
        dp[0][0] = 0.0
        for k in range(1, n + 1):
            for j in range(1, m):
                if (k == n) != (j == m - 1):
                    continue
                for i in range(j):
                    if dp[k - 1][i] == INF:
                        continue
                    sp = speech_time(pts[i], pts[j], inner)
                    if sp <= 0.3:
                        continue
                    cost = math.log(syl[k - 1] / sp / rate) ** 2 * syl[k - 1] / 10
                    if k < n:
                        cost -= 0.8 * min(plen[j], 1.0)
                    if dp[k - 1][i] + cost < dp[k][j]:
                        dp[k][j], back[k][j] = dp[k - 1][i] + cost, i
        idx, j = [], m - 1
        for k in range(n, 0, -1):
            idx.append(j)
            j = back[k][j]
        idx.reverse()
        bounds = [0.0] + [round(pts[i], 3) for i in idx[:-1]] + [round(total, 3)]
        how = "best fit"
    print(f"  line breaks ({how}); check the syl/s column, an outlier means a wrong break:")
    for ln, a, b, s in zip(lines, bounds[:-1], bounds[1:], syl):
        sp = speech_time(max(a, s0), min(b, e0), inner)
        print(f"    line {ln['id']}: {a:6.2f} → {b:6.2f}   {s:3d} syl / {sp:5.2f}s speech = {s / sp:4.1f} syl/s")
    return bounds, inner


# ------------------------------------------------------------- graphics ---

def font(path, size):
    return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)


def gradient(size, top, bottom):
    mask = Image.linear_gradient("L").resize(size)
    return Image.composite(Image.new("RGB", size, bottom), Image.new("RGB", size, top), mask)


def centered(draw, y, text, fnt, fill, W):
    for line in text.split("\n"):
        w = draw.textlength(line, font=fnt)
        draw.text(((W - w) / 2, y), line, font=fnt, fill=fill)
        y += int(fnt.size * 1.25)
    return y


def avatar_card(path, size, line_id):
    W, H = size
    im = gradient(size, (16, 20, 44), (52, 24, 84))
    ss = 3
    layer = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx, cy = W * ss // 2, 640 * ss
    d.ellipse([cx - 260 * ss, cy - 260 * ss, cx + 260 * ss, cy + 260 * ss], fill=(255, 255, 255, 28),
              outline=(255, 210, 63, 255), width=8 * ss)
    d.ellipse([cx - 85 * ss, cy - 150 * ss, cx + 85 * ss, cy + 20 * ss], fill=(235, 238, 250, 230))
    d.pieslice([cx - 175 * ss, cy + 40 * ss, cx + 175 * ss, cy + 390 * ss], 180, 360, fill=(235, 238, 250, 230))
    layer = layer.resize((W, H), Image.LANCZOS)
    im.paste(layer, (0, 0), layer)
    d = ImageDraw.Draw(im)
    y = centered(d, 960, "AVATAR", font(FONT_BLACK, 110), (255, 210, 63), W)
    centered(d, y + 10, f"line {line_id}\nyour HeyGen video goes here", font(FONT_SEMI, 46), (220, 224, 240), W)
    im.save(path)


def clip_card(path, size, text):
    W, H = size
    im = gradient(size, (30, 30, 34), (12, 12, 16))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([120, 420, W - 120, 1180], radius=40, outline=(255, 210, 63), width=6)
    y = centered(d, 500, "NEW CLIP NEEDED", font(FONT_BLACK, 76), (255, 210, 63), W)
    centered(d, y + 30, text, font(FONT_SEMI, 44), (235, 235, 240), W)
    im.save(path)


def ring_png(path, size, cx, cy, r):
    W, H = size
    ss = 2
    layer = Image.new("RGBA", (W * ss, H * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([(cx - r) * ss, (cy - r) * ss, (cx + r) * ss, (cy + r) * ss],
              outline=(255, 210, 63, 255), width=14 * ss)
    layer.resize((W, H), Image.LANCZOS).save(path)


# --------------------------------------------------------------- render ---

class Builder:
    def __init__(self, edl_path, mode):
        self.edl_path = Path(edl_path).resolve()
        self.base = self.edl_path.parent
        self.edl = json.loads(self.edl_path.read_text(encoding="utf-8"))
        self.W, self.H = self.edl["size"]
        self.fps = self.edl["fps"]
        self.src = {k: (self.base / v) for k, v in self.edl["sources"].items()}
        self.tmp = REPO / "tmp" / self.edl["output"]
        self.out_dir = REPO / "out"
        if self.tmp.exists():
            shutil.rmtree(self.tmp)
        self.tmp.mkdir(parents=True)
        self.out_dir.mkdir(exist_ok=True)
        heygen = self.src.get("heygen")
        if mode == "auto":
            mode = "final" if heygen and heygen.exists() else "draft"
        self.mode = mode
        self.n = 0

    def has(self, key):
        p = self.src.get(key)
        return bool(p and p.exists())

    # one rendered piece = exact frame count, no audio, same codec settings
    def encode(self, inputs, graph, frames, out):
        cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + [
            "-filter_complex", graph, "-map", "[v]", "-an", "-frames:v", str(frames),
            "-r", str(self.fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
            "-pix_fmt", "yuv420p", str(out)]
        run(cmd)
        got = int(probe(out, "stream=nb_frames")[0])
        if got != frames:  # a short piece would shift every later line against the voice
            raise SystemExit(f"{out.name}: rendered {got} frames, expected {frames}")

    def cover_crop(self, w, h):
        target = self.W / self.H
        if w / h > target:  # too wide: crop width
            cw = int(round(h * target / 2) * 2)
            return [(w - cw) // 2, 0, cw, h]
        ch = int(round(w / target / 2) * 2)
        return [0, (h - ch) // 2, w, ch]

    def piece_image(self, png, frames):
        self.n += 1
        out = self.tmp / f"p{self.n:03d}.mp4"
        graph = f"[0:v]fps={self.fps},scale={self.W}:{self.H},setsar=1,format=yuv420p[v]"
        self.encode(["-loop", "1", "-i", str(png)], graph, frames, out)
        return out

    def piece_video(self, path, t_in, t_out, frames, blur=(), crop=None, ring=None, speed=True, zoom=False,
                    fit="cover"):
        self.n += 1
        out = self.tmp / f"p{self.n:03d}.mp4"
        sw, sh = video_size(path)
        src_len = max(t_out - t_in, 0.05)
        want = frames / self.fps
        k = want / src_len
        k = min(max(k, 0.67), 1.3) if speed else 1.0  # >1 slows down, <1 speeds up
        g, cur = [f"[0:v]fps={self.fps},setpts=PTS-STARTPTS[c0]"], "c0"
        for i, name in enumerate(blur):
            x, y, w, h = self.edl["boxes"][name]
            x, y = max(0, x), max(0, y)
            w, h = min(w, sw - x), min(h, sh - y)
            rad = max(2, min(40, min(w, h) // 2 - 1))
            crad = max(1, min(rad, min(w, h) // 4 - 1))  # chroma plane is half size
            g.append(f"[{cur}]split[a{i}][b{i}];[b{i}]crop={w}:{h}:{x}:{y},"
                     f"boxblur=luma_radius={rad}:luma_power=4:chroma_radius={crad}:chroma_power=4[bb{i}];"
                     f"[a{i}][bb{i}]overlay={x}:{y}[c{i+1}]")
            cur = f"c{i+1}"
        cx, cy, cw, ch = self.edl["crops"][crop] if isinstance(crop, str) else (crop or self.cover_crop(sw, sh))
        if fit == "contain":  # whole region visible, centred over a blurred, darkened copy of itself
            W, H = self.W, self.H
            g.append(f"[{cur}]crop={cw}:{ch}:{cx}:{cy},split[f0][b0];"
                     f"[b0]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                     f"boxblur=luma_radius=30:luma_power=3:chroma_radius=20:chroma_power=3,eq=brightness=-0.18[bgb];"
                     f"[f0]scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos[fgs];"
                     f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1,setpts=PTS*{k:.4f},fps={self.fps}[s]")
        else:
            g.append(f"[{cur}]crop={cw}:{ch}:{cx}:{cy},scale={self.W}:{self.H}:flags=lanczos,setsar=1,"
                     f"setpts=PTS*{k:.4f},fps={self.fps}[s]")
        cur = "s"
        inputs = ["-ss", f"{t_in:.3f}", "-t", f"{src_len:.3f}", "-i", str(path)]
        if ring:
            rp = self.tmp / f"ring{self.n}.png"
            ring_png(rp, (self.W, self.H), *ring)
            inputs += ["-loop", "1", "-i", str(rp)]
            g.append(f"[1:v]format=rgba,fade=in:st=0.25:d=0.3:alpha=1[r];[{cur}][r]overlay=0:0:shortest=1[sr]")
            cur = "sr"
        kb = ""
        if zoom:  # slow push-in, keeps frozen frames alive
            rate = 0.07 / max(frames, 1)
            kb = (f",zoompan=z='1+{rate:.6f}*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                  f":d=1:s={self.W}x{self.H}:fps={self.fps}")
        g.append(f"[{cur}]tpad=stop_mode=clone:stop_duration={want + 1:.2f},"
                 f"trim=end_frame={frames},setpts=PTS-STARTPTS{kb},format=yuv420p[v]")
        self.encode(inputs, ";".join(g), frames, out)
        return out

    def resolve_clip(self, c):
        """Return ('video', path, in, out, opts) or ('card', text)."""
        key = c["src"]
        if self.has(key):
            p = self.src[key]
            t_in = c.get("in", 0.0)
            t_out = c.get("out", duration(p))
            return ("video", p, t_in, t_out, c)
        if c.get("optional"):
            if "fallback" in c and self.has(c["fallback"]["src"]):
                fb = c["fallback"]
                return ("video", self.src[fb["src"]], fb["in"], fb["out"], fb)
            return ("card", c.get("placeholder", c.get("note", key)))
        raise SystemExit(f"missing source '{key}': put it at {self.src.get(key)}")

    def line_pieces(self, ln, start, end):
        frames_total = int(round(end * self.fps)) - int(round(start * self.fps))
        if ln["kind"] == "avatar":
            if self.mode == "final":
                p = self.src["heygen"]
                return [self.piece_video(p, start, end, frames_total, speed=False)]
            png = self.tmp / f"avatar{ln['id']}.png"
            avatar_card(png, (self.W, self.H), ln["id"])
            return [self.piece_image(png, frames_total)]
        clips = [self.resolve_clip(c) for c in ln["clips"]]
        weights = []
        for spec, c in zip(clips, ln["clips"]):
            if "weight" in c:
                weights.append(c["weight"])
            elif spec[0] == "video":
                weights.append(spec[3] - spec[2])
            else:
                weights.append(2.0)
        tot = sum(weights)
        alloc, acc = [], 0
        for i, w in enumerate(weights):
            f = frames_total - acc if i == len(weights) - 1 else int(round(frames_total * w / tot))
            alloc.append(f)
            acc += f
        pieces = []
        for spec, f in zip(clips, alloc):
            if f <= 0:
                continue
            if spec[0] == "card":
                png = self.tmp / f"card{self.n + 1}.png"
                clip_card(png, (self.W, self.H), spec[1])
                pieces.append(self.piece_image(png, f))
            else:
                _, p, t_in, t_out, o = spec
                pieces.append(self.piece_video(p, t_in, t_out, f, blur=o.get("blur", ()),
                                               crop=o.get("crop"), ring=o.get("ring"),
                                               zoom=o.get("zoom", False), fit=o.get("fit", "cover")))
        return pieces

    # ------------------------------------------------------------ captions --
    @staticmethod
    def chunks(text, max_words=4, max_chars=24):
        words = text.replace("—", " — ").split()
        out, cur = [], []
        for w in words:
            if w == "—":
                if cur:
                    out.append(cur)
                    cur = []
                continue
            cur.append(w)
            if re.search(r"[?!.,…]$", w) or len(cur) >= max_words or len(" ".join(cur)) >= max_chars:
                out.append(cur)
                cur = []
        if cur:
            out.append(cur)
        clean = []
        for c in out:
            s = " ".join(c).rstrip(",")
            clean.append(s)
        return clean

    def caption_events(self, lines, bounds, pauses=()):
        """Spread each line's caption chunks over its actual speech, skipping the pauses."""
        ev = []
        for ln, a, b in zip(lines, bounds[:-1], bounds[1:]):
            parts = self.chunks(ln["text"])
            w = [syllables(p) for p in parts]
            segs = [(a + 0.05, b - 0.12)]
            for ps, pe in pauses:
                nxt = []
                for x, y in segs:
                    if pe <= x or ps >= y:
                        nxt.append((x, y))
                        continue
                    if ps > x:
                        nxt.append((x, ps))
                    if pe < y:
                        nxt.append((pe, y))
                segs = [g for g in nxt if g[1] - g[0] > 0.05] or segs
            total = sum(y - x for x, y in segs)

            def at(frac):  # speech-time fraction -> real time
                left = frac * total
                for x, y in segs:
                    if left < (y - x) - 1e-6:
                        return x + left
                    left -= (y - x)
                return segs[-1][1]
            acc, starts = 0, []
            for wi in w:
                starts.append(at(acc / sum(w)))
                acc += wi
            ends = starts[1:] + [b - 0.05]
            ev += list(zip(starts, ends, parts))
        return ev

    @staticmethod
    def ts_ass(t):
        cs = int(round(t * 100))
        return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"

    @staticmethod
    def ts_srt(t):
        ms = int(round(t * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    def write_captions(self, events, total, labels=()):
        ass = self.tmp / "captions.ass"
        head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {self.W}
PlayResY: {self.H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Noto Sans Telugu,74,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,0,0,1,7,3,2,90,90,440,1
Style: Tag,Inter,34,&H0000D2FF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,0,0,1,4,0,8,40,40,170,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        rows = []
        for a, b, text in events:
            rows.append(f"Dialogue: 0,{self.ts_ass(a)},{self.ts_ass(b)},Cap,,0,0,0,,"
                        r"{\fscx92\fscy92\t(0,110,\fscx100\fscy100)}" + text)
        for a, b, text in labels:
            rows.append(f"Dialogue: 1,{self.ts_ass(a)},{self.ts_ass(b)},Tag,,0,0,0,,{text}")
        if self.mode == "draft":
            rows.append(f"Dialogue: 1,{self.ts_ass(0)},{self.ts_ass(total)},Tag,,0,0,0,,"
                        "DRAFT · avatar + new clips pending")
        ass.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")
        srt = self.out_dir / f"{self.edl['output']}.srt"
        srt.write_text("\n".join(f"{i}\n{self.ts_srt(a)} --> {self.ts_srt(b)}\n{t}\n"
                                 for i, (a, b, t) in enumerate(events, 1)), encoding="utf-8")
        return ass, srt

    # ---------------------------------------------------------------- main --
    def build(self):
        lines = self.edl["lines"]
        print(f"mode: {self.mode}")
        pauses = []
        if self.mode == "final":
            print("aligning lines to the HeyGen voice:")
            bounds, pauses = align_boundaries(lines, self.src["heygen"], self.edl.get("heygen_breaks"))
        else:
            bounds = estimate_boundaries(lines)
        intro = self.edl.get("intro")
        d0 = 0.0
        pieces = []
        if intro:  # e.g. a news / speech clip with its own audio, before the HeyGen voice
            ia = intro["audio"]
            d0 = round(round((ia["out"] - ia["in"]) * self.fps) / self.fps, 3)
            pieces += self.line_pieces({"id": 0, "kind": "screen", "clips": intro["clips"]}, 0.0, d0)
            print(f"  intro          0.00 → {d0:6.2f}  ({d0:4.1f}s, own audio)")
        voice_bounds = bounds
        total = bounds[-1] + d0
        for ln, a, b in zip(lines, bounds[:-1], bounds[1:]):
            print(f"  line {ln['id']} {ln['kind']:6s} {a + d0:6.2f} → {b + d0:6.2f}  ({b - a:4.1f}s)")
        for ln, a, b in zip(lines, bounds[:-1], bounds[1:]):
            pieces += self.line_pieces(ln, a, b)
        lst = self.tmp / "pieces.txt"
        lst.write_text("".join(f"file '{p}'\n" for p in pieces))
        silent = self.tmp / "video.mp4"
        run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
             "-c", "copy", str(silent)])

        events = [(a + d0, b + d0, t) for a, b, t in self.caption_events(lines, voice_bounds, pauses)]
        labels = []
        if intro:
            events = [tuple(c) for c in intro.get("captions", [])] + events
            if intro.get("label"):
                labels.append((0.0, d0, intro["label"]))
        bounds = [0.0] + [b + d0 for b in voice_bounds] if intro else voice_bounds
        lines = ([{"id": 0, "kind": "intro"}] + lines) if intro else lines
        brand = self.edl.get("branding", {})
        wm, ec = brand.get("watermark"), brand.get("end_card")
        speech_end = (speech_layout(self.src["heygen"])[2] + d0) if self.mode == "final" else total - 0.3
        ec_start = speech_end + (ec or {}).get("delay", 0.15)
        out_total = max(total, ec_start + ec["fade"] + ec["hold"]) if ec else total
        if ec:  # no captions over the end card
            events = [(a, min(b, ec_start), t) for a, b, t in events if a < ec_start]
        ass, srt = self.write_captions(events, out_total, labels)
        out = self.out_dir / f"{self.edl['output']}_{self.mode}.mp4"
        sub = f"ass=filename='{ass}':fontsdir='{FONTS}':shaping=complex"

        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(silent)]
        afc = ""
        fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
        if self.mode == "final":
            cmd += ["-i", str(self.src["heygen"])]
            n_in, voice = 2, f"[1:a]{fmt}[vo]"
            if intro:
                ia = intro["audio"]
                cmd += ["-ss", f"{ia['in']:.3f}", "-t", f"{d0:.3f}", "-i", str(self.src[ia["src"]])]
                gain = ia.get("gain_db", 0)
                voice = (f"[2:a]{fmt},volume={gain}dB,afade=t=out:st={d0 - 0.08:.3f}:d=0.08,"
                         f"apad=whole_dur={d0:.3f}[ia];[1:a]{fmt}[hv];[ia][hv]concat=n=2:v=0:a=1[vo]")
                n_in = 3
            music_file, sfx_file = self.music_and_sfx(bounds, d0, ec_start if ec else None, out_total)
            au = self.edl.get("audio", {})
            if music_file:
                loop = ["-stream_loop", "-1"] if self.has("music") else []
                cmd += loop + ["-i", str(music_file), "-i", str(sfx_file)]
                m, x = n_in, n_in + 1
                # music ducks under the voice (sidechain), SFX on top, limiter to stay clean
                afc = (f"{voice};[vo]apad=whole_dur={out_total:.3f},asplit=2[vmix][vkey];"
                       f"[{m}:a]{fmt},atrim=0:{out_total:.3f},volume={au.get('music_db', -12)}dB,"
                       f"afade=t=in:d=1.0,afade=t=out:st={out_total - 1.5:.3f}:d=1.5[mu];"
                       f"[mu][vkey]sidechaincompress=threshold={au.get('duck_threshold', 0.03)}:"
                       f"ratio={au.get('duck_ratio', 8)}:attack=20:release=350[mud];"
                       f"[{x}:a]{fmt},volume={au.get('sfx_db', -4)}dB[fx];"
                       f"[vmix][mud][fx]amix=inputs=3:duration=first:dropout_transition=0:normalize=0,"
                       f"alimiter=limit=0.95[a]")
                n_in += 2
            else:
                afc = f"{voice};[vo]apad=whole_dur={out_total:.3f}[a]"
        else:
            cmd += ["-f", "lavfi", "-t", f"{out_total:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
            afc = "[1:a]anull[a]"
            n_in = 2

        # video: hold the last frame for the end card, corner badge, end card, then captions
        vfc = [f"[0:v]tpad=stop_mode=clone:stop_duration={max(0.0, out_total - total) + 0.1:.3f}[v0]"]
        cur = "v0"
        if wm:
            cmd += ["-loop", "1", "-i", str((self.base / wm["file"]).resolve())]
            until = ec_start if ec else out_total + 1
            vfc.append(f"[{n_in}:v]format=rgba,scale=iw*{wm.get('scale', 1.0)}:-1,"
                       f"colorchannelmixer=aa={wm.get('opacity', 0.9)}[wm];"
                       f"[{cur}][wm]overlay={wm.get('x', 36)}:{wm.get('y', 180)}:"
                       f"enable='lt(t,{until:.3f})':shortest=1[v1]")
            cur, n_in = "v1", n_in + 1
        if ec:
            cmd += ["-loop", "1", "-i", str((self.base / ec["file"]).resolve())]
            vfc.append(f"[{n_in}:v]scale={self.W}:{self.H},format=rgba,"
                       f"fade=in:st={ec_start:.3f}:d={ec['fade']}:alpha=1[ec];"
                       f"[{cur}][ec]overlay=0:0:shortest=1[v2]")
            cur, n_in = "v2", n_in + 1
        vfc.append(f"[{cur}]{sub}[v]")
        fc = ";".join(vfc + [afc])
        cmd += ["-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-t", f"{out_total:.3f}",
                "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)]
        total = out_total
        run(cmd)
        self.storyboard(out, lines, bounds)
        print(f"\nwrote {out}  ({total:.1f}s)\nwrote {srt}")
        return out

    def music_and_sfx(self, bounds, d0, ec_start, total):
        """Background music (the creator's sources/music.* or original generated music) and an SFX track:
        a whoosh at every line change, a riser into the first line after an intro, a chime on the end card."""
        au = self.edl.get("audio", {"music": "generate:upbeat"})
        if au.get("music") == "none":
            return None, None
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import numpy as np
        import make_music as mm
        if self.has("music"):
            music_file = self.src["music"]
        else:
            mood = str(au.get("music", "generate:upbeat")).split(":", 1)[-1]
            music_file = mm.write_wav(self.tmp / "music.wav", mm.music(mood, total + 0.5))
            print(f"  music: generated '{mood}' ({total:.1f}s)")
        sfx = {k: mm.__dict__[k]() for k in ("whoosh", "chime", "riser")}
        track = np.zeros(int((total + 0.5) * mm.SR))
        cuts = [b for b in bounds[1:-1]]
        for t in cuts:
            if intro_cut := (d0 and abs(t - d0) < 1e-3):
                mm.place(track, sfx["riser"], max(0.0, t - len(sfx["riser"]) / mm.SR), 0.8)
            else:
                mm.place(track, sfx["whoosh"], max(0.0, t - 0.28), 0.9)
        if ec_start:
            mm.place(track, sfx["chime"], ec_start, 1.0)
        sfx_file = mm.write_wav(self.tmp / "sfx.wav", track[: int(total * mm.SR)])
        print(f"  sfx: {len(cuts)} transitions" + (", end-card chime" if ec_start else ""))
        return music_file, sfx_file

    def storyboard(self, video, lines, bounds):
        frames = []
        for ln, a, b in zip(lines, bounds[:-1], bounds[1:]):
            t = a + (b - a) * 0.55
            png = self.tmp / f"sb{ln['id']}.png"
            run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video),
                 "-frames:v", "1", "-vf", "scale=270:480", str(png)])
            frames.append((ln, png))
        cols = 5
        rows = math.ceil(len(frames) / cols)
        sheet = Image.new("RGB", (cols * 280 + 10, rows * 530 + 10), (18, 18, 22))
        d = ImageDraw.Draw(sheet)
        f = font(FONT_SEMI, 24)
        for i, (ln, png) in enumerate(frames):
            x, y = 10 + (i % cols) * 280, 10 + (i // cols) * 530
            sheet.paste(Image.open(png), (x, y))
            d.text((x, y + 486), f"{ln['id']}. {ln['kind'].upper()}", font=f, fill=(255, 210, 63))
        p = self.out_dir / f"{self.edl['output']}_{self.mode}_storyboard.jpg"
        sheet.save(p, quality=88)
        print(f"wrote {p}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("edl")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--draft", action="store_true")
    g.add_argument("--final", action="store_true")
    a = ap.parse_args()
    mode = "draft" if a.draft else "final" if a.final else "auto"
    Builder(a.edl, mode).build()


if __name__ == "__main__":
    main()
