r"""MASTER-07. Today's backend inside a temporary copy of a finished package: routes and one replay.

    python scripts/lab_session/backend_check.py <finished kit> <new folder> <out.json>

The finished kit is only read. The new folder gets a copy whose runtime modules are staged from
this source by ``build.stage_runtime``, as the package build does it. It is no release: no archive
and no manifest is made, the version is the copied kit's. The folder is deleted at the end.

1. The packaged Python and the packaged worker score one recorded offline sample with the two
   research tables; the same windows computed from the source must give the same numbers. The pin
   exists only in this check.
2. The packaged product starts with a new profile and without a browser. No capture is started, so
   the inventory has no session and the neighbour cache is never read.
"""

import hashlib
import http.client
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "deploy" / "professional-live")]

import build  # noqa: E402
from restart import Client  # noqa: E402
from session import start_product, tree  # noqa: E402

INVENTORY = "/api/v1/network/inventory"
SHADOW = "/api/v1/ml/shadow"
# Runs in the kit's own interpreter and imports only the kit's modules.
INSIDE = """
import json, sys
from ipaddress import ip_address
from pathlib import Path
import ai_shadow, capture
host, sample, folder, pins = sys.argv[1], sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
code = ("import sys;from pathlib import Path;sys.path.insert(0,str(Path.cwd()));"
        "import ai_shadow_worker as w;"
        f"sys.exit(w.serve(sys.stdin.buffer,sys.stdout.buffer,pins={pins!r},folder={folder!r}))")
kept = []
class Kept(ai_shadow.ShadowSession):
    def _store(self, row):
        kept.append(row)
        super()._store(row)
run = Kept("check", "offline_replay", [ip_address(host)], reserve=lambda _: None,
           command=[sys.executable, "-B", "-c", code])
run.start()
with open(sample, "rb") as stream:
    rows = capture.packet_records(stream, 262_144)
    next(rows)
    for i, (stamp, wire, frame) in enumerate(rows):
        while i % 256 == 0 and len(run.queue) > 10_000 and run.state != "failed":
            __import__("time").sleep(0.002)
        frame = frame[:128]
        run.offer(stamp, stamp, frame, capture.endpoints(frame, wire))
run.finish()
run.join(60)
here = {Path(m.__file__).parent.name for m in (ai_shadow, capture)}
models = [r for w in kept for r in w["results"] if r["kind"] == "model"]
print(json.dumps({"state": run.state, "queueLoss": sum(run.skipped.values()),
    "modulesFrom": sorted(here),
    "scores": [[r["score"], r["state"], r["reason"]] for r in models]}))
"""


def temporary_kit(finished, folder):
    folder.mkdir(parents=True)
    kit = folder / "kit"
    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(finished, kit, ignore=skip)
    app = kit / "app"
    for path in app.glob("*.py"):
        path.unlink()
    shutil.rmtree(app / "research")
    build.stage_runtime(app)
    return kit


def scores(kit):
    from research.ai import deviation as dv
    from research.ai import deviation_check as check
    from research.ai import deviation_data as data
    from research.ai import sensor
    from research.ai.fast import FastWindows

    rows, host, files, _ = check.recorded()
    out = {}
    for name, path in files.items():
        table = dv.read(path.read_bytes())
        given = [host, str(data.store() / "sample.pcap"), str(path.parent),
                 json.dumps(check.pin(path, table))]  # fmt: skip
        done = subprocess.run(  # noqa: S603
            [str(kit / "app/python/python.exe"), "-B", "-c", INSIDE, *given],
            cwd=kit / "app", capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL,
        )  # fmt: skip
        if done.returncode:
            raise SystemExit(done.stderr[-2000:])
        got = json.loads(done.stdout)
        machine = FastWindows([sensor.ip_address(host)], sensor.capture_module().endpoints)
        vectors = [v for _, v in [*machine.run(rows), *machine.finish_pairs()]]
        want = [table.judge(v.named(), v.missing, v.quality["flags"]) for v in vectors]
        out[name] = {
            "state": got["state"], "queueLoss": got["queueLoss"], "modulesFrom": got["modulesFrom"],
            "windows": len(got["scores"]), "scored": sum(s[0] is not None for s in got["scores"]),
            "sameAsSource": got["scores"] == [[s, state, why] for state, why, s in want],
            "scoresSha256": hashlib.sha256(json.dumps(got["scores"]).encode()).hexdigest(),
        }  # fmt: skip
    return out


def routes(kit, profile):
    product, passwords = start_product(kit, profile)
    try:
        admin = Client("admin", passwords["admin"])
        analyst = Client("analyst", passwords["analyst"])
        nobody = {"headers": {"Origin": "http://127.0.0.1:47631"}}
        stranger = type("Stranger", (), nobody | {"call": Client.call})()
        yes = dict.fromkeys(("ownOrPermittedNetwork", "householdInformed", "readOnlyNoScan"), True)
        on = {"enabled": True, "sources": ["windows_neighbors"], "acknowledgements": yes}
        forged = type("Forged", (), {"headers": dict(admin.headers), "call": Client.call})()
        forged.headers.pop("X-CSRF-Token")
        far = type("Far", (), {"headers": dict(admin.headers), "call": Client.call})()
        far.headers["Host"] = "example.invalid"
        off, idle = admin.get(SHADOW), admin.get(INVENTORY)
        seen = {
            "shadowOff": [off["state"], off["diagnosis"]["stoppedAt"], off["diagnosis"]["reason"]],
            "inventoryIdle": [idle["state"], idle["sections"], idle["connectedClients"]["total"],
                              idle["access"]["enabled"]],
            "analystReads": [analyst.call("GET", INVENTORY)[0], analyst.call("GET", SHADOW)[0]],
            "analystRestricted": analyst.get(INVENTORY)["restricted"],
            "analystSwitch": analyst.call("POST", INVENTORY + "/switch", on)[0],
            "withoutSignIn": stranger.call("GET", INVENTORY)[0],
            "withoutCsrf": forged.call("POST", INVENTORY + "/switch", on)[0],
            "otherHostOnApiPort": raw_status(47632, dict(far.headers)),
            # Until rc.6 the web server in front answered to every name.
            "otherHostOnWebPort": raw_status(47631, dict(far.headers)),
            "foreignPageReads": raw_status(47631, {"Host": "example.invalid:47631"}),
            "foreignPagePosts": raw_status(47631, dict(far.headers) | {
                "Origin": "http://example.invalid:47631", "Host": "example.invalid:47631"}, on),
            "adminSwitch": admin.call("POST", INVENTORY + "/switch", on)[0],
            "listWithoutSession": admin.call("POST", INVENTORY + "/client-list", {})[0],
            "noModelRoutes": [admin.call("POST", SHADOW + tail, {})[0]
                              for tail in ("/model", "/score", "/import")],
        }  # fmt: skip
        after = admin.get(INVENTORY)
        seen["switchedOnButIdle"] = [after["state"], after["access"]["enabled"], after["sources"]]
        seen["packagedTree"] = sorted({p["name"] for p in tree(product.pid)})
        seen["analystShutdown"] = analyst.call("POST", "/api/v1/windows/shutdown", {})[0]
        begun = time.perf_counter()
        seen["shutdown"] = admin.call("POST", "/api/v1/windows/shutdown", {})[0]
        seen["exit"] = product.wait(40)
        seen["closeSeconds"] = round(time.perf_counter() - begun, 2)
        return seen
    finally:
        if product.poll() is None:  # only the process started here
            product.kill()


def raw_status(port, headers, body=None):
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    link.request("GET" if body is None else "POST", INVENTORY + ("/switch" if body else ""),
                 None if body is None else json.dumps(body), headers)  # fmt: skip
    reply = link.getresponse()
    reply.read()
    link.close()
    return reply.status


def judge(proof):
    r = proof["routes"]
    return {
        "scores": all(m["sameAsSource"] and m["scored"] > 0 and m["queueLoss"] == 0
                      and m["modulesFrom"] == ["app"] for m in proof["packagedScores"].values()),
        "shadowSaysWhy": r["shadowOff"] == ["off", "setting", "switch_off"],
        "idleIsNotEmpty": r["inventoryIdle"] == ["idle", None, None, False],
        "roles": r["analystReads"] == [200, 200] and r["analystRestricted"] is True
                 and r["analystSwitch"] == 403,
        "guards": r["withoutSignIn"] == 401 and r["withoutCsrf"] == 403
                  and r["otherHostOnApiPort"] in (400, 403, 421)
                  # The web server answers only to its own address (MASTER-08).
                  and (r["otherHostOnWebPort"], r["foreignPageReads"], r["foreignPagePosts"])
                  == (421, 421, 421),
        "switch": r["adminSwitch"] == 200 and r["switchedOnButIdle"] == ["idle", True, None],
        "listNeedsSession": r["listWithoutSession"] in (409, 422),
        "noModelRoute": all(code in (404, 405) for code in r["noModelRoutes"]),
        "close": (r["analystShutdown"], r["shutdown"], r["exit"]) == (403, 204, 0),
    }  # fmt: skip


def main(finished, folder, out):
    if folder.exists() or out.exists():
        raise SystemExit("folder and output must be new")
    if folder.resolve().is_relative_to(ROOT) or folder.resolve().is_relative_to(finished.resolve()):
        raise SystemExit("the temporary folder belongs outside the working tree and the kit")
    proof = {
        "schema": "agnobet-backend-package-check-v1",
        "note": "Temporary copy of a finished package with this source's runtime. No release, no "
                "archive, no capture, no neighbour cache read.",
        "commit": subprocess.check_output(  # noqa: S603
            [shutil.which("git"), "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
    }  # fmt: skip
    try:
        kit = temporary_kit(finished.resolve(), folder.resolve())
        proof["runtimeModules"] = len(list((kit / "app").glob("*.py")))
        proof["packagedScores"] = scores(kit)
        proof["routes"] = routes(kit, folder.resolve() / "profile")
        proof["checks"] = judge(proof)
        proof["ok"] = all(proof["checks"].values())
    finally:
        shutil.rmtree(folder)  # made above, by this run
    out.write_text(json.dumps(proof, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(proof, indent=1))
    return 0 if proof["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    sys.exit(main(*map(Path, sys.argv[1:])))
