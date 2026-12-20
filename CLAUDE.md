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

## Workflow the creator expects
- Plan and chat first. **Don't build until the creator says "build"**, or sends the final assets for an approved script.
- The script is written with the creator in their slang; the final version goes in a shared doc.
- The HeyGen avatar is used only for on-camera lines; screen recordings carry the rest. When only a few lines are on
  camera, suggest recording their own voice to save HeyGen credits.
- Deliverables per video: final MP4, `.srt`, thumbnail (two face options, key text inside the 3:4 safe area), and
  `upload.txt` (Instagram caption, YouTube title, description and tags, in Telugu script with a Tenglish backup).
- Large source media comes as Google Drive links. Keep it out of git (`videos/*/sources/` is ignored).

## YouTube helper skills
`.claude/skills/yt-*` (from Jakeschincariol/youtube-agent-skill, MIT, adapted for Telugu; see
`.claude/skills/YT_AGENT_SOURCE.md`) help with hooks, title and thumbnail checks, comments, retention exports and
planning. The rules above win where they differ. The channel's voice file is `.claude/youtube/voice.md`.

## Layout
See `README.md`. One folder per video under `videos/<name>/` with `edl.json`, `notes.md`, `upload.txt` and
thumbnails.
