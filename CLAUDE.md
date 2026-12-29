# The Ramu Swift Facts: standing instructions

Telugu tech reels (9:16, 40–60 s, never longer) for the creator's channel. These rules apply in every session.

## Always
- **Every video gets matching background music and sound effects.** No silent or voice-only final videos.
  - Music fits the mood (upbeat for fun tech tips, steady and serious for safety or awareness topics) and is ducked
    under the voice, so speech stays clear.
  - Add subtle SFX: a whoosh on scene changes and a soft chime on the end card.
  - Use only music the creator has rights to (`sources/music.mp3` if they send one), otherwise generate original music
    with `tools/make_music.py` (moods: upbeat, awareness, chill; `sfx` makes whoosh, chime and riser). Never use
    copyrighted songs.
  - `tools/build_reel.py` does this automatically through the `audio` block in `edl.json` (for example
    `"music": "generate:awareness"`, or `sources/music.*` when the creator sends a track): the music ducks under the
    voice (about 19 dB below speech), a whoosh plays at every line change, a riser leads out of an intro clip, and a
    chime plays on the end card. Keep it on, and check the voice-to-music gap after each build.
- **Brand every video:** corner badge on all frames, the logo end card at the close, and the logo on the thumbnail
  (`brand/`).
- **Captions in Telugu script**, with English only for names (app names, brands, people).
- **Protect privacy:** blur phone numbers, IMEIs, request IDs, names, Wi-Fi names and locations in screen
  recordings, and skip shots that can't be blurred cleanly.
- **Keep claims honest:** say "my experience" for personal results, never promise money or "free Premium", and
  never show or mention piracy sites.
- **Every script has a mid-video follow line in Telugu** (the creator asked for this from the kallu reel onward).
  - Place it right after the first open loop (part 04 of the script structure below), so a question is still open
    while it is spoken. Never inside the opening hook (first ~3 s), and not next to the closing CTA.
  - The standard line, in the creator's words (25 Dec 2026), tightened (about 4.5 s). "ప్రతిసారి" repeats on
    purpose, as a slogan beat; no other word repeats:
    "ఇలాంటి useful information రోజూ miss కాకూడదంటే follow అవ్వండి. ప్రతిసారి పక్కా knowledge, ప్రతిసారి కొత్త
    ముచ్చట, confirm!"
    (HeyGen Say line: "ఇలాంటి యూస్ఫుల్ ఇన్ఫర్మేషన్ రోజూ మిస్ కాకూడదంటే ఫాలో అవ్వండి. ప్రతిసారి పక్కా నాలెడ్జ్,
    ప్రతిసారి కొత్త ముచ్చట, కన్ఫర్మ్!"; expression: one finger, then two on each "ప్రతిసారి", a confident nod and
    smile on "కన్ఫర్మ్".)
  - "రోజూ" promises daily videos: keep it only while the channel posts every day; otherwise say "ఎప్పుడూ".
  - One action word only: **follow**. Saying "follow or subscribe" confused the HeyGen script, and one recording
    serves both platforms. Use follow in the closing CTA too, so a script never says both. The platform-specific word
    lives on screen: the Follow pill on Instagram, Subscribe on the YouTube version.
  - Put it in the script and the HeyGen prompt, so it gets recorded. In the edit, keep the picture moving and pop a
    small Follow pill with the logo (Subscribe on the YouTube version) while it is spoken, with a soft pop SFX.
    Captions spell it in Telugu letters (యూస్ఫుల్ ఇన్ఫర్మేషన్, ఫాలో, నాలెడ్జ్, కన్ఫర్మ్), like every caption.
- **India's map is always India's official boundary**, including PoK and Aksai Chin (CoK). Never cut them off.
  The Nipah reel showed India without them; the creator called it a big blunder. Use Natural Earth's India point-of-view
  file (`ne_10m_admin_0_countries_ind`, public domain), never the default de facto borders, and check every map frame
  that shows India's north before posting. A globe or map with no country borders drawn is fine.
- **Animated shots are real 3D scenes with a full cinematic look** (the creator's rule, 28 Dec 2026, from a "3D town
  street" prompt they sent). Every 3D shot (a street, station, train, temple, village, studio set) uses all eleven:
  1. **Textures:** real surface colour (brick, plaster, asphalt, metal, cloth), not flat colours.
  2. **Roughness map:** shiny and matte vary across a surface (wet road shiny, dry plaster matte).
  3. **Normal map:** small bumps and grooves (bricks, cracks, tiles) without extra geometry.
  4. **Ambient occlusion:** soft darkening in corners, under eaves and where objects meet the ground.
  5. **Key light:** one clear main light (sun or lamp) with shadows, plus soft fill.
  6. **Subsurface scattering:** light glowing through skin, leaves, flower petals, wax, cloth and paper lanterns.
  7. **Emission and bloom:** lit signs, lamps, windows and diyas glow and bleed light softly.
  8. **Planar reflection:** wet roads, floors, water and glass mirror the scene.
  9. **Volumetric light:** light rays through dust, mist or smoke (god rays from a window, a headlight beam).
  10. **Depth of field:** the subject sharp, the background softly out of focus, with focus pulls between subjects.
  11. **Filmic tone mapping:** ACES filmic curve, so highlights roll off smoothly and colours look like film.
  - Build with three.js (npm `three`): MeshPhysicalMaterial maps, transmission or thickness for subsurface, emissive
    plus UnrealBloomPass, Reflector, a god-rays or raymarched light pass, BokehPass, and ACESFilmicToneMapping. Render
    frame by frame in the pre-installed headless Chromium (WebGL2 through SwiftShader works here, CPU only, so keep
    scenes lean and time one 1080×1920 frame first), then encode with ffmpeg.
  - Textures and models are generated in code or CC0 only, like the music rule. No copyrighted assets, logos or
    real brands on signboards.
  - Render one still per scene and check it before rendering the whole shot. Captions, the corner badge, the Follow
    pill and the end card stay crisp 2D on top. Screen recordings and the HeyGen avatar are not 3D-rendered.
  - Telangana settings first (a town street with a chai bandi, a railway station, a temple street), to keep the local
    look the channel travels on. Any India map inside a 3D scene still follows the official-boundary rule.

## Workflow the creator expects
- Plan and chat first. **Don't build until the creator says "build"**, or sends the final assets for an approved script.
- **Length: 40–60 s, 60 s at most** (the creator's rule from 27 Dec 2026; earlier reels ran 60–100 s). After the
  usual pause trim and 1.2× speed-up, the voice runs about 2.8 words a second, so a whole script is about
  110–160 words, the follow line included. Count the words before sending a script, and cut a point rather than
  squeeze the pace.
- **Every script has these eight parts, in this order** (the creator's template, 27 Dec 2026). Label each line of
  the script table and each HeyGen scene with its part. Budgets are for ~140 words in total:

  | # | Part | What it does | Words | ~s |
  |---|---|---|---|---|
  | 01 | Hook | A "wait, what?" claim or challenge in the first 2 s | 8–12 | 3 |
  | 02 | Lead | Why it matters to the viewer, and the payoff promised for the end | 12–16 | 5 |
  | 03 | Body 1 | The first answer or fact | 18–24 | 8 |
  | 04 | Open loop | One short question or tease that Body 2 answers ("మరి ఎందుకు?") | 5–8 | 2 |
  | | Follow line | The standard mid-video follow line, while loop 04 is still open | 18 | 5 |
  | 05 | Body 2 | Answers loop 04 and adds the next fact | 18–24 | 8 |
  | 06 | Open loop | Teases the biggest reveal ("ఇక్కడే అసలు ట్విస్ట్…") | 5–8 | 2 |
  | 07 | Body 3 | The biggest reveal, paying off the Lead's promise | 18–24 | 8 |
  | 08 | CTA | One-word opinion question, who to send it to, follow | 14–20 | 7 |
- The script is written with the creator in their slang; the final version goes in a shared doc. Every time a script
  is written or changed, also paste the full script in chat (the creator asked for this, 26 Dec 2026).
- The HeyGen avatar is used only for on-camera lines; screen recordings carry the rest. When only a few lines are on
  camera, suggest recording their own voice to save HeyGen credits.
- Deliverables per video: final MP4, `.srt`, thumbnail (two face options, key text inside the 3:4 safe area), and
  `upload.txt` (Instagram caption, YouTube title, description and tags, in Telugu script with a Tenglish backup).
- Large source media comes as Google Drive links. Keep it out of git (`videos/*/sources/` is ignored).
- **Plan every video to travel** (working theory, 26 Dec 2026: of 11 reels, Instagram pushed only nipah-toddy and
  kallu, the only two about Telangana's own culture; confirm against the creator's Insights when they send them):
  - Prefer Telangana/Telugu identity topics (food, drink, festivals, village life, local news), or give a general
    topic a clearly local angle.
  - Ride live local interest, and follow up within days on the same topic, so the new reel reaches the audience the
    last one warmed up (Nipah, then kallu types).
  - Build a reason to send it into the script: name who to send it to, a family-safety use, or local pride.
  - Ask one easy opinion question anyone can answer in a word ("తాటిదా ఈతదా?").
  - Challenge the viewer in the first 2 s, and promise a payoff at the end to hold watch time.
  - **Write in open loops** (from a reference reel the creator sent, 27 Dec 2026). Besides parts 04 and 06, every
    line answers the last question and leaves a small new one, so the viewer always has a reason to stay. Open the
    next question at the end of a line, not at the start of the next one, and keep the Lead's promise open until
    Body 3.
  - YouTube is the opposite case: there the gold and space Shorts did best (about 4K-12K views) and kallu stayed near
    1-1.5K. YouTube runs on broad interest and search, not friends sharing. Best bets for both platforms: a big-interest
    core (money, space, health, tech) with a local angle. Write the YouTube title with words people actually type
    (Gold, 22K, Supermoon, a date, Kallu, Toddy) and the Instagram caption with a reason to send it. Treat alcohol
    topics as Instagram-first: YouTube's Restricted Mode filters alcohol discussion, and an age-restricted video is
    hidden from under-18 and signed-out viewers. When a topic touches alcohol, frame it as safety, science or history,
    and don't show drinking (glasses, cheers, pouring); a non-alcoholic angle (నీరా) avoids the issue.

## YouTube helper skills
`.claude/skills/yt-*` (from Jakeschincariol/youtube-agent-skill, MIT, adapted for Telugu; see
`.claude/skills/YT_AGENT_SOURCE.md`) help with hooks, title and thumbnail checks, comments, retention exports and
planning. The rules above win where they differ. The channel's voice file is `.claude/youtube/voice.md`.

## Layout
See `README.md`. One folder per video under `videos/<name>/` with `edl.json`, `notes.md`, `upload.txt` and
thumbnails.
