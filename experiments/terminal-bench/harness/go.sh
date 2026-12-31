#!/bin/bash
# go.sh WAVE ARM=JOB... — start the clocks of the jobs and number their prompts in the order given
cd /home/user/vo; w=$1; shift; mkdir -p /home/user/t/$w; n=0; : > /home/user/t/$w/index.txt
python3 harness/wave.py go "$@" > /dev/null
for pair in "$@"; do job=${pair#*=}
  for p in $(ls -d /home/user/handoff/$job/*/ | sort); do n=$((n+1)); f=$(printf %02d $n)
    ln -sf ${p}prompt.md /home/user/t/$w/$f.md; echo "$f $job $(basename $p)" >> /home/user/t/$w/index.txt; done; done
echo "$n prompts"; awk '{print $2}' /home/user/t/$w/index.txt | uniq -c; cat /home/user/handoff/${1#*=}/*/deadline | sort -u | head -1
