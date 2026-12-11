# Gold history: "ఇప్పుడు Gold కొనాలా, Wait చేయాలా?"

Follow-up to `videos/gold-check/` (same series look). Status: first full render 11 Dec 2026.

## Inputs
- `sources/avatar.mp4` (git-ignored): HeyGen avatar, 77.02 s, 624x1112 (rotated 1112x624), 25 fps, -19.6 LUFS,
  no burned-in captions. A 1080p download from HeyGen would look sharper; re-run `render.py` after swapping it.
- No music sent: original generated music (`tools/make_music.py` upbeat, like the last gold video).
- `../gold-check/thumbnail.jpg`: shown in the "Last video" callback.

## How the render works (`render.py`)
- The voice plays 1.05x from 0.75 s (pitch kept), so the reel is 73.0 s. Every time in the script is output time:
  out = (source - 0.75) / 1.05.
- Section starts are the pause ends in the voice (`pauses.txt`, 34 sentences; each pause lands on a sentence end of
  the script). Cue words inside a sentence (e.g. "అరవై మూడు", "ఇరవై ఐదు వేల") are placed by syllable count. No
  speech-to-text model was used (the creator chose the pause method; Whisper's model host is blocked here).
- Avatar shots: lowered full-screen avatar like the last video, with jump zooms on the face (punch-in + flash on
  "ఇప్పుడు twist!").
- Graphic scenes are drawn frame by frame in Pillow over the blurred avatar, with the avatar in a gold ring at the
  bottom-left: callback (last video's thumbnail + ✅), coins piling up (mom story), the price line chart (draws
  itself, then zooms into 2016-2026 with the 2026 drop in red), three outlook tiles, the reserves bar chart (India
  highlighted, a gap row for Switzerland #7), homes + temples + gold bars with the 25,000 t reveal, the six
  countries stacking into one bar and the households bar passing it, and the coin pile again for the close.
- Cards (navy, gold border, Inter + Noto Sans Telugu + colour emoji) in the top third from y 292; the corner label
  "America vs మన ఇళ్లు 👀" runs from the hook to the twist. Footer "Not financial advice - do your own research"
  from the outlook to the comment ask.
- Captions: Ramabhadra, Telugu script (English for countries, RBI, World Gold Council), MarginV 390 so they end at
  y 1530, above the bottom 20 % UI zone.
- Audio: voice +3 dB, music -10 dB ducked by the voice, SFX (whoosh per cut, pops per card, coin clinks, riser +
  boom + shimmer on the twist / 25,000 t / households passing the six countries, chime on the end card), then gain
  to -14 LUFS with a -1 dBFS limiter.
- `--preview` renders only the section 8 window (49.9-60.9 s); `--still T` writes a layout test frame with the
  safe zones marked; `--reuse` keeps the rendered shots and cards and redoes captions, audio and the mix.

## Section map (output time)
| # | Section | Cue | Starts |
|---|---|---|---|
| 1 | Hook | మీ ఇంట్లో ఉన్న gold | 0.2 |
| 2 | Callback | Last video లో | 6.3 |
| 3 | Mom story | పది సంవత్సరాల క్రితం మా అమ్మ | 11.2 |
| 4 | Price history | ఎందుకంటే 1964 లో | 18.6 |
| 5 | Dip | కానీ dips కూడా | 25.5 |
| 6 | Outlook | Next మూడు months | 30.2 |
| 7 | Reserves | ఇప్పుడు twist! | 38.3 |
| 8 | Household reveal | కానీ మన ఇళ్లలో, గుడుల్లో | 44.8 |
| 9 | Close | అందుకే మా అమ్మ లాగా | 61.2 |
| 10 | Comment + CTA | మీ ఇంట్లో మొదటి ... Comment లో | 67.0 |

End card (logo + "Follow Ramu Swift Facts") from 70.05 s, on "Ramu Swift Facts ని follow చేయండి".

## Fact checks
- Chart: the creator's verified yearly averages only (bankbazaar.com is blocked here, so missing years 1974-79,
  1986-88, 2008-09, 2011-15 and 2025 are left out and the line joins the known points). 2026 points are market rates.
- "Today ~₹1.28 lakh": IBJA Gold 999 on 09/12/2026 was 1,28,075 (AM) / 1,28,701 (PM) per 10 g (frame from the
  gold-check video).
- Six countries: 8,133.5 + 3,349.1 + 2,451.8 + 2,437.0 + 2,409.6 + 2,264.3 = 21,045.3 t.
- India is #8; Switzerland (#7) is not in the given list, so the bar chart shows a gap row before India.

## Thumbnails and upload text
- `make_thumbnail.py`: avatar on the right, four face options from the original avatar (`--all`): shock 60.85 s
  (`thumbnail.png`), excited 45.70 s, head tilt 63.80 s, smile 29.00 s. A mini
  60-year price graph on the left (1964: ₹63, Jan 2026: ₹1.76 L, today ~₹1.28 L in red), and the video title as
  the big text, at the creator's request: "ఇప్పుడు Gold కొనాలా," (Gold in gold), big gold "Wait చేయాలా? 🤔", red
  pill "60 ఏళ్ల Graph చెప్పే నిజం!" (Gold, Wait and Graph in English, as in the title). Text block y 1052-1419,
  inside the 3:4 area.
- `upload.txt`: the creator's YouTube title, Instagram caption, description with sources and hedges, tags,
  before-posting checklist, Tenglish backup.
