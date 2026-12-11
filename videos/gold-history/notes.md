# Gold history: "ఇప్పుడు Gold కొనాలా, Wait చేయాలా?"

Follow-up to `videos/gold-check/` (same series look). Status: planning; waiting for the creator's OK on style and timing.

## Inputs
- `sources/avatar.mp4`: HeyGen avatar, 77.02 s, 624x1112 (rotated 1112x624), 25 fps, -19.6 LUFS. No burned-in captions.
- No music sent: use original generated music (`tools/make_music.py`, upbeat like the last gold video).

## Section map (from speech pauses, `pauses.txt`; every pause lands on a sentence end)
Output time assumes 1.05x speed starting at 0.75 s: out = (src - 0.75) / 1.05.

| # | Section | Cue | Source s | Output s |
|---|---|---|---|---|
| 1 | Hook | మీ ఇంట్లో ఉన్న gold | 0.98 | 0.2 |
| 2 | Callback | Last video లో | 7.38 | 6.3 |
| 3 | Mom story | పది సంవత్సరాల క్రితం మా అమ్మ | 12.49 | 11.2 |
| 4 | Price history | ఎందుకంటే 1964 లో | 20.27 | 18.6 |
| 5 | Dip | కానీ dips కూడా | 27.51 | 25.5 |
| 6 | Outlook | Next మూడు months | 32.44 | 30.2 |
| 7 | Reserves | ఇప్పుడు twist! | 41.00 | 38.3 |
| 8 | Household reveal | కానీ మన ఇళ్లలో, గుడుల్లో | 47.83 | 44.8 |
| 9 | Close | అందుకే మా అమ్మ లాగా | 65.06 | 61.2 |
| 10 | Comment + CTA | మీ ఇంట్లో మొదటి ... Comment లో | 71.09 | 67.0 |

Speech ends 76.05 s (output 71.7 s); "Ramu Swift Facts ని follow చేయండి" starts 74.36 s (output 70.1 s).

## Fact checks
- "Today ~₹1.28 lakh": IBJA Gold 999 on 09/12/2026 was 1,28,075 (AM) / 1,28,701 (PM) per 10 g (frame from the gold-check video).
- 6 countries sum: 8,133.5 + 3,349.1 + 2,451.8 + 2,437.0 + 2,409.6 + 2,264.3 = 21,045.3 t.
- India is #8; Switzerland (#7) is not in the given list, so the bar chart shows a gap before India.
- bankbazaar.com is blocked by this session's network, so missing years (1974-79, 1986-88, 2008-09, 2011-15, 2025) are not filled.
