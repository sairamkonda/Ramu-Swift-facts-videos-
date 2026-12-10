# Gold check reel (BIS hallmark + ibjarates.com): notes

Status: first full render done 10 Dec 2026 (`python3 videos/gold-check/render.py` → `out/gold-check/final.mp4`, 79.9 s,
`final.srt`, `contact_sheet.jpg`). The creator's spec (script, edit plan, 8 English cards, caption rules) was pasted in chat
on 9 Dec 2026; "is it done" on 10 Dec was taken as the go-ahead on the timestamp plan.

## How the render works
- `render.py` has its own pipeline (build_reel can't do the avatar circle, building cards, reveal or spotlight):
  shots → exact-frame pieces → cards layer (qtrle with alpha) → badge, end card, Ramabhadra captions, music + SFX.
- Line breaks in the voice: build_reel's best fit (in `UNITS`); caption chunks are placed by a second best fit that
  prefers pause onsets and wants long pauses where the script has punctuation.
- Audio: voice +3 dB, generated "upbeat" music at -8 dB ducked (ratio 6) → voice about 20 dB above the music under
  speech, -16.6 LUFS, peak -0.8 dBFS. SFX: whoosh per cut, riser + boom into the reveal, pop per card step, ding on
  the 916 row, chime on the end card.
- `--reuse` keeps the rendered shots and cards layer and only redoes captions, audio and the final mix.
- HUID card (`make_huid_card.py`) is an illustration marked SAMPLE; its fields appear as the voice names them.
- HeyGen's own auto-edit of the script (`sources/heygen_edit.mp4`, 81 s, different voice take) was sent on 10 Dec.
  Two of its graphics are reused as framed cards, retimed to our voice and cropped above HeyGen's burned-in captions:
  "MCX LIVE GOLD MARKET" (33.7-46.4 s, replaces the MCX avatar shot and English card 4) and "BEFORE YOU BUY: PRICE
  CHECK" (63.0-69.3 s, replaces that avatar shot and card 7). Not used: its "3 authenticity marks" panel (generic
  ring photos), its BIS Care result mock (imitates the app, names a jeweller), and the parts our reveal / 916
  spotlight already cover.
- Avatar is 624x1112 from HeyGen; a 1080p download would be sharper (re-run render.py, nothing else changes).
- Thumbnails (`make_thumbnail.py`): thumbnail.jpg (shock face, avatar 18.56 s) and thumbnail_doubt.jpg (head-tilt
  "really?" face, 1.20 s). Website kept off the thumbnail and title on purpose; gold "22K 916 ?" coin, no BIS logo.
- `upload.txt`: Instagram caption, YouTube title, description and tags in Telugu script with a Tenglish backup.
## Spec highlights
- 1080×1920, 30 fps, H.264 + AAC, `-preset veryfast`, output `final.mp4` + a 6-frame contact sheet
- Avatar full screen: hook, 3 marks, MCX, closing (from "మీరు షాప్‌కి వెళ్ళే ముందు")
- bisapp full screen + avatar circle (bottom corner): "BIS Care యాప్ ఇన్‌స్టాల్ చేసి…" → "…వెయిట్ కూడా వచ్చేస్తాయి!"
- "ibjarates.com" pop/zoom reveal, then ibjarates + avatar circle → "…నైన్-వన్-సిక్స్ రేట్ చూడండి", zoom/highlight the 916 row
- English cards (top third, bold, emoji as images), Telugu captions in Ramabhadra only (bottom third, 3–5 words, digits
  and English abbreviations), blur personal details. Standing rules add: music + SFX, corner badge, end card

## Sources checked
`ibjarates.mp4` (1:21, 1080×2400, silent): 0:00–0:15 home + live table 09/12/2026, Gold 916 ₹1,17,317 AM / ₹1,17,890 PM per
10 g; 0:20 + 0:28 note "rates without 3% GST and making charges"; 0:75–0:80 clean table. Skip 0:52–0:54, 0:73 (IBJA contact
emails/phones), 0:31–0:36 (PDF).
`bisapp.mp4` (2:03, 1080×2400, silent): 0:13 splash; 0:15–0:27 home → Verify HUID; 0:27–0:28 "Enter 6-digit HUID" screen.
No HUID entered, no result. Skip 0:30–0:31 (Instagram notification with channel name + another user's handle),
0:53–0:56 (lab contacts), 0:90–1:03 (map of the creator's area, location permission).

## Fact-check (9 Dec 2026)
- BIS Care photo + weight: not on BIS's official page; third-party guides say only recently hallmarked pieces show
  photo/weight. Suggested to the creator: hedge the line or record a real HUID result
- IBJA: IBJA's spot-polling PDF says rates are displayed around 12:05 PM and 5:05 PM on business days ✅
- MCX close 11:55 PM is the US-winter schedule (shifts to 11:30 PM around mid-March) ✅ for December

## Fonts
`fonts/Ramabhadra-Regular.ttf`: Telugu + Latin subsets from @fontsource/ramabhadra 5.3.1 merged (OFL, license in
`fonts/LICENSE-Ramabhadra.txt`). No "·" glyph, so don't use it in captions.
