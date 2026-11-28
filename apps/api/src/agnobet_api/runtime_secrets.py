"""Explicit file mounts; no Vault/KMS integration or secret contents in errors."""

import os
import stat
from pathlib import Path
from typing import Any

from pydantic.fields import FieldInfo
from pydantic_settings import PydanticBaseSettingsSource

SECRET_FIELDS = ("database_url", "redis_url", "worker_redis_url")


def runtime_file_secrets() -> dict[str, str]:
    result = {}
    for field in SECRET_FIELDS:
        location = os.environ.get(f"AGNOBET_{field.upper()}_FILE")
        if location is None:
            continue
        try:
            path = Path(location)
            if not path.is_absolute() or path.is_symlink() or not path.is_file():
                raise ValueError
            info = path.stat()
            if info.st_size > 8192 or (
                os.name != "nt" and info.st_mode & (stat.S_IRWXG | stat.S_IRWXO)
            ):
                raise ValueError
            value = path.read_text(encoding="utf-8").strip()
            if not value or "\n" in value or "\r" in value or "CHANGE_ME" in value:
                raise ValueError
            result[field] = value
        except (OSError, ValueError):
            raise ValueError("runtime_secret_file_unavailable_or_invalid") from None
    return result


class RuntimeFileSecretSource(PydanticBaseSettingsSource):
    def get_field_value(self, field: FieldInfo, field_name: str) -> tuple[Any, str, bool]:
        return None, field_name, False

    def __call__(self) -> dict[str, Any]:
        return runtime_file_secrets()
