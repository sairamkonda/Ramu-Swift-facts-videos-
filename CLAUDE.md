# The Ramu Swift Facts: standing instructions

Telugu tech reels (9:16, ~60–80 s) for the creator's channel. These rules apply in every session.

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
  - Place it where interest peaks: right after the hook pays off, or just before the biggest reveal. Never inside the
    opening hook (first ~3 s), and not next to the closing CTA.
  - The standard line (sharpened 25 Dec 2026 from the creator's wording; no word used twice, about 3.5 s). It stops
    the scroll, teases what's coming, then asks, so viewers follow and keep watching:
    "ఆగండి, అసలు ముచ్చట ముందుంది! ఈలోపు follow అవ్వండి, ఇలాంటి knowledge ఇస్తానని promise!"
    (HeyGen Say line: "ఆగండి, అసలు ముచ్చట ముందుంది! ఈలోపు ఫాలో అవ్వండి, ఇలాంటి నాలెడ్జ్ ఇస్తానని ప్రామిస్!";
    expression: palm up on "ఆగండి", lean in on "ముందుంది", a warm smile on "ప్రామిస్".)
  - Use it just before the biggest reveal. Where nothing big follows (for example right after the hook), use the
    fallback: "ఒక్క సెకన్! ఇలాంటి useful information ఇస్తానని promise, miss కాకూడదంటే follow అవ్వండి!" (HeyGen:
    "ఒక్క సెకన్! ఇలాంటి యూస్ఫుల్ ఇన్ఫర్మేషన్ ఇస్తానని ప్రామిస్, మిస్ కాకూడదంటే ఫాలో అవ్వండి!")
  - One action word only: **follow**. Saying "follow or subscribe" confused the HeyGen script, and one recording
    serves both platforms. Use follow in the closing CTA too, so a script never says both. The platform-specific word
    lives on screen: the Follow pill on Instagram, Subscribe on the YouTube version.
  - Put it in the script and the HeyGen prompt, so it gets recorded. In the edit, keep the picture moving and pop a
    small Follow pill with the logo (Subscribe on the YouTube version) while it is spoken, with a soft pop SFX.
    Captions spell it in Telugu letters (ఫాలో, ప్రామిస్), like every caption.
- **India's map is always India's official boundary**, including PoK and Aksai Chin (CoK). Never cut them off.
  The Nipah reel showed India without them; the creator called it a big blunder. Use Natural Earth's India point-of-view
  file (`ne_10m_admin_0_countries_ind`, public domain), never the default de facto borders, and check every map frame
  that shows India's north before posting. A globe or map with no country borders drawn is fine.

## Workflow the creator expects
- Plan and chat first. **Don't build until the creator says "build"**, or sends the final assets for an approved script.
- The script is written with the creator in their slang; the final version goes in a shared doc.
- The HeyGen avatar is used only for on-camera lines; screen recordings carry the rest. When only a few lines are on
  camera, suggest recording their own voice to save HeyGen credits.
- Deliverables per video: final MP4, `.srt`, thumbnail (two face options, key text inside the 3:4 safe area), and
  `upload.txt` (Instagram caption, YouTube title, description and tags, in Telugu script with a Tenglish backup).
- Large source media comes as Google Drive links. Keep it out of git (`videos/*/sources/` is ignored).

## Layout
See `README.md`. One folder per video under `videos/<name>/` with `edl.json`, `notes.md`, `upload.txt` and
thumbnails.
