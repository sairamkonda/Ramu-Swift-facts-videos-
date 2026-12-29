# Reel toolkit

Everything the reels are built with, what is already in the cloud container, and how to install the rest.
Start a session with `bash tools/setup.sh` (seconds); install Whisper or the voice clone only when a video needs them.
The rules for every video are in `CLAUDE.md`.

## Already in the cloud container
| Tool | Used for |
|---|---|
| ffmpeg 6.1 (libass, loudnorm, sidechaincompress, rubberband, atempo) | cutting, speed-up, burned captions, ducking, −14 LUFS, voice fitting, encoding |
| Python 3.13 with numpy and Pillow (raqm, so Telugu shapes correctly) | every frame and thumbnail |
| Node 22, Chromium and Playwright | headless WebGL for the 3D scenes, reading JavaScript sites (IRCTC) |
| git, curl, gh, uv | |

## Installed by `tools/setup.sh`
| Tool | Used for |
|---|---|
| scipy, soxr, soundfile | music synthesis, resampling, WAV files |
| cairocffi, cairosvg, fonttools | vector drawing (cards, chips, LED boards), SVG icons, font checks |
| earshot (github.com/Leonxlnx/earshot) | sound effects: `earshot make --sound <id> -o out.wav` (whoosh, chime, bell, coins, train, shutter…) |
| three 0.188 (`tools/three/node_modules`) | 3D scenes |

## Repo tools
| Tool | What it does |
|---|---|
| `tools/build_reel.py` | Simple reels from `edl.json`: avatar and screen-recording lines, Telugu captions, music ducked about 19 dB under the voice, whoosh on line changes, chime on the end card (see `README.md`) |
| `tools/make_music.py` | Original music by mood (`upbeat`, `awareness`, `chill`) and `sfx` (whoosh, chime, riser, temple bell, hand bell, gong, conch). Bigger reels write their own `score.py` (see `videos/kashi-train/score.py`) |
| `tools/render3d.js` + `tools/three/lib.js` | Renders a three.js scene frame by frame in headless Chromium. `lib.js` has generated textures (colour, roughness, normal, AO maps), diyas, flames, marigolds, garlands, god-ray beams, mist, dust, a planar mirror, `envFrom` and the post chain (god rays → depth-of-field → bloom → ACES filmic): the eleven-item 3D look in `CLAUDE.md`. `node tools/render3d.js scene.js out_dir --dur 6 --still 0.5,3` checks stills first; a 1080×1920 frame takes about 3.5-6 s |
| `tools/transcribe.py` | Whisper large-v3 word times and pauses for a HeyGen video or a recording (`transcript_heygen.json`, `pauses.txt`) |
| `tools/commons.py` | Wikimedia Commons: search with previews, file licence and author, download at 1920 px with `credits.json` |
| `tools/icons.py` | Noto Emoji icons (Apache 2.0) as SVG into `videos/<name>/assets/icons/` |
| `tools/voice_say.py` | Telugu lines in the creator's cloned voice (IndicF5), for voice-overs that save HeyGen credits |
| `videos/supermoon/gfx.py`, `cine.py`; `videos/hangover/hkit.py` | Drawing kits for the custom reels: text, glows, chips, icons, captions (ASS), end card, Follow/Subscribe pill, mixing, contact sheets. Start a new custom reel by copying `videos/kashi-train/render.py` |
| `videos/kashi-train/make_thumbnail.py` | Thumbnail with two face options, logo and text inside the 3:4 safe area |
| `.claude/skills/yt-*` | YouTube helper skills adapted for Telugu: hooks (`yt-script`, `hookscore.py`), titles and thumbnails (`yt-package`), SEO, chapters, comments, retention exports, Shorts, planning. `CLAUDE.md` wins where they differ |
| `tools/add-music-rule-to-claude-memory.sh` | Adds the always-music rule to `~/.claude/CLAUDE.md` |

Fonts are in `fonts/` (Ramabhadra for Telugu headlines, Noto Sans Telugu Bold, Inter; licences included), and the logo,
corner badge and end card are in `brand/`.

## On-demand installs (large; keep them out of git)
These were set up by hand in earlier sessions; the commands below are the ones that worked there.

**Whisper** (about 5.5 GB with torch, plus 2.9 GB for the large-v3 model, from openaipublic.azureedge.net):
```
python3 -m venv tools/.venv-whisper && tools/.venv-whisper/bin/pip install -q openai-whisper
tools/.venv-whisper/bin/python tools/transcribe.py videos/<name>/sources/heygen.mp4 videos/<name> --prompt "topic words"
```

**IndicF5 voice clone** (about 6.6 GB plus 1.5 GB of model; the model is gated, so it needs the Hugging Face read
token saved on the environment as a network secret, never pasted in chat):
```
git clone -q --depth 1 https://github.com/AI4Bharat/IndicF5.git tools/.voice/IndicF5
grep -v -E "^bitsandbytes|^wandb" tools/.voice/IndicF5/requirements.txt > tools/.voice/req.txt
uv venv -q -p 3.11 tools/.venv-voice
uv pip install -q -p tools/.venv-voice/bin/python -r tools/.voice/req.txt "datasets==3.2.0" "pyarrow<19" wandb
uv pip install -q -p tools/.venv-voice/bin/python --no-deps -e tools/.voice/IndicF5
HF_HUB_DISABLE_XET=1 WANDB_MODE=disabled tools/.venv-voice/bin/python tools/voice_say.py REF.wav "REF TEXT" "TEXT" out.wav
```
The reference recording is the creator's own voice: ask them for it (5-12 s, clean) and keep it in `videos/*/sources/`.

## Network and keys (the cloud environment)
Allowed beyond package registries and GitHub: Google Drive (the creator's source media), openaipublic.azureedge.net
(Whisper models), Hugging Face (IndicF5), www.irctctourism.com, commons.wikimedia.org, upload.wikimedia.org,
thumb.wikimedia.org. Any other host needs the creator's approval. Keys live on the environment as network secrets
(a Hugging Face read token today); never in files, chat or environment variables.

## What stays out of git
`videos/*/sources/` (HeyGen videos, recordings, voice samples), `tmp/` (renders, photos, frames), `out/` (final
videos), `node_modules/`, `tools/.venv-*`, `tools/.voice/`.
