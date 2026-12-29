r"""Start a packaged candidate twice on one new profile. Loopback HTTP only.

    python scripts/lab_session/restart.py <kit> <new profile> <older alerts file> <out.json>

The new profile starts with a copy of an alerts file written by an earlier package, so the check
also covers old records. The product is shut down through its API, started again and compared. No
capture and no lab run is started.
"""

import http.client
import json
import shutil
import sys
from pathlib import Path

from session import start_product

KEEP = ("alerts", "alertIds", "decisions", "abstentionReasons")


class Client:
    def __init__(self, user, password):
        self.headers = {"Origin": "http://127.0.0.1:47631", "Content-Type": "application/json"}
        body = {"username": user, "password": password}
        status, _, cookie = self.call("POST", "/api/v1/auth/login", body)
        if status != 200:
            raise SystemExit(f"login {status}")
        self.headers["Cookie"] = cookie.split(";")[0]
        self.headers["X-CSRF-Token"] = self.get("/api/v1/auth/session")["csrf_token"]

    def call(self, method, path, body=None):
        link = http.client.HTTPConnection("127.0.0.1", 47631, timeout=60)
        link.request(method, path, None if body is None else json.dumps(body), self.headers)
        reply = link.getresponse()
        raw, cookie = reply.read(), reply.getheader("Set-Cookie") or ""
        link.close()
        return reply.status, json.loads(raw) if raw else None, cookie

    def get(self, path):
        status, value, _ = self.call("GET", path)
        if status != 200:
            raise SystemExit(f"{path} {status}")
        return value


def view(admin):
    status = admin.get("/api/v1/windows/ids")
    counts = status["engine"]["alerts"]["lab_live"]
    alerts = admin.get("/api/v1/windows/ids/alerts?source=lab_live")
    return {
        "capture": status["liveCapture"]["state"],
        "alerts": alerts["total"],
        "alertIds": sorted(a["id"] for a in alerts["items"]),
        "decisions": counts["decisions"],
        "abstentionReasons": counts["abstentionReasons"],
    }


def main(kit, profile, older, out):
    if profile.exists() or out.exists():
        raise SystemExit("profile and output must be new")
    profile.mkdir(parents=True)
    shutil.copyfile(older, profile / "live-alerts.json")
    written = json.loads(older.read_text(encoding="utf-8"))
    proof, passwords, product = {"mode": "restart", "starts": []}, None, None
    try:
        for _ in range(2):
            product, printed = start_product(kit.resolve(), profile.absolute(), "app/launch.py")
            passwords = passwords or printed  # first start only; kept in memory, written nowhere
            admin = Client("admin", passwords["admin"])
            row = {"passwordsPrinted": len(printed)}
            row |= view(admin)
            row["analystShutdown"] = Client("analyst", passwords["analyst"]).call(
                "POST", "/api/v1/windows/shutdown", {}
            )[0]
            row["shutdown"] = admin.call("POST", "/api/v1/windows/shutdown", {})[0]
            row["exit"] = product.wait(40)
            proof["starts"].append(row)
    finally:
        if product is not None and product.poll() is None:  # only the process started here
            product.kill()
    first, second = proof["starts"]
    proof["kept"] = {k: first[k] == second[k] for k in KEEP}
    # A file from before DETECT-03A has no reasons: its abstentions must read as unattributed.
    proof["olderFile"] = {
        "alerts": len(written["alerts"]),
        "hadReasons": "abstentionReasons" in written,
        "abstained": written["decisions"]["lab_live"]["abstained"],
    }
    proof["ok"] = (
        all(proof["kept"].values())
        and first["alerts"] == len(written["alerts"]) > 0
        and all(
            (r["capture"], r["analystShutdown"], r["shutdown"], r["exit"]) == ("idle", 403, 204, 0)
            for r in proof["starts"]
        )
    )
    for row in proof["starts"]:
        row["alertIds"] = len(row["alertIds"])
    out.write_text(json.dumps(proof, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(proof))
    return 0 if proof["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    sys.exit(main(*map(Path, sys.argv[1:])))
