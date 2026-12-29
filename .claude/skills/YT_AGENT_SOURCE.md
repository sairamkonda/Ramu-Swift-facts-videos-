# yt-* skills: source and local changes

The `yt-*` folders here come from https://github.com/Jakeschincariol/youtube-agent-skill (commit a2feb21, MIT
licence below). They write and check; nothing in them publishes, uses the network or touches media.

## Local changes
- Every skill reads the voice file from `.claude/youtube/voice.md` in this repo instead of `~/.claude/youtube/voice.md`
  (a home folder does not survive between cloud sessions).
- `yt-script/hookscore.py`: counts Telugu-script words and adds a few Telugu cue words (మీరు, ఎందుకు, తెలుసా, ...).
  Upstream only read a-z, so a Telugu hook scored 9/100 with zero words seen.
- `yt-package/title.py`: counts Telugu-script words, so the thumbnail-repeats-title check works on Telugu.
- `yt-script` and `yt-package` have a "Local notes" section; `yt-edit`'s description says it is not for building
  this channel's reels.

## How useful each one is here
- Most useful: `yt-retention` (YouTube Studio retention CSV + the video's .srt -> the second people left and what
  was said), `yt-comment` (triage, replies, which comment to pin), `yt-package` (title length and repeat checks).
- Useful sometimes: `yt-script` (hook formulas; rank hooks against each other), `yt-plan`, `yt-audit`, `yt-seo`,
  `yt-viral` (needs a list of videos collected outside this cloud environment, which cannot reach YouTube).
- Not for these reels: `yt-shorts` (cuts Shorts from long videos), `yt-chapters` (Shorts have no chapters),
  `yt-edit` (English filler words; the render pipeline already handles pauses).

## Licence

MIT License

Copyright (c) 2026 Jake Schincariol

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
