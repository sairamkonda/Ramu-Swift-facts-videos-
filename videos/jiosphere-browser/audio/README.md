# Voiceover and music

**Per-scene voiceover (recommended):** record each scene's line as its own file:
`scene01.mp3`, `scene02.mp3` … `scene11.mp3` (`.wav .m4a .aac .ogg` also work).
Each scene then lasts as long as its clip plus a short pause, and the captions follow
that timing. Scenes without a clip keep their `duration` from `scenes.json`.

**Single voiceover:** `voiceover.mp3` plays from 0:00. In this case, set each scene's
`duration` in `scenes.json` to match your reading.

**Music (optional):** `music.mp3` loops under everything at low volume. Use only
music you have the rights to, such as the YouTube Audio Library or Instagram's own
music added in the app.
