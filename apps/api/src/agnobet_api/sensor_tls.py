"""Versioned, direct TLS boundary. Forwarded HTTP headers are never identities."""

from __future__ import annotations

import hashlib
import ssl
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from cryptography import x509
from cryptography.x509.oid import ExtendedKeyUsageOID

TLS_POLICY_VERSION = "sensor-tls/1"
SENSOR_URI_PREFIX = "urn:agnobet:sensor:"


class CertificateRejected(ValueError):
    """A fixed error without certificate material or submitted values."""


@dataclass(frozen=True)
class VerifiedPeer:
    sensor_id: UUID
    certificate_sha256: str
    expires_at: datetime


def peer_identity(connection: ssl.SSLObject | ssl.SSLSocket | None) -> VerifiedPeer:
    """Call only on a socket accepted by server_context (CERT_REQUIRED).

    OpenSSL verifies the chain, validity, client purpose and key possession.
    This second layer constrains the certificate to our sensor identity profile.
    Database revocation and scope must still be checked on EVERY request.
    """
    if connection is None or connection.context.verify_mode != ssl.CERT_REQUIRED:
        raise CertificateRejected("verified_tls_required")
    der = connection.getpeercert(binary_form=True)
    if not der:
        raise CertificateRejected("client_certificate_required")
    try:
        cert = x509.load_der_x509_certificate(der)
        eku = cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
        basic = cert.extensions.get_extension_for_class(x509.BasicConstraints).value
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        names = san.get_values_for_type(x509.UniformResourceIdentifier)
        now = datetime.now(UTC)
        if (
            basic.ca
            or ExtendedKeyUsageOID.CLIENT_AUTH not in eku
            or len(names) != 1
            or not names[0].startswith(SENSOR_URI_PREFIX)
            or not cert.not_valid_before_utc <= now < cert.not_valid_after_utc
        ):
            raise CertificateRejected("certificate_profile_rejected")
        sensor = UUID(names[0][len(SENSOR_URI_PREFIX) :])
        # Canonical, unambiguous identity; no alternate textual UUID forms.
        if names[0] != f"{SENSOR_URI_PREFIX}{sensor}":
            raise CertificateRejected("certificate_profile_rejected")
        return VerifiedPeer(sensor, hashlib.sha256(der).hexdigest(), cert.not_valid_after_utc)
    except (ValueError, x509.ExtensionNotFound) as exc:
        raise CertificateRejected("certificate_profile_rejected") from exc


def server_context(ca: Path, certificate: Path, private_key: Path) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_verify_locations(cafile=str(ca))
    context.load_cert_chain(str(certificate), str(private_key))
    context.options |= ssl.OP_NO_TICKET
    context.num_tickets = 0
    context.set_ciphers("ECDHE+AESGCM:ECDHE+CHACHA20")
    return context
