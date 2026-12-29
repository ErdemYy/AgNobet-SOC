"""MASTER-14C. A permission with an end, for one unaccepted model to give its score on the research
screen.

It accepts nothing: ``PINNED_MODELS`` stays empty and the model stays unaccepted. An administrator
opens it on the computer itself, for a time that they choose, and only when each of the eleven
checks of ``docs/v2/MASTER_14C_AKADEMIK_GOLGE.md`` is met. The checks are judged here from their
numbers, never taken from a word like "passed". The permission lives in memory: it ends with its
time, with the sign-in, with one button and with the application, and nothing opens it again.

The seventh check needs real traffic. For it alone there is a permission to *measure*: the model
works, but its scores are thrown away unseen, and only time, loss, delay and cost are kept.

There is one place for a model and no way to name another: ``research-live`` beside the profile,
filled by the source's own tool, ``research_permit``. Like every file of the user's own, it does not
withstand a person who forges it on purpose."""

import contextlib
import hashlib
import json
import math
import os
import threading
import time
import winreg
from datetime import UTC, datetime, timedelta
from pathlib import Path

import ai_deviation as deviation
import ai_shadow_models as models

SCHEMA, CHECKS_SCHEMA = "agnobet-research-permit-v1", "agnobet-research-checks-v1"
MODEL, RECORD, MEASURED = "model.json", "checks.json", "measured.json"
MAX_RECORD = 256 * 1024
# Written before the third day's result was known; the end of 7 January 2027 in Turkey.
LAST_MOMENT = datetime(2027, 1, 7, 20, 59, 59, tzinfo=UTC)
MINUTES, MEASURE_MINUTES = (30, 60, 120, 240), 120
SHORTEST = 60.0  # seconds; a permission that would end sooner is not opened
CHECKS = (
    "alarms_unchanged", "no_way_to_an_alert", "third_day", "model_file", "same_score",
    "explanation", "real_capture", "failure_is_harmless", "labelled_as_research",
    "nothing_stands_in", "no_address",
)  # fmt: skip
TESTED = (  # shown by tests of the very release that runs
    "alarms_unchanged", "no_way_to_an_alert", "failure_is_harmless", "labelled_as_research",
    "nothing_stands_in", "no_address",
)  # fmt: skip
LIMITS = {
    "fullHalfHours": 10, "flaggedShare": 0.02, "episodesPerHour": 2.0,
    "cleanHalfHoursNoticed": 0.10, "silentRuleNoticed": 0.80,
    "recordings": 5, "riseRemoved": 0.40, "timesRandom": 2.0,
    "hours": 1.0, "latencyP95Ms": 5000.0, "peakMemoryMiB": 384.0, "cpuCores": 1.5,
}  # fmt: skip
# What a check says is about this code. When a file changes, the check has to be made again.
CODE = (
    "ai_research.py", "ai_shadow.py", "ai_shadow_worker.py", "ai_shadow_models.py",
    "ai_deviation.py", "ai_trial_models.py", "ai_explain.py", "ai_periods.py",
)  # fmt: skip
HERE = Path(__file__).resolve().parent


class ResearchError(ValueError):
    """One code: why there is no permission."""


def need(ok, code):
    if not ok:
        raise ResearchError(code)


def code_digest(folder=HERE):
    names = {n: hashlib.sha256((folder / n).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
             for n in CODE}  # fmt: skip
    return hashlib.sha256(json.dumps(names, sort_keys=True).encode()).hexdigest()


def this_computer():
    """A mark for this Windows installation. It stays in the user's own folder."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography") as key:
        value = str(winreg.QueryValueEx(key, "MachineGuid")[0])
    return hashlib.sha256(b"agnobet-research-live\0" + value.encode()).hexdigest()


# ------------------------------------------------------------------------------- the eleven checks
def number(value):
    need(type(value) in (int, float) and math.isfinite(value) and value >= 0, "record_invalid")
    return value


def whole(value):
    need(type(value) is int and value >= 0, "record_invalid")
    return value


def tested(e, about):
    same = (e["release"], e["codeSha256"]) == (about["release"], about["codeSha256"])
    if not same or about["release"] is None:
        return None, {}  # another release was tested, not this one
    seen = {"tests": whole(e["tests"]), "failed": whole(e["failed"])}
    return seen["tests"] > 0 and seen["failed"] == 0, seen


def third_day(e, about):
    if e["modelSha256"] != about["modelSha256"]:
        return None, {}
    marked, of = map(whole, e["cleanHalfHoursNoticed"])
    seen = {k: number(e[k]) for k in ("fullHalfHours", "flaggedShare", "episodesPerHour")}
    kinds = [(whole(a), whole(n)) for a, n in e["silentRuleNoticed"]]
    met = (
        seen["fullHalfHours"] >= LIMITS["fullHalfHours"]
        and of >= LIMITS["fullHalfHours"]
        and seen["flaggedShare"] <= LIMITS["flaggedShare"]
        and seen["episodesPerHour"] <= LIMITS["episodesPerHour"]
        and marked <= LIMITS["cleanHalfHoursNoticed"] * of
        and any(n and a >= LIMITS["silentRuleNoticed"] * n for a, n in kinds)
    )
    return met, seen | {"cleanHalfHoursNoticed": marked}


def of_this_model(e, about):
    return (e["modelSha256"], e["codeSha256"]) == (about["modelSha256"], about["codeSha256"])


def same_score(e, about):
    if not of_this_model(e, about):
        return None, {}
    seen = {k: whole(e[k]) for k in ("recordings", "scored", "different", "queueLost")}
    met = seen["recordings"] >= LIMITS["recordings"] and seen["scored"] > 0
    return met and seen["different"] == seen["queueLost"] == 0, seen


def explanation(e, about):
    if not of_this_model(e, about):
        return None, {}
    named, chance = number(e["named"]), number(e["random"])
    seen = {"markedWindows": whole(e["markedWindows"]), "named": named, "random": chance}
    met = named >= LIMITS["riseRemoved"] and named >= LIMITS["timesRandom"] * chance
    return met and seen["markedWindows"] > 0, seen


def real_capture(e, about):
    if not of_this_model(e, about) or e["release"] != about["release"]:
        return None, {}
    seen = {k: number(e[k]) for k in ("hours", "latencyP95Ms", "peakMemoryMiB", "cpuCores")}
    seen |= {k: whole(e[k]) for k in ("queueLost", "captureLost")}
    met = seen["hours"] >= LIMITS["hours"] and seen["queueLost"] == seen["captureLost"] == 0
    return met and all(
        seen[k] <= LIMITS[k] for k in ("latencyP95Ms", "peakMemoryMiB", "cpuCores")
    ), seen  # fmt: skip


JUDGES = dict.fromkeys(TESTED, tested) | {
    "third_day": third_day, "same_score": same_score, "explanation": explanation,
    "real_capture": real_capture,
}  # fmt: skip


def judge(name, evidence, about):
    """One row. What is not there, is about something else or cannot be read is never "met"."""
    try:
        met, seen = JUDGES[name](evidence, about)
    except (ResearchError, KeyError, TypeError, ValueError):
        met, seen = None, {}
    state = "missing" if met is None else "met" if met else "failed"
    return {"id": name, "state": state, "measured": seen}


# --------------------------------------------------------------------------------- the permission
class Grant:
    """One permission. It is handed to each session that begins while it lasts."""

    def __init__(self, *, measuring, raw, pin, until, deadline, now, clock):
        self.measuring, self.raw, self.pin = measuring, raw, pin
        self.until, self.deadline, self.now, self.clock = until, deadline, now, clock
        self.sessions = []  # what each ended session cost and lost, while measuring

    def left(self):
        """Seconds. Two clocks, and the earlier one counts: setting the clock back gains nothing."""
        return min(self.deadline - self.clock(), (self.until - self.now()).total_seconds())

    def over(self):
        return self.left() <= 0


def summed(sessions):
    """Only a session that ended by itself, and whose driver said what it lost, adds time. What
    went wrong counts from every session."""
    good = [s for s in sessions if s["finished"] and s["captureLost"] is not None]
    timed = [s["latencyP95Ms"] for s in good if s["latencyP95Ms"] is not None]
    cost = {k: [s[k] for s in good if s[k] is not None] for k in ("peakMemoryMiB", "cpuCores")}
    return {
        "sessions": len(sessions), "hours": round(sum(s["hours"] for s in good), 4),
        "queueLost": sum(s["queueLost"] for s in sessions),
        "captureLost": sum(s["captureLost"] or 0 for s in sessions),
        "latencyP95Ms": max(timed) if len(timed) == len(good) > 0 else None,
        **{k: max(v) if len(v) == len(good) > 0 else None for k, v in cost.items()},
    }  # fmt: skip


def read_json(path, code):
    try:
        with path.open("rb") as stream:
            raw = stream.read(MAX_RECORD + 1)
        value = json.loads(raw)
    except (OSError, ValueError, RecursionError) as exc:
        raise ResearchError(code) from exc
    need(len(raw) <= MAX_RECORD and type(value) is dict, code)
    return value


class Research:
    """What the page shows about the permission, and the two actions. ``shadow`` runs the model."""

    def __init__(self, folder, shadow, *, release, computer=this_computer,
                 now=lambda: datetime.now(UTC), clock=time.monotonic):  # fmt: skip
        self.folder, self.shadow, self.release = Path(folder), shadow, release
        self.computer, self.now, self.clock = computer, now, clock
        self.lock = threading.RLock()
        self.grant = None  # the permission that this object opened and has not yet seen end
        self.ended_by = self.measurement = None
        self.unheard = []  # ends that the audit log has not been told of yet
        self.code, self.kept = code_digest(), (None, None)

    # ------------------------------------------------------------------ the record on the disk
    def record(self):
        """The record and the model's digest, or a code. Read again only when a file changed."""
        need((self.folder / RECORD).is_file(), "no_candidate")
        try:
            stats = [(self.folder / n).stat() for n in (RECORD, MODEL)]
        except OSError as exc:
            raise ResearchError("model_file_missing") from exc
        mark = [(s.st_mtime_ns, s.st_size) for s in stats]
        if self.kept[0] != mark:
            told = read_json(self.folder / RECORD, "record_invalid")
            need(stats[1].st_size <= models.MAX_MODEL_BYTES, "model_too_large")
            self.kept = mark, (told, self.fault(told))
        told, fault = self.kept[1]
        try:
            need(told["schema"] == CHECKS_SCHEMA and type(told["checks"]) is dict, "record_invalid")
            model = told["model"]
            need(all(type(model[k]) is str for k in ("id", "version", "task", "sha256", "family")),
                 "record_invalid")  # fmt: skip
            last = datetime.fromisoformat(told["notAfter"])
            need(last.tzinfo is not None, "record_invalid")
            need(told["computer"] == self.computer(), "other_computer")
        except (KeyError, TypeError, ValueError, OSError) as exc:
            if isinstance(exc, ResearchError):
                raise
            raise ResearchError("record_invalid") from exc
        if self.now() >= last:
            self.forget()
            raise ResearchError("model_expired")
        need(fault is None, fault)
        return told, min(last, LAST_MOMENT)

    def fault(self, told):
        """The fourth check: digest, input contract, form and the model's own first question."""
        try:
            self.opened(told["model"])
        except (ResearchError, models.ShadowModelError) as exc:
            return str(exc)
        except (KeyError, TypeError, OSError):
            return "record_invalid"
        return None

    def forget(self):
        """The right to keep what was learned from the user's days ends with those days."""
        for name in (MODEL, MEASURED, RECORD):
            with contextlib.suppress(OSError):
                (self.folder / name).unlink(missing_ok=True)
        self.kept = None, None

    def rows(self, told):
        about = {"release": self.release, "codeSha256": self.code,
                 "modelSha256": told["model"]["sha256"]}  # fmt: skip
        found = dict(told["checks"])
        found.pop("real_capture", None)  # only this program measures it
        with contextlib.suppress(ResearchError):
            found["real_capture"] = read_json(self.folder / MEASURED, "record_invalid")
        out = [judge(n, found.get(n), about) for n in CHECKS if n != "model_file"]
        out.insert(CHECKS.index("model_file"), {"id": "model_file", "state": "met", "measured": {}})
        return out

    # ------------------------------------------------------------------ the page
    def standing(self):
        """(record, last moment, rows, what may be opened, why not)."""
        blank = [{"id": n, "state": "missing", "measured": {}} for n in CHECKS]
        try:
            told, last = self.record()
        except ResearchError as exc:
            return None, None, blank, None, str(exc)
        rows = self.rows(told)
        open_ = [r["id"] for r in rows if r["state"] != "met"]
        if (last - self.now()).total_seconds() < SHORTEST:
            return told, last, rows, None, "period_over"
        may = "show" if not open_ else "measure" if open_ == ["real_capture"] else None
        why = None if may else "check_failed" if any(r["state"] == "failed" for r in rows) \
            else "checks_missing"  # fmt: skip
        return told, last, rows, may, why

    def state(self):
        self.tick_quietly()
        with self.lock:
            told, last, rows, may, why = self.standing()
            grant = self.grant
            live = grant is not None and not grant.over()
            return {
                "schema": SCHEMA, "accepted": False,
                "state": ("measuring" if grant.measuring else "open") if live else "closed",
                "may": may, "reason": why,
                "model": None if told is None else {
                    "family": told["model"]["family"], "mark": told["model"]["sha256"][:12],
                    "until": last.isoformat()},
                "checks": rows, "minutes": list(MINUTES), "measureMinutes": MEASURE_MINUTES,
                "until": grant.until.isoformat() if live else None,
                "secondsLeft": max(0, int(grant.left())) if live else None,
                "endedBy": None if live else self.ended_by,
                "measurement": summed(grant.sessions) if live and grant.measuring
                else self.measurement,
            }  # fmt: skip

    # ------------------------------------------------------------------ the two actions
    def start(self, body, token):
        """``{"purpose": "show" | "measure", "minutes": n, "model": mark, "acknowledged": true}``.
        Starts no capture. The model works from the next monitoring session on."""
        if type(body) is not dict or set(body) != {"purpose", "minutes", "model", "acknowledged"}:
            return 422, {"error": "invalid_input"}
        if body["purpose"] not in ("show", "measure"):
            return 422, {"error": "invalid_input"}
        if body["acknowledged"] is not True:
            return 422, {"error": "acknowledgement_required"}
        measuring = body["purpose"] == "measure"
        minutes, choice = body["minutes"], (MEASURE_MINUTES,) if measuring else MINUTES
        if type(minutes) is not int or minutes not in choice:
            return 422, {"error": "invalid_input"}
        self.tick_quietly()
        with self.lock:
            if self.grant is not None:
                return 409, {"error": "research_open"}
            told, last, _, may, why = self.standing()
            if may != body["purpose"]:
                return 409, {"error": "research_not_ready", "reason": why or "checks_missing"}
            if body["model"] != told["model"]["sha256"][:12]:
                return 409, {"error": "research_not_ready", "reason": "model_changed"}
            until = min(self.now() + timedelta(minutes=minutes), last)
            try:
                raw = self.opened(told["model"])
            except (ResearchError, models.ShadowModelError) as exc:
                return 409, {"error": "research_not_ready", "reason": str(exc)}
            pin = {k: told["model"][k] for k in ("id", "version", "task", "sha256")}
            pin |= {"role": "shadow", "approval": "research, by the user, until notAfter",
                    "notAfter": until.isoformat()}  # fmt: skip
            end = self.clock() + (until - self.now()).total_seconds()
            grant = Grant(measuring=measuring, raw=raw, pin=pin, until=until, deadline=end,
                          now=self.now, clock=self.clock)  # fmt: skip
            self.shadow.open_research(token, grant)
            self.grant, self.ended_by, self.measurement = grant, None, None
        return 200, {"state": "measuring" if measuring else "open", "until": until.isoformat()}

    def opened(self, model):
        """The bytes that will run, checked once more as a whole: a file could have changed since
        the page was drawn."""
        with (self.folder / MODEL).open("rb") as stream:
            raw = stream.read(models.MAX_MODEL_BYTES + 1)
        need(hashlib.sha256(raw).hexdigest() == model["sha256"], "model_digest_mismatch")
        # Trained on the user's own ordinary days. A model that learned attacks is not one of these.
        need(model["task"] == deviation.TASK, "model_task_mismatch")
        try:
            schema = json.loads(raw)["featureSchemaSha256"]
        except (KeyError, TypeError, ValueError, RecursionError) as exc:
            raise ResearchError("model_format_invalid") from exc
        pin = {k: model[k] for k in ("id", "version", "task", "sha256")}
        table = models.admit(raw, pin | {"role": "shadow", "approval": "research"},
                             schema_sha256=schema, features=()).table  # fmt: skip
        need(table.family == model["family"], "model_task_mismatch")
        return raw

    def stop(self):
        self.shadow.close_research("switched_off")
        self.tick_quietly()
        return 200, {"state": "closed"}

    # ------------------------------------------------------------------ the end
    def tick(self):
        """Once a second, and before every answer. Returns why the permission ended, once."""
        with self.lock:
            grant = self.grant
            if grant is None:
                return None
            self.shadow.collect_research()
            enough = grant.measuring and summed(grant.sessions)["hours"] >= LIMITS["hours"]
            if enough:
                self.shadow.close_research("measured")
            elif grant.over():
                self.shadow.close_research("time_ended")
            if self.shadow.grant is grant:
                return None
            self.grant, self.ended_by = None, self.shadow.closed_by
            if grant.measuring:
                self.measurement = summed(grant.sessions)
                if enough:
                    self.write(grant)
            return self.ended_by

    def tick_quietly(self):
        """An answer to the page must not swallow the end that the audit log has to hear of."""
        why = self.tick()
        if why is not None:
            self.unheard.append(why)

    def ended(self):
        """Every end since the last call, for the audit log."""
        self.tick_quietly()
        with self.lock:
            out, self.unheard = self.unheard, []
        return out

    def write(self, grant):
        """The seventh check's numbers, good or bad, and how many times it was tried."""
        before = 0
        with contextlib.suppress(ResearchError, KeyError, TypeError):
            before = int(read_json(self.folder / MEASURED, "record_invalid")["attempt"])
        told = summed(grant.sessions) | {
            "modelSha256": grant.pin["sha256"], "codeSha256": self.code, "release": self.release,
            "attempt": before + 1, "at": self.now().isoformat(),
        }  # fmt: skip
        part = self.folder / (MEASURED + ".part")
        with contextlib.suppress(OSError):
            part.write_text(json.dumps(told, indent=1) + "\n", encoding="utf-8")
            os.replace(part, self.folder / MEASURED)
