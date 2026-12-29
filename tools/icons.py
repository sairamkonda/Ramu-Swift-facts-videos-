#!/usr/bin/env python3
"""Export Noto Emoji icons (Google, Apache 2.0) as SVG files for a video's on-screen graphics.

  python3 tools/icons.py videos/<name>/assets/icons fire diya-lamp hindu-temple folded-hands
  python3 tools/icons.py --find temple                      # list icon names that contain a word

The icon set comes from the npm package @iconify-json/noto, fetched once into tmp/noto/. The render kits draw them
with cairosvg (hkit.icon(name, size) reads videos/<name>/assets/icons/<name>.svg).
"""
import json
import subprocess
import sys
import tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CACHE = REPO / "tmp" / "noto"


def icon_set():
    js = CACHE / "package" / "icons.json"
    if not js.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        tgz = subprocess.run(["npm", "pack", "@iconify-json/noto", "--silent"], cwd=CACHE, capture_output=True,
                             text=True, check=True).stdout.strip().splitlines()[-1]
        with tarfile.open(CACHE / tgz) as t:
            t.extractall(CACHE, filter="data")
    return json.loads(js.read_text())


def svg(d, name):
    while name in d.get("aliases", {}):
        name = d["aliases"][name]["parent"]
    ic = d["icons"][name]
    w, h = ic.get("width", d.get("width", 128)), ic.get("height", d.get("height", 128))
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{ic["body"]}</svg>'


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    d = icon_set()
    if sys.argv[1] == "--find":
        names = sorted(set(d["icons"]) | set(d.get("aliases", {})))
        print("\n".join(n for n in names if all(w in n for w in sys.argv[2:])))
        return
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[2:]:
        try:
            (out / f"{name}.svg").write_text(svg(d, name))
            print("wrote", out / f"{name}.svg")
        except KeyError:
            print("no icon named", name, "(try --find)")


if __name__ == "__main__":
    main()
