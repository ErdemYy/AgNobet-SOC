"""AgNobet Phase 3: one offline Zeek 9.0.2 analysis of the lab fixture PCAP in a locked-down container.

Image is referenced only by the pre-verified linux/amd64 manifest digest. Logs are written to a size-limited
tmpfs (16 MiB) inside the container and streamed out as a tar on stdout, so nothing in the container writes to
the host except the read-only inputs being read.
"""
import hashlib, io, json, os, subprocess, sys, tarfile, time, uuid
from pathlib import Path

DIGEST = "sha256:72ce114e08861889004732ca3f65744eb9b5b6ac69940e9633c58a496eb0f320"
CONFIG_ID = "sha256:10906000a51fade29192fbf3be0d49458e77b375c6b997c945b921f4162d5115"
IMAGE = f"zeek/zeek@{DIGEST}"
REPO = Path(r"%USERPROFILE%\Documents\AgNobet")
SCRIPT_DIR = REPO / "sensors" / "zeek"
SCRIPT_SHA = "1ea7a1f5ddeea17d51ca37dd0ce59a29bef9316f31234167d8029f3e44a83d6a"
MAX_OUT = 16 * 2**20
TIMEOUT = 120


def sh(*args, check=True, **kw):
    r = subprocess.run(["docker", *args], capture_output=True, **kw)
    if check and r.returncode:
        raise SystemExit(f"docker {args[0]} failed: {r.stderr.decode(errors='replace')[:400]}")
    return r


def hardened(name, entrypoint, input_dir):
    return [
        "run", "--name", name, "--pull", "never", "--platform", "linux/amd64",
        "--label", "org.agnobet.engine=zeek", "--label", "org.agnobet.phase=3",
        "--network", "none", "--read-only", "--restart", "no", "--no-healthcheck", "--log-driver", "none",
        "--ipc", "private", "--cap-drop", "ALL", "--security-opt", "no-new-privileges:true",
        "--user", "65534:65534", "--workdir", "/output",
        "--memory", "512m", "--memory-swap", "512m", "--cpus", "1", "--pids-limit", "64",
        "--tmpfs", "/output:rw,noexec,nosuid,nodev,size=16m,mode=1777",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m,mode=1777",
        "--mount", f"type=bind,source={input_dir},target=/input,readonly,bind-recursive=disabled",
        "--mount", f"type=bind,source={SCRIPT_DIR},target=/agnobet,readonly,bind-recursive=disabled",
        "--entrypoint", entrypoint, IMAGE,
    ]


def inspect_container(name):
    d = json.loads(sh("container", "inspect", name).stdout)[0]
    hc, st = d["HostConfig"], d["State"]
    return {
        "image": d["Image"], "exit_code": st["ExitCode"], "oom_killed": st["OOMKilled"], "error": st["Error"],
        "started_at": st["StartedAt"], "finished_at": st["FinishedAt"], "user": d["Config"]["User"],
        "labels": {k: v for k, v in d["Config"]["Labels"].items() if k.startswith("org.agnobet")},
        "network_mode": hc["NetworkMode"], "readonly_rootfs": hc["ReadonlyRootfs"], "memory": hc["Memory"],
        "memory_swap": hc["MemorySwap"], "nano_cpus": hc["NanoCpus"], "pids_limit": hc["PidsLimit"],
        "cap_drop": hc["CapDrop"], "cap_add": hc["CapAdd"], "privileged": hc["Privileged"],
        "security_opt": hc["SecurityOpt"], "restart": hc["RestartPolicy"]["Name"], "tmpfs": hc["Tmpfs"],
        "mounts": [{"target": m["Destination"], "rw": m["RW"], "type": m["Type"]} for m in d["Mounts"]],
        "networks": list(d["NetworkSettings"]["Networks"]),
    }


def main(base: Path):
    if base.exists():
        raise SystemExit(f"refusing to reuse {base}")
    sys.path.insert(0, str(REPO / "apps" / "ingest" / "src"))
    from agnobet_ingest.fixture import write_fixture

    if hashlib.sha256((SCRIPT_DIR / "agnobet.zeek").read_bytes()).hexdigest() != SCRIPT_SHA:
        raise SystemExit("agnobet.zeek differs from the pinned acceptance digest")
    img = json.loads(sh("image", "inspect", IMAGE).stdout)[0]
    if img["Id"] != CONFIG_ID or img["Os"] != "linux" or img["Architecture"] != "amd64":
        raise SystemExit(f"image identity mismatch: {img['Id']} {img['Os']}/{img['Architecture']}")
    input_dir = base / "input"
    input_dir.mkdir(parents=True)
    pcap = input_dir / "capture.pcap"
    write_fixture(pcap)
    pcap_sha = hashlib.sha256(pcap.read_bytes()).hexdigest()
    out = {"image": IMAGE, "image_id": img["Id"], "repo_digests": img["RepoDigests"], "image_size": img["Size"],
           "image_version_label": img["Config"]["Labels"].get("org.opencontainers.image.version"),
           "image_revision_label": img["Config"]["Labels"].get("org.opencontainers.image.revision"),
           "pcap_sha256": pcap_sha, "script_sha256": SCRIPT_SHA}

    # 1) version + tool probe, same lockdown
    vname = f"agnobet-phase3-zeek-version-{uuid.uuid4().hex[:12]}"
    r = sh(*hardened(vname, "/bin/bash", input_dir), "-c",
           "zeek --version; command -v tar; id; cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/cpu.max /sys/fs/cgroup/pids.max",
           check=False, timeout=TIMEOUT)
    out["version_probe"] = {"rc": r.returncode, "stdout": r.stdout.decode(errors="replace"),
                            "stderr": r.stderr.decode(errors="replace")[-2000:], "container": inspect_container(vname)}
    sh("container", "rm", vname)

    # 2) analysis: logs to tmpfs, streamed out as tar on stdout; diagnostics on stderr
    name = f"agnobet-phase3-zeek-{uuid.uuid4().hex[:12]}"
    script = ("zeek -C -r /input/capture.pcap /agnobet/agnobet.zeek 1>&2; rc=$?; "
              "echo \"zeek_exit=$rc\" 1>&2; echo \"memory.peak=$(cat /sys/fs/cgroup/memory.peak)\" 1>&2; "
              "echo \"output_bytes=$(du -sb /output | cut -f1)\" 1>&2; "
              "[ $rc -eq 0 ] && tar -C /output -cf - . ; exit $rc")
    t0 = time.perf_counter()
    r = sh(*hardened(name, "/bin/bash", input_dir), "-c", script, check=False, timeout=TIMEOUT)
    out["duration_s"] = round(time.perf_counter() - t0, 3)
    out["analysis"] = {"rc": r.returncode, "stderr": r.stderr.decode(errors="replace")[-4000:],
                       "tar_bytes": len(r.stdout), "container": inspect_container(name)}
    sh("container", "rm", name)
    if len(r.stdout) > MAX_OUT:
        raise SystemExit("zeek output exceeded 16 MiB")
    zeek_dir = base / "zeek"
    zeek_dir.mkdir()
    files = {}
    with tarfile.open(fileobj=io.BytesIO(r.stdout)) as tf:
        for m in tf.getmembers():
            name_ = Path(m.name).name
            if m.isdir():
                continue
            if not m.isfile() or "/" in m.name.lstrip("./") or not name_.endswith(".log"):
                raise SystemExit(f"unexpected tar member {m.name!r}")
            data = tf.extractfile(m).read()
            (zeek_dir / name_).write_bytes(data)
            files[name_] = {"bytes": len(data), "records": sum(1 for line in data.splitlines() if line.strip()),
                            "sha256": hashlib.sha256(data).hexdigest()}
    out["log_files"] = files
    (zeek_dir / "engine-console.txt").write_text(out["analysis"]["stderr"], encoding="utf-8")
    (base / "summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
