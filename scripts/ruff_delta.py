"""Compare Ruff findings of two source trees without counting moved lines as new ones.

    python scripts/ruff_delta.py <old tree> <new tree> [--json out.json]

A finding is identified by its file, rule, enclosing function or class and the text of its line, so
a shifted line number is not a new finding. Identical findings are counted, not merged. Both trees
are read with the new tree's Ruff configuration and version. Nothing in either tree is changed.
"""

import argparse
import ast
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

Key = tuple[str, str, str, str]


def symbols(source: str) -> list[tuple[int, int, str]]:
    """(first line, last line, dotted name) of every function and class; inner ones come later."""
    found: list[tuple[int, int, str]] = []

    def walk(node: ast.AST, prefix: str) -> None:
        for child in ast.iter_child_nodes(node):
            name = prefix
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                name = f"{prefix}.{child.name}" if prefix else child.name
                found.append((child.lineno, child.end_lineno or child.lineno, name))
            walk(child, name)

    try:
        walk(ast.parse(source), "")
    except SyntaxError:
        return []
    return found


def findings(tree: Path, config: Path) -> Counter[Key]:
    command = [sys.executable, "-m", "ruff", "check", "--no-cache", "--output-format", "json",
               "--config", str(config), "."]  # fmt: skip
    run = subprocess.run(command, cwd=tree, capture_output=True, check=False)  # noqa: S603
    if run.returncode not in (0, 1):
        raise SystemExit(run.stderr.decode("utf-8", "replace"))
    out: Counter[Key] = Counter()
    files: dict[str, tuple[list[str], list[tuple[int, int, str]]]] = {}
    for item in json.loads(run.stdout):
        path = Path(item["filename"])
        name = path.relative_to(tree.resolve()).as_posix()
        if name not in files:
            text = path.read_text(encoding="utf-8")
            files[name] = (text.splitlines(), symbols(text))
        lines, spans = files[name]
        row = item["location"]["row"]
        inside = [s for first, last, s in spans if first <= row <= last]
        line = lines[row - 1].strip() if 0 < row <= len(lines) else ""
        out[(name, item["code"] or "syntax", inside[-1] if inside else "", line)] += 1
    return out


def compare(old: Counter[Key], new: Counter[Key]) -> dict[str, object]:
    added, removed = new - old, old - new
    return {
        "old": old.total(),
        "new": new.total(),
        "added": added.total(),
        "removed": removed.total(),
        "addedByRule": dict(Counter(k[1] for k in added.elements()).most_common()),
        "addedByFile": dict(Counter(k[0] for k in added.elements()).most_common()),
        "findings": [{"file": f, "rule": r, "symbol": s, "line": t, "count": n}
                     for (f, r, s, t), n in sorted(added.items())],
    }  # fmt: skip


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("old", type=Path)
    parser.add_argument("new", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    config = args.new.resolve() / "pyproject.toml"
    result = compare(findings(args.old.resolve(), config), findings(args.new.resolve(), config))
    if args.json:
        text = json.dumps(result, indent=1, ensure_ascii=False) + "\n"
        args.json.write_text(text, encoding="utf-8", newline="\n")
    print(json.dumps({k: v for k, v in result.items() if k != "findings"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
