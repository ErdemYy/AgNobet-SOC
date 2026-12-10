cg=/sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)
n=0; i=0
while [ $i -lt 100 ]; do i=$((i+1)); if sleep 4 2>/dev/null & then n=$((n+1)); fi; done 2>/dev/null
sleep 1; echo "pids.current=$(cat $cg/pids.current) pids.events: $(cat $cg/pids.events)"
wait 2>/dev/null; true
