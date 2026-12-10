head -c 20000000 /dev/zero > /opt/agnobet/out/fill 2>&1 && echo "20 MB WRITTEN" || echo "write stopped: $(du -b /opt/agnobet/out/fill | cut -f1) bytes"
rm -f /opt/agnobet/out/fill
