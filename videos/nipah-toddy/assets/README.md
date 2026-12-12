# Assets for the Nipah + toddy reel

All third-party art here is open-licensed. Keep these notes with the files.

- `icons/*.svg`: Noto Emoji by Google, from the npm package `@iconify-json/noto` 1.2.10. License: Apache 2.0
  (https://github.com/googlefonts/noto-emoji). Used unmodified; rendered to bitmaps with cairosvg at build time.
- `telangana_districts.json`: Telangana district outlines (32 SVG paths, district codes such as JAG and KAR), taken
  from the npm package `svgmap-telangana` 0.0.2. License: ISC.
- `asia_countries.json`: South and Southeast Asia country outlines decoded from `world-atlas` 2.0.2
  (`countries-50m.json`, npm). License: ISC; the shapes come from Natural Earth, which is public domain.

The clay pot, palm tree, bamboo cover, people and charts are drawn in code (`gfx.py`).
