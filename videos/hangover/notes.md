# Hangover science reel: notes

Status (26 Dec 2026): **built** from the creator's two HeyGen takes (see Build below). Script, research table,
HeyGen prompt, title, thumbnail text and pinned comment are in the shared doc
https://claude.ai/artifact/7hhviiSkPbCw71mc9gCgrZ. Hook C ("ఒక్క పెగ్ వేస్తే హ్యాంగోవర్ దిగుతది అంటరు. నిజమా?"),
eleven lines, the standard follow line as line 4, the morning-after drink-driving point saved for the end. Post on
30 Dec (before the 31 Dec party; people search "hangover" on 1 Jan). Length 1:40 at 1.2x, longer than the usual
60-80 s (the creator chose 1.2x; 1.3x would give about 1:33).

**Two takes.** The first HeyGen video (`sources/heygen.mp4`, 1:51) stops after "బండి తీస్తే బ్రెత్ టెస్ట్" in line
10. The creator re-recorded the rest (`sources/heygen_end.mp4`, 22 s, from "బండి తీస్తే" to the end). `render.py`
joins them at 108.30 s, in the pause after "...ఉండొచ్చు.", from 0.20 s before the second take's first word, with the
second take 1.6 dB quieter to match. The framing matches, and the join falls under the breath-test graphics, so it
never shows on screen. Cues after the join are in the joined file's seconds (second-take time + 107.60).

## Why this topic (the reach theory in CLAUDE.md)
- Instagram: a reason to send it (the morning-after point, "December 31 పార్టీకి పోయే దోస్తుకు పంపండి"), one-word
  opinion question ("నిమ్మరసమా, మజ్జిగా?"), a local angle (Telangana home remedies in our slang), the payoff promised
  in the hook ("లాస్ట్ పాయింట్").
- YouTube: "Hangover" is searched on 1 Jan, so the title leads with it. Alcohol is told as science and safety; the
  picture never shows drinking (no glasses, bottles, pouring or cheers), so it stays clear of age limits.

## Build
```
python3 videos/hangover/render.py --shots           # shot list and timings
python3 videos/hangover/render.py --still 3,12      # test frames
python3 videos/hangover/render.py                   # out/hangover/final_youtube.mp4, final_instagram.mp4, final.srt
python3 videos/hangover/make_thumbnail.py [--face shock|smile]
```
- Voice: HeyGen's voice and avatar, two takes joined (lines 1, 4 and 11 on camera, nothing of HeyGen's own graphics; the backdrop is
  plain navy, so no push-in is needed). Pauses over 0.22 s are cut to 0.14 s (line breaks keep about 0.24 s), then
  the whole thing is sped up 1.2x (the creator's choice, 26 Dec, after "do it speed a bit").
- Cues: `cues.py`, HeyGen seconds from Whisper large-v3 word times (`transcript_heygen.json`, run in short chunks
  split at pauses: long chunks made Whisper skip whole sentences) + 0.12 s; line starts are the speech starts.
- Shots (`render.py`, drawing kit `hkit.py`): calendar 31 DEC tears to 1 JAN with fireworks and the morning-after
  head; avatar with the remedies (lemon, buttermilk, coconut), the microscope and the locked "లాస్ట్ పాయింట్" card;
  the x-ray head ("అసలు కారణం?"); the blood-alcohol vial draining over a night-to-morning clock and skyline, the
  "హ్యాంగోవర్ మొదలు!" stamp at zero and "8-16 గంటల తర్వాత"; fever (thermometer); the x-ray body with immune cells
  swarming and inflammation glowing at the head and joints ("ఇన్ఫ్లమేషన్ = వాపు"); the three symptoms and the
  scientist; avatar with the Follow / Subscribe pill (tapped: Following / Subscribed) and "పక్కా నాలెడ్జ్",
  "కొత్త ముచ్చట", "కన్ఫర్మ్!" stamp; the sleep graph (smooth, then broken after midnight; alarm clock; 8 గంటలు;
  yawn); kidneys and the water tap held by the hormone lock that alcohol opens; bathroom, dry mouth, thirst, the water
  meter refilling but the headache staying; "మిత్స్!" stamp, "బీర్ తర్వాత వైన్ = వైన్ తర్వాత బీర్", the 90-person
  grid; light and dark lab flasks with congener molecules and hangover bars; "తెల్లారి ఒక్క పెగ్?" stamped
  అబద్ధం with the hangover curve pushed later and higher; lemon, buttermilk, coconut "దాహానికి మంచిదే" then
  "విరుగుడు కాదు"; a plain unbranded tablet strip, "జాగ్రత్త!", + ఆల్కహాల్ = the liver in danger (Mayo Clinic),
  "డాక్టర్ ని అడగండి"; the unlocked last point, the liver's cog and "గంటకు ~1 డ్రింక్"; coffee and a cold shower
  crossed out, the hourglass; 2 AM to 8 AM with the vial still not empty; the bike, police lights and a generic
  breath tester passing the 30 mg limit; "₹10,000 ఫైన్ + జైలు కూడా" and "బండి తీయకండి, క్యాబ్ బుక్ చేసుకోండి";
  avatar close with the chips, the poll, the send icon and the pill again.
- Icons: Noto Emoji SVGs (Apache 2.0) from the `@iconify-json/noto` npm package, in `assets/icons/`. The fireworks
  emoji has a dark square, so the hook draws its own bursts.
- Music: `score.py`, original, A minor at 112 BPM ("night lab"): the hook is the party through a wall (low-passed
  groove, a clock ticking) cut dead on "నిజమా?"; a steady pulse for the science, a bell lullaby that stutters for the
  broken sleep, drop-like plucks for water, the full groove with hits on the myth stamps, a drone and a held string
  for the paracetamol warning, a riser into the last point, heartbeat and clock under the morning-after, and a
  resolve to C (add9) with the bell motif on the end card. Ducked about 19 dB under the voice.
- SFX (earshot): a whoosh on every scene change (whip, flash, dissolve and cut each have their own), paper rip on the
  calendar, stamp presses, a pop and a tap on the follow pill, a snore and an alarm for sleep, drips and a lock for the
  water hormone, typewriter ticks on the 90 counter, a warning pulse on జాగ్రత్త, a motorcycle and a far siren for
  the breath test, a hit and a cash register on the fine, the chime on the end card.
- Captions: Telugu script (Ramabhadra), English words in Telugu letters (యూస్ఫుల్ ఇన్ఫర్మేషన్, ఫాలో, నాలెడ్జ్,
  కన్ఫర్మ్, మిత్స్, ఇన్ఫ్లమేషన్); only "Mayo Clinic" and "Ramu Swift Facts" stay English.

## Facts used (all in the doc's research table)
- Hangover begins as blood alcohol returns to zero, about 8-16 h after drinking (Verster 2008).
- Inflammation is the leading explanation (PMC 2020 review; Išerić, Scholey, Verster 2024); dehydration explains
  thirst, not the hangover (NIAAA, Cedars-Sinai).
- Sleep: you fall asleep faster but sleep is disrupted in the second half of the night (NIAAA).
- Order of drinks makes no difference: 90 volunteers (University of Cambridge, 2019). Darker drinks: more congeners,
  worse hangovers (Rohsenow 2010).
- "Hair of the dog" delays it and makes it worse; paracetamol with alcohol can harm the liver (Mayo Clinic).
- Only time sobers you up, about one standard drink an hour; coffee does not (Cleveland Clinic).
- India: 30 mg per 100 ml blood limit; first offence ₹10,000 fine or up to 6 months (MV Act Section 185).
