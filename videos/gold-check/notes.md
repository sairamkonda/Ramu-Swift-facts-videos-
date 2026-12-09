# Gold check reel (BIS hallmark + ibjarates.com): notes

Status: waiting for the HeyGen render (`sources/avatar.mp4`). The creator's full spec (script, edit plan, 8 English cards,
caption rules, steps) was pasted in chat on 9 Dec 2026. Show the timestamp plan and wait for OK before rendering.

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
