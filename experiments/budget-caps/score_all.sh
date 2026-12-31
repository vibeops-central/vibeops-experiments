#!/usr/bin/env bash
# score_all.sh <run>...: score runs that have no score yet, two at a time.
here="$(cd "$(dirname "$0")" && pwd)"
for run in "$@"; do
  [ -s "$here/runs/$run/score.json" ] && continue
  task=$(python3 -c "import json,sys; print([p['task'] for p in json.load(open('$here/plan.json')) if p['run']==sys.argv[1]][0])" "$run")
  echo "$task /tmp/work/$run $here/runs/$run/score.json"
done | xargs -P 2 -L 1 sh -c '/opt/gfvenv/bin/python "'"$here"'/score.py" "$0" "$1" --python /opt/gfvenv/bin/python > "$2"'
