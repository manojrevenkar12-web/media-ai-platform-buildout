"""The platform decides from estimates and observed orders only; it never sees the world's truth."""

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "mapb"


def imports(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_platform_never_imports_world_or_lab():
    for f in (SRC / "platform").glob("*.py"):
        bad = {m for m in imports(f) if m.startswith(("mapb.world", "mapb.lab"))}
        assert not bad, f"{f.name} imports {bad}"


def test_platform_never_reads_world_config():
    for f in (SRC / "platform").glob("*.py"):
        text = f.read_text()
        assert 'load("world")' not in text and "world.yaml" not in text, f.name


def test_only_world_and_lab_read_world_config():
    for f in SRC.rglob("*.py"):
        if f.parent.name in ("world", "lab"):
            continue
        assert 'load("world")' not in f.read_text(), f


def test_business_settings_live_in_config():
    for f in (SRC / "platform").glob("*.py"):
        text = f.read_text()
        for literal in ("2400000", "0.90", "2.40", "165000"):
            assert literal not in text, f"{f.name} hard-codes {literal}"
