"""Compare Redis AOF recovery under R9C on disposable data and loopback ports."""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import secrets
import subprocess
import tarfile
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path

import httpx
from pydantic import SecretStr
from redis import Redis
from redis.exceptions import AuthenticationError, NoPermissionError, RedisError

from agnobet_api.config import Settings
from agnobet_api.main import create_app
from scripts import v1_local_acceptance as a
from scripts.v1_local_rehearsal import CHECKPOINT_USER, Lab, migrate
from scripts.v1_local_release import ROOT, canonical, digest

LEGACY = "redis@sha256:da23c2478319ceb4903857d77a2fd7aa5137d9e9d4c8165dafbacedac6403e95"
KEY = a.TELEMETRY_STREAM
GROUPS = ("persisters", "detectors")
ARCHIVE = "tar -cf - -C /data appendonlydir dump.rdb"
RDB = "tar -cf - -C /data dump.rdb"
DURABLE = (
    "network_observations",
    "detection_signals",
    "incidents",
    "incident_signals",
    "audit_events",
)


def redis_worker(lab: Lab, name: str) -> Redis:
    return Redis.from_url(lab.redis_url(name, worker=True), decode_responses=True, socket_timeout=5)


def inventory(client: Redis) -> dict:
    rows = client.xrange(KEY)
    groups = {}
    for item in client.xinfo_groups(KEY):
        name = item["name"]
        groups[name] = {
            "cursor": item["last-delivered-id"],
            "entries_read": item["entries-read"],
            "lag": item["lag"],
            "pending_count": item["pending"],
            "consumers": {row["name"]: row["pending"] for row in client.xinfo_consumers(KEY, name)},
            "pending": {
                row["message_id"]: [row["consumer"], row["times_delivered"]]
                for row in client.xpending_range(KEY, name, "-", "+", max(1, item["pending"]))
            },
        }
    return {
        "stream": {
            identifier: {"sha256": digest(canonical(payload)), "event_id": payload.get("event_id")}
            for identifier, payload in rows
        },
        "groups": groups,
    }


def state(lab: Lab, name: str) -> dict:
    with redis_worker(lab, name) as client:
        result = inventory(client)
    # A disposable observer checks key properties without widening application roles.
    with diagnostics(lab, name) as client:
        result["ttl"] = client.ttl(KEY)
        result["stream_type"] = client.type(KEY)
    return result


def diagnostics(lab: Lab, name: str) -> Redis:
    return Redis(
        host="127.0.0.1",
        port=lab.port(name, 6379),
        username=CHECKPOINT_USER,
        password=lab.checkpoint_password,
        decode_responses=True,
        socket_timeout=5,
    )


def replay_blockers(expected: dict, observed: dict, durable_ids: set[str]) -> list[str]:
    """Require a trusted inventory and evidence for all acknowledged persister rows."""
    blockers = []
    if expected["stream"] != observed["stream"]:
        blockers.append("stream_missing_or_changed")
    if (expected["stream_type"], expected["ttl"]) != (observed["stream_type"], observed["ttl"]):
        blockers.append("stream_key_properties_changed")
    expected_groups, groups = expected["groups"], observed["groups"]
    if set(expected_groups) != set(GROUPS) or expected_groups != groups:
        blockers.append("group_or_pel_metadata_changed")
    persister = groups.get("persisters")
    if persister is not None:
        cursor = tuple(map(int, persister["cursor"].split("-")))
        for identifier, row in observed["stream"].items():
            if tuple(map(int, identifier.split("-"))) <= cursor and (
                identifier not in persister["pending"] and row["event_id"] not in durable_ids
            ):
                blockers.append("acknowledged_observation_missing")
                break
    return blockers


def durable(lab: Lab) -> dict:
    query = " union all ".join(
        f"select '{table}', count(*), md5(coalesce(string_agg("  # noqa: S608 - fixed table names
        "md5(to_jsonb(t)::text), ',' order by md5(to_jsonb(t)::text)),'')) "
        f"from {table} t"
        for table in DURABLE
    )
    return {
        name: {"count": int(count), "rows_md5": signature}
        for name, count, signature in (
            row.split("|") for row in lab.sql("postgres", query).splitlines()
        )
    }


async def readiness(env: dict) -> int:
    app = create_app(
        Settings(
            _env_file=None,
            env="test",
            database_url=SecretStr(env["AGNOBET_DATABASE_URL"]),
            redis_url=SecretStr(env["AGNOBET_REDIS_URL"]),
            worker_redis_url=SecretStr(env["AGNOBET_WORKER_REDIS_URL"]),
            allowed_hosts=("127.0.0.1",),
            log_level="WARNING",
        )
    )
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=a.ORIGIN) as client,
    ):
        return (await client.get("/health/ready")).status_code


def expect_denied(call, error) -> None:
    try:
        call()
    except error:
        return
    raise a.AcceptanceError("A Redis operation crossed its ACL boundary.")


def probes(lab: Lab, name: str) -> dict:
    with diagnostics(lab, name) as admin:
        acl = [
            {key: row[key] for key in ("reason", "context", "object", "username", "count")}
            for row in admin.acl_log()
            if row["username"] == "default" and row["context"] == "multi"
        ]
        info = admin.info("persistence")
    log = lab.compose("logs", "--no-color", name).decode()
    # Keep only fixed classifications. Full engine logs can contain Redis values.
    evidence = {
        "acl_loading_denials": acl,
        "startup_log": {
            "loaded_aof": "DB loaded from append only file" in log,
            "loaded_rdb": "Done loading RDB" in log,
            "acl_error": "ACLs rules changed" in log,
            "truncated": "truncat" in log.lower(),
            "ready": "Ready to accept connections" in log,
        },
        "persistence": {
            key: info[key]
            for key in ("loading", "aof_enabled", "aof_last_write_status", "rdb_last_bgsave_status")
        },
    }
    lab.secure_probe(name)
    with (
        redis_worker(lab, name) as worker,
        Redis.from_url(lab.redis_url(name), socket_timeout=4) as api,
        Redis(
            host="127.0.0.1",
            port=lab.port(name, 6379),
            username="default",
            password=secrets.token_urlsafe(24),
            socket_timeout=3,
        ) as default,
    ):
        a.require(
            api.ping() and worker.ping() and api.xlen(KEY) == worker.xlen(KEY),
            "Named Redis role failed.",
        )
        expect_denied(default.ping, AuthenticationError)
        expect_denied(worker.config_get, NoPermissionError)
        expect_denied(api.config_get, NoPermissionError)
        expect_denied(
            lambda: worker.xadd("outside-lab-scope", {"test": "blocked"}), NoPermissionError
        )
    evidence["named_acl_and_health"] = True
    evidence["api_readiness"] = asyncio.run(readiness(lab.runtime(redis=name)))
    a.require(
        evidence["api_readiness"] == 200 and info["loading"] == 0, "Candidate readiness failed."
    )
    return evidence


def seed(lab: Lab) -> None:
    with redis_worker(lab, "redis") as client:
        for number in range(1, 4):
            client.xadd(KEY, {"fixture": f"entry-{number}"}, id=f"{number}-0")
        for group in GROUPS:
            client.xgroup_create(KEY, group, "0-0", entries_read=0)
            for consumer in ("alpha", "beta"):
                client.xgroup_createconsumer(KEY, group, consumer)
            client.xreadgroup(group, "alpha", {KEY: ">"}, count=2)
            client.xack(KEY, group, "1-0")
        a.require(client.ping(), "Seed did not reach Redis.")
    lab.checkpoint_redis()


def advance(lab: Lab) -> None:
    with redis_worker(lab, "redis") as client:
        for number in range(4, 6):
            client.xadd(KEY, {"fixture": f"entry-{number}"}, id=f"{number}-0")
        for group in GROUPS:
            if group == "detectors":
                client.xgroup_setid(KEY, group, "2-0", entries_read=2)
            client.execute_command(
                "XCLAIM", KEY, group, "beta", 0, "2-0", "RETRYCOUNT", 3, "JUSTID"
            )
            client.xreadgroup(group, "beta", {KEY: ">"}, count=2)
            client.xack(KEY, group, "3-0")
            if group == "persisters":
                client.xgroup_setid(KEY, group, "4-0", entries_read=4)
        actual = inventory(client)
        a.require(
            len(actual["stream"]) == 5
            and all(
                group["cursor"] == "4-0"
                and group["entries_read"] == 4
                and group["lag"] == 1
                and group["pending"] == {"2-0": ["beta", 3], "4-0": ["beta", 1]}
                and group["consumers"] == {"alpha": 0, "beta": 2}
                for group in actual["groups"].values()
            ),
            "Unexpected synthetic cursor or PEL fixture.",
        )
    # Judge replay of bytes already written to the local process filesystem.
    time.sleep(2)


def aof_order(lab: Lab) -> dict:
    manifest = lab.redis_volume("redis", "cat /data/appendonlydir/appendonly.aof.manifest")
    raw = lab.redis_volume("redis", "cat /data/appendonlydir/*.incr.aof")
    reader = io.BytesIO(raw)
    order = []
    while count := reader.readline():
        a.require(count.startswith(b"*"), "Unexpected AOF RESP header.")
        args = []
        for _ in range(int(count[1:])):
            length = reader.readline()
            a.require(length.startswith(b"$"), "Unexpected AOF argument.")
            args.append(reader.read(int(length[1:])))
            a.require(reader.read(2) == b"\r\n", "Unexpected AOF separator.")
        command = args[0].decode("ascii").upper()
        if command == "XGROUP":
            command += " " + args[1].decode("ascii").upper()
        if command in {"XADD", "XCLAIM", "XACK", "XGROUP SETID", "MULTI", "EXEC", "SELECT"}:
            order.append(command)
    return {
        "manifest": manifest.decode().splitlines(),
        "incremental_sha256": digest(raw),
        "order": order,
    }


def capture(lab: Lab, name: str, expected: dict, db: dict) -> dict:
    actual = state(lab, name)
    return {
        "expected": expected,
        "actual": actual,
        "stream_match": expected["stream"] == actual["stream"],
        "groups_match": expected["groups"] == actual["groups"],
        "key_properties_match": all(expected[k] == actual[k] for k in ("ttl", "stream_type")),
        "postgres_match": db == durable(lab),
        **probes(lab, name),
    }


def archive_formats(frozen: bytes) -> dict:
    with tarfile.open(fileobj=io.BytesIO(frozen), mode="r:") as archive:
        members = [m for m in archive.getmembers() if m.isfile()]
        headers = {}
        for member in members:
            if member.name.endswith(".rdb"):
                with archive.extractfile(member) as source:
                    header = source.read(9).decode("ascii")
                a.require(
                    header.startswith("REDIS") and header[5:].isdigit(), "Invalid RDB header."
                )
                headers[member.name] = header
    return {"sha256": digest(frozen), "rdb_headers": headers}


def upgrade_rehearsal(lab: Lab, evidence: dict) -> None:
    """Upgrade an immutable byte copy and prove rollback from a separate old snapshot."""
    a.require(a.image_id(LEGACY), "The pinned legacy image is unavailable.")
    compose = json.loads(lab.path.read_bytes())
    for name in ("redis", "rdb"):
        compose["services"][name]["image"] = LEGACY
    lab.path.write_bytes(canonical(compose))
    lab.up("postgres")
    lab.prepare_redis("redis")
    version = lab.compose("exec", "-T", "redis", "redis-server", "--version").decode()
    a.require("v=8.2.11 " in version, "Unexpected source Redis version.")
    migrate(lab.runtime(), "upgrade", "head")
    db = durable(lab)
    seed(lab)
    advance(lab)
    before = state(lab, "redis")
    # Take a full 8.2 snapshot without rewriting the incremental AOF under test.
    with diagnostics(lab, "redis") as source:
        a.require(source.save(), "Legacy rollback snapshot did not complete.")
    lab.compose("kill", "-s", "SIGKILL", "redis")
    evidence["legacy_incremental"] = aof_order(lab)
    frozen = lab.redis_volume("redis", ARCHIVE)
    rollback = lab.redis_volume("redis", RDB)
    evidence["legacy_archive"] = archive_formats(frozen)
    rollback_sha = digest(rollback)
    evidence["rollback_backup_sha256"] = rollback_sha
    lab.prepare_redis("aof", frozen)
    evidence["upgraded"] = capture(lab, "aof", before, db)

    with redis_worker(lab, "aof") as worker:
        worker.xadd(KEY, {"fixture": "post-upgrade"}, id="6-0")
        worker.xreadgroup("persisters", "beta", {KEY: ">"}, count=2)
    updated = state(lab, "aof")
    a.require(set(updated["stream"]) - set(before["stream"]) == {"6-0"}, "New write did not land.")
    lab.checkpoint_redis("aof")
    lab.compose("stop", "aof")
    evidence["candidate_archive"] = archive_formats(lab.redis_volume("aof", ARCHIVE))
    lab.up("aof")
    evidence["candidate_restart"] = capture(lab, "aof", updated, db)

    a.require(digest(rollback) == rollback_sha, "The frozen rollback backup changed.")
    lab.prepare_redis("rdb", rollback)
    evidence["legacy_rollback"] = capture(lab, "rdb", before, db)
    a.require(
        evidence["upgraded"]["startup_log"]["loaded_aof"]
        and evidence["candidate_restart"]["startup_log"]["loaded_aof"]
        and evidence["legacy_rollback"]["startup_log"]["loaded_rdb"]
        and not evidence["legacy_rollback"]["persistence"]["aof_enabled"],
        "A restore did not load the expected persistence format.",
    )
    dropped = sorted(set(updated["stream"]) - set(evidence["legacy_rollback"]["actual"]["stream"]))
    evidence["rollback_after_new_writes"] = {
        "requires_reconciliation": bool(dropped),
        "missing_from_old_snapshot": dropped,
    }
    a.require(dropped == ["6-0"], "Post-upgrade write reconciliation guard was not exercised.")
    a.require(
        lab.redis_volume("redis", ARCHIVE) == frozen and lab.redis_volume("redis", RDB) == rollback,
        "The stopped legacy source changed during the rehearsal.",
    )
    for key in ("upgraded", "candidate_restart", "legacy_rollback"):
        result = evidence[key]
        a.require(
            all(
                result[field]
                for field in (
                    "stream_match",
                    "groups_match",
                    "key_properties_match",
                    "postgres_match",
                )
            )
            and not result["acl_loading_denials"]
            and not result["startup_log"]["acl_error"]
            and not result["startup_log"]["truncated"],
            f"Redis {key} did not preserve the expected inventory.",
        )


def compare(lab: Lab, evidence: dict, legacy: bool) -> None:
    # Swap only the image of the disposable source in the negative control.
    if legacy:
        a.require(a.image_id(LEGACY), "The pinned legacy image is unavailable.")
        document = json.loads(lab.path.read_bytes())
        document["services"]["redis"]["image"] = LEGACY
        lab.path.write_bytes(canonical(document))
    lab.up("postgres")
    lab.prepare_redis("redis")
    env = lab.runtime()
    migrate(env, "upgrade", "head")
    db = durable(lab)
    seed(lab)
    advance(lab)
    before = state(lab, "redis")
    version = lab.compose("exec", "-T", "redis", "redis-server", "--version").decode()
    a.require(
        f"v={'8.2.11' if legacy else a.REDIS_VERSION} " in version,
        "Unexpected source Redis version.",
    )
    freezer = lab.compose
    freezer("kill", "-s", "SIGKILL", "redis")
    evidence["incremental_aof"] = aof_order(lab)
    frozen = lab.redis_volume("redis", ARCHIVE)
    if legacy:
        # Pull the frozen bytes into the current image before restarting 8.2.
        lab.prepare_redis("aof", frozen)
        evidence["same_legacy_bytes_candidate"] = capture(lab, "aof", before, db)
        lab.up("redis")
        evidence["legacy_sigkill"] = capture(lab, "redis", before, db)
        baseline = evidence["legacy_sigkill"]
        a.require(
            baseline["stream_match"]
            and not baseline["groups_match"]
            and baseline["actual"]["groups"]["detectors"]["cursor"] == "2-0"
            and baseline["acl_loading_denials"]
            and baseline["startup_log"]["acl_error"],
            "8.2.11 negative control did not reproduce metadata loss.",
        )
        return
    lab.up("redis")
    evidence["sigkill_incremental_pending"] = capture(lab, "redis", before, db)
    freezer("kill", "-s", "SIGTERM", "redis")
    freezer("wait", "redis")
    lab.up("redis")
    evidence["sigterm"] = capture(lab, "redis", before, db)
    freezer("stop", "redis")
    lab.up("redis")
    evidence["second_restart"] = capture(lab, "redis", before, db)
    lab.checkpoint_redis()
    freezer("stop", "redis")
    lab.prepare_redis("aof", lab.redis_volume("redis", ARCHIVE))
    lab.prepare_redis("rdb", lab.redis_volume("redis", RDB))
    evidence["aof_restore"] = capture(lab, "aof", before, db)
    evidence["rdb_only_restore"] = capture(lab, "rdb", before, db)
    lab.up("redis")
    evidence["planned_checkpoint_shutdown"] = capture(lab, "redis", before, db)


def pipeline(lab: Lab, work: Path, evidence: dict) -> None:
    lab.up("postgres")
    lab.prepare_redis("redis")
    env = lab.runtime()
    a.exercise(env, work, evidence.setdefault("golden", {}))
    run_id = evidence["golden"]["run_id"]
    expected = state(lab, "redis")
    db = durable(lab)
    time.sleep(2)
    lab.compose("kill", "-s", "SIGKILL", "redis")
    lab.up("redis")
    env = lab.runtime()
    recovered = capture(lab, "redis", expected, db)
    evidence["post_crash"] = {k: v for k, v in recovered.items() if k not in ("expected", "actual")}
    ids = set(lab.sql("postgres", "select id::text from network_observations").splitlines())
    a.require(
        not replay_blockers(expected, recovered["actual"], ids)
        and recovered["postgres_match"]
        and not recovered["acl_loading_denials"]
        and not recovered["startup_log"]["acl_error"]
        and not recovered["startup_log"]["truncated"],
        "The recovered PCAP queue did not pass the replay gate.",
    )
    first_message = next(iter(expected["stream"]))
    event_id = expected["stream"][first_message]["event_id"]
    synthetic_missing = state(lab, "redis")
    del synthetic_missing["stream"][first_message]
    synthetic_pel = state(lab, "redis")
    synthetic_pel["groups"]["persisters"]["consumers"] = {}
    evidence["operator_gate"] = {
        "missing_payload": replay_blockers(expected, synthetic_missing, ids),
        "ack_without_postgres": replay_blockers(expected, expected, ids - {event_id}),
        "consumer_or_pel_drift": replay_blockers(expected, synthetic_pel, ids),
        "reconciled": replay_blockers(expected, expected, ids),
    }
    a.require(
        evidence["operator_gate"]
        == {
            "missing_payload": ["stream_missing_or_changed"],
            "ack_without_postgres": ["acknowledged_observation_missing"],
            "consumer_or_pel_drift": ["group_or_pel_metadata_changed"],
            "reconciled": [],
        },
        "Reconciliation gate failed closed checks.",
    )
    # Reset cursors only in this disposable, already drained replay fixture.
    with redis_worker(lab, "redis") as client:
        for group in GROUPS:
            client.xgroup_setid(KEY, group, "0-0", entries_read=0)
    evidence["full_replay"] = {
        "ingest": a.cli(env, "ingest", "consume", "--until-idle", "--name", "phase4c-replay"),
        "detector_delivery": a.cli(env, "detector", "run", "--until-idle"),
        "detector_replay": a.cli(env, "detector", "replay", "--run", run_id),
        "correlator_replay": a.cli(env, "correlator", "replay", "--run", run_id),
        "queue": a.cli(env, "ingest", "pending"),
        "postgres_before": db,
        "postgres_after": durable(lab),
        **probes(lab, "redis"),
    }
    replay = evidence["full_replay"]
    a.require(
        replay["postgres_before"] == replay["postgres_after"]
        and replay["ingest"]["duplicates"] == len(expected["stream"])
        and replay["ingest"]["persisted"] == replay["detector_delivery"]["signals_inserted"] == 0
        and replay["detector_delivery"]["dead_lettered"]
        == replay["queue"]["dead_letter_length"]
        == 0
        and replay["detector_replay"]["inserted"]
        == replay["correlator_replay"]["new_memberships"]
        == 0
        and all(group["lag"] == group["pending"] == 0 for group in replay["queue"]["groups"]),
        "Full replay changed PostgreSQL or left a queue undrained.",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--upgrade-rehearsal", action="store_true")
    args = parser.parse_args()
    output = args.result.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        parser.error("result must be a fresh external path")
    evidence: dict = {"scope": "isolated_loopback_synthetic", "status": "failed"}
    parent = ROOT / "data"
    try:
        a.require(parent.resolve() == parent, "The workspace data path is indirect.")
        cases = (
            ("upgrade", "pipeline")
            if args.upgrade_rehearsal
            else ("baseline", "candidate", "pipeline")
        )
        for name in cases:
            with (
                tempfile.TemporaryDirectory(prefix="v1-redis-recovery-", dir=parent) as tmp,
                ExitStack() as stack,
            ):
                work = Path(tmp)
                a.private_directory(work)
                result = evidence.setdefault(name, {})
                lab = Lab(work, stack, result, False, acl_diagnostics=True)
                if name == "upgrade":
                    upgrade_rehearsal(lab, result)
                elif name == "pipeline":
                    pipeline(lab, work, result)
                else:
                    compare(lab, result, name == "baseline")
        checked = []
        if not args.upgrade_rehearsal:
            checked = [evidence["baseline"]["same_legacy_bytes_candidate"]]
            checked.extend(
                result
                for result in evidence["candidate"].values()
                if isinstance(result, dict) and "groups_match" in result
            )
        a.require(
            all(
                result["stream_match"]
                and result["groups_match"]
                and result["postgres_match"]
                and result["key_properties_match"]
                and not result["acl_loading_denials"]
                and not result["startup_log"]["acl_error"]
                and not result["startup_log"]["truncated"]
                for result in checked
            ),
            "Candidate Redis recovery did not preserve the complete inventory.",
        )
        evidence["status"] = "passed"
    except (
        RuntimeError,
        OSError,
        ValueError,
        KeyError,
        RedisError,
        subprocess.SubprocessError,
        httpx.HTTPError,
    ) as exc:
        evidence["error"] = str(exc) if isinstance(exc, a.AcceptanceError) else type(exc).__name__
    with output.open("xb") as stream:
        stream.write(canonical(evidence))
    print(json.dumps({"status": evidence["status"], "error": evidence.get("error")}))
    return int(evidence["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
