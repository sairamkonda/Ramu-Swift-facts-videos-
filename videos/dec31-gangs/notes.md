# Dec 31 "రెండు గ్యాంగ్‌లు" reel: party gang vs దుప్పటి gang

Posted on the night of 31 Dec 2026. The creator's idea: a relatable "two kinds of people on Dec 31" reel that both
the party crowd and the people who keep it a normal day share, with the Janus payoff (January is named after the
two-faced Roman god who looks at the old year and the new one, so both gangs are right). No mid-video follow line
(the creator asked to drop it for this reel); the closing CTA says follow.

## Script v2 (as recorded, 123 words; HeyGen voice, reel 44.4 s)

| # | Part | Line |
|---|---|---|
| 01 | Hook | డిసెంబర్ 31 రాత్రి, మనుషులు రెండే రకాలు! మీరు ఏ రకం? |
| 02 | Lead | ఒక గ్యాంగ్ పార్టీ, ఇంకో గ్యాంగ్ తొమ్మిదికే దుప్పటి! ఎవరు కరెక్ట్? లాస్ట్ ల తేలుస్త! |
| 03 | Body 1 | పార్టీ గ్యాంగ్ ప్లాన్ మూడు రోజుల ముందే. DJ సౌండ్, పాటలు, స్టెప్పులు! గ్యాంగ్ల ఒకడు పన్నెండు కాకముందే టైట్ అయ్యి, అందరినీ హగ్ చేస్కోని "నువ్వే నా ప్రాణం రా" అంటడు! వాడికి బండి కీస్ మాత్రం ఇయ్యకండి! |
| 04 | Open loop | మరి రెండో గ్యాంగ్ ఏం చేస్తది? |
| 05 | Body 2 | రెండో గ్యాంగ్‌కి, ఇది మామూలు రాత్రే. అమ్మ చేసిన అన్నం, టీవీల పాత సినిమా, తొమ్మిదింటికే నిద్ర. పన్నెండు కొట్టేటప్పటికి గురకలు! పొద్దున్నే లేచి, గుడికో, పనికో! |
| 06 | Open loop | ఇక్కడే ట్విస్ట్… జవాబు జనవరి పేరులనే ఉన్నది! |
| 07 | Body 3 | జనవరి పేరు, రోమన్ దేవుడు జానస్ నుంచి వచ్చింది. ఆయనకు రెండు ముఖాలు. ఒకటి పాత ఏడాదిని చూస్తది, ఇంకోటి కొత్త ఏడాదిని. అరిచి సెలబ్రేట్ చేసినా, సైలెంట్‌గా పడుకున్నా, ఇద్దరూ కరెక్టే! |
| 08 | CTA | మీరు ఏ గ్యాంగ్? పార్టీనా, దుప్పటా? కామెంట్ చేయండి! మీ పార్టీ దోస్తుకు, మీ దుప్పటి దోస్తుకు ఈ వీడియో పంపండి, ఫాలో అవ్వండి! |

The drunk friend is "టైట్" (slang) with a road-safety line ("బండి కీస్ ఇయ్యకండి"); no drinking is shown (no glasses,
bottles or pouring), per the alcohol rule.

## Fact check
- January comes from Latin *Ianuarius*, the month of Janus, the Roman god of doors, gates and beginnings, shown with
  two faces looking in opposite directions (past and future). Standard etymology (Oxford, Merriam-Webster, Britannica).

## Timing
Cues come from the pause map (`pauses.txt`, silencedetect -35 dB / 0.2 s), phrase by phrase (`cues.py`). Whisper
large-v3 heard the first 10 s word for word as the script and was then stopped to free the CPU for the 3D render on
the night; every other pause falls at a comma or full stop of the script. Caption chunks inside a phrase are timed by
syllable share.

## Build
```
node tools/render3d.js videos/dec31-gangs/scenes/colony.js tmp/dec31/3d/wide  --w 720 --h 1280 --dur 4.0 --params '{"shot":"wide"}'
node tools/render3d.js videos/dec31-gangs/scenes/colony.js tmp/dec31/3d/party --w 720 --h 1280 --dur 6.0 --params '{"shot":"party"}'
node tools/render3d.js videos/dec31-gangs/scenes/colony.js tmp/dec31/3d/quiet --w 720 --h 1280 --dur 3.5 --params '{"shot":"quiet"}'
#   (add --still 1.5 to check one frame first; about 4-5 s a frame at 720x1280, three renders in parallel)
python3 tools/commons.py fetch tmp/dec31/photos '{"janus": "File:Janus_coin.png"}'
python3 videos/dec31-gangs/render.py            # --shots, --still 3,12, --reuse
python3 videos/dec31-gangs/make_thumbnail.py    # --face smile for the second option
```
- The 3D shots were rendered at 720x1280 (scaled up in the composite) to post on the night; the depth of field and
  bloom hide the scaling. Rendering at 1080x1920 takes about 8.6 s a frame.
- `scenes/colony.js`: a Telangana colony lane at night. Party house (pale yellow plaster, string lights, DJ beams,
  dancers on the terrace, a lit "2027" sign, fireworks) next to the quiet house (mint plaster, dark windows, one
  window with the TV and a blanket-wrapped sleeper on the sofa, a tulsi pot, a scooter at the gate). Eleven-point look:
  generated plaster/asphalt/wood textures with roughness, normal and AO maps; the sodium street lamp as key light with
  shadows; transmission on tulsi leaves (subsurface); emissive bulbs, sign and fireworks with bloom; the wet road as a
  planar mirror; lamp and DJ beams through smoke (volumetric); depth of field with focus pulls; ACES filmic.
- 2D on top: the midnight wall clock, the January calendar card, emoji stickers (Noto, `assets/icons`), chips,
  captions, badge, pill, end card with "హ్యాపీ న్యూ ఇయర్ 2027".
- Music: `score.py`, original (124 BPM party groove with a dappu-like tom, a needle-stop into a music-box lullaby
  for the quiet gang, a riser and gong-like hit for the twist, bells for Janus, both together on "ఇద్దరూ కరెక్టే").
  Voice is 19.3 dB above the music while speaking. Whoosh on every scene change, chime on the end card (earshot).

## Credits
- Janus coin: Roman Republic quadrigatus, `File:Janus_coin.png`, public domain (PD-old), Wikimedia Commons.
- Everything else (3D scenes, textures, music) made in code for this video; icons are Noto Emoji (Apache 2.0).
