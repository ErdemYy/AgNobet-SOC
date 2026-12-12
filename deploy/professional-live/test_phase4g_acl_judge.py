"""Phase 4G: the ACL acceptance checker never passes a wrong owner, missing inheritance or broad access.

Pure SDDL analysis (no file, no token, no ACL change); the acceptance run itself is
``scripts/phase4g_acl_acceptance.py``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows ACL checker (ctypes advapi32)")

if sys.platform == "win32":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import phase4g_acl_acceptance as acc

USER = "S-1-5-21-1-2-3-1001"
GOOD = f"O:BAD:AI(A;OICIIOID;GA;;;CO)(A;OICIID;FA;;;{USER})(A;OICIID;FA;;;SY)(A;OICIID;FA;;;BA)"


def problems(sd, parent=None):
    return acc.judge(acc.parse(sd, USER), parent=acc.parse(parent, USER) if parent else None)


def test_inherited_profile_acl_passes():
    assert problems(GOOD) == []
    assert problems(f"O:{USER}D:AI(A;ID;FA;;;{USER})(A;ID;FA;;;SY)") == []


def test_inherited_appcontainer_capability_is_no_longer_accepted():
    """Phase 4G-R: the secure profile root removes every inherited extra ACE, so none is excused any more."""
    sd = f"O:BAD:AI(A;OICIID;GA;;;S-1-15-3-35-1-2)(A;OICIID;FA;;;{USER})(A;OICIID;FA;;;SY)"
    assert "unexpected_trustee:S-1-15-3-35-1-2" in problems(sd)


@pytest.mark.parametrize("sd,expected", [
    (f"O:BAD:AI(A;OICIID;FA;;;WD)(A;OICIID;FA;;;{USER})", "unexpected_trustee:Everyone"),
    (f"O:BAD:AI(A;OICIID;FR;;;AU)(A;OICIID;FA;;;{USER})", "unexpected_trustee:Authenticated Users"),
    (f"O:BAD:AI(A;OICIID;FR;;;BU)(A;OICIID;FA;;;{USER})", "unexpected_trustee:Users"),
    (f"O:BAD:AI(A;OICIID;FR;;;S-1-5-21-1-2-3-1002)(A;OICIID;FA;;;{USER})", "unexpected_trustee:<other-account>"),
    (f"O:BAD:AI(A;OICI;GA;;;S-1-15-3-35-1-2)(A;OICIID;FA;;;{USER})", "explicit_ace:S-1-15-3-35-1-2"),
    ("O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)", "dacl_protected"),
    ("O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;OW)", "user_has_no_read_ace"),
    (f"O:BAD:(A;OICI;FA;;;{USER})", "explicit_ace:<user>"),
    (f"O:S-1-5-21-1-2-3-1002D:AI(A;OICIID;FA;;;{USER})", "unexpected_owner:<other-account>"),
    (f"O:WDD:AI(A;OICIID;FA;;;{USER})", "unexpected_owner:Everyone"),
    ("O:BAD:AI(A;OICIID;FA;;;SY)(A;OICIID;FA;;;BA)", "user_has_no_read_ace"),
    (f"O:BAD:AI(D;OICIID;FA;;;{USER})", "user_has_no_read_ace"),
])
def test_wrong_acl_is_never_passed(sd, expected):
    assert expected in problems(sd)


def test_missing_inheritance_from_parent_is_named():
    child = f"O:BAD:AI(A;OICIID;FA;;;{USER})(A;OICIID;FA;;;SY)"
    assert problems(child, parent=GOOD) == ["acl_differs_from_parent"]
    assert problems(GOOD, parent=GOOD) == []


def test_evidence_is_sanitised():
    acl = acc.parse(f"O:{USER}D:AI(A;OICIID;FR;;;S-1-5-21-9-9-9-1500)(A;OICIID;FA;;;{USER})", USER)
    assert USER not in acl["sddl"] and "S-1-5-21-9-9-9-1500" not in acl["sddl"]
    assert acl["owner"] == "<user>"


def test_steps_refuse_the_wrong_security_context(monkeypatch, capsys):
    monkeypatch.setattr(acc, "context", lambda: {"userSid": USER, "elevated": False, "integrity": "medium",
                                                 "administratorsEnabled": False})
    for step in ("prepare", "cleanup"):
        with pytest.raises(SystemExit) as exc:
            acc.main([step])
        assert exc.value.code == 2 and "requires_elevated" in capsys.readouterr().out
    monkeypatch.setattr(acc, "context", lambda: {"userSid": USER, "elevated": True, "integrity": "high",
                                                 "administratorsEnabled": True})
    with pytest.raises(SystemExit):
        acc.main(["verify"])
    assert "normal_non_elevated" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        acc.main(["prepare", "--base", "C:/elsewhere"])
    assert "self-test only" in capsys.readouterr().out
