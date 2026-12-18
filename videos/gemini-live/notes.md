# Gemini Live reel: ChatGPT Skydive hook → Gemini Live screen sharing

Status (18 Dec 2026): script v1 drafted in the shared doc ("Gemini Live reel: HeyGen script"), waiting for the
creator's edits and their Gemini Live screen-sharing recordings. Next step: cut the
useful clips, then write the script around them. Don't build until the creator says "build".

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
