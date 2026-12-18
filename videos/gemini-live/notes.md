# Gemini Live reel: ChatGPT Skydive hook → Gemini Live screen sharing

Status (18 Dec 2026): **built** in the Nipah house style (the creator asked for it: "it went huge viral"). The
HeyGen render arrived the same day (106.6 s, 546x972). See "Build" at the end.

## Idea (creator)
Open with the viral ChatGPT Skydive hook, then build hype for Gemini Live, using the creator's own Gemini Live
screen-sharing clips.

## Facts so far (check again before the script)
- **ChatGPT Skydive** (OpenAI, launched mid-December 2026): sees your screen, listens and acts on the computer by
  voice (clicks, types, edits). Viral demos: video editing, games, eBay sniping, Figma screens.
  - ChatGPT desktop app for **macOS only**; Windows "being worked on", no date.
  - **Pro** (and Business Premium) only; not in Go or Plus. India is not excluded (only EEA, UK, Switzerland).
  - India price of Pro: one source says ₹10,699 a month with GST, another says ₹19,900. **Conflicting: confirm
    on openai.com/chatgpt/pricing before using a number.**
  - Privacy: it needs a live feed of the screen and the mic; OpenAI says no video or audio is kept or used for
    training, but a transcript may be saved.
- **Gemini Live screen sharing** (Google): sees your phone screen (or camera) and talks with you about it, live.
  - Free for all Android users with the Gemini app since April-May 2025 (not free on iPhone). Coverage is from 2025:
    confirm on the creator's phone that it still shows "Share screen with Live" without a subscription.
  - Start: open the Gemini overlay → "Share screen with Live". Stop: "Stop sharing" in the notification shade.

## Honesty line for the script
Skydive **does** things on the computer; Gemini Live **sees and tells you** what to do, it doesn't tap for you.
So the pitch is not "Gemini does the same for free". It is closer to: "Skydive needs a Mac and a Pro plan; on the
Android phone in your pocket, Gemini Live can already see your screen and guide you, in Telugu, without a
subscription." No claims we can't show in the creator's own clips.

## Hook footage
OpenAI's launch video and other people's viral demos are not ours to reuse (YouTube Content ID, Instagram
takedowns). Plan: recreate the hook with motion graphics (a laptop screen with the cursor moving on its own, a
voice bubble, "Skydive" headline cards), or a quick shot of news headlines with credit. No OpenAI logo on our
thumbnail.

## Clip wishlist (Gemini Live screen sharing on the creator's Android phone)
Record with the phone's screen recorder set to "media + mic" so Gemini's voice and the creator's are both in it.
Talk in Telugu where possible (checks whether Gemini answers in Telugu, the big local hook).
1. A confusing settings screen (storage full, a hidden setting): Gemini says where to tap.
2. A suspicious SMS or WhatsApp message: "ఇది scam ఆ?" (fits the channel's safety topics).
3. An English letter, bill or form: "Telugu లో explain చెయ్".
4. Shopping: two phones or products on Flipkart or Amazon: "ఏది better?".
5. An English reel or YouTube video: "ఇది ఏం చెప్తుంది?".
6. Maps or a train/bus booking screen: plan a trip.
7. A homework or exam question on screen.
Privacy: avoid real names, numbers, UPI IDs, addresses and OTPs on screen; anything left gets blurred.

## Recording 1 (19 Dec): `sources/screen1.mp4`
Gemini app on the creator's Android phone, asked by voice in Telugu to send WhatsApp messages to a contact called
Prabhu. Not screen sharing. 143.7 s, 418x928, **no sound** (the audio track is silent). Three runs:
- 11-86 s: "WhatsApp open చేసి ప్రభు ki hi from Google Gemini అని మెసేజ్ పెట్టు." Several contacts match "Prabhu"
  (list with names and phone numbers: blurred); "ఈ లిస్ట్ లో లాస్ట్ నెంబర్." works; card "Hi from Google Gemini";
  "లేదు నువ్వు పంపించేసేయ్" → Gemini: Android security rules mean you tap Send yourself; a Focus-mode popup (cut);
  "ప్రభుకి ఆ మెసేజ్ విజయవంతంగా వెళ్ళింది."
- 86-108 s (best): "తిన్నావా ఏం చేస్తున్నావ్ అని మెసేజ్ పెట్టు." → card with the Telugu message → "పంపించేసేయ్." →
  "ఆ మెసేజ్ కూడా ప్రభుకి వెళ్లిపోయింది."
- 117-143 s: a repeat with the contact list again; not used.
- Cut: the idle "Your move, Sai!" start, waits while text streams, the Focus popup, the third run.

`cut_clips.py` writes `out/gemini-live/clips/`: `clip1_telugu_message_sent.mp4` (8.0 s),
`clip2_pick_contact_and_send.mp4` (9.1 s), `clip3_you_tap_send.mp4` (5.3 s).

Script impact: this feature acts (it sends the message after you confirm), so it is closer to Skydive than screen
sharing. Script v2 in the doc is built on these action clips instead of screen sharing.

## Recording 2 (19 Dec): `sources/screen2.mp4`
Gemini overlay on the home screen, then Google Maps opens and starts driving navigation by itself. 33.5 s, 560x1242.
The audio has only the Maps voice ("Turn left" at 25.6 s); the creator's request to Gemini is neither heard nor
shown, so the destination is unknown (route: 220 km, 4 hr 55 min). Ask the creator before naming it in a caption.
- 0-20 s: Gemini listening on the home screen. 20.2 s: Maps opens. 22.3 s: satellite view with the position dot.
  23.2 s: "Finding best route…". 24.9 s: navigation starts. 25.5-26 s: the turn banner slides in. 30.6 s: a Maps
  menu popup (not used).
- Privacy: the map shows the creator's live location (village and road names, the position dot). The satellite view
  is fully blurred; in navigation the map, the status bar and the edges around the turn banner are blurred, and the
  banner slide-in is blurred too. The turn banner, the "Then" chip and the ETA bar stay sharp.
- Cut: the long idle wait on the home screen, the Maps menu popup, the end.

`clip4_maps_navigation.mp4` (6.7 s, with the Maps audio): listening → Maps opens → "Finding best route…" →
navigation on, "Turn left".

For the next recordings: set the screen recorder to record **media + mic**, so the request to Gemini is heard.

## Recording 3 (19 Dec): `sources/screen3.mp4`
Gemini Live overlay on the home screen. 72 s, 560x1242, **no sound** again, and no text on screen, so what was asked
is unknown. The Live bubble moves while Gemini talks (about 15-27, 41-48, 50-57, 64-67 s).
- 21.2 s: Google Docs result cards pop up ("vMotion Optimizat…" and a second one cut off at the edge). The titles look
  like work files: blurred; "Google Docs" and "Open" stay readable.
- 49.5 s: Google Drive confirmation, "Are you sure you want to proceed with this action? video_generation_0", Cancel
  and Delete greyed out until 55.1 s. 59.0 s: the dialog and the cards close with no visible tap, so the recording
  doesn't show whether Delete or Cancel was pressed. Ask the creator; the clip stops while the choice is open.
- Cut: the long idle and talking stretches with nothing changing on screen, the close at 59 s, the end.

`clip5_docs_found.mp4` (5.4 s): Gemini Live talking → the Docs cards pop up.
`clip6_drive_asks_before_delete.mp4` (6.2 s): the Drive "are you sure?" dialog → Cancel and Delete become active.
Script use: clip 6 shows Gemini asks before a delete, which fits the safety line (line 9).

## Recording 4 (19 Dec): `sources/screen4.mp4`
Gemini Live overlay on the home screen switching settings. 34.4 s, 560x1242, **no sound**. Nothing private on screen.
- 1.1 s Bluetooth on · 6.8 s Flashlight card, already on · 14.9 s flashlight off · 21.2 s Bluetooth off ·
  26.5 s Do Not Disturb on · 31.8 s Do Not Disturb off.
- Cut: the waits while Gemini talks, the switch-offs and the repeated Bluetooth card.

`clip7_settings_by_voice.mp4` (5.5 s): Bluetooth on → Do Not Disturb on → Flashlight on (held), for line 6. Wi-Fi and
airplane mode are not in the recording.

## Final script (in the doc)
10 lines, about 65 s, plus a clean HeyGen agent script (no labels, pauses as dots). Lines 1, 3, 9, 10 on camera.
Gemini is called అది. Dropped: the "which Prabhu" line (clip 2) and the Docs search line; clip 5's file list now leads
into the delete confirmation (line 7). Line 6 (settings by voice) uses clip 7. Line 9 is the awareness line: if you aren't familiar with it or don't understand what it will
do, don't tap Allow and don't use AI for it; never near bank apps, OTPs or payments.

## Build (18 Dec 2026)
`render.py` (scenes, clips, captions, audio, mix), `cues.py` (cue times and caption lines), `gfx.py` (drawing kit,
copied from the Geminids reel) and `make_thumbnail.py`. The screen recordings come from `cut_clips.py`, so run that
first on a fresh checkout (it writes `out/gemini-live/clips/`). Run from the repo root:

    python3 videos/gemini-live/cut_clips.py              # the 7 blurred clips → out/gemini-live/clips/
    python3 videos/gemini-live/render.py                 # full build → out/gemini-live/
    python3 videos/gemini-live/render.py --still 12,45   # a sheet of stills → tmp/gemini-live/stills_sheet.jpg
    python3 videos/gemini-live/render.py --window 30 40  # a short preview
    python3 videos/gemini-live/render.py --reuse         # keep the picture, redo captions, audio and mix
    python3 videos/gemini-live/make_thumbnail.py --face smile|wow|excited

- HeyGen render: `sources/heygen.mp4` (git-ignored), 546x972 portrait (stored 972x546 with rotation), 25 fps.
- Voice edit: pauses over 0.40 s cut to 0.30 s, then 1.12x (pitch kept): 106.6 s → 85.7 s (speech ends 84.0 s,
  end card from 82.3 s). Cue times from Whisper large-v3 (`transcript_heygen.json`, silences in `pauses.txt`).
- The voice follows the final script, including "Wi-Fi … airplane mode" in line 6. Whisper garbled two English
  stretches ("Final decision మనదే", "files, apps"); their words are dropped from the transcript and those cues come
  from the pauses.
- Nipah style: every line has its own drawn scene, the avatar sits in a gradient ring at the bottom-left, and goes
  full screen only where the voice talks straight to the viewer: "ఆ plan ధర ఎంతో తెలుసా?", "కానీ ఒక్క మాట,
  జాగ్రత్తగా వినండి", and the closing question. Numbered header chips 1-4 for the demos, icon chips elsewhere,
  the creator's 9 English cards, source footers.
- Scenes, in order: trending feed with "ఈ వారం VIRAL! 🔥" and a parachute dropping onto "ChatGPT Skydive!"; a
  laptop whose cursor clicks through six apps by itself, the voice pill, the mouse crossed out, "పనులన్నీ
  అయిపోతాయి!"; "కానీ…", the "ఒక CATCH ఉంది!" stamp, a lock dropping on the laptop, "ChatGPT Pro plan ఉంటేనే",
  "Mac లో మాత్రమే"; the price tag counting up to ₹10,000+ with 😱 and flying money; "Tension వద్దు! 😎", an
  Android phone with a Gemini-style sparkle listening, four task icons ticking, the "నేను TRY చేసా!" stamp;
  then the creator's recordings in a phone frame on the right with the chat on the left:
  1 WhatsApp (clip 1: the Telugu request, "✅ తెలుగులోనే message రెడీ", "✨ పంపమంటారా?", "🗣️ పంపించేసెయ్!",
  "✅ వెళ్లిపోయింది!" with an envelope flying off), 2 Maps (clip 4, ticks for "Maps open" and "Navigation start"),
  3 Settings (clip 7 beside five quick-settings tiles that light up as the voice names them, "టక్కున ON! ⚡"),
  4 "అడిగాకే చేస్తుంది" (clips 5 → 6 → 3: the file list, the Drive "are you sure?" dialog with "✨ పక్కా నా? 🤔",
  the Send card, "Final decision మనదే! 👍"); Skydive (Mac + ₹10,000) VS Gemini (మన జేబులోనే) with "మన
  తెలుగులోనే! ✅"; the warning on a warmer, calmer background: messages, files and apps flying from a phone to a
  robot, "అలవాటు లేదా? / అర్థం కాలేదా?", a permission dialog where the finger hovers over Allow and never taps,
  Allow crossed out, "AI ని వాడకండి!", then Bank apps / OTP / Payments with no-entry signs and "అస్సలు వద్దు!";
  the avatar full screen with task pills, "ఏ పని నచ్చింది?", "Gemini కి ఫస్ట్ task?", "Comments లో రాయండి! 👇";
  the logo end card.
- Clip sync: each clip runs on a time map so its moments land on the voice: the WhatsApp card on "message రెడీ
  చేసి", the question on "పంపమంటారా", the reply on "పంపించేసెయ్", the sent line on "వెళ్లిపోయింది"; Maps opens on
  "Maps open చేసి", navigation on "navigation"; Bluetooth flips on "Bluetooth", DND on "Do Not Disturb", the
  flashlight card on "టక్కున on"; the Drive dialog on "వెంటనే delete చేయలే", its buttons on "పక్కా నా?".
- Honesty: footers say "నా phone లో నా test" and what was blurred. Wi-Fi and airplane mode aren't in the recording,
  so their tiles light only as the voice names them, with the footer "Wi-Fi, airplane mode కూడా: Google help page
  ప్రకారం". The price footer gives both India Pro tiers (₹10,699 or ₹19,900 a month with GST). The first name
  "Prabhu" stays on the WhatsApp card, as in the script; the contact list with numbers was cut.
- Audio: original music (tools/make_music.py): "upbeat" for the hook and the demos, crossfading to the steady
  "awareness" bed for the warning and back for the close; sidechain-ducked, the voice sits 19.3 dB above the music
  while speaking. Whoosh on every scene change, pops on headers, cards and bubbles, clicks for the cursor and the
  tiles, ticks for the price counter, a riser and boom into the price, a zap on "టక్కున on", soft thuds (no
  playful sounds) in the warning, a chime on the end card. Mixed to -14.2 LUFS, peak -1.2 dBFS.
- Captions: 90 chunks, Ramabhadra, snapped to Whisper word starts; Telugu script, English only for names (ChatGPT
  Skydive, ChatGPT Pro, Android, Gemini, WhatsApp, Google Maps, Wi-Fi, Bluetooth, Drive, the "Allow" button, Ramu
  Swift Facts). `out/gemini-live/final.srt`.
- Thumbnails: `thumbnail.png` (smile, 40.9 s in the HeyGen file) and `thumbnail_wow.png` (surprised "O", 19.6 s,
  the price reaction); an excited option is one flag away (`--face excited`, 4.1 s). Key text inside y 240-1680.
- Art licences: `assets/README.md` (Noto Emoji Apache 2.0; no brand logos drawn).
- Name (creator, 18 Dec): the feature in the recordings is **Gemini Live**, so every drawn label, card, header chip,
  the thumbnail pill and upload.txt say "Gemini Live". The voice says "Gemini", so the captions keep "Gemini" to match
  the speech.
