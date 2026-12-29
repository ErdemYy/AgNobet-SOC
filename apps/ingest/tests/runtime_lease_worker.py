"""Fixed QA worker for the authorized two-process lease test. Not a pytest entry."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from types import ModuleType
from typing import Any
from uuid import UUID


def _worker(root: Path, channel: str) -> int:
    if channel not in {"A", "B"} or not root.is_absolute() or root.name != "lease-race":
        return 2
    module_path = (
        Path(__file__).resolve().parents[1] / "src" / "agnobet_ingest" / "runtime_lease.py"
    )
    denied = {"network": 0, "process": 0, "file": 0}

    def inside(value: object) -> bool:
        return isinstance(value, (bytes, str, os.PathLike)) and Path(
            os.fsdecode(value)
        ).absolute().is_relative_to(root)

    def audit(event: str, args: tuple[Any, ...]) -> None:
        if event.startswith("socket."):
            denied["network"] += 1
            raise PermissionError("worker socket denied")
        if event.startswith("subprocess.") or event in {
            "os.system",
            "os.startfile",
            "os.posix_spawn",
            "_winapi.CreateProcess",
        }:
            denied["process"] += 1
            raise PermissionError("worker process denied")
        if event == "open" and not isinstance(args[0], int):
            path = Path(os.fsdecode(args[0]))
            if path.name.startswith(".env") or (
                args[2] & (os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_TRUNC | os.O_CREAT)
                and not inside(args[0])
            ):
                denied["file"] += 1
                raise PermissionError("worker write denied")
        if event in {
            "os.mkdir",
            "os.rmdir",
            "os.remove",
            "os.rename",
            "os.chmod",
            "os.link",
            "os.symlink",
        }:
            paths = args[:2] if event in {"os.rename", "os.link", "os.symlink"} else args[:1]
            if event in {"os.link", "os.symlink"} or not all(inside(path) for path in paths):
                denied["file"] += 1
                raise PermissionError("worker filesystem change denied")

    sys.addaudithook(audit)
    deadline = time.monotonic() + 25.0

    def wait(path: Path) -> None:
        while not path.is_file():
            if time.monotonic() >= deadline:
                raise TimeoutError("worker deadline")
            time.sleep(0.015)

    def report(name: str, status: str, **extra: object) -> None:
        pending = root / (name + ".pending")
        with pending.open("x", encoding="utf-8") as file:
            json.dump({"pid": os.getpid(), "status": status, "guard": denied, **extra}, file)
        pending.rename(root / (name + ".json"))

    spec = importlib.util.spec_from_file_location("_agnobet_qa_lease", module_path)
    if spec is None or spec.loader is None:
        return 3
    mod: ModuleType = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    base = root / "slots"
    scope = mod.LeaseScope("synthetic-daemon-lease-test", "a" * 64)
    run_id = UUID("177ade59-ae4b-403e-906b-8fa62b38afd1")
    key = bytes(range(32))
    context = None
    lease = None
    report(f"{channel}-ready", "READY")
    for index in range(1, 13):
        cmd = root / f"{channel}-{index}.cmd"
        wait(cmd)
        command = cmd.read_text(encoding="utf-8").strip()
        name = f"{channel}-{index}"
        try:
            if command == "provision" and channel == "A" and index == 1:
                pin = mod.provision_lease(base, scope, key)
                report("pin", "PROVISIONED", directory=pin.directory, lock=pin.lock)
                report(name, "PROVISIONED")
            elif command in {"take", "race"} and lease is None:
                pin_data = json.loads((root / "pin.json").read_text(encoding="utf-8"))
                pin = mod.LeasePin(tuple(pin_data["directory"]), tuple(pin_data["lock"]))
                store = mod.LeaseStore(base, scope, pin, key)
                if command == "race":
                    report(f"{channel}-barrier", "READY")
                    wait(root / "go")
                candidate = store.reserve(run_id)
                lease = candidate.__enter__()
                context = candidate
                record = lease.assert_current()
                report(name, "ACQUIRED", nonce=str(record.nonce), start=record.process_start)
            elif command == "release" and lease is not None:
                record = lease.assert_current()
                lease.release(
                    mod.StageRelease(
                        record.run_id, record.nonce, record.engine, record.container_id, True, True
                    )
                )
                if context is not None:
                    context.__exit__(None, None, None)
                lease = context = None
                report(name, "RELEASED")
            elif command == "crash" and channel == "A" and lease is not None:
                lease.mark_launch()
                report(name, "CRASH_WITH_PENDING_LAUNCH")
                os._exit(23)
            elif command == "exit" and lease is None:
                report(name, "EXIT")
                return 0
            else:
                report(name, "UNEXPECTED_COMMAND")
                return 4
        except mod.LeaseDenied as exc:
            report(name, str(exc))
    return 5


if __name__ == "__main__":
    sys.exit(_worker(Path(sys.argv[1]), sys.argv[2]) if len(sys.argv) == 3 else 2)
