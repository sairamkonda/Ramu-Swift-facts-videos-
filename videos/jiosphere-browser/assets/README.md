# Screen recordings for this reel

Drop real JioSphere screen recordings here. The renderer picks them up automatically.

**One clip per scene**: name it after the scene number. Any of `.mp4 .mov .m4v .webm .mkv` works.

| File | Scene | What to record |
|---|---|---|
| `scene03.mp4` | Settings → Ad Blocker on | Open Settings → Privacy & Security → turn **Ad Blocker** on |
| `scene04.mp4` | YouTube · most ads gone | A song playing on youtube.com inside JioSphere, no ad break |
| `scene05.mp4` | Only in the browser (optional) | YouTube open in the browser, not in the YouTube app |
| `scene06.mp4` | Privacy + VPN | Anti-tracking setting, PIN-locked incognito, VPN toggle |
| `scene07.mp4` | 20+ Indian languages | The language list in settings |
| `scene08.mp4` | JioCoin rewards | The JioCoin / rewards screen |

Any scene without a clip uses the animated placeholder.

**Or one long recording**: put it here, for example `full.mp4`, and point scenes at
parts of it in `../scenes.json`:

```json
"clip": { "file": "assets/full.mp4", "start": 42.5 }
```

`start` is in seconds. The clip plays for as long as the scene lasts, and the last frame
holds if the clip runs out.

**Size tips:** export at 720p, 30 fps. GitHub's web upload takes at most 25 MB per file,
and a git push at most 100 MB. Phone screen recordings are usually 9:16 or taller.
They are scaled to fill the frame, with the title on top and captions below.
