"""Disposable, authenticated end-to-end acceptance for the built-in offline fixture."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import httpx
from pydantic import SecretStr
from redis import Redis
from redis.exceptions import AuthenticationError, NoPermissionError, RedisError

from agnobet_api.config import REPO_ROOT, TELEMETRY_STREAM, Settings
from agnobet_api.main import create_app
from agnobet_detector.config import DETECTION_DLQ
from agnobet_ingest.config import IngestSettings
from agnobet_ingest.engines import Engine, EngineError, engine_version
from scripts.phase5c_validate import private_directory
from scripts.phase5cr_redis_secure import (
    DEFAULT_DISABLED,
    HEALTH_USER,
    docker,
    hash_rule,
    named_roles,
    stage_credentials,
)

API_USER = "agnobet_api_v1"
WORKER = "agnobet_worker_v1"
PG_IMAGE = "postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94"
REDIS_IMAGE = "redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63"
REDIS_VERSION = "8.4.8"
SURICATA_ID = "sha256:23ce8a329e7789affedb7127d23ec677a54f573686af8beace20a57872c1b7d8"
SURICATA_PARENT = (
    "jasonish/suricata@sha256:d5a3a1785299ab40918d465e54fedf8e3afeeedba76bb64b0cc74dbc20bda2c3"
)
ZEEK_ID = "sha256:fbffe5246dfdd863f8a7e8803b39a0911288a9f5bef22ea9c517adc802760737"
ZEEK_UPSTREAM = "zeek/zeek@sha256:524cb0ce29f26a6a954fb9c357a8f92b95812476d8240f0ece26617ace249dd0"
FIXTURE_HASH = "c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa"
REFERENCE = {
    "packets": 19259,
    "suricata": 711,
    "zeek": 619,
    "events": 1330,
    "signals": 16,
    "incidents": 3,
}
CONFIG_DIGESTS = {
    "sensors/suricata/agnobet-overrides.yaml": (
        "a3afd2a8a67ce5800418218d5e1d785f710f4639b3d114bcefdc0bb08185cf78"
    ),
    "sensors/suricata/rules/agnobet-fixture.rules": (
        "502d69d60071ccc77e40a87be2b12beaeb6b360000e6d6aa45e0da04a8086c82"
    ),
    "sensors/zeek/agnobet.zeek": (
        "1ea7a1f5ddeea17d51ca37dd0ce59a29bef9316f31234167d8029f3e44a83d6a"
    ),
    "apps/detector/config/detectors.toml": (
        "202f77f0cc653b964ba6fe8bd114f477d0c7b6a5cb79afb636461a14cc20d023"
    ),
    "apps/correlator/config/correlation.toml": (
        "2291e2dca9be110250a2891dc3100b1bdf25a3b81a0296b0da7a8dec8ff3287a"
    ),
    "deploy/local-redis/redis.conf": (
        "63b343fd901b7c7923a6aa77f2656df69bdf8c9d68da814244e3f2820679a667"
    ),
}
ORIGIN = "https://127.0.0.1"
ROUTES = "/api/v1"
ROLE_RULES = {
    API_USER: (
        "%RW~agnobet:auth:fail:* %R~agnobet:network-events:* %R~agnobet:detections:* "
        "+ping +select +mget +ttl +incr +incrby +expire +del +multi +exec +discard "
        "+xinfo +xlen +xpending +xrange +client|setinfo"
    ),
    WORKER: (
        "%RW~agnobet:network-events:* %RW~agnobet:detections:* "
        "+ping +select +xgroup +xreadgroup +xread +xadd +xack +xautoclaim +xclaim "
        "+xpending +xinfo +xrange +xlen +exists +eval +multi +exec +discard +client|setinfo"
    ),
}


class AcceptanceError(RuntimeError):
    """A failure whose message is safe to show to the operator."""


class ReferenceDrift(AcceptanceError):
    """The pipeline is internally consistent but differs from the reference."""


def require(ok: object, label: str) -> None:
    if not ok:
        raise AcceptanceError(label)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(
    args: list[str],
    *,
    env: dict[str, str] | None = None,
    timeout: int = 180,
    label: str | None = None,
) -> bytes:
    result = subprocess.run(  # noqa: S603 - fixed repository-owned commands, no shell
        args,
        env=env,
        cwd=REPO_ROOT,
        capture_output=True,
        check=False,
        timeout=timeout,
    )
    if result.returncode:
        detail = ""
        try:
            result_json = json.loads(result.stdout)
            code = result_json.get("error_code") or result_json.get("code")
            if isinstance(code, str) and re.fullmatch(r"[a-z0-9_]{1,80}", code):
                detail = f" ({code})"
        except (ValueError, AttributeError):
            pass
        raise AcceptanceError(f"{label or ' '.join(args[:3])} exit={result.returncode}{detail}")
    return result.stdout


def image_id(reference: str) -> str | None:
    try:
        result = docker(
            "image", "inspect", "--format", "{{.Id}} {{.Os}}/{{.Architecture}}", reference
        )
    except RuntimeError:
        return None
    image, platform = result.decode().strip().split()
    require(
        platform == "linux/amd64" and re.fullmatch(r"sha256:[a-f0-9]{64}", image),
        "Unsupported image platform or image ID; this profile requires linux/amd64.",
    )
    return image


def engine_images(prepare: bool, *, phase0: bool = False) -> dict[str, dict[str, str]]:
    try:
        endpoint = (
            docker(
                "context",
                "inspect",
                "--format",
                '{{(index .Endpoints "docker").Host}}',
            )
            .decode()
            .strip()
        )
        require(
            all(
                host.startswith(("unix:///", "npipe:////./pipe/"))
                for host in (endpoint, os.environ.get("DOCKER_HOST") or endpoint)
            ),
            "Select the local Docker Desktop context. Remote Docker endpoints are unsupported.",
        )
        platform = docker("info", "--format", "{{.OSType}} {{.Architecture}}").strip()
    except AcceptanceError:
        raise
    except RuntimeError:
        raise AcceptanceError(
            "Start Docker Desktop or connect to a local Linux Docker engine."
        ) from None
    require(
        platform in (b"linux x86_64", b"linux amd64"),
        "This lab profile requires Linux x86-64 images.",
    )
    suricata = SURICATA_ID if phase0 else SURICATA_PARENT
    zeek = ZEEK_ID if phase0 else ZEEK_UPSTREAM
    result = {}
    for key, reference, version in (
        ("suricata", suricata, "8.0.8"),
        ("zeek", zeek, "9.0.1"),
        ("postgres", PG_IMAGE, "17.6"),
        ("redis", REDIS_IMAGE, REDIS_VERSION),
    ):
        if prepare and "@" in reference and not image_id(reference):
            print(f"Preparing pinned {key} image.", flush=True)
            run(["docker", "pull", "--platform", "linux/amd64", reference], timeout=900)
        identifier = image_id(reference)
        missing_hint = (
            "Load the verified Phase 0 image archive (Quick Start)."
            if phase0 and key in ("suricata", "zeek")
            else "Run with --prepare-images (Quick Start)."
        )
        require(identifier, f"Missing {key} lab image. {missing_hint}")
        result[key] = {"reference": reference, "id": identifier, "version": version}
    settings = IngestSettings(
        _env_file=None, suricata_image=result["suricata"]["id"], zeek_image=result["zeek"]["id"]
    )
    for engine in Engine:
        try:
            observed = engine_version(settings, engine)
        except EngineError as exc:
            raise AcceptanceError(f"{engine.value}: {exc.code}") from None
        require(
            observed == result[engine]["version"], f"Unexpected {engine.value} version: {observed}"
        )
    return result


def owned_container(cleanup: ExitStack, tag: str, role: str, *args: str) -> str:
    name = f"agnobet-v1a-{tag}-{role}"

    def remove() -> None:
        matches = (
            docker(
                "ps",
                "-aq",
                "--no-trunc",
                "--filter",
                f"label=agnobet.v1a={tag}",
                "--filter",
                f"name=^/{name}$",
            )
            .decode()
            .splitlines()
        )
        for identifier in matches:
            docker("rm", "-fv", identifier)

    cleanup.callback(remove)
    docker("run", "-d", "--name", name, "--label", f"agnobet.v1a={tag}", "--pull", "never", *args)
    return name


def port(container: str, target: int) -> int:
    m = re.fullmatch(r"127\.0\.0\.1:(\d+)\s*", docker("port", container, str(target)).decode())
    if m is None:
        raise AcceptanceError(f"{container} did not publish a private loopback endpoint.")
    value = int(m.group(1))
    require(value not in (5432, 6379, 6380), "Unexpected shared dependency port.")
    return value


def provision(cleanup: ExitStack, work: Path, tag: str, images: dict) -> dict[str, str]:
    pg_image, redis_image = images["postgres"]["id"], images["redis"]["id"]
    pg_password, api_password, worker_password, health_password = (
        secrets.token_urlsafe(32) for _ in range(4)
    )
    pg_secret = work / "pg.password"
    pg_secret.write_text(pg_password + "\n", encoding="ascii")
    database = f"agnobet_v1a_{tag}_test"
    network = (
        docker("network", "create", "--label", f"agnobet.v1a={tag}", f"agnobet-v1a-{tag}")
        .decode()
        .strip()
    )
    cleanup.callback(docker, "network", "rm", network)
    postgres = owned_container(
        cleanup,
        tag,
        "pg",
        "--network",
        network,
        "--publish",
        "127.0.0.1::5432",
        "--tmpfs",
        "/var/lib/postgresql/data",
        "--env",
        "POSTGRES_USER=v1lab",
        "--env",
        f"POSTGRES_DB={database}",
        "--env",
        "POSTGRES_PASSWORD_FILE=/pg.password",
        "--mount",
        f"type=bind,source={pg_secret},target=/pg.password,readonly",
        pg_image,
    )
    credential_volume = f"agnobet-redis-secure-credentials-v1a-{tag}"

    def remove_volume() -> None:
        volumes = (
            docker(
                "volume",
                "ls",
                "--filter",
                "label=agnobet.scope=redis-secure-credentials",
                "--format",
                "{{.Name}}",
            )
            .decode()
            .splitlines()
        )
        if credential_volume in volumes:
            docker("volume", "rm", credential_volume)

    require(
        credential_volume not in docker("volume", "ls", "-q").decode().splitlines(),
        "Credential volume name collision.",
    )
    cleanup.callback(remove_volume)
    roles = named_roles(
        "\n".join(
            f"user {user} on {hash_rule(pw)} -@all {ROLE_RULES[user]}"
            for user, pw in ((API_USER, api_password), (WORKER, worker_password))
        )
    )
    stage_credentials(
        redis_image,
        credential_volume,
        [
            DEFAULT_DISABLED,
            *roles,
            f"user {HEALTH_USER} on {hash_rule(health_password)} "
            "resetkeys resetchannels -@all +ping",
        ],
        health_password,
    )
    conf = REPO_ROOT / "deploy/local-redis/redis.conf"
    redis = owned_container(
        cleanup,
        tag,
        "redis",
        "--network",
        network,
        "--publish",
        "127.0.0.1::6379",
        "--user",
        "999:1000",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--tmpfs",
        "/data:uid=999,gid=1000,mode=0700",
        "--mount",
        f"type=volume,source={credential_volume},target=/run/agnobet-redis,readonly",
        "--mount",
        f"type=bind,source={conf},target=/etc/redis/agnobet.conf,readonly",
        redis_image,
        "redis-server",
        "/etc/redis/agnobet.conf",
    )
    pg_port, redis_port = port(postgres, 5432), port(redis, 6379)
    for _ in range(120):
        try:
            docker("exec", postgres, "pg_isready", "-h", "127.0.0.1", "-U", "v1lab", "-d", database)
            with Redis(
                host="127.0.0.1",
                port=redis_port,
                username=HEALTH_USER,
                password=health_password,
                socket_timeout=1,
            ) as probe:
                if probe.ping():
                    secure_redis_probe(probe, redis_port, api_password)
                    break
        except (RuntimeError, RedisError) as exc:
            if isinstance(exc, AcceptanceError):
                raise
        time.sleep(0.5)
    else:
        raise AcceptanceError("Disposable PostgreSQL or Redis did not become ready.")
    pg_version = docker("exec", postgres, "postgres", "--version").decode()
    redis_version = docker("exec", redis, "redis-server", "--version").decode()
    require(
        re.search(r"\b17\.6\b", pg_version)
        and re.search(rf"\bv={re.escape(REDIS_VERSION)}\b", redis_version),
        "Unexpected PostgreSQL or Redis runtime version.",
    )
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("AGNOBET_", "PW_"))}
    env.update(
        AGNOBET_ENV="test",
        AGNOBET_DATABASE_URL=f"postgresql+asyncpg://v1lab:{pg_password}@127.0.0.1:{pg_port}/{database}",
        AGNOBET_REDIS_URL=f"redis://{API_USER}:{api_password}@127.0.0.1:{redis_port}/0",
        AGNOBET_WORKER_REDIS_URL=f"redis://{WORKER}:{worker_password}@127.0.0.1:{redis_port}/0",
        AGNOBET_DATA_DIR=str(work / "data"),
        AGNOBET_SENSORS_DIR=str(REPO_ROOT / "sensors"),
        AGNOBET_SURICATA_IMAGE=images["suricata"]["id"],
        AGNOBET_ZEEK_IMAGE=images["zeek"]["id"],
        AGNOBET_CORS_ORIGINS=ORIGIN,
        AGNOBET_ALLOWED_HOSTS="127.0.0.1",
        AGNOBET_SESSION_COOKIE_SECURE="true",
        AGNOBET_TELEMETRY_ACCESS="local_only",
        AGNOBET_LOG_LEVEL="WARNING",
    )
    return env


def secure_redis_probe(probe: Redis, port: int, api_password: str) -> None:
    try:
        probe.xlen(TELEMETRY_STREAM)
    except NoPermissionError:
        pass
    else:
        raise AcceptanceError("Redis health user unexpectedly has stream access.")
    with Redis(host="127.0.0.1", port=port, socket_timeout=2) as default:
        try:
            default.ping()
        except AuthenticationError:
            pass
        else:
            raise AcceptanceError("Redis accepted unauthenticated access.")
    with Redis(
        host="127.0.0.1", port=port, username=API_USER, password=api_password, socket_timeout=2
    ) as api:
        try:
            api.xadd(TELEMETRY_STREAM, {"acceptance": "unexpected"})
        except NoPermissionError:
            return
    raise AcceptanceError("Redis API user unexpectedly has write access.")


def cli(env: dict[str, str], component: str, *args: str) -> dict[str, Any]:
    return json.loads(python_module(env, f"agnobet_{component}.cli", *args))


# Disable local dotenv overrides before any CLI reads settings. Child processes
# receive explicit ephemeral connection URLs and use checked-in defaults.
ISOLATED_PYTHON = """
from agnobet_api.config import Settings
from agnobet_ingest.config import IngestSettings
from agnobet_detector.config import DetectorSettings
from agnobet_correlator.config import CorrelatorSettings
for settings in (Settings, IngestSettings, DetectorSettings, CorrelatorSettings):
    settings.model_config['env_file'] = None
"""


def python_module(env: dict[str, str], module: str, *args: str) -> bytes:
    code = (
        ISOLATED_PYTHON
        + """
import runpy
import sys
module = sys.argv.pop(1)
runpy.run_module(module, run_name='__main__', alter_sys=True)
"""
    )
    return run([sys.executable, "-c", code, module, *args], env=env, timeout=450, label=module)


def seed_accounts(env: dict[str, str], destination: Path) -> dict[str, Any]:
    # Existing E2E fixture seeding uses only the validated, disposable URLs.
    code = ISOLATED_PYTHON + (
        "import asyncio,json,sys; from e2e_accounts import setup; "
        "from pathlib import Path; "
        "Path(sys.argv[1]).write_text(json.dumps(asyncio.run(setup())), encoding='utf-8')"
    )
    env["AGNOBET_E2E_DATABASE_URL"] = env["AGNOBET_DATABASE_URL"]
    env["AGNOBET_E2E_REDIS_URL"] = env["AGNOBET_WORKER_REDIS_URL"]
    env["PYTHONPATH"] = str(REPO_ROOT / "scripts")
    run([sys.executable, "-c", code, str(destination)], env=env, label="seed test accounts")
    return json.loads(destination.read_text(encoding="utf-8"))["accounts"]


async def api_evidence(env: dict[str, str], account: dict, run_id: str | None) -> dict:
    settings = Settings(
        _env_file=None,
        env="test",
        database_url=SecretStr(env["AGNOBET_DATABASE_URL"]),
        redis_url=SecretStr(env["AGNOBET_REDIS_URL"]),
        worker_redis_url=SecretStr(env["AGNOBET_WORKER_REDIS_URL"]),
        cors_origins=(ORIGIN,),
        session_cookie_secure=True,
        allowed_hosts=("127.0.0.1",),
        stream=TELEMETRY_STREAM,
        telemetry_access="local_only",
        log_level="WARNING",
    )
    # Explicit init values win over the file-secret source in Settings.
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url=ORIGIN,
        ) as client,
    ):
        require((await client.get("/health/ready")).status_code == 200, "API readiness failed.")
        require(
            (await client.get(f"{ROUTES}/telemetry/summary")).status_code == 401,
            "Anonymous API access was not denied.",
        )
        auth = await client.post(
            f"{ROUTES}/auth/login",
            headers={"Origin": ORIGIN},
            json={k: account[k] for k in ("username", "password")},
        )
        require(auth.status_code == 200, f"Test analyst login failed: HTTP {auth.status_code}.")

        async def get(path: str, **params: str | int) -> dict:
            response = await client.get(ROUTES + path, params=params)
            require(response.status_code == 200, f"{path}: HTTP {response.status_code}")
            return response.json()

        telemetry = await get("/telemetry/summary")
        detections = await get("/detections/summary")
        incidents = await get("/incidents/summary")
        sensors = await get("/sensors")
        orbital = await get("/visualization/observations", limit=500)
        counts = {
            "events": telemetry["total_events"],
            "signals": detections["total"],
            "incidents": incidents["total"],
            "open_incidents": incidents["open"],
            "sensors": len(sensors["items"]),
        }
        if not run_id:
            require(
                not any(counts[key] for key in ("events", "signals", "incidents"))
                and not orbital["observations"],
                "Expected an empty installation.",
            )
            return counts
        run_evidence = await get(f"/telemetry/runs/{run_id}")
        require(
            run_evidence["pcap_sha256"] == FIXTURE_HASH
            and run_evidence["origin"] == "lab_simulation"
            and run_evidence["classification"] == "lab_fixture"
            and run_evidence["status"] == "persisted"
            and run_evidence["persisted_events"] == counts["events"]
            and telemetry["synthetic_events"] == counts["events"]
            and telemetry["runs_total"] == 1,
            "Telemetry lineage or summary mismatch.",
        )
        cases = await get("/incidents", limit=100)
        require(
            len(cases["items"]) == counts["incidents"] == counts["open_incidents"],
            "Incident overview and list disagree.",
        )
        risks = []
        for case in cases["items"]:
            case_id = case["id"]
            detail = await get(f"/incidents/{case_id}")
            evidence = await get(f"/incidents/{case_id}/evidence")
            scoped = await get("/visualization/observations", incident_id=case_id, limit=500)
            score, breakdown = detail["risk_score"], detail["score_breakdown"]
            require(
                case["origin"] == "lab_simulation"
                and 0 < score <= 100
                and score == case["risk_score"] == breakdown["score"]
                and breakdown["basis"] == "heuristic"
                and breakdown["components"]
                and breakdown["signals"],
                "Risk breakdown mismatch.",
            )
            evidence_ids = {
                o["id"]
                for s in evidence["signals"]
                for o in s["observations"]
                if o["run_id"] == run_id and o["record_sha256"]
            }
            require(
                evidence_ids
                and any(o["id"] in evidence_ids for o in scoped["observations"])
                and any(
                    i["id"] == case_id and i["risk_score"] == score and i["signal_ids"]
                    for i in scoped["incidents"]
                ),
                "Orbital case/evidence links missing.",
            )
            risks.append({"id": case_id, "score": score, "components": breakdown["components"]})
        edges: set[tuple[str, str, str]] = set()
        observed: set[str] = set()
        while True:
            require(orbital["geography"] == "unavailable", "Orbital geography scope changed.")
            for row in orbital["observations"]:
                require(
                    row["run_id"] == run_id
                    and row["origin"] == "lab_simulation"
                    and row["is_synthetic"]
                    and row["record_sha256"]
                    and row["id"] not in observed,
                    "Orbital provenance or pagination mismatch.",
                )
                observed.add(row["id"])
                edges.add((row["src_ip"], row["dst_ip"], row["protocol"]))
            if not orbital["next_cursor"]:
                break
            orbital = await get(
                "/visualization/observations", limit=500, cursor=orbital["next_cursor"]
            )
        require(len(observed) == counts["events"] and edges, "Orbital and Overview totals differ.")
        return {
            **counts,
            "engines": telemetry["by_engine"],
            "risks": sorted(risks, key=lambda r: r["id"]),
            "orbital_observations": len(observed),
            "orbital_unique_directional_edges": len(edges),
        }


def exercise(env: dict[str, str], work: Path, evidence: dict) -> None:
    python_module(env, "alembic", "-c", "apps/api/alembic.ini", "upgrade", "head")
    account = seed_accounts(env, work / "accounts.json")["analyst"]
    evidence["empty"] = asyncio.run(api_evidence(env, account, None))
    capture = work / "correlation.pcap"
    fixture = cli(env, "correlator", "scenario", "--out", str(capture))
    require(digest(capture) == fixture["sha256"] == FIXTURE_HASH, "Unexpected fixture SHA-256.")
    analysis = cli(env, "ingest", "analyze", str(capture), "--classification", "lab_fixture")
    run_id = analysis["run_id"]
    stored = work / "data" / "runs" / UUID(run_id).hex / "input" / "capture.pcap"
    require(
        digest(stored) == analysis["pcap"]["sha256"] == FIXTURE_HASH
        and analysis["origin"] == "lab_simulation",
        "Input copy or manifest failed verification.",
    )
    norm = analysis["normalization"]
    require(
        not any(n["rejected"] or n["duplicates"] for n in norm.values())
        and all(
            result["status"] == "succeeded" and result["exit_code"] == 0
            for result in analysis["engines"].values()
        )
        and analysis["engines"]["suricata"]["version"] == "8.0.8"
        and analysis["engines"]["zeek"]["version"] == "9.0.1"
        and analysis["ruleset"].endswith(
            CONFIG_DIGESTS["sensors/suricata/rules/agnobet-fixture.rules"][:12]
        ),
        "Engine/normalization failure.",
    )
    persist = cli(env, "ingest", "consume", "--until-idle", "--name", "v1a")
    detect = cli(env, "detector", "run", "--until-idle")
    correlate = cli(env, "correlator", "run", "--until-idle")
    evidence.update(
        run_id=run_id,
        fixture_sha256=FIXTURE_HASH,
        normalization=norm,
        persistence=persist,
        detection=detect,
        correlation=correlate,
    )
    counts = {
        "packets": analysis["pcap"]["packet_count"],
        **{key: norm[key]["normalized"] for key in ("suricata", "zeek")},
        "events": persist["persisted"],
        "signals": detect["signals_inserted"],
        "incidents": correlate["outcomes"].get("created", 0),
    }
    evidence.update(reference=REFERENCE, observed=counts)
    if counts != REFERENCE:
        evidence["reference_delta"] = {
            key: counts[key] - value for key, value in REFERENCE.items() if counts[key] != value
        }
    first = asyncio.run(api_evidence(env, account, run_id))
    evidence["dashboard_and_orbital"] = first
    require(
        all(first[key] == counts[key] for key in ("events", "signals", "incidents"))
        and counts["events"] == analysis["published_events"] == persist["delivered"]
        and not persist["dead_lettered"]
        and counts["events"] == counts["suricata"] + counts["zeek"],
        "Worker and API counts disagree.",
    )

    with Redis.from_url(env["AGNOBET_WORKER_REDIS_URL"], socket_timeout=5) as worker:
        _, payload = worker.xrange(TELEMETRY_STREAM, count=1)[0]
        worker.xadd(TELEMETRY_STREAM, payload)
    duplicate = cli(env, "ingest", "consume", "--until-idle", "--name", "v1a")
    cli(env, "detector", "run", "--until-idle")
    detector_replay = cli(env, "detector", "replay", "--run", run_id)
    correlation_replay = cli(env, "correlator", "replay", "--run", run_id)
    queue = cli(env, "ingest", "pending")
    with Redis.from_url(env["AGNOBET_WORKER_REDIS_URL"], socket_timeout=5) as worker:
        queue["detector_dead_letter_length"] = worker.xlen(DETECTION_DLQ)
    after = asyncio.run(api_evidence(env, account, run_id))
    evidence.update(
        duplicate=duplicate,
        detector_replay=detector_replay,
        correlation_replay=correlation_replay,
        queue=queue,
    )
    require(
        duplicate["duplicates"] == 1
        and duplicate["persisted"] == 0
        and first == after
        and detector_replay["inserted"] == 0
        and detector_replay["existing"] == first["signals"]
        and correlation_replay["new_memberships"] == 0,
        "Duplicate delivery or replay changed persisted evidence.",
    )
    require(
        queue["length"] == counts["events"] + 1
        and queue["dead_letter_length"] == 0
        and queue["detector_dead_letter_length"] == 0
        and {g["name"] for g in queue["groups"]} == {"persisters", "detectors"}
        and all(g["pending"] == g["lag"] == 0 for g in queue["groups"]),
        "Redis queues did not drain.",
    )
    if counts != REFERENCE:
        raise ReferenceDrift(
            "Reference counts differ. Compare image IDs, normalization and worker results "
            "before accepting the new counts."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prepare-images", action="store_true", help="Prepare missing pinned lab images."
    )
    parser.add_argument(
        "--phase0-images", action="store_true", help="Use the exact saved Phase 0 engine images."
    )
    parser.add_argument(
        "--preflight", action="store_true", help="Verify engine images/config only."
    )
    args = parser.parse_args()
    tag = uuid4().hex[:12]
    root = REPO_ROOT / "data" / "v1-acceptance"
    if root.resolve() != root:
        print("The acceptance output directory must be inside this checkout.", file=sys.stderr)
        return 1
    private_directory(root)
    evidence: dict[str, Any] = {
        "scope": "synthetic_offline_lab",
        "image_profile": "phase0" if args.phase0_images else "portable",
        "mode": "preflight" if args.preflight else "acceptance",
        "status": "failed",
        "id": tag,
    }
    destination = root / f"{tag}.json"
    try:
        configs = {path: digest(REPO_ROOT / path) for path in CONFIG_DIGESTS}
        require(
            configs == CONFIG_DIGESTS, "Versioned lab configuration differs from the Phase 0 lock."
        )
        evidence["configuration_sha256"] = configs
        images = engine_images(args.prepare_images, phase0=args.phase0_images)
        evidence["images"] = images
        if not args.preflight:
            with (
                tempfile.TemporaryDirectory(prefix=f"v1a-{tag}-", dir=root) as temporary,
                ExitStack() as cleanup,
            ):
                work = Path(temporary)
                private_directory(work)
                env = provision(cleanup, work, tag, images)
                exercise(env, work, evidence)
        evidence["status"] = "passed"
    except ReferenceDrift as exc:
        evidence.update(status="review_required", error=str(exc))
    except AcceptanceError as exc:
        evidence["error"] = str(exc)
    except EngineError as exc:
        evidence["error"] = exc.code
    except RuntimeError as exc:
        code = str(exc)
        evidence["error"] = (
            f"{code}. Check Docker Desktop, image preflight, ports and bind-mount access."
            if re.fullmatch(r"docker_[a-z_]+(?:_exit_\d+)?", code)
            else type(exc).__name__
        )
    except (OSError, ValueError, subprocess.SubprocessError, RedisError) as exc:
        evidence["error"] = type(exc).__name__
    finally:
        destination.write_text(
            json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    if "error" in evidence:
        print(evidence["error"], file=sys.stderr)
    print(f"{evidence['status'].upper()} — {destination.relative_to(REPO_ROOT)}")
    return {"passed": 0, "failed": 1, "review_required": 2}[evidence["status"]]


if __name__ == "__main__":
    sys.exit(main())
