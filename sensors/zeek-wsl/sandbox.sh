#!/bin/sh
# agnobet-zeek-wsl-sandbox-v1
#
# Runs inside the dedicated "agnobet-zeek-9.0.2" WSL distribution. It starts as root only to build the
# sandbox; Zeek itself runs as 65534:65534 with no capabilities, no_new_privs, no network (new, empty
# network namespace), a read-only root, a size-limited tmpfs for logs, and a cgroup v2 limit of
# 512 MiB RAM (no swap), 1 CPU and 64 tasks.
#
# stdin : the PCAP, base64-encoded (binary-safe across wsl.exe)
# stdout: a tar of the Zeek *.log files, base64-encoded
# stderr: diagnostics (zeek output, exit code, cgroup memory.peak / memory.events)
set -eu
umask 077
export LC_ALL=C PATH=/usr/local/zeek/bin:/usr/sbin:/usr/bin:/sbin:/bin

A=/opt/agnobet
SCRIPT_SHA=1ea7a1f5ddeea17d51ca37dd0ce59a29bef9316f31234167d8029f3e44a83d6a
ENGINE="zeek version 9.0.2"
MEM_MAX=536870912
CPU_MAX="100000 100000"
PIDS_MAX=64
IN_MAX=8m
OUT_MAX=16m
TMP_MAX=16m
TIMEOUT=120
CG=/sys/fs/cgroup

fail() { echo "agnobet-sandbox: $1" >&2; exit "$2"; }

[ "$(id -u)" = 0 ] || fail "must start as root to build the sandbox" 71
[ "$(sha256sum "$A/agnobet.zeek" | cut -d' ' -f1)" = "$SCRIPT_SHA" ] || fail "agnobet.zeek pin mismatch" 72
version=$(zeek --version 2>&1) || true
[ "$version" = "$ENGINE" ] || fail "unexpected engine: $version" 73
[ -f "$CG/cgroup.controllers" ] || fail "cgroup v2 is not mounted" 74
for c in memory cpu pids; do
    grep -qw "$c" "$CG/cgroup.controllers" || fail "cgroup controller $c is unavailable" 74
done
for c in memory cpu pids; do
    if ! grep -qw "$c" "$CG/cgroup.subtree_control"; then
        echo "+$c" > "$CG/cgroup.subtree_control"
        echo "agnobet-sandbox: enabled cgroup controller $c for child groups (VM runtime state)" >&2
    fi
done

ORIG="$CG$(cut -d: -f3 /proc/self/cgroup)"
J="$CG/agnobet-zeek-$$"
mkdir "$J"
cleanup() {
    echo $$ > "$ORIG/cgroup.procs" 2>/dev/null || echo $$ > "$CG/cgroup.procs" 2>/dev/null || true
    for p in $(cat "$J/cgroup.procs" 2>/dev/null); do [ "$p" = "$$" ] || kill -9 "$p" 2>/dev/null || true; done
    rmdir "$J" 2>/dev/null || echo "agnobet-sandbox: cgroup $J was not removed" >&2
}
trap cleanup EXIT INT TERM
echo "$MEM_MAX" > "$J/memory.max"
[ ! -f "$J/memory.swap.max" ] || echo 0 > "$J/memory.swap.max"
echo "$CPU_MAX" > "$J/cpu.max"
echo "$PIDS_MAX" > "$J/pids.max"
echo $$ > "$J/cgroup.procs"
[ "$(cat "$J/memory.max")" = "$MEM_MAX" ] || fail "memory limit was not applied" 75

set +e
unshare --mount --net --ipc --uts --pid --fork --mount-proc --propagation private /bin/sh -eu -c '
    A=/opt/agnobet
    for m in $(awk "{print \$2}" /proc/self/mounts | grep -E "^/(mnt|usr/lib/wsl)(/|\$)" | sort -r); do
        umount -l "$m" 2>/dev/null || true
    done
    if awk "{print \$2}" /proc/self/mounts | grep -qE "^/(mnt|usr/lib/wsl)(/|\$)"; then
        echo "agnobet-sandbox: WSL host mounts remain in the sandbox" >&2; exit 76
    fi
    mount -t tmpfs -o size='"$IN_MAX"',mode=0755,nosuid,nodev,noexec agnobet-in "$A/in"
    base64 -d > "$A/in/capture.pcap"
    chmod 0444 "$A/in/capture.pcap"
    mount -o remount,ro,nosuid,nodev,noexec "$A/in"
    mount -t tmpfs -o size='"$OUT_MAX"',mode=0700,uid=65534,gid=65534,nosuid,nodev,noexec agnobet-out "$A/out"
    mount -t tmpfs -o size='"$TMP_MAX"',mode=1777,nosuid,nodev,noexec agnobet-tmp /tmp
    mount -o remount,bind,ro /
    cd "$A/out"
    rc=0
    timeout -k 5 '"$TIMEOUT"' setpriv --reuid=65534 --regid=65534 --clear-groups --inh-caps=-all \
        --ambient-caps=-all --bounding-set=-all --no-new-privs -- \
        zeek -C -r "$A/in/capture.pcap" "$A/agnobet.zeek" 1>&2 || rc=$?
    echo "zeek_exit=$rc" >&2
    echo "output_bytes=$(du -sb "$A/out" | cut -f1)" >&2
    [ "$rc" -eq 0 ] || exit "$rc"
    tar -C "$A/out" --owner=0 --group=0 --numeric-owner -cf - . | base64 -w0
'
rc=$?
set -e
echo "memory.peak=$(cat "$J/memory.peak" 2>/dev/null || echo unavailable)" >&2
echo "memory.events=$(tr '\n' ' ' < "$J/memory.events")" >&2
echo "pids.peak=$(cat "$J/pids.peak" 2>/dev/null || echo unavailable)" >&2
echo "cpu.stat=$(tr '\n' ' ' < "$J/cpu.stat")" >&2
exit "$rc"
