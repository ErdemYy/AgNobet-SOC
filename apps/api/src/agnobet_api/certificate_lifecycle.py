"""Read-only certificate state from server-verified metadata, never heartbeat."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from agnobet_api.sensor_trust_models import SensorCredential


class CertificateStatus(BaseModel):
    state: Literal["valid", "expiring_soon", "expired", "revoked", "not_verified", "unknown"]
    expires_at: datetime | None = None
    remaining_seconds: int | None = None
    warning_seconds: int


def certificate_status(
    credential: SensorCredential | None, now: datetime, warning_seconds: int
) -> CertificateStatus:
    if now.utcoffset() is None or warning_seconds < 0:
        raise ValueError("utc_clock_and_nonnegative_threshold_required")
    result = CertificateStatus(state="unknown", warning_seconds=warning_seconds)
    if credential is None:
        return result
    if credential.revoked_at is not None:
        result.state = "revoked"
    elif credential.authenticated_at is None:
        result.state = "not_verified"
    elif credential.certificate_expires_at is None:
        result.state = "unknown"
    else:
        seconds = (credential.certificate_expires_at - now).total_seconds()
        result.state = (
            "expired"
            if seconds <= 0
            else "expiring_soon"
            if seconds <= warning_seconds
            else "valid"
        )
    if credential.authenticated_at is not None and credential.certificate_expires_at is not None:
        result.expires_at = credential.certificate_expires_at
        result.remaining_seconds = int((credential.certificate_expires_at - now).total_seconds())
    return result
