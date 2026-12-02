# Sanchar Saathi reel: planning notes

Status: files checked, planning the script. Don't build until the creator says "build".
Scope (creator): the full set of Sanchar Saathi benefits, not only the SIMs-on-Aadhaar check.

## Source 1: app screen recording (`sources/app_rec.mp4`, 5:39, 1080×2400, silent, recorded 2 Dec 2026)
| Time | What's on screen |
|---|---|
| 0:00–0:11 | Play Store: search "sanchar saathi app", app page (4.5★, Government, 25 MB) |
| 0:12 | ⚠️ Quick settings pulled down: Wi-Fi name shows the creator's surname. Never use |
| 0:15–0:27 | App installing |
| 0:27–0:45 | Splash, **23 languages** picker, "Explore Services / Skip and continue to register" |
| 0:48–1:12 | Permissions, SMS verification to 14422, "Active mobile number detected", ⚠️ "Mobile Number [full number] successfully registered" |
| 1:15–1:21 | Home: **15.20 lakh mobile handsets recovered** banner + Citizen Centric Services grid |
| 1:24–2:24 | **Know Mobile Connections in Your Name**: "Mobile Numbers Registered: 4" (masked), options Not My Number / Required / Not Required; creator reports 2 as Not Required, gets request IDs |
| 2:27 | ⚠️ SMS notification "Thankyou for registering request" |
| 2:30–3:18 | Track submitted request: ⚠️ full number + Track ID, status PENDING; "Already Reported" dialog |
| 3:21–3:51 | **Chakshu: report suspected fraud** (Call / SMS / WhatsApp, category, screenshot, number, date-time, details, declaration) |
| 3:51–4:24 | **Block Lost/Stolen Mobile**: Block / Un-block found / Check status / Forgot request ID; block form (IMEI 1/2, brand, model, invoice) |
| 4:27 | Banner: **61.87 lakh actions based on citizens' suspected fraud reporting** |
| 4:30–4:39 | **Know Genuineness of Your Handset**: IMEI via *#06#, enter 15-digit IMEI |
| 4:42–4:54 | **Report Incoming International Call with Indian Number** form |
| 4:57–5:00 | **Trusted Contact Details (Beta)**: search by Name / Website / Email / Contact Number |
| 5:03–5:15 | Keep Yourself Aware: scam awareness cards (UPI fraud, loan apps, investment scam, sextortion), video "Do not share OTP or PIN" |
| 5:18 | Banner: **393.22 lakh requests resolved: Know mobile connections in your name** |
| 5:21–5:27 | Menu: designed and developed by C-DOT |

Blur list: full phone number, masked numbers list, request / track IDs, timestamps, SMS notification; skip 0:12.

## Source 2: Mann Ki Baat explainer (`sources/mannkibaat.mp4`, 4:55, 1280×720, PM Modi's voice in Hindi, English subtitles burned in, AIR + Mann Ki Baat logos)
Episode/date not confirmed online, so credit it as "PM Modi, Mann Ki Baat".
| Time (approx) | Subtitle / content |
|---|---|
| 0:30 | "You can get your lost mobile phone back" |
| 0:40–0:43 | "Its name is 'Sanchaar Saathi'" |
| 0:45–0:50 | Portal crossed more than **30 crore visits** |
| 0:52–0:55 | App downloaded nearly **3 crore times** (Modi cut-out) |
| 1:10–1:12 | "It is called IMEI number" |
| 1:24–1:35 | Police complaint + submit IMEI on Sanchar Saathi to get it blocked |
| 1:37–1:42 | No one can use the phone even if they insert a new SIM |
| 1:57–2:00 | Easier for police to track its location |
| 2:02–2:12 | More than **14 lakh** lost phones recovered, returned to owners (police handover footage) |
| 2:36–3:00 | Fraud call story: report suspected calls on Sanchar Saathi |
| 3:06–3:24 | Pune citizen reported 900+ fraud numbers; ~17–18 thousand connections disconnected |
| 3:27–3:32 | ⭐ **A citizen from Nellore, Andhra Pradesh** praised (Telugu connection; subtitle spelling of the name unclear) |
| 4:06–4:12 | 1,600+ institutions (banks, payment apps, telecom companies, police) connected |
| 4:24–4:27 | Potential losses of more than **₹5,000 crore** prevented |
| 4:30–4:36 | App in **23 languages**, simple to use |
| 4:42–4:52 | "Tell more people… our small precautions make the digital world safer" |

Use: 2–3 short clips (3–5 s each), keep the AIR / Mann Ki Baat credit visible, add Telugu captions over the Hindi voice.

## Agreed flow (2 Dec 2026), the creator writes the lines in their own slang
Target ~75 s: about 62 s of avatar/voice (~140–160 words) + ~13 s of Mann Ki Baat clips (Modi's own voice).
The HeyGen script must NOT include the Modi parts; the clips are cut in between lines with their own audio.

| # | Part | On screen | Facts to use (safe wording) |
|---|---|---|---|
| 1 | Hook (~10 s) | 🎭 avatar | SIMs in your name without your knowledge? Lost phone gone forever? |
| 2 | Modi clip 1 (~4 s) | 🎙️ MKB 0:40–0:43 | "Its name is Sanchar Saathi" (lead-in line before it) |
| 3 | SIMs in your name (~10 s) | 📱 app 1:24–2:24 | Shows every number on your ID; mark Not my number / Not required. Creator's story: 4 numbers |
| 4 | Lost phone (~8 s + 4 s) | 📱 app 3:51–4:24, 1:15 banner; 🎙️ MKB 1:37–1:42 | Block by IMEI, unusable even with a new SIM; unblock when found; 15.20 lakh phones recovered (app banner) |
| 5 | Chakshu (~8 s + 5 s) | 📱 app 3:21–3:51, 4:27 banner; 🎙️ MKB 3:27–3:32 | Report fraud calls/SMS/WhatsApp; 61.87 lakh actions on citizens' reports; Modi praises a Nellore (AP) citizen |
| 6 | More tools (~6 s) | 📱 app 4:30–5:00 | Genuine phone check via *#06# (second-hand phones); international call showing an Indian number; trusted bank numbers |
| 7 | Free + Telugu (~5 s) | 📱 app 0:00–0:11, 0:30 | Free government app, 23 languages incl. Telugu |
| 8 | CTA (~6 s) | 🎭 avatar | Share with family, comment |

## Change (2 Dec 2026): Modi only as the opening hook
Creator doesn't want Modi throughout. New flow: Mann Ki Baat clip 0:24–0:32 ("not like that anymore… you can get your lost
phone back") opens the video; everything after is the avatar or app screens. The Nellore citizen and "new SIM" facts are now
in the creator's own lines. Draft script in the Claude doc "Sanchar Saathi Reel Script" (~64 s), awaiting the creator's approval.

## Script approved (2 Dec 2026), in the Claude doc "Sanchar Saathi Reel Script"
Order: Modi clip (0:24–0:32) → AVATAR intro → SCREEN: SIMs, lost phone, Chakshu, more tools, Play Store → AVATAR CTA. ~64 s.
Only 2 lines are on camera (intro ~10 s, CTA ~6 s), so a full HeyGen render would waste credits.
Recommended production: the creator records the whole voice-over on the phone; Claude cuts the two avatar-line audio clips;
the creator uploads those to HeyGen as audio (lip-sync) → ~16 s of HeyGen credits instead of ~60 s; one consistent real voice.
Open: the SIMs-line suggestion in the doc is not accepted yet (the voice script keeps the creator's own wording).

## Final build v1 (2 Dec 2026)
- HeyGen render (chat upload, 68.5 s, full script) aligned by best fit: 7 lines, even speaking speed (6.3–8.2 syl/s)
- Intro: Mann Ki Baat audio 23.85–33.45 s ("However, it is not like that anymore… you can get your lost mobile phone back",
  matched by the burned-in subtitles, which change exactly at the audio pauses). Visuals: worried man → recovered phones →
  police returning a phone. Label "PM Modi · Mann Ki Baat (AIR)" for the whole intro
- Blurred: number pill and the masked numbers list on every SIM-check shot; avoided the Wi-Fi panel (0:12), the registration
  success screen, track-ID screens and the Chakshu form once the number is filled in
- Output `out/sanchar-saathi-reel_final.mp4`, 79.2 s (intro 9.6 + voice 68.5 + end card)

## Music + SFX (2 Dec 2026)
Original generated "awareness" music (tools/make_music.py), ducked under the voice: measured voice -20.4 dB, music under
speech -39.6 dB (19 dB gap), music in pauses -32 dB. SFX: riser into line 1 after the Modi intro, whoosh at each line change,
chime on the end card. Integrated loudness -19.1 LUFS, peak -3.2 dBFS.
