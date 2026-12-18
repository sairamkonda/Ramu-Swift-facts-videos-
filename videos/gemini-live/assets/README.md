# Assets for the Gemini Live reel

All third-party art here is open-licensed. Keep these notes with the files.

- `icons/*.svg`: Noto Emoji by Google, from the npm package `@iconify-json/noto` 1.2.10. License: Apache 2.0
  (https://github.com/googlefonts/noto-emoji). Used unmodified; rendered to bitmaps with cairosvg at build time.

The laptop, phones, Gemini-style sparkle, cursor, price tag, quick-settings tiles, permission dialog and chat
bubbles are drawn in code (`render.py`, `gfx.py`). No OpenAI, Google, WhatsApp or Maps logos are drawn; the only
app screens are the creator's own screen recordings (cut and blurred by `cut_clips.py`).
