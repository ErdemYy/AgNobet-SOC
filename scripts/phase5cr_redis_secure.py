"""Stage a new Redis credential volume using named ACL rules supplied on stdin."""

from __future__ import annotations

import argparse
import re
import secrets
import shutil
import subprocess
import sys
from hashlib import sha256

APP_USERS = {"agnobet_api_v1", "agnobet_worker_v1"}
HEALTH_USER = "agnobet_health_v1"
DEFAULT_DISABLED = "user default off resetpass resetkeys resetchannels -@all"
CREDENTIAL_VOLUME = re.compile(r"agnobet-redis-secure-credentials-[a-z0-9-]+")
IMAGE_DIGEST = re.compile(r"(?:[a-zA-Z0-9./:_-]+@)?sha256:[a-f0-9]{64}")
VERIFIER = re.compile(r"#[a-f0-9]{64}")


def docker(*args: str, payload: bytes | None = None) -> bytes:
    executable = shutil.which("docker")
    if executable is None:
        raise RuntimeError("docker_not_found")
    result = subprocess.run(  # noqa: S603 - fixed executable and argument vector, no shell
        [executable, *args],
        input=payload,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if result.returncode:
        # Docker and Redis errors may contain paths, commands or ACL data.
        raise RuntimeError(f"docker_{args[0]}_exit_{result.returncode}")
    return result.stdout


def named_roles(text: str) -> list[str]:
    """Accept exactly the existing named app accounts and retain their rule order."""
    lines = [line for line in text.splitlines() if line.strip()]
    seen: set[str] = set()
    for line in lines:
        fields = line.split()
        if (
            len(fields) < 4
            or fields[0] != "user"
            or fields[1] not in APP_USERS - seen
            or "on" not in fields[2:]
            or {"off", "nopass", "resetpass", "reset", "+@all", "allcommands"}.intersection(
                fields[2:]
            )
            or sum(VERIFIER.fullmatch(field) is not None for field in fields[2:]) != 1
            or any(field.startswith((">", "<", "!")) for field in fields[2:])
        ):
            raise ValueError("expected_restricted_named_acl_rules")
        seen.add(fields[1])
    if seen != APP_USERS:
        raise ValueError("named_acl_users_missing")
    return lines


def hash_rule(password: str) -> str:
    return "#" + sha256(password.encode("ascii")).hexdigest()


def stage_credentials(
    image: str,
    volume: str,
    acl_lines: list[str],
    health_password: str,
) -> None:
    """Install ACL and health secret from stdin in a fresh, private Linux volume."""
    if not CREDENTIAL_VOLUME.fullmatch(volume) or not IMAGE_DIGEST.fullmatch(image):
        raise ValueError("explicit_credential_volume_and_digest_required")
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", health_password):
        raise ValueError("invalid_health_secret_format")
    if any("\n" in line or "\r" in line for line in acl_lines):
        raise ValueError("invalid_acl_line")
    present = docker("volume", "ls", "--format", "{{.Name}}").decode().splitlines()
    if volume in present:
        raise ValueError("credential_volume_already_exists")
    docker("volume", "create", "--label", "agnobet.scope=redis-secure-credentials", volume)
    script = """
set -eu
test -z "$(ls -A /secrets)"
umask 077
mkdir /secrets/.staging
IFS= read -r probe
test -n "$probe"
printf '%s\n' "$probe" > /secrets/.staging/health.password
unset probe
cat > /secrets/.staging/users.acl
test -s /secrets/.staging/users.acl
chmod 600 /secrets/.staging/health.password /secrets/.staging/users.acl
chown 999:1000 /secrets/.staging/health.password /secrets/.staging/users.acl
mv /secrets/.staging/health.password /secrets/.staging/users.acl /secrets/
rmdir /secrets/.staging
chmod 700 /secrets
chown 999:1000 /secrets
test "$(stat -c '%u:%g:%a' /secrets)" = 999:1000:700
test "$(stat -c '%u:%g:%a' /secrets/users.acl)" = 999:1000:600
test "$(stat -c '%u:%g:%a' /secrets/health.password)" = 999:1000:600
"""
    docker(
        "run",
        "--rm",
        "--pull",
        "never",
        "-i",
        "--network",
        "none",
        "--read-only",
        "--tmpfs",
        "/data",
        "--user",
        "0:0",
        "--mount",
        f"type=volume,source={volume},target=/secrets",
        "--entrypoint",
        "sh",
        image,
        "-ec",
        script,
        payload=("\n".join([health_password, *acl_lines]) + "\n").encode("ascii"),
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--volume", required=True)
    args = parser.parse_args()
    try:
        text = sys.stdin.read(16_385)
        if len(text) > 16_384:
            raise ValueError("acl_input_too_large")
        roles = named_roles(text)
        probe = secrets.token_urlsafe(32)
        stage_credentials(
            args.image,
            args.volume,
            [
                DEFAULT_DISABLED,
                *roles,
                f"user {HEALTH_USER} on {hash_rule(probe)} resetkeys resetchannels -@all +ping",
            ],
            probe,
        )
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"Credential staging failed ({type(exc).__name__}).", file=sys.stderr)
        return 1
    print("Credential volume staged. Application ACL rules preserved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
