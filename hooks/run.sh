#!/bin/sh
# Claude Code adapter for track. It contains no logic of its own: it calls
# the project's vendored tracking/bin/track, or the plugin's copy (guard only).
event="$1"
project="${CLAUDE_PROJECT_DIR:-$PWD}"
local_track="$project/tracking/bin/track"
plugin_track="${CLAUDE_PLUGIN_ROOT:-$(dirname -- "$0")/..}/track/track"

case "$event" in
  session-start)
    [ -f "$local_track" ] || exit 0
    sh "$local_track" status --hook 2>/dev/null
    exit 0
    ;;
  pre-compact)
    [ -f "$local_track" ] || exit 0
    cat <<'TEXT'
This project uses track (tracking/ folder). In the summary, keep: the active campaign ID and phase; the IDs of issues and decisions touched in this session; findings not yet recorded as issues; and what was verified versus not verified. After compaction, first record any unrecorded findings with `tracking/bin/track new issue` and bring the campaign's Progress section up to date.
TEXT
    exit 0
    ;;
  guard)
    if [ -f "$local_track" ]; then exec sh "$local_track" guard; fi
    exec sh "$plugin_track" guard
    ;;
esac
exit 0
