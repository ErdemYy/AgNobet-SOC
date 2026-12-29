"""docs/v2/EDITIONS_CAPABILITY_TABLE.md names only existing routes, in the right column."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
WINDOWS = (REPO / "deploy/professional-live/server.py").read_text(encoding="utf-8")
SOURCES = sorted((REPO / "apps/api/src/agnobet_api").glob("*.py"))
DOCKER = "\n".join(p.read_text(encoding="utf-8") for p in SOURCES)


def rows():
    text = (REPO / "docs/v2/EDITIONS_CAPABILITY_TABLE.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip("|").split("|")]
        if line.startswith("|") and len(cells) == 3:
            yield cells


def routes(cell):
    return re.findall(r"`(/[a-z/*-]+)`", cell)


def in_docker(route):
    """Routers have a prefix, so the last part must be a route and the first part a prefix."""
    first, _, last = route.strip("/").partition("/")
    whole = f'"/{first}/{last}"' if last else f'"/{first}"'
    return whole in DOCKER or (f"/{first}" in DOCKER and (not last or f'"/{last}"' in DOCKER))


def test_every_route_in_the_table_exists():
    seen = 0
    for _, windows, docker in rows():
        for route in routes(windows):
            assert f'"{route.rstrip("*")}' in WINDOWS, route
            seen += 1
        for route in routes(docker):
            assert in_docker(route), route
            seen += 1
    assert seen == 14


def test_what_the_table_calls_absent_is_absent():
    assert '"/retention' not in WINDOWS
    assert '"/coverage"' not in DOCKER
    assert "text/event-stream" not in DOCKER
    assert "text/event-stream" in WINDOWS
