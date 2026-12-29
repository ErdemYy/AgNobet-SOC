"""MASTER-12: the device memory. Invented devices only; nothing reads this computer's network."""

import json
import time
from pathlib import Path
from unittest.mock import patch

import device_memory as dm
import network_inventory as ni
import pytest
from test_live_network import _audit, server  # noqa: F401 - ``server`` is a fixture
from test_network_inventory import (
    GATEWAY,
    HOST,
    ON,
    PATH,
    RANDOM,
    A,
    B,
    C,
    World,
    clients,
    neighbor,
    on_air,
    physical,
)

YES = dict.fromkeys(dm.ACKNOWLEDGEMENTS, True)
START = {"remember": True, "notify": True, "acknowledgements": YES}
SECRET = b"m" * 32


@pytest.fixture(autouse=True)
def no_real_cache(monkeypatch):
    def refuse():
        raise AssertionError("a test must never open the system's neighbour cache")

    monkeypatch.setattr(ni, "_iphlpapi", refuse)


class Home(World):
    """A watched network with a device memory beside the inventory; every token has an account."""

    def __init__(self, folder, uid="u-1", remember=True):
        super().__init__()
        self.folder, self.uid = folder, uid
        self.open()
        if remember:
            assert self.memory.settings(uid, START)[0] == 200
        self.on()

    def open(self):
        self.memory = dm.DeviceMemory(
            self.folder / "device-memory.json", SECRET, clock=lambda: self.time + self.step
        )
        self.inv.marker = self.memory.mark

    def pass_time(self, seconds=ni.NEIGHBOR_SECONDS):
        self.time += seconds
        self.inv.tick()
        self.memory.observe(self.uid, self.inv.sightings())
        return self.memory.view(self.uid)

    def learn(self):
        for _ in range(dm.LEARN["windows_neighbors"]):
            view = self.pass_time()
        assert (view["network"]["known"], view["network"]["learning"]) == (True, False)
        return view

    def restart_capture(self):
        """The same network, a new capture session with a new key."""
        self.cap.state = "stopped"
        self.pass_time(1)
        self.cap.key = b"another session key ------------"[:32]
        self.cap.state = "running"
        self.cap.devices.clear()


def new(view):
    return [i for i in view["items"] if i["review"] == "new"]


# ---------------------------------------------------------------- off, empty and unknown
def test_nothing_is_kept_before_the_person_turns_it_on(tmp_path):
    w = Home(tmp_path, remember=False)
    w.rows = [neighbor("10.9.0.7", A)]
    view = w.pass_time()
    assert (view["items"], view["counts"], view["network"]) == ([], None, None)
    assert view["settings"] == {"remember": False, "notify": True}
    assert not (tmp_path / "device-memory.json").exists()
    for body in (
        {"remember": True, "notify": True},
        START | {"acknowledgements": YES | {"householdInformed": False}},
    ):
        assert w.memory.settings("u-1", body)[1]["error"] == "acknowledgement_required"
    for body in (None, {}, {"remember": 1, "notify": True}, START | {"more": 1}):
        assert w.memory.settings("u-1", body)[0] == 422


def test_no_device_is_an_empty_known_network_not_an_unknown_one(tmp_path):
    w = Home(tmp_path)
    view = w.learn()
    assert view["counts"] == {"remembered": 0, "seenBefore": 0, "new": 0}
    w.cap.state = "stopped"
    assert w.pass_time(1)["counts"] is None  # nothing is watched: not known, not zero


def test_without_a_gateway_nobody_can_say_which_network_it_is(tmp_path):
    w = Home(tmp_path)
    w.cap.adapters[0]["gatewayTag"] = None
    w.rows = [neighbor("10.9.0.7", A)]
    view = w.pass_time()
    assert view["network"] == {"known": False, "learning": False, "id": None}
    assert (view["counts"], view["items"]) == (None, [])


# ---------------------------------------------------------------- what is new, and what is not
def test_what_was_there_when_watching_began_is_not_new(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.1", GATEWAY, router=True), neighbor("10.9.0.7", A)]
    view = w.learn()
    assert len(view["items"]) == 2
    assert new(view) == []
    by = {i["kind"]: i for i in view["items"]}
    assert by["router"]["kindBasis"] == "gateway"  # the gateway is the only kind with a proof
    assert by[None]["kindBasis"] is None


def test_a_new_device_is_told_once_and_stays_known(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A)]
    w.learn()
    w.rows.append(neighbor("10.9.0.8", B))
    (found,) = new(w.pass_time())
    assert w.memory.view("u-1")["counts"]["new"] == 1
    assert found["present"] is True
    assert found["firstSeenAt"] == found["lastSeenAt"]
    assert w.memory.review("u-1", {"ids": [found["id"]]}) == (200, {"reviewed": 1})
    assert new(w.pass_time()) == []
    # Another address, another session, another start of the application: still the same device.
    w.rows[1] = neighbor("10.9.0.99", B)
    w.restart_capture()
    w.memory.close()
    w.open()
    view = w.pass_time()
    assert new(view) == []
    assert {i["id"] for i in view["items"]} >= {found["id"]}
    assert len(view["items"]) == 2


def test_an_old_cache_entry_is_no_arrival(tmp_path):
    w = Home(tmp_path)
    w.learn()
    w.rows = [neighbor("10.9.0.7", A, "stale"), neighbor("10.9.0.8", B, "permanent")]
    assert w.pass_time()["items"] == []
    w.rows = [neighbor("10.9.0.7", A)]
    assert len(new(w.pass_time())) == 1


def test_a_stale_entry_at_the_beginning_is_known_without_an_invented_time(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A, "stale")]
    (item,) = w.learn()["items"]
    assert (item["firstSeenAt"], item["lastSeenAt"], item["present"]) == (None, None, False)
    w.rows = [neighbor("10.9.0.7", A)]
    (item,) = w.pass_time()["items"]
    assert item["review"] == "known_before"
    assert item["firstSeenAt"] is not None


def test_another_network_learns_for_itself(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A)]
    w.learn()
    w.restart_capture()
    w.cap.adapters[0]["gatewayTag"] = "f" * 64
    w.rows = [neighbor("10.9.0.7", A), neighbor("10.9.0.8", B)]
    view = w.pass_time()
    assert view["network"]["learning"] is True
    assert new(view) == []
    assert sorted(i["thisNetwork"] for i in view["items"]) == [False, True, True]
    assert view["counts"]["remembered"] == 2


def test_the_first_complete_list_is_learned_and_the_second_tells(tmp_path):
    w = Home(tmp_path)
    w.pass_time()
    first = clients(on_air(A, "10.9.0.7"), exported=w.time)
    assert w.inv.import_clients(first, "token")[0] == 200
    view = w.pass_time(1)
    assert len(view["items"]) == 1
    assert new(view) == []
    second = clients(on_air(A, "10.9.0.7"), on_air(B, "10.9.0.8"), exported=w.time)
    assert w.inv.import_clients(second, "token")[0] == 200
    assert len(new(w.pass_time(1))) == 1


def test_a_private_address_is_marked_and_goes_sooner(tmp_path):
    w = Home(tmp_path)
    w.learn()
    w.rows = [neighbor("10.9.0.9", RANDOM), neighbor("10.9.0.7", A)]
    items = {i["randomized"]: i for i in w.pass_time()["items"]}
    assert set(items) == {True, False}
    w.rows = []
    w.memory.close()
    w.step += dm.KEEP_RANDOMIZED + 60
    assert [i["randomized"] for i in w.memory.view("u-1")["items"]] == [False]
    w.open()
    assert "true" not in json.dumps([r["randomized"] for r in
                                     w.memory.users["u-1"]["devices"].values()])  # fmt: skip


def test_ipv4_and_ipv6_are_one_record_and_a_shared_address_too(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A), neighbor("fe80::7", A), neighbor("10.9.0.8", B),
              neighbor("10.9.0.9", B)]  # fmt: skip
    assert len(w.learn()["items"]) == 2


def test_300_devices_and_the_limit_of_the_memory(tmp_path, monkeypatch):
    w = Home(tmp_path)
    many = [bytes.fromhex(f"00005e01{n:04x}") for n in range(300)]
    w.rows = [neighbor(f"10.9.{n // 200 + 1}.{n % 200 + 2}", m) for n, m in enumerate(many)]
    w.cap.scopes = ni.Scopes(["10.9.0.0/16"])
    w.inv._forget()
    view = w.pass_time()
    assert len(view["items"]) == 300  # more than one section shows; the memory sees them all
    w.memory.describe("u-1", {"id": view["items"][0]["id"], "name": "Televizyon"})
    monkeypatch.setattr(dm, "MAX_DEVICES", 300)
    w.rows = [neighbor("10.9.4.3", C)]
    view = w.pass_time()
    assert len(view["items"]) == 300
    assert "Televizyon" in {i["name"] for i in view["items"]}  # what a person wrote stays


# ---------------------------------------------------------------- what the person writes
def test_a_description_is_kept_and_checked(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A)]
    w.learn()
    w.rows.append(neighbor("10.9.0.8", B))
    (found,) = new(w.pass_time())
    body = {"id": found["id"], "name": " Salon televizyonu ", "kind": "tv", "known": True,
            "note": "Duvarda.\nMisafirler de izler."}  # fmt: skip
    assert w.memory.describe("u-1", body)[0] == 200
    w.open()
    row = next(i for i in w.memory.view("u-1")["items"] if i["id"] == found["id"])
    assert (row["name"], row["kind"], row["kindBasis"]) == ("Salon televizyonu", "tv", "person")
    assert (row["known"], row["review"]) == (True, "reviewed")
    assert row["note"].count("\n") == 1
    for bad in (
        {"id": found["id"]},
        {"id": found["id"], "name": "x" * 41},
        {"id": found["id"], "name": "a\u202eb"},
        {"id": found["id"], "name": "a\nb"},
        {"id": found["id"], "note": "x" * 501},
        {"id": found["id"], "kind": "toaster"},
        {"id": found["id"], "known": "yes"},
        {"id": found["id"], "safe": True},
        [],
    ):
        assert w.memory.describe("u-1", bad)[0] == 422, bad
    assert w.memory.describe("u-1", {"id": "rec-none", "name": "x"})[0] == 404
    assert w.memory.describe("u-1", {"id": ["x"], "name": "x"})[0] == 404


def test_an_answer_never_claims_what_the_disk_did_not_take(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A)]
    (item,) = w.learn()["items"]
    with patch.object(dm.os, "replace", side_effect=OSError):
        code, _ = w.memory.describe("u-1", {"id": item["id"], "name": "Telefon"})
    assert code == 503
    assert w.memory.view("u-1")["items"][0]["name"] == ""


def test_one_account_never_sees_another(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A)]
    (item,) = w.learn()["items"]
    other = w.memory.view("u-2")
    assert (other["items"], other["counts"], other["settings"]["remember"]) == ([], None, False)
    assert w.memory.describe("u-2", {"id": item["id"], "name": "x"})[0] == 404
    assert w.memory.forget("u-2", {"id": item["id"]})[0] == 404
    assert w.memory.forget("u-2", {"all": True})[1] == {"forgotten": 0}
    # The other account watches the same network: it starts from nothing, with marks of its own.
    assert w.memory.settings("u-2", START)[0] == 200
    w.uid = "u-2"
    (theirs,) = w.pass_time()["items"]
    assert theirs["id"] != item["id"]
    marks = [set(u["devices"]) for u in w.memory.users.values()]
    assert not marks[0] & marks[1]
    assert w.memory.view("u-1")["counts"] is None


def test_forgetting_and_pausing(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A), neighbor("10.9.0.8", B)]
    items = w.learn()["items"]
    assert w.memory.forget("u-1", {"id": items[0]["id"]}) == (200, {"forgotten": 1})
    assert w.memory.settings("u-1", {"remember": False, "notify": False})[0] == 200
    before = (tmp_path / "device-memory.json").read_text(encoding="utf-8")
    assert len(w.pass_time(120)["items"]) == 1  # paused: kept, not continued
    assert (tmp_path / "device-memory.json").read_text(encoding="utf-8") == before
    assert w.memory.forget("u-1", {"all": True}) == (200, {"forgotten": 1})
    data = json.loads((tmp_path / "device-memory.json").read_text(encoding="utf-8"))
    assert (data["users"]["u-1"]["devices"], data["users"]["u-1"]["networks"]) == ({}, {})
    for bad in ({}, {"all": 1}, {"all": True, "id": "x"}, None):
        assert w.memory.forget("u-1", bad)[0] == 422


def test_the_file_holds_no_address_and_a_damaged_one_is_put_aside(tmp_path):
    w = Home(tmp_path)
    w.rows = [neighbor("10.9.0.7", A), neighbor("fe80::7", A)]
    w.packet("10.9.0.7", HOST)
    w.learn()
    w.memory.close()
    path = tmp_path / "device-memory.json"
    text = (path.read_text(encoding="utf-8") + json.dumps(w.memory.view("u-1"))).lower()
    for private in ("10.9.0", "fe80", A.hex(), A.hex(":"), A.hex("-"), GATEWAY.hex()):
        assert private not in text
    path.write_text("{", encoding="utf-8")
    w.open()
    assert w.memory.view("u-1")["damaged"] is True
    assert path.with_suffix(".damaged").read_text(encoding="utf-8") == "{"


def test_a_known_device_hides_no_alert():
    """Nothing that detects, alerts or blocks reads the memory."""
    here = Path(__file__).parent
    readers = {
        p.name for p in here.glob("*.py")
        if not p.name.startswith("test_") and "device_memory" in p.read_text(encoding="utf-8")
    }  # fmt: skip
    assert readers == {"server.py", "build.py"}
    code = (here / "server.py").read_text(encoding="utf-8")
    uses = {line.split("self.memory.")[1].split("(")[0].strip(",)")
            for line in code.splitlines() if "self.memory." in line}  # fmt: skip
    assert uses == {"mark", "observe", "close"}


# ---------------------------------------------------------------- through the server
DEVICES = "/api/v1/network/devices"


def test_the_routes_are_for_administrators_and_leave_no_word_in_the_audit(server, monkeypatch):  # noqa: F811
    srv, req, login, *_ = server
    srv.memory.clock = lambda: srv.inventory.clock()
    try:
        assert req("GET", DEVICES)[0] == 401
        _, admin, csrf = physical(srv, req, login, monkeypatch, [neighbor("10.9.0.7", A)])
        analyst, analyst_csrf = login("analyst")
        assert req("GET", DEVICES, cookie=analyst)[0] == 403
        for action in ("settings", "describe", "review", "forget", "network"):
            path = f"{DEVICES}/{action}"
            assert req("POST", path, START, analyst, analyst_csrf)[0] == 403
            assert req("POST", path, START, admin)[0] == 403  # CSRF missing
        assert req("POST", DEVICES + "/scan", {}, admin, csrf)[0] == 404
        assert req("POST", DEVICES + "/settings", START, admin, csrf)[0] == 200
        assert req("POST", PATH + "/switch", ON, admin, csrf)[0] == 200
        srv.inventory_step()
        view = req("GET", DEVICES, cookie=admin)[1]
        (item,) = view["items"]
        shown = req("GET", PATH, cookie=admin)[1]["sections"]["networkDevices"]["items"]
        assert item["current"] == shown[0]["id"]
        name = {"id": item["id"], "name": "Erişilmez-ad", "note": "gizli-not"}
        assert req("POST", DEVICES + "/describe", name, admin, csrf)[0] == 200
        assert req("GET", DEVICES, cookie=admin)[1]["items"][0]["name"] == "Erişilmez-ad"
        text = json.dumps(srv.soc.audit_entries, ensure_ascii=False)
        assert "Erişilmez-ad" not in text
        assert "gizli-not" not in text
        assert _audit(srv, "devices.describe")[0]["outcome"] in ("success", "denied")
        assert req("POST", "/api/v1/auth/logout", {}, admin, csrf)[0] == 204
        srv.inventory_step()
        assert srv.memory.seen == {}
        assert req("GET", DEVICES, cookie=admin)[0] == 401
        again, _ = login("admin")
        view = req("GET", DEVICES, cookie=again)[1]
        assert (len(view["items"]), view["counts"], view["items"][0]["present"]) == (1, None, None)
    finally:
        patch.stopall()
        srv.capture.stop("test_done")


def test_a_tablet_may_name_a_device_and_not_erase_the_memory(server):  # noqa: F811
    srv, req, login, *_ = server
    login("admin")
    user = next(u for u in srv.users.values() if u["role"] == "admin")
    token = srv.tablet_session({"id": "t-1", "userId": user["id"], "tokenSha256": "a" * 64})
    csrf = srv.sessions[token][1]["csrf_token"]
    assert req("GET", DEVICES, cookie=token)[0] == 200
    for action in ("settings", "forget"):
        code, answer, _ = req("POST", f"{DEVICES}/{action}", START, token, csrf)
        assert (code, answer["error"]) == (403, "computer_only")
    body = {"id": "rec-x", "name": "x"}
    assert req("POST", DEVICES + "/describe", body, token, csrf)[0] == 404


def test_a_list_of_256_devices_fits_through_the_route(server, monkeypatch):  # noqa: F811
    srv, req, login, *_ = server
    try:
        _, admin, csrf = physical(srv, req, login, monkeypatch)
        assert req("POST", PATH + "/switch", ON, admin, csrf)[0] == 200
        many = [on_air(bytes.fromhex(f"00005e01{n:04x}"), f"10.9.0.{n % 200 + 2}")
                for n in range(256)]  # fmt: skip
        body = clients(*many, exported=time.time())
        assert len(json.dumps(body)) > 8192
        assert req("POST", PATH + "/client-list", body, admin, csrf)[0] == 200
        assert (
            req("POST", PATH + "/switch", {"enabled": False, "x": "y" * 9000}, admin, csrf)[0]
            == 422
        )
    finally:
        patch.stopall()
        srv.capture.stop("test_done")
