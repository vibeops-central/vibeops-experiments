#!/bin/bash
# start_job.sh JOB TRIES CONCURRENCY [TASK...] — start a Harbor job whose trials wait for outside agents
cd /home/user/vo; job=$1; k=$2; n=$3; shift 3; inc=""; for t in "$@"; do inc="$inc -i $t"; done
PYTHONPATH=/home/user/vo nohup /root/.local/bin/harbor run -p /var/lib/tbpriv/tasks $inc \
  -a harness.external_agent:ExternalAgent --ak handoff_dir=/home/user/handoff/$job --ak limit_sec=1500 \
  -k $k -n $n -o jobs --job-name $job -y -q > logs-$job.txt 2>&1 &
