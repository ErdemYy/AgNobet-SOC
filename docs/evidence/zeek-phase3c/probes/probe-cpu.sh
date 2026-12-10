t0=$(date +%s%N)
for i in 1 2 3 4; do timeout 6 sh -c 'while :; do :; done' & done; wait
echo "4 busy loops ran for wall_ms=$(( ($(date +%s%N)-t0)/1000000 ))"
