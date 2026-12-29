# The Ramu Swift Facts: video builds

Telugu tech reels for **The Ramu Swift Facts**, built from a HeyGen avatar render plus phone
screen recordings.

## Layout

```
tools/build_reel.py          builds a 1080×1920 reel from an edit list
tools/TOOLS.md               the whole toolkit: what's installed, repo tools, on-demand installs (Whisper, voice clone)
fonts/                       Inter + Noto Sans Telugu and other Indic fonts (OFL)
brand/                       channel logo, corner badge (224×134) and 1080×1920 end card
videos/<name>/edl.json       the edit list: script lines, which clips play under them, blur boxes
videos/<name>/sources/       source media (git-ignored): recordings, HeyGen render, extra clips
planning-notes.md            script history, research and decisions
```

## Build

```
python3 tools/build_reel.py videos/jiosphere-browser/edl.json
```

- **Final** (when `sources/heygen.mp4` exists): the HeyGen voice and avatar drive the timing.
  Each script line starts at the matching paragraph pause. AVATAR lines show the avatar, and
  SCREEN lines cut to the screen clips while the voice keeps going. Telugu captions are burned in.
- **Draft** (no HeyGen file yet, or `--draft`): placeholder avatar cards, estimated timing, silent.

Output goes to `out/`: the reel MP4, an `.srt` caption file for YouTube, and a storyboard image.
Needs `ffmpeg` and Python with Pillow (built with raqm for Telugu text).

## Edit list format (`edl.json`)

- `lines[]`: `id`, `kind` (`avatar` | `screen`), `text` (also used for captions), and for screen
  lines `clips[]`.
- A clip: `src` (a key in `sources`), `in`/`out` in seconds, optional `blur` (names from
  `boxes`), `crop` (a name from `crops`, default centre 9:16), `ring` `[x, y, r]` to circle
  something, `zoom` for a slow push-in, `weight` for its share of the line, and `optional` with
  a `fallback` clip or a `placeholder` card when the file isn't there yet.
- Clips are fitted to the line's length by changing speed slightly (0.67–1.3×), then freezing
  or trimming the end.
