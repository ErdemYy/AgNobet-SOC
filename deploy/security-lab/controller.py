"""Phase 4M lifecycle for a local, isolated infrastructure lab."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import time


ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent.parent
PROJECT = "agnobet-security-lab"
CONTEXT = "desktop-linux"
OWNER = "org.agnobet.security-lab.owner"
COMPOSE_LABEL = "com.docker.compose.project"
HEAD = "899eb486c876b1bef73df699e1fc4a7079c294c5"
GIB = 1024**3
MIB = 1024**2
SERVICES = {
    "postgres": ("data", 512, 0.75, 64),
    "migrate": ("data", 384, 0.5, 64),
    "redis": ("data", 256, 0.5, 64),
    "target": ("traffic", 96, 0.25, 24),
    "client": ("traffic", 64, 0.25, 16),
}
VOLUMES = {"postgres-data", "redis-data"}
NETWORKS = {"data", "traffic"}
GATEWAY_MODE = "com.docker.network.bridge.gateway_mode_ipv4"
SECRET_NAMES = {
    "pg-bootstrap", "pg-migrator", "pg-runtime", "redis-health", "redis-api", "redis-worker"
}
ENGINE_IMAGES = {
    "suricata": "agnobet-suricata@sha256:23ce8a329e7789affedb7127d23ec677a54f573686af8beace20a57872c1b7d8",
    "zeek": "agnobet-zeek@sha256:fbffe5246dfdd863f8a7e8803b39a0911288a9f5bef22ea9c517adc802760737",
}
APP_IMAGE = "agnobet-api@sha256:85769bb86713665f03e4a4f8c3fb12fb7ef1e290f917164033c1c4346a8399d6"
SERVICE_IMAGES = {
    "postgres": "postgres@sha256:ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94",
    "redis": "redis@sha256:35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63",
    "migrate": APP_IMAGE,
    "target": APP_IMAGE,
    "client": APP_IMAGE,
}
SECRET_TARGET = "/run/lab-secrets/"
BINDINGS = {
    "postgres": {"/docker-entrypoint-initdb.d/10-roles.sh": ROOT / "postgres-roles.sh"},
    "migrate": {
        "/lab/migrate.sh": ROOT / "migrate.sh",
        "/lab/alembic.ini": REPO / "apps/api/alembic.ini",
        "/lab/migrations": REPO / "apps/api/migrations",
        "/lab/api-src": REPO / "apps/api/src",
        "/lab/schema-src": REPO / "packages/schema/src",
    },
    "redis": {"/lab/redis.conf": ROOT / "redis.conf"},
    "target": {"/lab/target.py": ROOT / "target.py"},
    "client": {},
}
SECRET_BINDS = {"postgres": {"pg-bootstrap", "pg-migrator", "pg-runtime"}, "migrate": {"pg-migrator"},
                "redis": {"redis.acl", "redis-health"}, "target": set(), "client": set()}


class GateError(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise GateError(reason)


def run(args, *, env=None, stdin=None, timeout=15):
    try:
        result = subprocess.run(
            args, cwd=ROOT, env=env, input=stdin, capture_output=True, timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GateError(f"{Path(args[0]).name}: unavailable or timed out") from exc
    # Docker errors can contain evaluated configuration. Keep stdout opt-in.
    require(result.returncode == 0, f"{Path(args[0]).name}: exit {result.returncode}")
    return result.stdout.decode("utf-8", errors="replace").replace("\x00", "").strip()


def docker(*args, **kwargs):
    return run(["docker", "--context", CONTEXT, *args], **kwargs)


def powershell(command):
    return run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command])


def check_context():
    overrides = {"DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG"}
    require(not (overrides & os.environ.keys()), "Docker environment override")
    require(run(["docker", "context", "show"]) == CONTEXT, "wrong Docker context")
    endpoint = docker("context", "inspect", CONTEXT, "--format", "{{.Endpoints.docker.Host}}")
    require(endpoint == "npipe:////./pipe/dockerDesktopLinuxEngine", "unexpected Docker endpoint")
    version = docker("version", "--format", "{{.Server.Version}}")
    require(re.match(r"^(?:2[89]|[3-9]\d)\.", version), "isolated gateway mode requires Engine 28+")
    return version


def state_dir():
    local = Path(os.environ["LOCALAPPDATA"])
    require(local.is_absolute() and local.drive and not str(local).startswith("\\\\"), "invalid local state location")
    return local / "AgNobet" / "security-lab-4m"


def check_acl(create=False):
    args = ["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
            str(ROOT / "secure-directory.ps1"), "-Path", str(state_dir())]
    run(args + (["-Create"] if create else []))


def owner_token():
    if not state_dir().exists():
        return None
    check_acl()
    path = state_dir() / "owner-id"
    if not path.exists():
        return None
    token = path.read_text(encoding="ascii").strip()
    require(re.fullmatch(r"[a-f0-9]{32}", token), "invalid ownership marker")
    return token


def compose(token, *args, **kwargs):
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith(("COMPOSE_", "LAB_", "AGNOBET_"))}
    env.update(LAB_OWNER=token, LAB_SECRETS=state_dir().as_posix())
    return docker("compose", "--file", str(ROOT / "compose.yml"), "--env-file", str(ROOT / "compose.env"),
                  "--project-directory", str(ROOT), "--project-name", PROJECT, *args, env=env, **kwargs)


def check_source():
    manifest = json.loads((ROOT / "reviewed-files.json").read_text(encoding="utf-8"))
    for relative, expected in manifest.items():
        path = ROOT / relative
        require(path.is_file() and not path.is_symlink(), f"missing reviewed source: {relative}")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, f"reviewed source changed: {relative}")
    require(run(["git", "rev-parse", "HEAD"]) == HEAD, "reviewed product HEAD changed")
    changed = run(["git", "status", "--porcelain", "--untracked-files=all", "--", "../../apps/api/alembic.ini",
                   "../../apps/api/migrations", "../../apps/api/src", "../../packages/schema/src"])
    require(not changed, "migration source has local changes")


def check_config(token):
    config = json.loads(compose(token, "config", "--format", "json"))
    require(config.get("name") == PROJECT and set(config["services"]) == SERVICES.keys(), "project or services differ")
    require(set(config["volumes"]) == VOLUMES and set(config["networks"]) == NETWORKS, "network or volume set differs")
    for name, definition in config["volumes"].items():
        require(not definition.get("external") and not definition.get("driver_opts")
                and definition["name"] == f"{PROJECT}_{name}", f"unexpected volume: {name}")
    for name, definition in config["networks"].items():
        require(definition.get("internal") and not definition.get("external") and not definition.get("enable_ipv6")
                and definition.get("driver") == "bridge" and definition["driver_opts"] == {GATEWAY_MODE: "isolated"}
                and definition["name"] == f"{PROJECT}_{name}", f"unexpected network: {name}")
    forbidden = {"ports", "network_mode", "privileged", "cap_add", "devices", "build", "pid", "ipc", "env_file"}
    for name, service in config["services"].items():
        network, ram, cpus, pids = SERVICES[name]
        require(service.get("image") == SERVICE_IMAGES[name], f"unapproved image: {name}")
        require(not any(service.get(key) for key in forbidden) and service["read_only"]
                and service["cap_drop"] == ["ALL"] and service["pull_policy"] == "never"
                and not service["user"].startswith("0") and set(service["networks"]) == {network}
                and service["labels"].get(OWNER) == token and service["dns"] == ["127.0.0.1"],
                f"sandbox differs: {name}")
        require(int(service["mem_limit"]) == ram*MIB and float(service["cpus"]) == cpus
                and service["pids_limit"] == pids, f"resource limits differ: {name}")
        approved_binds = BINDINGS[name] | {SECRET_TARGET + file: state_dir() / file for file in SECRET_BINDS[name]}
        approved_volumes = {"postgres": "/var/lib/postgresql/data", "redis": "/data"}
        observed_targets = set()
        for mount in service.get("volumes", []):
            target = mount["target"]
            require(target not in observed_targets, f"duplicate mount: {name}")
            observed_targets.add(target)
            if mount["type"] == "volume":
                require(mount["source"] == f"{name}-data" and mount["source"] in VOLUMES
                        and target == approved_volumes.get(name), f"foreign volume: {name}")
            else:
                require(mount["type"] == "bind" and mount["read_only"] and not mount["bind"]["create_host_path"]
                        and Path(mount["source"]) == approved_binds.get(target),
                        f"unsafe bind: {name}")
        expected_targets = set(approved_binds)
        if name in approved_volumes:
            expected_targets.add(approved_volumes[name])
        require(observed_targets == expected_targets, f"missing expected mount: {name}")
        require(not any(re.search(r"(?:postgres(?:ql)?|redis)\w*://", value, re.I)
                        for value in service.get("environment", {}).values()), f"unexpected connection URL: {name}")
    return config


def inspect(kind, ids):
    return json.loads(docker(kind, "inspect", *ids)) if ids else []


def owned_inventory(token):
    inventory = {}
    commands = {"container": ("ps", "-a", "--no-trunc", "--format", "{{.ID}}|{{.Names}}|{{.Labels}}"),
                "network": ("network", "ls", "--no-trunc", "--format", "{{.ID}}|{{.Name}}|{{.Labels}}"),
                "volume": ("volume", "ls", "--format", "{{.Name}}|{{.Name}}|{{.Labels}}")}
    for kind, args in commands.items():
        identifiers = []
        for line in docker(*args).splitlines():
            identifier, name, labels = line.split("|", 2)
            if f"{COMPOSE_LABEL}={PROJECT}" in labels.split(",") or name == PROJECT or name.startswith((PROJECT + "-", PROJECT + "_")):
                identifiers.append(identifier)
        candidates = {}
        for obj in inspect(kind, identifiers):
            name = obj["Name"].lstrip("/")
            labels = (obj["Config"].get("Labels") if kind == "container" else obj.get("Labels")) or {}
            if labels.get(COMPOSE_LABEL) != PROJECT and not (name == PROJECT or name.startswith((PROJECT + "-", PROJECT + "_"))):
                continue
            require(token and labels.get(OWNER) == token and labels.get(COMPOSE_LABEL) == PROJECT, f"ownership or name conflict: {name}")
            candidates[name] = obj
        inventory[kind] = candidates
    return inventory


def check_images(config):
    images = {item["image"] for item in config["services"].values()} | set(ENGINE_IMAGES.values())
    by_ref = {}
    for ref in sorted(images):
        image = inspect("image", [ref])[0]
        require(ref in image.get("RepoDigests", []) and image["Os"] == "linux" and image["Architecture"] == "amd64",
                f"unexpected image: {ref}")
        by_ref[ref] = image["Id"]
    return by_ref


def capacity(samples=3):
    script = ('$os=Get-CimInstance Win32_OperatingSystem; $cp=@(Get-CimInstance Win32_Processor); '
              '[pscustomobject]@{ram=[long]$os.FreePhysicalMemory*1024; '
              'cpu=($cp | Measure-Object LoadPercentage -Maximum).Maximum; '
              'logical=($cp | Measure-Object NumberOfLogicalProcessors -Sum).Sum} | ConvertTo-Json -Compress')
    host = []
    for index in range(samples):
        host.append(json.loads(powershell(script)))
        if index + 1 < samples:
            time.sleep(1)
    info = json.loads(docker("info", "--format", "{{json .}}"))
    meminfo = run(["wsl.exe", "-d", "docker-desktop", "--", "cat", "/proc/meminfo"])
    available = re.search(r"(?m)^MemAvailable:\s+(\d+) kB", meminfo)
    diskinfo = run(["wsl.exe", "-d", "docker-desktop", "--", "df", "-Pk", "/mnt/docker-desktop-disk"])
    docker_disk = int(diskinfo.splitlines()[-1].split()[3]) * 1024
    report = dict(host=host, docker_cpus=info["NCPU"], docker_memory=info["MemTotal"],
                  wsl_available=int(available[1])*1024 if available else 0, docker_disk=docker_disk,
                  host_disk=min(shutil.disk_usage(ROOT).free, shutil.disk_usage(state_dir().parent).free))
    print(json.dumps({"capacity": report}), flush=True)
    require(all(s["ram"] >= 6*GIB for s in host), "stable host available RAM below 6 GiB")
    require(all(s["cpu"] is not None and s["cpu"] <= 75 and s["logical"] >= 4 for s in host), "host CPU pressure")
    require(info["OSType"] == "linux" and info["NCPU"] >= 4 and info["MemTotal"] >= 3*GIB
            and report["wsl_available"] >= 3*GIB, "Docker/WSL capacity insufficient")
    require(min(report["host_disk"], docker_disk) >= 2*GIB, "disk headroom insufficient")


def verify(token, config, images):
    inventory = owned_inventory(token)
    containers = inventory["container"]
    require(set(inventory["network"]) <= {f"{PROJECT}_{name}" for name in NETWORKS}
            and set(inventory["volume"]) <= {f"{PROJECT}_{name}" for name in VOLUMES}, "unexpected owned resources")
    container_ids = {c["Id"] for c in containers.values()}
    for name, network in inventory["network"].items():
        require(network["Internal"] and not network["EnableIPv6"] and network["Driver"] == "bridge"
                and network["Options"].get(GATEWAY_MODE) == "isolated"
                and set(network.get("Containers") or {}) <= container_ids, f"unexpected network topology: {name}")
    for name, volume in inventory["volume"].items():
        require(volume["Driver"] == "local" and not volume.get("Options"), f"unexpected data volume: {name}")
    statuses = {}
    for name, item in containers.items():
        service = item["Config"]["Labels"].get("com.docker.compose.service")
        require(service in SERVICES and name == f"{PROJECT}-{service}-1", f"unknown container: {name}")
        network, ram, cpus, pids = SERVICES[service]
        expected = config["services"][service]
        host = item["HostConfig"]
        actual = item["Config"]
        require(item["Image"] == images[expected["image"]] and item["Config"]["User"] == expected["user"]
                and host["NetworkMode"] == f"{PROJECT}_{network}"
                and set(item["NetworkSettings"]["Networks"]) <= {f"{PROJECT}_{network}"}
                and not host.get("PortBindings") and not host.get("Privileged") and not host.get("CapAdd")
                and not host.get("PublishAllPorts") and not host.get("Devices")
                and host.get("Dns") == ["127.0.0.1"] and host["ReadonlyRootfs"]
                and host.get("CapDrop") == ["ALL"] and "no-new-privileges:true" in host.get("SecurityOpt", []),
                f"container sandbox differs: {service}")
        require(all(actual.get(field) == expected[key] for key, field in (("entrypoint", "Entrypoint"), ("command", "Cmd"))
                    if expected.get(key)), f"container command differs: {service}")
        require(host["Memory"] == ram*MIB and host["NanoCpus"] == int(cpus*1e9) and host["PidsLimit"] == pids,
                f"runtime limits differ: {service}")
        require(host["RestartPolicy"]["Name"] == "no" and host["LogConfig"]["Type"] == "local"
                and host["LogConfig"]["Config"] == {"max-size": "2m", "max-file": "2"}
                and host.get("Init") is True and host.get("Tmpfs", {}).get("/tmp") == "size=16m,noexec,nosuid,nodev",
                f"runtime OS limits differ: {service}")
        expected_mounts = {m["target"]: m for m in expected.get("volumes", [])}
        require({m["Destination"] for m in item["Mounts"]} == expected_mounts.keys(), f"unexpected mounts: {service}")
        for mount in item["Mounts"]:
            definition = expected_mounts[mount["Destination"]]
            require(mount["Type"] == definition["type"], f"mount type differs: {service}")
            if mount["Type"] == "volume":
                require(mount.get("Name") == f"{PROJECT}_{definition['source']}" and mount["Name"] in inventory["volume"],
                        f"foreign data volume: {service}")
            else:
                reported = mount["Source"].replace("\\", "/")
                expected_path = Path(definition["source"]).as_posix()
                drive, tail = expected_path.split(":", 1)
                legal = [expected_path, f"/run/desktop/mnt/host/{drive}{tail}", f"/host_mnt/{drive}{tail}"]
                require(not mount["RW"] and reported.casefold() in {path.casefold() for path in legal},
                        f"unexpected bind source: {service}")
        state = item["State"]
        statuses[service] = {"status": state["Status"], "exit": state["ExitCode"],
                             "health": state.get("Health", {}).get("Status")}
        if state["Running"]:
            require(set(item["NetworkSettings"]["Networks"]) == {f"{PROJECT}_{network}"}, f"missing active network: {service}")
            routes = docker("exec", item["Id"], "cat", "/proc/net/route").splitlines()[1:]
            require(not any(row.split()[1] == "00000000" for row in routes), f"unexpected default route: {service}")
    print(json.dumps({"services": statuses, "volumes": sorted(inventory["volume"]),
                      "networks": sorted(inventory["network"])}), flush=True)
    return containers, statuses


def initialize(token):
    base = state_dir()
    if token:
        for name in SECRET_NAMES:
            require(re.fullmatch(r"[a-f0-9]{64}", (base / name).read_text(encoding="ascii")), "invalid lab secret file")
        require((base / "redis.acl").read_text(encoding="ascii") == redis_acl(base), "unexpected lab Redis ACL")
        return token
    require(not any((base / name).exists() for name in SECRET_NAMES | {"redis.acl"}), "partial credential initialization")
    for name in sorted(SECRET_NAMES):
        with (base / name).open("x", encoding="ascii") as output:
            output.write(secrets.token_hex(32))
    with (base / "redis.acl").open("x", encoding="ascii", newline="\n") as output:
        output.write(redis_acl(base))
    token = secrets.token_hex(16)
    with (base / "owner-id").open("x", encoding="ascii") as output:
        output.write(token)
    check_acl()
    return token


def redis_acl(base):
    roles = {
        "health": "+ping",
        "api": "%RW~agnobet:auth:fail:* %R~agnobet:lab4m:* +ping +incr +expire +ttl +del +xinfo +xlen +xpending +xrange +client|setinfo",
        "worker": "~agnobet:lab4m:* +ping +xadd +xack +xclaim +xgroup|create +xreadgroup +xpending +xinfo +xrange +xlen +exists +eval +multi +exec +discard +client|setinfo",
    }
    lines = ["user default off resetpass -@all"]
    for role, permissions in roles.items():
        digest = hashlib.sha256((base / f"redis-{role}").read_bytes()).hexdigest()
        lines.append(f"user lab_{role} reset on #{digest} {permissions}")
    return "\n".join(lines) + "\n"


@contextmanager
def lifecycle_lock(create=False):
    import msvcrt

    check_acl(create=create)
    with (state_dir() / "operation.lock").open("a+b") as lock:
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def stop(token):
    current = owned_inventory(token)["container"]
    require(set(current) <= {f"{PROJECT}-{name}-1" for name in SERVICES}, "unexpected container cannot be stopped")
    running = [item["Id"] for item in current.values() if item["State"]["Running"]]
    if running:
        docker("stop", "--time", "8", *running, timeout=25)
    print(json.dumps({"stopped": len(running), "volumes_preserved": True}))


def postgres_acceptance(container):
    script = ('PGPASSWORD="$(cat /run/lab-secrets/pg-bootstrap)" '
              'psql -X -w -h 127.0.0.1 -U lab_bootstrap -d agnobet_lab -At -v ON_ERROR_STOP=1')
    sql = ("BEGIN; GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO agnobet_lab_runtime; "
           "REVOKE UPDATE ON audit_events FROM agnobet_lab_runtime; "
           "REVOKE INSERT, UPDATE ON alembic_version FROM agnobet_lab_runtime; "
           "GRANT DELETE ON detection_checkpoints TO agnobet_lab_runtime; COMMIT; "
           "SELECT version_num FROM alembic_version; "
           "SELECT NOT has_schema_privilege('agnobet_lab_runtime','public','CREATE') "
           "AND NOT has_table_privilege('agnobet_lab_runtime','audit_events','UPDATE') "
           "AND NOT has_table_privilege('agnobet_lab_runtime','audit_events','TRUNCATE');")
    result = docker("exec", "-i", container, "sh", "-c", script, stdin=sql.encode("ascii"))
    require(result.splitlines()[-2:] == ["0012", "t"], "lab PostgreSQL schema or role assertion failed")


def data_separation_probes(containers):
    postgres = containers[f"{PROJECT}-postgres-1"]["Id"]
    command = ('PGPASSWORD="$(cat /run/lab-secrets/pg-runtime)" '
               'psql -X -w -h 127.0.0.1 -U agnobet_lab_runtime -d agnobet_lab -At -v ON_ERROR_STOP=1')
    sql = ("BEGIN READ ONLY; SELECT current_database(),current_user,version_num "
           "FROM alembic_version; ROLLBACK;")
    result = docker("exec", "-i", postgres, "sh", "-c", command, stdin=sql.encode("ascii"))
    require(result.splitlines() == ["BEGIN", "agnobet_lab|agnobet_lab_runtime|0012", "ROLLBACK"],
            "lab PostgreSQL runtime identity differs")
    redis = containers[f"{PROJECT}-redis-1"]["Id"]
    require(docker("exec", redis, "redis-cli", "--raw", "PING").startswith("NOAUTH"),
            "Redis default access is not closed")
    command = ('REDISCLI_AUTH="$(cat /run/lab-secrets/redis-health)" '
               'redis-cli --user lab_health --raw')
    require(docker("exec", redis, "sh", "-c", command + " PING") == "PONG"
            and docker("exec", redis, "sh", "-c", command + " GET lab_health_probe").startswith("NOPERM"),
            "Redis health ACL authority differs")


def start(images):
    with lifecycle_lock(create=True):
        token = owner_token()
        owned_inventory(token)
        token = initialize(token)
        config = check_config(token)
        _, initial = verify(token, config, images)
        previous_migration = initial.get("migrate")
        if previous_migration:
            require(previous_migration["status"] == "exited" and previous_migration["exit"] == 0,
                    "previous migration needs review")
        else:
            require(not any(initial.get(name, {}).get("status") == "running" for name in ("redis", "target", "client")),
                    "unexpected running services before migration")
        try:
            for service in SERVICES:
                capacity(samples=1)
                verify(token, config, images)
                if service == "migrate" and not previous_migration:
                    compose(token, "up", "-d", "--no-deps", "--no-recreate", "--pull", "never",
                            "migrate", timeout=35)
                    containers, _ = verify(token, config, images)
                    job = containers[f"{PROJECT}-migrate-1"]["Id"]
                    require(docker("wait", job, timeout=80) == "0", "lab migration failed")
                elif service != "migrate":
                    compose(token, "up", "-d", "--no-deps", "--no-recreate", "--pull", "never",
                            "--wait", "--wait-timeout", "40", service, timeout=55)
                containers, statuses = verify(token, config, images)
                require(service in statuses, f"missing service after start: {service}")
                if service == "migrate":
                    require(statuses[service]["status"] == "exited" and statuses[service]["exit"] == 0,
                            "lab migration failed")
                    postgres_acceptance(containers[f"{PROJECT}-postgres-1"]["Id"])
                elif service == "redis":
                    data_separation_probes(containers)
                running = [item["Id"] for item in containers.values() if item["State"]["Running"]]
                print(json.dumps({"stats": docker("stats", "--no-stream", "--format", "{{.Name}} {{.MemUsage}} {{.CPUPerc}}", *running)}), flush=True)
            client = containers[f"{PROJECT}-client-1"]["Id"]
            code = ('import urllib.request; assert urllib.request.urlopen('
                    '"http://target:8080/health", timeout=1).read() == b"agnobet-lab\\n"')
            docker("exec", client, "python", "-I", "-c", code)
        except (GateError, OSError, ValueError, KeyError, IndexError):
            stop(token)
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["preflight", "validate-config", "start", "status", "stop",
                                          "verify-isolation", "verify-data-separation", "verify-resource-limits"])
    action = parser.parse_args().action
    try:
        require(os.name == "nt", "Windows Docker Desktop required")
        version = check_context()
        token = owner_token()
        if action == "stop":
            if token:
                with lifecycle_lock():
                    stop(token)
            else:
                owned_inventory(None)
                print(json.dumps({"stopped": 0, "volumes_preserved": True}))
            return 0
        check_source()
        config = check_config(token or "0"*32)
        if action == "validate-config":
            print(json.dumps({"config_valid": True, "engine": version}))
            return 0
        images = check_images(config)
        containers, statuses = verify(token, config, images)
        if action in {"preflight", "start"}:
            capacity()
            print("LAB_START_ALLOWED = TRUE", flush=True)
            if action == "start":
                start(images)
        elif action.startswith("verify-"):
            require(all(statuses.get(service, {}).get("status") == "running" for service in SERVICES if service != "migrate"),
                    "runtime verification requires the lab services to be running")
            if action == "verify-data-separation":
                data_separation_probes(containers)
        return 0
    except GateError as exc:
        print(f"LAB_START_ALLOWED = FALSE\n{exc}")
        return 2
    except (OSError, ValueError, KeyError, IndexError):
        print("LAB_START_ALLOWED = FALSE\nLocal configuration or required evidence could not be read")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
