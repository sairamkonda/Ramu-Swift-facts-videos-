#!/usr/bin/env bash
# Install the light part of the reel toolkit and check it. Safe to run again (seconds when already installed).
#   bash tools/setup.sh
# The heavy, on-demand tools (Whisper for transcripts, IndicF5 for the cloned voice) are in tools/TOOLS.md.
set -e
cd "$(dirname "$0")/.."
pip3 install -q scipy cairocffi cairosvg fonttools soxr soundfile "earshot @ git+https://github.com/Leonxlnx/earshot"
(cd tools/three && npm install --no-audit --no-fund --silent)
python3 -c "import numpy, PIL, scipy, cairocffi, cairosvg, fontTools, soxr, soundfile, earshot"
ffmpeg -hide_banner -filters 2>/dev/null | grep -q " ass " || echo "warning: ffmpeg has no libass (burned captions)"
ffmpeg -hide_banner -filters 2>/dev/null | grep -q " rubberband " || echo "warning: ffmpeg has no rubberband (voice fit)"
node -e "require('playwright')" || echo "warning: Playwright for Node is missing (3D renders)"
echo "reel toolkit ready"
