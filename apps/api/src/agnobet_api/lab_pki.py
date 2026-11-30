"""Isolated laboratory CA using X.509/OpenSSL. Not a production CA service."""

from __future__ import annotations

import base64
import ipaddress
import os
import ssl
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from pydantic import SecretStr

from agnobet_api.sensor_tls import SENSOR_URI_PREFIX, server_context


def run_windows_acl_script(path: Path, script: str) -> bool:
    """Pass a fixed ACL script and its literal path separately."""
    command = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    # PowerShell 7's module path can shadow Windows PowerShell's ACL cmdlets.
    env = {key: value for key, value in os.environ.items() if key.upper() != "PSMODULEPATH"}
    env["AGNOBET_PRIVATE_DIRECTORY"] = str(path)
    result = subprocess.run(  # noqa: S603 - fixed executable and caller-supplied script literal
        [
            "C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-EncodedCommand",
            command,
        ],
        env=env,
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


class LaboratoryPKI:
    def __init__(self, root: Path) -> None:
        if root.is_symlink() or root.is_junction() or any(root.iterdir()):
            raise ValueError("new_empty_laboratory_directory_required")
        self.root = root
        if os.name == "nt":
            script = """$ErrorActionPreference = 'Stop'
            $directory = [IO.DirectoryInfo]::new($env:AGNOBET_PRIVATE_DIRECTORY)
            $user = [Security.Principal.WindowsIdentity]::GetCurrent().User
            $system = [Security.Principal.SecurityIdentifier]::new('S-1-5-18')
            $access = [Security.AccessControl.AccessControlSections]::Access
            $acl = $directory.GetAccessControl($access)
            $acl.SetAccessRuleProtection($true, $false)
            foreach ($entry in @($acl.Access)) {
                $acl.RemoveAccessRuleSpecific($entry)
            }
            foreach ($sid in @($user, $system)) {
                $rule = [Security.AccessControl.FileSystemAccessRule]::new(
                    $sid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
                $acl.AddAccessRule($rule)
            }
            $directory.SetAccessControl($acl)
            """
            if not run_windows_acl_script(root, script):
                raise ValueError("private_directory_acl_required")
        else:
            root.chmod(0o700)
        self.key = ec.generate_private_key(ec.SECP256R1())
        now = datetime.now(UTC)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Agnobet disposable test CA")])
        self.ca = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(self.key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(days=2))
            .not_valid_after(now + timedelta(days=2))
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(
                x509.SubjectKeyIdentifier.from_public_key(self.key.public_key()), critical=False
            )
            .add_extension(
                x509.KeyUsage(True, False, False, False, False, True, True, False, False),
                critical=True,
            )
            .sign(self.key, hashes.SHA256())
        )
        self.ca_path = root / "ca.pem"
        self.ca_path.write_bytes(self.ca.public_bytes(serialization.Encoding.PEM))
        server_cert, server_key, _ = self.leaf(None)
        self.server_certificate, self.server_key = server_cert, server_key
        self.server_context = server_context(self.ca_path, server_cert, server_key)

    def save_authority(self, password: SecretStr) -> None:
        if len(password.get_secret_value()) < 16:
            raise ValueError("laboratory_ca_password_too_short")
        raw = self.key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(password.get_secret_value().encode()),
        )
        fd = os.open(self.root / "authority.key", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(raw)

    @classmethod
    def load_authority(cls, root: Path, password: SecretStr) -> LaboratoryPKI:
        key = serialization.load_pem_private_key(
            (root / "authority.key").read_bytes(), password.get_secret_value().encode()
        )
        if not isinstance(key, ec.EllipticCurvePrivateKey):
            raise ValueError("unsupported_laboratory_ca_key")
        ca = x509.load_pem_x509_certificate((root / "ca.pem").read_bytes())
        if (
            not ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
            or not ca.not_valid_before_utc <= datetime.now(UTC) < ca.not_valid_after_utc
            or ca.public_key().public_bytes(
                serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
            )
            != key.public_key().public_bytes(
                serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
            )
        ):
            raise ValueError("invalid_laboratory_ca")
        result = object.__new__(cls)
        result.root, result.ca_path, result.ca, result.key = root, root / "ca.pem", ca, key
        return result

    def leaf(
        self,
        sensor: UUID | None,
        *,
        expired: bool = False,
        not_yet_valid: bool = False,
        client_auth: bool = True,
    ) -> tuple[Path, Path, str]:
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Disposable TLS test leaf")])
        now = datetime.now(UTC)
        san = (
            [x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
            if sensor is None
            else [x509.UniformResourceIdentifier(f"{SENSOR_URI_PREFIX}{sensor}")]
        )
        cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(self.ca.subject)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(
                now + timedelta(hours=1) if not_yet_valid else now - timedelta(days=1)
            )
            .not_valid_after(
                now - timedelta(minutes=1)
                if expired
                else min(now + timedelta(hours=12), self.ca.not_valid_after_utc)
            )
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(
                x509.AuthorityKeyIdentifier.from_issuer_public_key(self.key.public_key()),
                critical=False,
            )
            .add_extension(
                x509.KeyUsage(True, False, False, False, False, False, False, False, False),
                critical=True,
            )
            .add_extension(
                x509.ExtendedKeyUsage(
                    [
                        ExtendedKeyUsageOID.SERVER_AUTH
                        if sensor is None or not client_auth
                        else ExtendedKeyUsageOID.CLIENT_AUTH
                    ]
                ),
                critical=True,
            )
            .add_extension(x509.SubjectAlternativeName(san), critical=False)
            .sign(self.key, hashes.SHA256())
        )
        cert_path, key_path = self.root / f"{uuid4()}.pem", self.root / f"{uuid4()}.key"
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        # Exclusive creation and inherited private directory ACL on Windows.
        fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
        return cert_path, key_path, cert.fingerprint(hashes.SHA256()).hex()

    def client(self, cert: Path | None = None, key: Path | None = None) -> ssl.SSLContext:
        context = ssl.create_default_context(cafile=str(self.ca_path))
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        if cert and key:
            context.load_cert_chain(str(cert), str(key))
        return context
