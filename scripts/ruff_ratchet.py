"""No new Ruff debt: compare the whole tree with the committed baseline.

    python scripts/ruff_ratchet.py           fails if a file has more findings of a rule than before
    python scripts/ruff_ratchet.py --update  writes the baseline; only ever lower it

``apps`` and ``packages`` are held to zero by CI. The older Windows, sensor, script code has known
findings (mostly long lines and asserts in tests). They are listed by file and rule, no rule is
switched off, and any new one fails. Files that ``ruff format`` would change count as rule FORMAT.
One exception: an ``assert`` in a ``test_*.py`` file is counted but does not fail, because that is
how a pytest test checks something (pyproject.toml says the same for the ``tests`` folders).
"""

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = Path(__file__).with_name("ruff_baseline.json")
Counts = dict[str, dict[str, int]]


def ruff(*arguments: str) -> str:
    command = [sys.executable, "-m", "ruff", *arguments, "."]
    run = subprocess.run(command, cwd=ROOT, capture_output=True, check=False)  # noqa: S603
    if run.returncode not in (0, 1):
        raise SystemExit(run.stderr.decode("utf-8", "replace"))
    return run.stdout.decode("utf-8", "replace")


def measure() -> Counts:
    found: dict[str, Counter[str]] = {}
    for item in json.loads(ruff("check", "--no-cache", "--output-format", "json")):
        name = Path(item["filename"]).relative_to(ROOT).as_posix()
        found.setdefault(name, Counter())[item["code"] or "syntax"] += 1
    for line in ruff("format", "--no-cache", "--check", "--output-format", "concise").splitlines():
        if m := re.match(r"(.+?\.pyi?):\d+:\d+: ", line):
            name = Path(m[1]).as_posix()
            found.setdefault(name, Counter())["FORMAT"] = 1
    return {f: dict(sorted(c.items())) for f, c in sorted(found.items())}


def worse(old: Counts, new: Counts) -> list[str]:
    return [
        f"{file}: {rule} {old.get(file, {}).get(rule, 0)} -> {n}"
        for file, rules in new.items()
        for rule, n in rules.items()
        if n > old.get(file, {}).get(rule, 0)
        and not (rule == "S101" and Path(file).name.startswith("test_"))
    ]


def total(counts: Counts) -> int:
    return sum(n for rules in counts.values() for n in rules.values())


def main(arguments: list[str]) -> int:
    now = measure()
    if arguments == ["--update"]:
        BASELINE.write_text(json.dumps(now, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(f"baseline: {total(now)} findings in {len(now)} files")
        return 0
    before: Counts = json.loads(BASELINE.read_text(encoding="utf-8"))
    problems = worse(before, now)
    print(f"known {total(before)}, now {total(now)}, new {len(problems)}", *problems, sep="\n")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
