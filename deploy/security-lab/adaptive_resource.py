"""Resource admission for isolated QA stages. The legacy lab uses its own gate."""

import json
import re
import shutil
import time
from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from controller import GIB, GateError, docker, powershell, require, run

PROFILE = "ADAPTIVE_LOW_MEMORY_QA"
# Continue reserves from the real Phase 4T run. Charge additional stage demand
# and baseline variation separately at admission.
RAM_RESERVE = 2 * GIB
COMMIT_RESERVE = GIB
DISK_RESERVE = 3 * GIB

_HOST = """
$ErrorActionPreference = 'Stop'
$m = Get-CimInstance Win32_PerfRawData_PerfOS_Memory
$p = Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter "Name='_Total'"
$l = Get-CimInstance Win32_ComputerSystem
$v = @(Get-Process -Name VmmemWSL)
if ($v.Count -ne 1 -or $null -eq $p.PercentProcessorTime) {
    throw 'missing process or CPU evidence'
}
[pscustomobject]@{ram=[long]$m.AvailableBytes; commit=[long]$m.CommitLimit-[long]$m.CommittedBytes;
cpu=[int]$p.PercentProcessorTime; logical=[int]$l.NumberOfLogicalProcessors;
pageins=[long]$m.PagesInputPersec; vm_rss=[long]$v[0].WorkingSet64;
vm_commit=[long]$v[0].PrivateMemorySize64} | ConvertTo-Json -Compress
"""


@dataclass(frozen=True)
class Workload:
    memory: int
    peak: int
    millicpus: int
    pids: int


@dataclass(frozen=True)
class Stage:
    workloads: tuple[Workload, ...]
    host_commit_peak: int
    host_disk: int
    guest_disk: int


@dataclass(frozen=True)
class Sample:
    at: float
    daemon: str
    boot_id: str
    bridge_id: str
    host_ram: int
    host_commit: int
    host_cpu: int
    host_cores: int
    vm_rss: int
    vm_commit: int
    pageins: int
    guest_ram: int
    guest_total: int
    guest_cores: int
    guest_commit: int
    guest_swap_used: int
    guest_swap_io: int
    guest_oom: int
    guest_pressure: float
    host_disk: int
    guest_disk: int


def guest(*args):
    return run(["wsl.exe", "-d", "docker-desktop", "--exec", *args])


def sample(evidence_dir: Path) -> Sample:
    try:
        host = json.loads(powershell(_HOST))
        info = json.loads(docker("info", "--format", "{{json .}}"))
        require(
            info["OSType"] == "linux" and info["CgroupVersion"] == "2",
            "Linux cgroup v2 required",
        )
        controllers = guest("cat", "/sys/fs/cgroup/cgroup.controllers").split()
        require({"memory", "cpu", "pids"} <= set(controllers), "guest cgroup controllers missing")
        boot_id = guest("cat", "/proc/sys/kernel/random/boot_id")
        bridge_id = docker("network", "inspect", "bridge", "--format", "{{.Id}}")
        require(
            re.fullmatch(r"[a-f0-9-]{36}", boot_id) and re.fullmatch(r"[a-f0-9]{64}", bridge_id),
            "runtime identity evidence missing",
        )
        mem = {k: int(v) * 1024 for k, v in re.findall(
            r"(?m)^([\w()]+):\s+(\d+) kB$", guest("cat", "/proc/meminfo")
        )}
        vm = {k: int(v) for k, v in re.findall(
            r"(?m)^(pswpin|pswpout|oom_kill) (\d+)$", guest("cat", "/proc/vmstat")
        )}
        psi = re.search(r"(?m)^full avg10=(\d+\.\d+) ", guest("cat", "/proc/pressure/memory"))
        require(psi is not None, "guest pressure measurement missing")
        disk = guest("df", "-Pk", "/mnt/docker-desktop-disk").splitlines()[-1].split()
        require(disk[-1] == "/mnt/docker-desktop-disk", "guest Docker disk mount missing")
        require(info["MemTotal"] == mem["MemTotal"], "daemon and guest memory identity differ")
        return Sample(
            time.monotonic(), info["ID"], boot_id, bridge_id,
            host["ram"], host["commit"], host["cpu"], host["logical"],
            host["vm_rss"], host["vm_commit"], host["pageins"], mem["MemAvailable"],
            mem["MemTotal"], info["NCPU"], mem["CommitLimit"] - mem["Committed_AS"],
            mem["SwapTotal"] - mem["SwapFree"], vm["pswpin"] + vm["pswpout"], vm["oom_kill"],
            float(psi[1]), shutil.disk_usage(evidence_dir).free, int(disk[3]) * 1024,
        )
    except (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError) as exc:
        raise GateError("unreliable host/guest resource measurements") from exc


def validate_headroom(s: Sample) -> None:
    require(0 <= s.host_cpu <= 75 and s.host_cores >= 4 and s.guest_cores >= 4,
            "CPU headroom insufficient")
    require(0 <= s.guest_pressure < 0.10 and 0 <= s.guest_ram <= s.guest_total,
            "guest memory stalls or invalid headroom")
    require(s.vm_rss > 0 and s.vm_commit > 0, "missing WSL baseline")


def check_pressure(previous: Sample, current: Sample) -> None:
    elapsed = current.at - previous.at
    require(0 < elapsed <= 30 and current.daemon and previous.daemon == current.daemon,
            "resource samples stale or daemon changed")
    require(current.boot_id and current.bridge_id and
            (previous.boot_id, previous.bridge_id) == (current.boot_id, current.bridge_id),
            "WSL boot or default Docker bridge changed")
    validate_headroom(current)
    require(0 <= current.pageins - previous.pageins <= 4096 * elapsed, "host paging pressure")
    require(
        previous.guest_swap_io == current.guest_swap_io
        and previous.guest_oom == current.guest_oom
        and 0 <= current.guest_swap_used <= previous.guest_swap_used,
        "guest swap activity or OOM",
    )


def admission(stage: Stage, measurements: tuple[Sample, ...]) -> dict[str, int]:
    require(len(measurements) >= 3 and 0 <= time.monotonic() - measurements[-1].at <= 10,
            "fresh stable baseline required")
    require(measurements[-1].at - measurements[0].at <= 30, "baseline window expired")
    require(stage.workloads and all(
        0 < w.peak < w.memory and w.millicpus > 0 and w.pids > 0 for w in stage.workloads
    ) and stage.host_commit_peak > 0 and stage.host_disk > 0 and stage.guest_disk > 0,
            "stage requires measured peaks and hard limits")
    validate_headroom(measurements[0])
    for previous, current in pairwise(measurements):
        check_pressure(previous, current)
    memory = sum(w.memory for w in stage.workloads)
    peak = sum(w.peak for w in stage.workloads)
    cpu = sum(w.millicpus for w in stage.workloads)
    require(all(cpu * 100 <= 1000 * min(s.host_cores * (75 - s.host_cpu), s.guest_cores * 75)
                for s in measurements), "stage CPU budget exceeds headroom")

    def variation(attribute):
        values = [getattr(s, attribute) for s in measurements]
        return max(values) - min(values)

    host_margin = max(variation("host_ram"), variation("vm_rss"))
    guest_margin = variation("guest_ram")
    commit_margin = max(variation("host_commit"), variation("vm_commit"))
    # A measured peak cannot replace a cgroup ceiling. Charge the ceilings even
    # when historical demand is lower. WSL baseline is already in host usage.
    needs = {
        "host_ram": RAM_RESERVE + max(memory, stage.host_commit_peak) + host_margin,
        "host_commit": COMMIT_RESERVE + max(memory, stage.host_commit_peak) + commit_margin,
        "guest_ram": RAM_RESERVE + memory + guest_margin,
        "guest_commit": COMMIT_RESERVE + memory + variation("guest_commit"),
        "host_disk": DISK_RESERVE + stage.host_disk,
        "guest_disk": DISK_RESERVE + stage.guest_disk,
    }
    for field, required in needs.items():
        require(
            all(getattr(s, field) >= required for s in measurements),
            f"stage {field} budget insufficient",
        )
    return needs | {"cgroup_memory": memory, "measured_peak": peak, "millicpus": cpu,
                    "pids": sum(w.pids for w in stage.workloads)}


def continuation(previous: Sample, current: Sample) -> None:
    check_pressure(previous, current)
    require(min(current.host_ram, current.guest_ram) >= RAM_RESERVE, "runtime RAM reserve breached")
    require(min(current.host_commit, current.guest_commit) >= COMMIT_RESERVE,
            "runtime commit reserve breached")
    require(
        min(current.host_disk, current.guest_disk) >= DISK_RESERVE, "runtime disk reserve breached"
    )
