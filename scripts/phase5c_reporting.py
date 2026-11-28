"""Redact reporting copies without changing test results or suppressing failures."""

import re
from pathlib import Path


def redact_report(raw: bytes, known: set[bytes]) -> bytes:
    # Windows PowerShell redirects native output as UTF-16. Redact its text
    # before encoding it back, so wide-character credentials cannot bypass us.
    wide = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    if wide:
        raw = raw.decode("utf-16").encode("utf-8")
    for value in sorted(known, key=len, reverse=True):
        if value:
            raw = raw.replace(value, b"REDACTED")
    # Covers unknown fixture/connection credentials too; XML/JSON stays valid.
    raw = re.sub(
        rb"(?:postgresql(?:\+[a-z]+)?|rediss?)://[^\s<>'\"]+",
        b"REDACTED_CONNECTION_URL",
        raw,
    )
    raw = re.sub(
        rb'("(?:password|token|csrf_token|session_secret)"\s*:\s*")[^"]*(")',
        rb"\g<1>REDACTED\g<2>",
        raw,
    )
    return raw.decode("utf-8").encode("utf-16") if wide else raw


def redirect_junit(
    args: list[str],
    private_directory: Path,
    allowed_root: Path,
) -> tuple[list[str], Path | None]:
    result = list(args)
    destination = None
    for index, argument in enumerate(args):
        if argument.startswith(("--junitxml=", "--junit-xml=")):
            destination = Path(argument.split("=", 1)[1]).resolve()
            result[index] = f"--junitxml={private_directory.resolve() / 'junit.xml'}"
        elif argument in {"--junitxml", "--junit-xml"}:
            if index + 1 == len(args):
                raise ValueError("junit_destination_required")
            destination = Path(args[index + 1]).resolve()
            result[index + 1] = str(private_directory.resolve() / "junit.xml")
    if destination is not None and (
        not destination.is_relative_to(allowed_root.resolve()) or destination.exists()
    ):
        raise ValueError("fresh_report_destination_inside_reports_required")
    return result, destination
