cg=/sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup)
echo "cgroup: $cg memory.max=$(cat $cg/memory.max) swap.max=$(cat $cg/memory.swap.max) cpu.max=$(cat $cg/cpu.max) pids.max=$(cat $cg/pids.max)"
head -c 300000000 /dev/zero | tail -c 300000000 | wc -c | sed 's/^/positive control 300 MB held: /'
head -c 700000000 /dev/zero | tail -c 700000000 | wc -c | sed 's/^/700 MB held: /'
echo "after 700 MB attempt: memory.events: $(tr '\n' ' ' < $cg/memory.events)"
