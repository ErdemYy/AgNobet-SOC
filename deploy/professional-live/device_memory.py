"""MASTER-12: what an administrator lets AğNöbet remember about the devices of a network
(``agnobet.devices.v1``): when a device was first and last seen, and the name, kind, note and
"I know it" that the person gave it.

Off until the person turns it on. Every record belongs to one account and one network; another
account never sees it. No address and no hardware address is stored: a device is a keyed mark that
only this profile can make again, and the network is known by the keyed tag of its gateway. Without
such a tag nothing is remembered, because nobody could say which network it was.

A record says that something was seen before. It never says that a device is safe: nothing here is
read by a detector, an alert or a block.

MASTER-12B: every network has a record of its own (a name the person gives, how it was reached, when
it was last seen), devices of different networks are never mixed, and what was told about new
devices stays readable as a history."""

import contextlib
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import unicodedata
from pathlib import Path

import device_kinds
from network_inventory import iso

CONTRACT = "agnobet.devices.v1"
SCHEMA = "agnobet-device-memory-v1"
KINDS = device_kinds.KINDS  # else null: not known
PLACES = ("home", "work", "hotspot", "public")  # what the person says a network is
MEDIA = ("wifi", "ethernet", "mobile", "bluetooth", "other")
ACKNOWLEDGEMENTS = ("householdInformed", "storedOnThisComputer")
MAX_DEVICES = 512  # per account
MAX_NAME, MAX_NOTE = 40, 500
DAY = 86_400
KEEP_PLAIN = 90 * DAY  # since the last sighting
KEEP_RANDOMIZED = 14 * DAY  # a private address nobody described: such addresses come and go
KEEP_DESCRIBED = 365 * DAY  # the person wrote something about it
# What is already there when a network is first watched is not new. The Windows cache fills slowly,
# so its first five minutes (30 readings) only learn; a complete list says everything at once.
LEARN = {"windows_neighbors": 30, "router_client_list": 1}
MAX_NETWORKS, MAX_EVENTS = 64, 200
KEEP_EVENTS = 90 * DAY
# New devices that arrive close together are one piece of news. Private addresses change by
# themselves, so they are gathered for a day.
TOGETHER, TOGETHER_PRIVATE = 10 * 60, DAY
SAVE_SECONDS = 60
LOOK_SECONDS = 5


def described(row):
    return bool(row["name"] or row["note"] or row["kind"] or row["known"])


def clean(text, limit, lines=False):
    """The person's own words, or None when they cannot be kept. Nothing invisible gets through."""
    if type(text) is not str:
        return None
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n")).strip()
    if len(text) > limit:
        return None
    for c in text:
        if unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp") and not (
            (lines and c == "\n") or c == "\u200d"  # joins the parts of one emoji
        ):
            return None
    return text


class DeviceMemory:
    def __init__(self, path, key, clock=time.time):
        self.path, self.key, self.clock = Path(path), key, clock
        self.lock = threading.RLock()
        self.users = {}
        self.damaged = False
        self.seen = {}  # account -> what the running session shows: network, and record -> item id
        self.dirty, self.saved, self.looked = False, clock(), None
        self._load()

    # -------------------------------------------------------------------- the file
    def _load(self):
        if not self.path.is_file():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if data["schema"] != SCHEMA:
                raise ValueError("schema")
            self.users = {uid: self._account(raw) for uid, raw in data["users"].items()}
        except (ValueError, KeyError, TypeError, AttributeError):
            # Kept beside the new file, so that what a person wrote is not thrown away unasked.
            self.users, self.damaged = {}, True
            with contextlib.suppress(OSError):
                os.replace(self.path, self.path.with_suffix(".damaged"))
        self._prune()

    @staticmethod
    def _account(raw):
        rows = {}
        for mark, r in raw["devices"].items():
            row = EMPTY | {k: r[k] for k in EMPTY if k != "auto"}
            auto = r.get("auto")
            if auto is not None and auto["kind"] in KINDS and auto["basis"] in device_kinds.BASES:
                row["auto"] = {k: str(auto[k]) for k in ("kind", "basis", "confidence")}
            if type(row["id"]) is not str or row["kind"] not in (None, *KINDS):
                raise ValueError("row")
            rows[mark] = row
        return {
            "remember": raw["remember"] is True,
            "notify": raw["notify"] is True,
            "networks": {n: DeviceMemory._network(v) for n, v in raw["networks"].items()},
            "devices": rows,
            "events": [
                {
                    "id": str(e["id"]), "kind": e["kind"], "net": str(e["net"]),
                    "at": float(e["at"]), "last": float(e["last"]), "count": int(e["count"]),
                    "private": int(e["private"]), "told": e["told"] is True,
                    "seen": None if e["seen"] is None else float(e["seen"]),
                    "devices": [str(d) for d in e["devices"]],
                }
                for e in raw.get("events", []) if e["kind"] in ("new_devices", "network_first")
            ],
        }  # fmt: skip

    @staticmethod
    def _network(raw):
        place, media = raw.get("place"), raw.get("medium")
        return NETWORK | {
            "id": str(raw.get("id") or "net-" + secrets.token_hex(6)),
            "name": clean(raw.get("name", ""), MAX_NAME) or "",
            "place": place if place in PLACES else None,
            "medium": media if media in MEDIA else None,
            "first": raw.get("first"), "last": raw.get("last"),
        } | {s: int(raw[s]) for s in LEARN}  # fmt: skip

    def _save(self):
        tmp = self.path.with_suffix(".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump({"schema": SCHEMA, "users": self.users}, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        finally:
            tmp.unlink(missing_ok=True)
        self.dirty, self.saved = False, self.clock()

    def close(self):
        with self.lock:
            self.seen = {}
            if self.dirty:
                with contextlib.suppress(OSError):
                    self._save()

    def _prune(self):
        now = self.clock()
        for account in self.users.values():
            rows = account["devices"]
            for mark in [m for m, r in rows.items() if now - (r["last"] or r["made"]) > keep(r)]:
                del rows[mark]
                self.dirty = True
            used = {r["net"] for r in rows.values()} | {v["network"] for v in self.seen.values()}
            nets = account["networks"]
            gone = [
                n for n, v in nets.items() if n not in used and now - (v["last"] or 0) > stay(v)
            ]
            for net in gone:
                del nets[net]
                self.dirty = True
            old = [e for e in account["events"] if now - e["last"] > KEEP_EVENTS
                   or e["net"] not in nets]  # fmt: skip
            if old:
                account["events"] = [e for e in account["events"] if e not in old]
                self.dirty = True

    # -------------------------------------------------------------------- what is seen
    def mark(self, raw):
        """A hardware address as the inventory hands it over: a keyed mark, not the address."""
        return hmac.new(self.key, b"device|" + raw, hashlib.sha256).digest()

    def _keyed(self, uid, *parts):
        return hmac.new(self.key, "|".join((uid, *parts)).encode(), hashlib.sha256).hexdigest()[:32]

    def observe(self, uid, sight):
        """``sight`` is ``Inventory.sightings()``. Called once a second; mostly does nothing."""
        with self.lock:
            account = self.users.get(uid)
            if sight is None or account is None or not account["remember"]:
                self.seen, self.looked = {}, None
            elif sight["network"] is None:
                self.seen, self.looked = (
                    {uid: {"network": None, "items": {}, "present": set()}},
                    None,
                )
            else:
                now, look = self.clock(), (uid, sight["session"], tuple(sight["readings"].items()))
                if (
                    self.looked is None
                    or self.looked[0] != look
                    or (now - self.looked[1] >= LOOK_SECONDS)
                ):
                    fresh = self.looked is None or self.looked[0] != look
                    self._look(uid, account, sight, fresh)
                    self.looked = look, now
            if self.dirty and self.clock() - self.saved >= SAVE_SECONDS:
                self._prune()
                self._save()

    def _look(self, uid, account, sight, fresh):
        net, now = self._keyed(uid, "net", sight["network"]), sight["at"]
        before = self.seen.get(uid)
        same = before and (before["network"], before["session"]) == (net, sight["session"])
        done = before["readings"] if same else {}
        learned = self._here(account, net, sight, now)
        # Judged by what was known before this look: what the last learning reading shows was there.
        ready = {s for s, enough in LEARN.items() if learned[s] >= enough}
        if fresh:
            for source, enough in LEARN.items():
                more = max(0, sight["readings"][source] - done.get(source, 0))
                if more and learned[source] < enough:
                    learned[source] = min(enough, learned[source] + more)
                    self.dirty = True
        items, present, news = {}, set(), []
        for item in sight["devices"]:
            mark = self._keyed(uid, "dev", net, item["mark"].hex())
            row = account["devices"].get(mark)
            if row is None:
                row = self._add(account, mark, net, item, now, ready)
                if row is None:
                    continue
                if row["review"] == "new":
                    news.append(row)
            if item["present"]:
                row["first"] = now if row["first"] is None else row["first"]
                if row["last"] is None or now > row["last"]:
                    row["last"], self.dirty = now, True
                present.add(mark)
            row["gateway"] = row["gateway"] or item["gateway"]
            self._classify(row, item.get("class"))
            if mark not in items or item["present"]:
                items[mark] = item["id"]
        self.seen = {
            uid: {
                "network": net,
                "session": sight["session"],
                "items": items,
                "present": present,
                "readings": dict(sight["readings"]),
                "learning": all(learned[s] < enough for s, enough in LEARN.items()),
            }
        }
        if news:
            self._tell(account, net, news, now)
        if news or not same:
            with contextlib.suppress(OSError):  # tried again with the next regular save
                self._save()

    def _here(self, account, net, sight, now):
        """The record of the network that is being watched; the oldest unnamed one makes room."""
        nets = account["networks"]
        row = nets.get(net)
        if row is None:
            if len(nets) >= MAX_NETWORKS:
                oldest = min(nets, key=lambda n: (bool(nets[n]["name"]), nets[n]["last"] or 0))
                self._drop_network(account, oldest)
            row = nets[net] = NETWORK | {"id": "net-" + secrets.token_hex(6), "first": now}
            self._event(account, "network_first", net, now, seen=now)
        if row["last"] is None or now - row["last"] >= SAVE_SECONDS:
            row["last"], self.dirty = now, True
        link = sight.get("link") or {}
        if link.get("medium") in MEDIA and row["medium"] != link["medium"]:
            row["medium"], self.dirty = link["medium"], True
        return row

    @staticmethod
    def _drop_network(account, net):
        gone = [m for m, r in account["devices"].items() if r["net"] == net]
        for mark in gone:
            del account["devices"][mark]
        account["networks"].pop(net, None)
        account["events"] = [e for e in account["events"] if e["net"] != net]
        return len(gone)

    def _classify(self, row, found):
        """The last kind that had evidence stays with the record. A guess is not written down."""
        if not found or not found["kind"]:
            return
        auto = {"kind": found["kind"], "basis": found["basis"][0],
                "confidence": found["confidence"]}  # fmt: skip
        if row["auto"] != auto:
            row["auto"], self.dirty = auto, True

    def _event(self, account, kind, net, now, seen=None):
        event = {"id": "evt-" + secrets.token_hex(6), "kind": kind, "net": net, "at": now,
                 "last": now, "count": 0, "private": 0, "devices": [], "seen": seen,
                 "told": False}  # fmt: skip
        account["events"] = [*account["events"], event][-MAX_EVENTS:]
        self.dirty = True
        return event

    def _tell(self, account, net, rows, now):
        """Arrivals join the open notice of the same network instead of making one each."""
        for row in rows:
            within = TOGETHER_PRIVATE if row["randomized"] else TOGETHER
            event = next((e for e in reversed(account["events"]) if e["kind"] == "new_devices"
                          and e["net"] == net and e["seen"] is None), None)  # fmt: skip
            if event is None or now - event["last"] > within:
                event = self._event(account, "new_devices", net, now)
            event["devices"].append(row["id"])
            event["count"] += 1
            event["private"] += row["randomized"]
            event["last"], event["told"] = now, account["notify"]

    def _settle(self, account):
        """A notice is seen when none of its devices is new any more."""
        waiting = {r["id"] for r in account["devices"].values() if r["review"] == "new"}
        for e in account["events"]:
            if e["seen"] is None and not waiting & set(e["devices"]):
                e["seen"] = self.clock()

    def _add(self, account, mark, net, item, now, ready):
        """A device without a record. It is new only if this source already knows the network, and
        only while it is really there: an old cache entry is no arrival."""
        if not item["present"] and item["from"] <= ready:
            return None
        rows = account["devices"]
        if len(rows) >= MAX_DEVICES:
            plain = [m for m, r in rows.items() if not described(r) and r["review"] != "new"]
            if not plain:
                return None
            del rows[min(plain, key=lambda m: rows[m]["last"] or rows[m]["made"])]
        new = item["present"] and bool(ready & item["via"]) and not item["gateway"]
        rows[mark] = EMPTY | {
            "id": "rec-" + secrets.token_hex(6),
            "net": net,
            "made": now,
            "randomized": item["randomized"],
            "gateway": item["gateway"],
            "review": "new" if new else "known_before",
        }
        self.dirty = True
        return rows[mark]

    # -------------------------------------------------------------------- what the person does
    def _find(self, uid, rid):
        rows = self.users.get(uid, {}).get("devices", {})
        return next(((m, r) for m, r in rows.items() if r["id"] == rid), (None, None))

    def _keep(self, before):
        """Saved, or taken back: an answer never claims what the disk did not take."""
        try:
            self._save()
        except OSError:
            self.users = before
            return 503, {"error": "local_evidence_unavailable"}
        return None

    def _change(self, uid, work):
        with self.lock:
            before = json.loads(json.dumps(self.users))
            answer = work()
            return answer if answer[0] != 200 else self._keep(before) or answer

    def settings(self, uid, body):
        if (
            type(body) is not dict
            or not {"remember", "notify"} <= set(body) <= {"remember", "notify", "acknowledgements"}
            or type(body["remember"]) is not bool
            or type(body["notify"]) is not bool
        ):
            return 422, {"error": "invalid_input"}
        said = body.get("acknowledgements")

        def work():
            account = self.users.get(uid)
            if (
                body["remember"]
                and not (account and account["remember"])
                and (
                    type(said) is not dict
                    or set(said) != set(ACKNOWLEDGEMENTS)
                    or any(said[a] is not True for a in ACKNOWLEDGEMENTS)
                )
            ):
                return 422, {
                    "error": "acknowledgement_required",
                    "required": list(ACKNOWLEDGEMENTS),
                }
            account = self.users.setdefault(uid, {"networks": {}, "devices": {}, "events": []})
            account |= {"remember": body["remember"], "notify": body["notify"]}
            if not body["remember"]:
                self.seen, self.looked = {}, None
            return 200, {"remember": body["remember"], "notify": body["notify"]}

        return self._change(uid, work)

    def describe(self, uid, body):
        """Name, kind, note and "I know this device". The words stay on this computer."""
        if type(body) is not dict or not {"id"} < set(body) <= {
            "id",
            "name",
            "kind",
            "known",
            "note",
        }:
            return 422, {"error": "invalid_input"}
        change = {k: v for k, v in body.items() if k != "id"}
        for field, limit in (("name", MAX_NAME), ("note", MAX_NOTE)):
            if field in change:
                change[field] = clean(change[field], limit, lines=field == "note")
                if change[field] is None:
                    return 422, {"error": f"device_{field}_invalid"}
        if change.get("kind") not in (None, *KINDS) or type(change.get("known", False)) is not bool:
            return 422, {"error": "invalid_input"}

        def work():
            _, row = self._find(uid, body["id"])
            if row is None:
                return 404, {"error": "device_not_found"}
            row.update(change)
            row["review"] = "reviewed" if row["review"] == "new" else row["review"]
            self._settle(self.users[uid])
            return 200, {"id": row["id"]}

        return self._change(uid, work)

    def review(self, uid, body):
        """The person has looked at these new devices; they are not told about again."""
        ids = body.get("ids") if type(body) is dict and set(body) == {"ids"} else None
        if type(ids) is not list or not 0 < len(ids) <= MAX_DEVICES:
            return 422, {"error": "invalid_input"}

        def work():
            rows, done = self.users.get(uid, {}).get("devices", {}).values(), 0
            for row in rows:
                if row["id"] in ids and row["review"] == "new":
                    row["review"], done = "reviewed", done + 1
            if done:
                self._settle(self.users[uid])
            return 200, {"reviewed": done}

        return self._change(uid, work)

    def network(self, uid, body):
        """The person's own name for a network, and what kind of place it is."""
        if type(body) is not dict or not {"id"} < set(body) <= {"id", "name", "place"}:
            return 422, {"error": "invalid_input"}
        change = {k: v for k, v in body.items() if k != "id"}
        if "name" in change:
            change["name"] = clean(change["name"], MAX_NAME)
            if change["name"] is None:
                return 422, {"error": "network_name_invalid"}
        if change.get("place") not in (None, *PLACES):
            return 422, {"error": "invalid_input"}

        def work():
            nets = self.users.get(uid, {}).get("networks", {}).values()
            row = next((v for v in nets if v["id"] == body["id"]), None)
            if row is None:
                return 404, {"error": "network_not_found"}
            row.update(change)
            return 200, {"id": row["id"]}

        return self._change(uid, work)

    def _forget_network(self, uid, nid):
        def work():
            account = self.users.get(uid, {"networks": {}})
            net = next((n for n, v in account["networks"].items() if v["id"] == nid), None)
            if net is None:
                return 404, {"error": "network_not_found"}
            gone = self._drop_network(account, net)
            self.seen, self.looked = {}, None
            return 200, {"forgotten": gone}

        return self._change(uid, work)

    def forget(self, uid, body):
        """One record, one network with its devices, or everything this account has. It cannot be
        undone."""
        if type(body) is dict and set(body) == {"network"}:
            return self._forget_network(uid, body["network"])
        if type(body) is dict and set(body) == {"all"} and body["all"] is True:

            def work():
                account = self.users.get(uid, {"devices": {}, "networks": {}})
                gone = len(account["devices"])
                account["devices"], account["networks"], account["events"] = {}, {}, []
                self.seen, self.looked = {}, None
                return 200, {"forgotten": gone}

            done = self._change(uid, work)
            if done[0] == 200:
                with contextlib.suppress(OSError):
                    self.path.with_suffix(".damaged").unlink(missing_ok=True)
            return done
        if type(body) is not dict or set(body) != {"id"}:
            return 422, {"error": "invalid_input"}

        def one():
            mark, row = self._find(uid, body["id"])
            if row is None:
                return 404, {"error": "device_not_found"}
            del self.users[uid]["devices"][mark]
            for e in self.users[uid]["events"]:
                e["devices"] = [d for d in e["devices"] if d != row["id"]]
            self._settle(self.users[uid])
            return 200, {"forgotten": 1}

        return self._change(uid, one)

    # -------------------------------------------------------------------- what a request reads
    def view(self, uid):
        with self.lock:
            account = self.users.get(uid) or {
                "remember": False, "notify": True, "devices": {}, "networks": {},
                "events": [],
            }  # fmt: skip
            seen = self.seen.get(uid)
            net = seen["network"] if seen else None
            now = self.clock()
            rows = [(m, r) for m, r in account["devices"].items()
                    if now - (r["last"] or r["made"]) <= keep(r)]  # fmt: skip
            here = [(m, r) for m, r in rows if net is not None and r["net"] == net]
            nets = account["networks"]
            items = [
                {
                    "id": r["id"],
                    "name": r["name"],
                    **kind_of(r),
                    "network": nets[r["net"]]["id"] if r["net"] in nets else None,
                    "known": r["known"],
                    "note": r["note"],
                    "randomized": r["randomized"],
                    "review": r["review"],
                    "firstSeenAt": iso(r["first"]),
                    "lastSeenAt": iso(r["last"]),
                    "forgottenAfter": iso((r["last"] or r["made"]) + keep(r)),
                    "thisNetwork": r["net"] == net if net is not None else None,
                    "present": m in seen["present"] if seen and net == r["net"] else None,
                    "current": seen["items"].get(m) if seen and net == r["net"] else None,
                }
                for m, r in sorted(rows, key=lambda x: (-(x[1]["last"] or 0), x[1]["id"]))
            ]
            return {
                "contract": CONTRACT,
                "schemaVersion": 1,
                "generatedAt": iso(now),
                "settings": {"remember": account["remember"], "notify": account["notify"]},
                "damaged": self.damaged,
                "policy": {
                    "keepDays": KEEP_PLAIN // DAY,
                    "keepRandomizedDays": KEEP_RANDOMIZED // DAY,
                    "keepDescribedDays": KEEP_DESCRIBED // DAY,
                    "keepEventsDays": KEEP_EVENTS // DAY,
                    "maxDevices": MAX_DEVICES,
                    "maxName": MAX_NAME,
                    "maxNote": MAX_NOTE,
                    "acknowledgements": list(ACKNOWLEDGEMENTS),
                },
                "network": None if seen is None else {
                    "known": net is not None,
                    "learning": net is not None and seen["learning"],
                    "id": nets[net]["id"] if net in nets else None,
                },
                "networks": [
                    {
                        "id": v["id"],
                        "name": v["name"],
                        "place": v["place"],
                        "medium": v["medium"],
                        "firstSeenAt": iso(v["first"]),
                        "lastSeenAt": iso(v["last"]),
                        "devices": sum(r["net"] == n for _, r in rows),
                        "current": n == net,
                    }
                    for n, v in sorted(
                        nets.items(),
                        key=lambda x: (x[0] != net, -(x[1]["last"] or 0), x[1]["id"]),
                    )
                ],
                "events": [
                    {
                        "id": e["id"],
                        "kind": e["kind"],
                        "network": nets[e["net"]]["id"],
                        "at": iso(e["at"]),
                        "lastAt": iso(e["last"]),
                        "count": e["count"],
                        "private": e["private"],
                        "devices": e["devices"],
                        "seenAt": iso(e["seen"]),
                        "told": e["told"],
                    }
                    for e in reversed(account["events"])
                    if e["net"] in nets and now - e["last"] <= KEEP_EVENTS
                ],
                "counts": None if net is None else {
                    "remembered": len(here),
                    "seenBefore": sum(m not in seen["present"] and r["last"] is not None
                                      for m, r in here),
                    "new": sum(r["review"] == "new" for _, r in here),
                },
                "items": items,
            }  # fmt: skip


EMPTY = {
    "id": None, "net": None, "made": 0.0, "first": None, "last": None, "randomized": False,
    "gateway": False, "review": "known_before", "name": "", "kind": None, "known": False,
    "note": "", "auto": None,
}  # fmt: skip
NETWORK = {
    "id": None, "name": "", "place": None, "medium": None, "first": None, "last": None,
} | dict.fromkeys(LEARN, 0)  # fmt: skip


def kind_of(row):
    """What the person wrote comes first; then what the gateway's role or other evidence says."""
    if row["kind"]:
        return {"kind": row["kind"], "kindBasis": "person", "kindConfidence": "certain"}
    if row["gateway"]:
        return {"kind": "router", "kindBasis": "gateway", "kindConfidence": "certain"}
    auto = row["auto"] or {"kind": None, "basis": None, "confidence": None}
    return {"kind": auto["kind"], "kindBasis": auto["basis"], "kindConfidence": auto["confidence"]}


def stay(net):
    return KEEP_DESCRIBED if net["name"] or net["place"] else KEEP_PLAIN


def keep(row):
    if described(row):
        return KEEP_DESCRIBED
    return KEEP_RANDOMIZED if row["randomized"] else KEEP_PLAIN
