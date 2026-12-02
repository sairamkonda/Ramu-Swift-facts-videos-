#!/usr/bin/env bash
# Adds the "always add music + SFX to videos" rule to your user-level Claude memory (~/.claude/CLAUDE.md).
# Safe to run more than once. Used as the cloud environment setup script; run it on your own computer too.
mkdir -p "$HOME/.claude"
f="$HOME/.claude/CLAUDE.md"
if ! grep -q "ALWAYS-MUSIC-RULE" "$f" 2>/dev/null; then
cat >> "$f" <<'EOF'
<!-- ALWAYS-MUSIC-RULE -->
## Videos: always add background music and sound effects (creator's standing rule)
- Every video you make or edit for me, in any repo or session, gets matching background music and sound effects.
- Music fits the mood (upbeat for fun tech, steady for safety/awareness) and is ducked under the voice.
- Add subtle SFX: a whoosh on scene changes, a soft chime on the end card.
- Use music I send, royalty-free music, or original generated music. Never copyrighted songs.
EOF
fi
