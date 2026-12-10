echo "id: $(id)"
grep -E "^(CapInh|CapPrm|CapEff|CapBnd|CapAmb|NoNewPrivs)" /proc/self/status | tr '\t' ' '
echo "net devices in sandbox netns (/proc/net/dev): $(tail -n +3 /proc/net/dev | cut -d: -f1 | tr -d " " | tr "
" " ")"
python3 - <<'PY'
import errno, socket
for host, port in (("1.1.1.1", 53), ("8.8.8.8", 443), (open("/opt/agnobet-test/gw").read().strip(), 53), ("127.0.0.1", 9)):
    s = socket.socket(); s.settimeout(3)
    try:
        s.connect((host, port)); print("NET CONNECTED", host, port)
    except OSError as e:
        print("net", host, port, errno.errorcode.get(e.errno), e.strerror)
try:
    socket.getaddrinfo("example.com", 80); print("DNS RESOLVED")
except OSError as e:
    print("dns example.com:", e)
PY
echo "/mnt entries: [$(ls -A /mnt | tr '\n' ' ')]"
echo "host fs mounts (9p/drvfs/virtiofs/wsl): $(grep -cE ' (9p|drvfs|virtiofs) |/mnt/|/usr/lib/wsl' /proc/self/mounts)"
ls /usr/lib/wsl/drivers 2>&1 | head -1
s=$(date +%s); timeout 30 /opt/agnobet-test/clinfo.exe > /tmp/ci 2>&1; rc=$?; echo "interop: clinfo.exe as 65534 exit=$rc after $(( $(date +%s)-s ))s output=[$(cat /tmp/ci)]"
echo "write /: $(touch /x 2>&1 || true)"
echo "write input: $(touch /opt/agnobet/in/x 2>&1 || true)"
echo "pcap readable: $(wc -c < /opt/agnobet/in/capture.pcap) bytes"
echo "visible pids: $(ls /proc | grep -c '^[0-9]')  hostname: $(hostname)"
echo "out mount: $(grep ' /opt/agnobet/out ' /proc/self/mounts)"
echo "root mount: $(grep ' / ' /proc/self/mounts | head -1)"
