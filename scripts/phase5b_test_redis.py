"""Provision an isolated, persistent fault-test Redis; never modifies shared Redis."""

from __future__ import annotations

import asyncio
import hashlib
import json
import secrets
import socket
from pathlib import Path

from redis.asyncio import Redis
from redis.exceptions import RedisError


def prepare() -> dict[str, str]:
    path = Path("data/phase5b/test-redis.json")
    if path.exists():
        return dict(json.loads(path.read_text()))
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 16380))
    identities = {}
    acl = []
    for role in ("default", "lab_api", "lab_worker"):
        password = secrets.token_urlsafe(32)
        identities[role] = f"redis://{role}:{password}@127.0.0.1:16380/6"
        prefix = f"user {role} on #{hashlib.sha256(password.encode()).hexdigest()} "
        if role == "default":
            acl.append(prefix + "~* &* +@all")
        elif role == "lab_api":
            acl.append(
                prefix + "%RW~agnobet:auth:fail:* %R~agnobet:* -@all +ping +select "
                "+mget +ttl +incrby +expire +del +multi +exec +discard +xinfo +xlen "
                "+xpending +xrange +client|setinfo"
            )
        else:
            acl.append(
                prefix + "%RW~agnobet:network-events:lab:* -@all +ping +select +eval "
                "+xgroup +xreadgroup +xadd +xack +xautoclaim +xclaim +xpending +xinfo "
                "+xrange +xlen +exists +multi +exec +discard +client|setinfo"
            )
    Path("data/phase5b/test-redis.acl").write_text("\n".join(acl) + "\n")
    Path("data/phase5b/test-redis.conf").write_text(
        "port 6379\nappendonly yes\nappendfsync always\ndir /data\naclfile /etc/redis/lab.acl\n"
    )
    with path.open("x") as output:
        json.dump(identities, output)
    return identities


async def main() -> None:
    identities = await asyncio.to_thread(prepare)
    process = await asyncio.create_subprocess_exec(
        "docker",
        "compose",
        "-f",
        "docker-compose.sensor-test.yml",
        "--profile",
        "sensor-lab",
        "up",
        "-d",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await process.communicate()
    if process.returncode:
        raise RuntimeError("isolated_test_redis_start_failed")
    client = Redis.from_url(identities["default"])
    try:
        for _attempt in range(50):
            try:
                await client.ping()
                break
            except (RedisError, OSError):
                await asyncio.sleep(0.2)
        else:
            raise RuntimeError("isolated_test_redis_not_ready")
        print(
            json.dumps(
                {
                    "isolated_redis": "127.0.0.1:16380",
                    "database": 6,
                    "appendfsync": "always",
                    "status": "PASS",
                }
            )
        )
        # Update only our generated laboratory files; shared runtime configuration stays intact.
        for name, role in (
            ("laboratory-runtime.json", "lab_worker"),
            ("laboratory-operator.json", "default"),
        ):
            path = Path("data/phase5b") / name
            content = json.loads(await asyncio.to_thread(path.read_text))
            content["redis_url"] = identities[role]
            await asyncio.to_thread(path.write_text, json.dumps(content))
    finally:
        await client.aclose()


if __name__ == "__main__":
    asyncio.run(main())
