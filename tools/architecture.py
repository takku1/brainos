"""Source-derived architecture facts: module inventory, live reachability, imports.

Replaces hand-maintained module counts in STATUS with numbers computed
from the code. Read-only: it parses files with ``ast`` and never imports
or executes them.

    py tools/architecture.py reach          # live reachability from the observatory
    py tools/architecture.py reach --json   # same, machine-readable
    py tools/architecture.py unclassified   # src/demo modules missing from the inventory
    py tools/architecture.py freeze         # rewrite experiments/FROZEN.sha256 (needs a reason)

Import reachability is a lower bound on what the live path *can* load,
not proof that a module executes or is architecturally necessary
(see docs/ARCHITECTURE.md, "Classification").
"""
from __future__ import annotations

import argparse
import ast
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DEMO = ROOT / "demo"
INVENTORY = ROOT / "docs" / "inventory.toml"
LIVE_ENTRY = DEMO / "observatory_server.py"


def _name_for(path: Path, base: Path) -> str:
    parts = list(path.relative_to(base).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def src_modules() -> dict[str, Path]:
    """Every module of the brainos package, by dotted name."""
    return {_name_for(p, SRC): p for p in sorted((SRC / "brainos").rglob("*.py"))
            if "__pycache__" not in p.parts}


def demo_modules() -> dict[str, Path]:
    """Demo modules as the observatory imports them (demo/ is on sys.path)."""
    return {_name_for(p, DEMO): p for p in sorted(DEMO.rglob("*.py"))
            if "__pycache__" not in p.parts and not p.relative_to(DEMO).parts[0].startswith(".")}


def _is_package(path: Path) -> bool:
    return path.name == "__init__.py"


def imported_names(path: Path, module: str) -> set[str]:
    """Absolute dotted names imported anywhere in the file (lazy imports included)."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    package = module if _is_package(path) else module.rpartition(".")[0]
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")
                base = base[:len(base) - (node.level - 1)] if node.level > 1 else base
                prefix = ".".join(p for p in base if p)
                stem = ".".join(p for p in (prefix, node.module or "") if p)
            else:
                stem = node.module or ""
            names.add(stem)
            names.update(f"{stem}.{alias.name}" for alias in node.names if stem)
    return {n for n in names if n}


def _resolve(name: str, known: dict[str, Path]) -> set[str]:
    """Known modules a dotted import name loads, including parent packages."""
    hits = set()
    parts = name.split(".")
    for i in range(1, len(parts) + 1):
        candidate = ".".join(parts[:i])
        if candidate in known:
            hits.add(candidate)
    return hits


def reachability() -> tuple[set[str], set[str]]:
    """(live src modules, live demo modules) reachable from the live entry."""
    srcs, demos = src_modules(), demo_modules()
    seen_src: set[str] = set()
    seen_demo: set[str] = set()
    stack: list[tuple[str, Path]] = [("observatory_server", LIVE_ENTRY)]
    while stack:
        module, path = stack.pop()
        for name in imported_names(path, module):
            for hit in _resolve(name, srcs):
                if hit not in seen_src:
                    seen_src.add(hit)
                    stack.append((hit, srcs[hit]))
            if not name.startswith("brainos"):
                local = name.removeprefix("demo.")
                for hit in _resolve(local, demos):
                    if hit not in seen_demo:
                        seen_demo.add(hit)
                        stack.append((hit, demos[hit]))
    return seen_src, seen_demo


FROZEN_MANIFEST = ROOT / "experiments" / "FROZEN.sha256"
FROZEN_GLOBS = ("src/brainos/experiments/*.py", "experiments/*.json")


def frozen_paths() -> list[Path]:
    """Frozen runners, preregistrations, pins and every rejected-direction fixture."""
    paths = {p for pattern in FROZEN_GLOBS for p in ROOT.glob(pattern)}
    rejected = [m for m, cls in load_inventory()["demo"].items() if cls == "rejected"]
    paths.update(demo_modules()[m] for m in rejected)
    return sorted(paths)


def digest(path: Path) -> str:
    """Line-ending-independent sha256 (core.autocrlf rewrites CRLF on Windows)."""
    import hashlib
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def frozen_digests() -> dict[str, str]:
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in frozen_paths()}


def read_frozen_manifest() -> dict[str, str]:
    entries = {}
    for line in FROZEN_MANIFEST.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            sha, path = line.split(maxsplit=1)
            entries[path] = sha
    return entries


def load_inventory() -> dict:
    with INVENTORY.open("rb") as handle:
        return tomllib.load(handle)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Source-derived architecture facts")
    parser.add_argument("command", choices=("reach", "unclassified", "freeze"))
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    srcs = src_modules()
    if args.command == "reach":
        live, live_demo = reachability()
        report = {
            "entry": str(LIVE_ENTRY.relative_to(ROOT)).replace("\\", "/"),
            "src_total": len(srcs),
            "src_live": sorted(live),
            "src_not_live": sorted(set(srcs) - live),
            "demo_live": sorted(live_demo),
        }
        if args.json:
            print(json.dumps(report, indent=2))
        else:
            print(f"{len(live)} of {len(srcs)} brainos modules reachable from {report['entry']}")
            print(f"{len(live_demo)} demo modules on the live path")
            print("not live:", " ".join(report["src_not_live"]))
        return 0
    if args.command == "freeze":
        lines = ["# Frozen evidence code: sha256 over LF-normalized bytes.",
                 "# Regenerate only for a recorded reason: py tools/architecture.py freeze"]
        lines += [f"{sha}  {path}" for path, sha in frozen_digests().items()]
        FROZEN_MANIFEST.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"froze {len(lines) - 2} files into {FROZEN_MANIFEST.relative_to(ROOT)}")
        return 0
    inventory = load_inventory()
    missing = sorted(set(srcs) - set(inventory["src"]))
    missing += sorted(f"demo:{m}" for m in set(demo_modules()) - set(inventory["demo"]))
    print("\n".join(missing) or "every module is classified")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
