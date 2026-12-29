"""MASTER-13. What may be tried: reviewed ids and digests of research models and recordings.

This list is not the live path's (``ai_shadow_models.PINNED_MODELS``, still empty) and nothing on
it is approved for alerts. The files are made on this computer by ``python -m research.ai.trials
prepare`` and are in no package; a page can only name an id from here, never a file."""

import hashlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PREPARE = "python -m research.ai.trials prepare"
ENDINGS = {"models": ".json", "recordings": ".pcap"}
MAX_BYTES = {"models": 4 * 2**20, "recordings": 32 * 2**20}
OFFICE = "192.168.10.16"  # the public data set's own address of computer H


def _model(name, sha256, size, family, failed, learned, clean, cases, trained_on=()):
    """``failed``: the conditions of the experiment that were not met. ``clean``: false events an
    hour, those no rule spoke at, marked half hours of 19 and marked control half hours. ``cases``:
    the 120 artificial mixtures: both, only model, only rules, neither, and set apart because the
    same half hour was marked without the malware too."""
    return {
        "id": name,
        "sha256": sha256,
        "bytes": size,
        "family": family,
        "role": "reference" if family == "robust" else "candidate",
        "failed": list(failed),
        "learned": learned,
        "trainedOn": list(trained_on),
        "experiment": {
            "cleanHours": 37.33,
            "ruleAlertsPerHour": 0.2411,
            "halfHours": 19,
            **dict(
                zip(
                    (
                        "episodesPerHour",
                        "onlyModelPerHour",
                        "halfHoursMarked",
                        "controlsMarked",
                        "controls",
                    ),
                    clean,
                    strict=True,
                )
            ),
            **dict(zip(("both", "onlyModel", "onlyRules", "neither", "apart"), cases, strict=True)),
        },
    }


def _recording(name, sha256, size, packets, malware=None):
    return {
        "id": name,
        "sha256": sha256,
        "bytes": size,
        "packets": packets,
        "host": OFFICE,
        "seconds": 2700,
        "malware": malware,
        "laidFrom": None if malware is None else 900,
    }


# The numbers are those of docs/evidence/master-13 (a test compares them).
MODELS: dict = {
    m["id"]: m
    for m in (
        _model(
            "isolation-forest",
            "15af1cd6105b20f7c241294ed11277b528fa38bf0e1f3028e2f665203cb75982",
            265383,
            "isolation_forest",
            ("K5", "K5b"),
            "own_normal",
            (1.018, 0.9376, 5, 2, 12),
            (58, 24, 2, 16, 20),
        ),
        _model(
            "autoencoder",
            "411a79d9433d9b1c25c07b954a738a927080cbefd0398d7874db3d0c88d03c74",
            16577,
            "autoencoder",
            ("K2", "K4", "K5", "K5b"),
            "own_normal",
            (2.6253, 1.9823, 6, 5, 12),
            (39, 17, 3, 11, 50),
        ),
        _model(
            "lightgbm",
            "d6e5754ecf76754f5a22b6bddd770df7ea3bd4849e5c6bfe2a92c8b496a20372",
            358121,
            "lightgbm",
            ("K5", "K5b"),
            "labelled",
            (0.4554, 0.3215, 1, 16, 60),
            (49, 24, 5, 10, 32),
            ("hakai", "mirai", "muhstik", "torii"),
        ),
        _model(
            "median",
            "c116081b5f20cabf815a9d16548b39f45cf613a9a4c9ea09c63581e9151fa584",
            2708,
            "robust",
            ("K4", "K5b", "K7"),
            "own_normal",
            (0.6965, 0.6429, 2, 1, 12),
            (51, 22, 15, 22, 10),
        ),
    )
}
RECORDINGS: dict = {
    r["id"]: r
    for r in (
        _recording(
            "normal-1",
            "9f4e013fa25b302f6565b7e5fea0e8c91bb893c0be1898bf03d9a67d93ef767f",
            5350701,
            48507,
        ),
        _recording(
            "normal-2",
            "c17bc1c258439dd4293555b8c35d189aa22e99875fe1179fae6760a325d1ba3f",
            3443261,
            30754,
        ),
        _recording(
            "mixed-hide-and-seek",
            "dddcafccfd14b75337c28e5bea0533338f5b0d3e596670a90ac1035dbe0fcbf0",
            5956708,
            55487,
            "hide_and_seek",
        ),
        _recording(
            "mixed-hakai",
            "f289008be1f999545fabe9812250f1977c1bc3f939a5c5c1bc47e60f5f8edb52",
            5383057,
            48853,
            "hakai",
        ),
        _recording(
            "mixed-torii",
            "d8310fded682f52fa39304966297fdb356946ea64f883eb76b84d21b0efb0b20",
            5458410,
            49710,
            "torii",
        ),
    )
}


class Unavailable(ValueError):
    pass


def folder():
    return Path(os.environ["LOCALAPPDATA"]) / "AgNobet" / "model-trials"


def _path(kind, item):
    return folder() / kind / (item["id"] + ENDINGS[kind])


def present(kind, item):
    """A quick look for the page: is a file of the right size there? The digest is checked when
    the file is used."""
    try:
        return _path(kind, item).stat().st_size == item["bytes"]
    except OSError:
        return False


def opened(kind, item):
    """The whole file, read once and checked; the caller never opens it again."""
    try:
        with _path(kind, item).open("rb") as stream:
            raw = stream.read(MAX_BYTES[kind] + 1)
    except OSError as exc:
        raise Unavailable("not_prepared") from exc
    if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise Unavailable("file_changed")
    return raw


def public():
    """For people: everything but the address and the digest of the files."""
    hidden = ("host", "bytes")
    return {
        kind: [
            {k: v for k, v in item.items() if k not in hidden} | {"ready": present(kind, item)}
            for item in known.values()
        ]
        for kind, known in (("models", MODELS), ("recordings", RECORDINGS))
    } | {"prepare": PREPARE}
