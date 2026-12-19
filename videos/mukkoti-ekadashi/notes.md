# Mukkoti Ekadashi at Dharmapuri

Status: script being finalized by the creator (research and HeyGen script in the shared doc). Clips cut from the
news report while waiting. Nothing built yet.

## Inputs (in `sources/`, not in git)
- `abn_dharmapuri.mp4`: ABN Andhra Jyothy news report on the Dharmapuri preparations (1280x720, 107 s). Third-party
  footage with a faint ABN watermark burned into the picture.
- `dharmapuri_night_photo.jpg`: night photo of the temple in lights (780x470, source not known).
- `clips/`: the shots cut by `cut_clips.py`.

## Clips (`cut_clips.py`)
Each clip keeps only the report's footage window (x 52-1228, y 114-554): no ticker, logo or handles, and no audio
(the report's audio is the anchor's voice-over). 1176x440, 29.97 fps, so in a 9:16 reel they fill a band across
the middle (see `out/mukkoti-ekadashi/clips_review.mp4`), not the full screen.

| # | Clip | Length | Shows |
|---|---|---|---|
| 01 | gopuram_night | 1.1 s | Rajagopuram in colour lights, night |
| 02 | facade_lights | 3.0 s | Decorated gate facade with deity panels, night |
| 03 | led_swami | 2.4 s | Swami in LED light art, night |
| 04 | vimanam_gold | 2.8 s | Golden-lit vimanams at dusk |
| 05 | entrance_board | 2.6 s | Main entrance board "Sri Laxminarasimha Swamy Temple, Dharmapuri", day |
| 06 | shrine_queue | 2.3 s | Small shrine with queue barricades, day |
| 07 | queue_lane | 3.5 s | Queue lane lined with barricades |
| 08 | lights_worker | 2.9 s | Worker fixing lights on the temple wall |
| 09 | decorated_door | 3.0 s | Decorated doorway in an orange frame (check whether it is the uttara dwaram) |
| 10 | idols_prep | 3.9 s | Priest readying the brass utsava idols (news location tag top-left) |
| 11 | godavari_crowd | 2.6 s | Devotees at the Godavari bank (news location tag top-left) |

Skipped: the anchor (0-6 s), officials and police walk-throughs (24-27, 30-33, 90-98 s), the EO interview
split-screen (33-87 s, its B-roll repeats the shots above at half size), and a 0.6 s night shot at the end.

## Gaps for the script
No shot of the Yama Dharmaraju shrine, the Godavari turning south, the 3 AM abhishekam or the gate opening. The
creator's own footage from Dharmapuri would cover these (and avoids reusing a news channel's footage).
