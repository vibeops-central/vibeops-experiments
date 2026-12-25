#!/usr/bin/env bash
# GRADFLO=<a clone of nlauchande/gradflo> make_workspace.sh <task> <folder>:
# Gradflo's repository as it was just before the task's fix,
# as a fresh git repository with one commit, so the fix is not in its history.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
repo="${GRADFLO:?set GRADFLO to a clone of nlauchande/gradflo}"
fix="$(python3 -c "import json,sys; print(json.load(open('$here/tasks.json'))[sys.argv[1]]['fix'])" "$1")"
mkdir -p "$2"
git -C "$repo" archive "$fix^" | tar -x -C "$2"
cd "$2"
git init -q && git add -A && git -c user.name=trial -c user.email=trial@example.invalid commit -qm "Start"
