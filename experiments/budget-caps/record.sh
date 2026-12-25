#!/usr/bin/env bash
# record.sh <batch start, unix seconds> <run> <final context tokens> <tool calls> <milliseconds> ...
# Keeps what a run left behind: its change as a patch, when it last touched gradflo/, and what
# the Agent tool reported. Scoring is separate (score_all.sh).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; start="$1"; shift
while [ $# -gt 0 ]; do
  run="$1"; ws="/tmp/work/$run"; out="$here/runs/$run"; mkdir -p "$out"
  git -C "$ws" add -A -- gradflo tests
  git -C "$ws" diff --cached -- gradflo tests > "$out/change.patch"
  last=$(find "$ws/gradflo" -name '*.py' -printf '%T@\n' | sort -n | tail -1 | cut -d. -f1)
  cp "/tmp/work/$run.prompt" "$out/prompt.md"
  printf '{"run": "%s", "context_tokens": %s, "tool_calls": %s, "duration_ms": %s, "batch_start": %s, "last_source_edit": %s}\n' \
    "$run" "$2" "$3" "$4" "$start" "$last" > "$out/usage.json"
  shift 4
done
