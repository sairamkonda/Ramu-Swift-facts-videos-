#!/usr/bin/env python3
"""Find and fetch freely licensed photos from Wikimedia Commons, with the licence and author for the credits.

  python3 tools/commons.py search OUT_DIR '{"puri": "Jagannath temple Puri night"}' [N]
      Saves up to N (default 15) 250 px previews per query in OUT_DIR/<key>/ and the file names in results.json.
      Look at the previews, then pick files by name.
  python3 tools/commons.py info 'File:Lord_Jagannath_temple_at_night.jpg'
      Prints size, licence, author, description and categories.
  python3 tools/commons.py fetch OUT_DIR '{"puri": "File:Lord_Jagannath_temple_at_night.jpg"}'
      Downloads each file 1920 px wide (1280 px when smaller) as OUT_DIR/<key>.jpg and writes OUT_DIR/credits.json.

Downloads go through thumb.wikimedia.org (upload.wikimedia.org answers bots with 429). Keep the volume low and the
User-Agent generic. Use only CC0, public-domain, CC BY, CC BY-SA or GODL files; credit every one on screen and in the
description. A CC BY-SA photo is shown whole and unchanged (a framed print or letterboxed), never cropped or zoomed.
"""
import html
import json
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

UA = "MediaFetcher/1.0 (personal video editing; low volume)"


def get(url, path=None, tries=4):
    for k in range(tries):
        r = subprocess.run(["curl", "-s", "-f", "-L", "-A", UA, "--max-time", "60", url]
                           + (["-o", str(path)] if path else []), capture_output=True)
        if r.returncode == 0:
            return r.stdout
        time.sleep(5 * (k + 1))
    return None


def _text(s):
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", s)).split())


def info(fname):
    p = get("https://commons.wikimedia.org/wiki/" + urllib.parse.quote(fname.replace(" ", "_")))
    if not p:
        return None
    p = p.decode("utf-8", "replace").replace("&#95;", "_")
    d = dict(file=fname, url="https://commons.wikimedia.org/wiki/" + fname.replace(" ", "_"))
    m = re.search(r'href="(https://upload\.wikimedia\.org/wikipedia/commons/[0-9a-f]/[0-9a-f]{2}/[^"]+)"', p)
    d["orig"] = html.unescape(m.group(1)).split("?")[0] if m else None
    m = re.search(r'([\d,]+) × ([\d,]+) pixels, file size', p)
    d["size"] = (int(m.group(1).replace(",", "")), int(m.group(2).replace(",", ""))) if m else None
    d["license"] = sorted(set(_text(x) for x in re.findall(r'<span class="licensetpl_short"[^>]*>(.*?)</span>', p, re.S)))
    m = re.search(r'id="fileinfotpl_aut".*?</td>\s*<td[^>]*>(.*?)</td>', p, re.S)
    d["author"] = _text(m.group(1))[:160] if m else None
    m = re.search(r'id="fileinfotpl_desc".*?</td>\s*<td[^>]*>(.*?)</td>', p, re.S)
    d["desc"] = _text(m.group(1))[:200] if m else None
    d["cats"] = [urllib.parse.unquote(c) for c in re.findall(r'href="/wiki/(Category:[^"]+)"', p)
                 if "Pages_" not in c and "License" not in c and "CC-" not in c][:12]
    return d


def thumb_url(orig, w):
    m = re.match(r"https://upload\.wikimedia\.org/wikipedia/commons/(\w)/(\w\w)/([^?]+)", orig)
    name = m.group(3)
    ext = ".jpg" if name.lower().endswith((".tif", ".tiff")) else ""
    return f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{m.group(1)}/{m.group(2)}/{name}/{w}px-{name}{ext}"


def search(out, queries, n=15):
    for key, q in queries.items():
        url = "https://commons.wikimedia.org/w/index.php?" + urllib.parse.urlencode(
            dict(search=q, title="Special:Search", ns6=1, fulltext=1, limit=30))
        page = get(url)
        if not page:
            print(key, "no page", flush=True)
            continue
        res = []
        for m in re.finditer(r'<li class="mw-search-result.*?</li>', page.decode("utf-8", "replace"), re.S):
            li = m.group(0)
            fn = re.search(r'href="/wiki/(File:[^"]+)"', li)
            th = re.search(r'<img[^>]+src="([^"]+)"[^>]*data-file-width="(\d+)" data-file-height="(\d+)"', li)
            if fn and th and re.search(r'\.(jpe?g|png|webp)$', fn.group(1), re.I):
                res.append(dict(file=html.unescape(urllib.parse.unquote(fn.group(1))), thumb=html.unescape(th.group(1)),
                                w=int(th.group(2)), h=int(th.group(3))))
        d = Path(out) / key
        d.mkdir(parents=True, exist_ok=True)
        (d / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
        for i, r in enumerate(res[:n]):
            t = re.sub(r"/\d+px-", "/250px-", r["thumb"].split("?")[0].replace("//upload.wikimedia.org", "//thumb.wikimedia.org"))
            get(t, d / f"{i:02d}.jpg", tries=2)
            time.sleep(0.5)
        print(key, len(res), "results", flush=True)
        time.sleep(2)


def fetch(out, picks):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    cf = out / "credits.json"
    credits = json.loads(cf.read_text()) if cf.exists() else {}
    for k, f in picks.items():
        d = info(f)
        if not d or not d["orig"]:
            print(k, "no file info", flush=True)
            continue
        p = out / f"{k}.jpg"
        if not p.exists():
            w = 1920 if d["size"] and d["size"][0] > 1920 else 1280
            if get(thumb_url(d["orig"], w), p) is None:
                get(thumb_url(d["orig"], 1280), p)
        print(k, d["size"], d["license"], d["author"], p.stat().st_size if p.exists() else "FAILED", flush=True)
        credits[k] = {x: d[x] for x in ("file", "url", "license", "author", "size")}
        time.sleep(2)
    cf.write_text(json.dumps(credits, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "search":
        search(sys.argv[2], json.loads(sys.argv[3]), int(sys.argv[4]) if len(sys.argv) > 4 else 15)
    elif cmd == "info":
        print(json.dumps(info(sys.argv[2]), ensure_ascii=False, indent=1))
    elif cmd == "fetch":
        fetch(sys.argv[2], json.loads(sys.argv[3]))
    else:
        print(__doc__)
