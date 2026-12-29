# Kashi–Ayodhya Bharat Gaurav train reel: notes

Status (29 Dec 2026): **built** from the creator's HeyGen take (`sources/heygen.mp4`, 60.6 s, 624×1112, git-ignored).
Script, HeyGen prompt and sources are in the shared doc https://claude.ai/artifact/6wYnC3E3F8qDBRiqguAzip.
IRCTC Tourism tour SCZBG72, from Secunderabad on 20 Jan 2027: Puri and Konark (day 2), Kashi (day 5), Ayodhya (day 6),
Prayagraj (day 7), Baidyanath (day 8). 3AC ₹26,400 per person; on 28 Dec only 3AC had seats.

Final length **45.0 s** (speech ends 42.8 s, end card from 42.6 s). No spoken mid-video follow line: the creator asked
to remove it for this reel. "ఫాలో" is not spoken either (the recording ends on "షేర్ చేయండి!"); the Follow pill
(Instagram) or Subscribe pill (YouTube) pops on screen during the CTA instead.

## The recording vs the script
- Hook: "పోయేలోపు" in place of "చచ్చేలోపు" (softer; captions follow the recording).
- Part 07 adds "మాత్రమే" ("త్రీ ఏసీ సీట్లే మాత్రమే మిగిలినయ్").
- CTA is shorter: "ఇంకా ఏ తీర్థయాత్రలకు పోయిన్రు? కామెంట్స్ ల రాయండి! ఫ్రెండ్స్ కి, ఫ్యామిలీకి షేర్ చేయండి!"
  ("ఈ ఆరింట్ల ఏ గుడి…" and "ఫాలో అవ్వండి" are not in the take).

## Build
```
node tools/render3d.js videos/kashi-train/scenes/platform.js tmp/kashi-train/3d/platform --dur 6.2
node tools/render3d.js videos/kashi-train/scenes/bell.js     tmp/kashi-train/3d/bell     --dur 2.2
node tools/render3d.js videos/kashi-train/scenes/gallery.js  tmp/kashi-train/3d/gallery  --dur 3.4
node tools/render3d.js videos/kashi-train/scenes/gold.js     tmp/kashi-train/3d/gold     --dur 6.4
#   (add --still 0.5,3 to check single frames first; about 3.5-6 s a frame at 1080x1920 on CPU)
python3 videos/kashi-train/render.py --shots          # shot list and timings
python3 videos/kashi-train/render.py --still 3,12     # test frames
python3 videos/kashi-train/render.py                  # out/kashi-train/final_youtube.mp4, final_instagram.mp4, final.srt
python3 videos/kashi-train/make_thumbnail.py [--face wish|smile]
```
- `cd tools/three && npm install` once (three 0.188). `tools/render3d.js` serves the repo to headless Chromium
  (SwiftShader WebGL2) and saves `f_%05d.png` frames; `tools/three/lib.js` holds the shared materials (procedural
  textures, flame, marigold, diya), `envFrom` and the post chain RenderPass → god rays → depth-aware bokeh →
  UnrealBloom → OutputPass with ACES filmic.
- Photos are fetched into `tmp/kashi-train/photos/` (git-ignored) from Wikimedia Commons thumbnails; credits are in
  `upload.txt`. The download script lives outside the repo; re-fetch from the Commons file pages listed below.
- Voice edit: pauses over 0.22 s cut to 0.14 s (with longer beats kept in `cues.py` KEEP), then 1.2×. Cues are
  HeyGen seconds from Whisper word times (`transcript_heygen.json`, `pauses.txt`).

## Shots
| s | Shot | What's on screen |
|---|---|---|
| 0.0 | hook | Avatar full screen, slow push-in, "కాశీ" glows in on the word |
| 3.3 | platform (3D) | Night platform in mist, the train's headlight rays, Secunderabad board; calendar "జనవరి 20"; lock card "ఖర్చెంత? లాస్ట్ ల చెప్త" |
| 9.0 | stations | LED board "ఎక్కే స్టేషన్లు · సికింద్రాబాద్ + ఇంకా చాలా స్టేషన్లు", chip "లిస్ట్ కామెంట్స్ ల" |
| 11.7 | puri | Framed print of the Commons photo (shown whole: CC BY-SA), day chip "2వ రోజు" and 6-dot route progress |
| 13.1 | konark | Ken Burns on the photo |
| 14.2 | aarti | Ken Burns, embers, "5వ రోజు · కాశీ గంగా హారతి" |
| 17.2 | bell (3D) | Brass temple bell swinging, garlands, jali god rays, diya ledge; a big "?" for loop 04 |
| 19.0 | ayodhya, sangam, deoghar | Day chips 6, 7, 8 with Ken Burns photos and credits |
| 25.1 | gallery (3D) | Mandapam wall with the six photos framed, floor diyas, "10 రోజులు · 6 క్షేత్రాలు", హోటల్ ✅ భోజనం ✅, "అన్నీ కలిపి!" |
| 28.1 | gold (3D) | Gold chain on velvet, coins, petals; "ఇక్కడే అసలు ట్విస్ట్…", "పావు తులం బంగారం (2.5 గ్రాములు)… కన్నా తక్కువ!", ₹26,400 counter, "3AC · ఒక్కరికి" |
| 34.2 | seats | LED board: స్లీపర్ ఫుల్ · 2AC ఫుల్ · 3AC సీట్లు ఉన్నయ్ (డిసెంబర్ 28 నాటికి), stamp "3AC మాత్రమే!" |
| 37.1 | link | "బుకింగ్ లింక్ / కామెంట్స్ ల", pointing hand, "బుక్ చేస్కోండి!", small "ఎంట్రీ టికెట్లు, గైడ్ ఖర్చు ఎక్స్‌ట్రా" |
| 38.7 | cta | Avatar full screen, the six photos as thumbnails, comment card, share chip, Follow / Subscribe pill with a tap |
| 42.6 | end card | Logo end card with chime |

The avatar shows full screen only for the hook and the CTA; from the Lead to Body 3 it sits in a gold-ringed circle at
the top right (the creator's ask: "use my face in circle if not needed on screen").

## 3D scenes and the eleven-item look
All textures are generated in code (canvas noise, brick, plaster, granite, velvet, lotus relief); no downloaded models
or textures, no brands.

| Item | platform | bell | gallery | gold |
|---|---|---|---|---|
| Textures | concrete tiles, steel, painted train | granite, brass, marigold | sandstone, red ochre, granite floor | velvet, lacquer, gold, coins |
| Roughness map | wet vs dry floor | worn brass | polished vs rough floor | lacquer vs velvet |
| Normal map | tile grooves, rivets | granite pits, carving | stone blocks | velvet folds, lotus relief on coins |
| Ambient occlusion | baked in corners and under the roof | carved joints | frame edges, wall base | under the chain and coins |
| Key light | headlight spot with shadows | sun through jali | frame spots | key spot with shadows |
| Subsurface | marigold garland on the board | marigold strands | garlands, diya flames | petals, diya |
| Emission + bloom | headlight, lamps, board | jali window, diyas | jali, diyas | diya, gold glints |
| Planar reflection | wet platform mirror | ledge mirror under diyas | floor mirror | lacquered tray mirror |
| Volumetric light | headlight god rays in mist | jali shafts, smoke | jali god rays, beam cones | beam shaft, dust |
| Depth of field | focus on the train nose | bell sharp, wall soft | rack focus diya → wall | focus pull chain → coin |
| ACES filmic | yes | yes | yes | yes |

## Photos (Wikimedia Commons)
| Shot | File | Author, licence |
|---|---|---|
| puri | File:Lord_Jagannath_temple_at_night.jpg | Kalyanpuranand, CC BY-SA 4.0 (shown whole, uncropped) |
| konark | File:16)konark_sun_tample.jpg | Anandbora2024, CC0 |
| aarti | File:Ganga_pooja_in_banaras.jpg | Rituraj Suryawanshi, CC0 |
| ayodhya | File:Shri_Ram_Janambhoomi_Mandir,_Ayodhya.jpg | Prime Minister's Office, GODL-India |
| sangam | File:536_Allahabad_(4236368069).jpg | ptwo, CC BY 2.0 |
| deoghar | File:Baidyanath_temple_and_temple_complex,_Deoghar_17.jpg | Pinakpani, CC BY 4.0 |

Each photo carries an on-screen credit line, and all are credited in the YouTube description.
Icons: Noto Emoji (Apache 2.0), from the `@iconify-json/noto` package, in `assets/icons/`.

## Audio
- Music: original (`score.py`), D major at 96 BPM: tanpura drone, bansuri-like flute, santoor, dholak-like drums,
  temple bells; a riser into the twist and a hit on the price; Dadd9 with a bell on the end card.
- SFX (earshot): whoosh on every cut, train arrival and horn, shutter + twinkle per photo, bell, stamps, coins, ticking
  counter, sparkle on the price, pop on chips, pop and tap on the pill, chime on the end card.
- Mix: music at −15 dB with sidechain ducking; voice 18.9 dB above the music while speaking; −14.4 LUFS, peak −2.3 dBFS.

## Before posting
- Re-check the booking page: if 3AC is full too, the seats and link shots need a new ending.
- Re-check the gold rate: the claim needs 2.5 g of gold above ₹26,400 (₹32,000 at ₹1.28 lakh per 10 g on 28 Dec).
- Pin the 16 boarding stations, the tour code and the link (the reel promises the list in the comments).
