"""Preserve a committed baseline and optional independent live-state captures.

Run from any directory. Output must be a new directory under results/.
Live databases are read through SQLite's backup API, never copied as files.
Database/checkpoint captures are explicitly not a certified organism cut.
"""
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import sqlite3
import subprocess
import sys
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_SUFFIXES = {".json", ".jsonl", ".csv", ".tsv", ".md", ".log", ".txt"}


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def capture(out, *, live_db=None, checkpoint=None):
    out = out.resolve()
    if not out.is_relative_to(ROOT / "results"):
        raise ValueError("baseline output must be under this repository's results/")
    if git("diff", "--name-only") or git("diff", "--cached", "--name-only"):
        raise ValueError("tracked baseline must be clean before capture")
    out.mkdir(parents=True, exist_ok=False)
    manifest = {"version": 1, "created_utc": datetime.now(UTC).isoformat(),
                "revision": git("rev-parse", "HEAD"),
                "working_tree": git("status", "--porcelain=v1"),
                "python": sys.version, "platform": platform.platform(),
                "capture_tool_sha256": sha(Path(__file__)), "dependencies": {},
                "tracked_files": {}, "evidence_files": {}, "errors": [],
                "state_semantics": "Independent captures; NOT a certified whole-organism cut"}
    (out / "capture-tool.py").write_bytes(Path(__file__).read_bytes())
    for package in ("setuptools", "hypothesis", "torch", "numpy", "scipy", "sympy"):
        try:
            manifest["dependencies"][package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            manifest["dependencies"][package] = None
    source_zip = out / "source.zip"
    subprocess.run(["git", "-C", str(ROOT), "archive", "--format=zip",
                    "--output", str(source_zip), manifest["revision"]], check=True)
    manifest["source_zip_sha256"] = sha(source_zip)
    for relative in git("ls-files").splitlines():
        path = ROOT / relative
        manifest["tracked_files"][relative] = {"sha256": sha(path),
                                               "bytes": path.stat().st_size}
    print("Committed source and tracked-file identities saved", flush=True)
    with zipfile.ZipFile(out / "evidence.zip", "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for directory, dirs, names in os.walk(ROOT / "results", onerror=lambda e: manifest["errors"].append(str(e))):
            dirs[:] = [d for d in dirs if not d.startswith("tmp")
                       and not (Path(directory) / d).resolve().is_relative_to(out)]
            for name in sorted(names):
                path = Path(directory) / name
                if path.suffix.lower() not in EVIDENCE_SUFFIXES:
                    continue
                before = path.stat()
                data = path.read_bytes()
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise RuntimeError("evidence changed during capture: " + str(path))
                relative = path.relative_to(ROOT).as_posix()
                archive.writestr(relative, data)
                manifest["evidence_files"][relative] = {
                    "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    manifest["evidence_zip_sha256"] = sha(out / "evidence.zip")
    manifest["evidence_scope"] = ("Readable report/log/text files under results/, excluding tmp* and this capture; "
                                  "prior DB/model payloads remain in place; optional live DB captured separately")
    print(f"Saved {len(manifest['evidence_files'])} existing evidence files", flush=True)
    if checkpoint is not None:
        data = checkpoint.read_bytes()
        checkpoint_copy = out / "checkpoint.json"
        checkpoint_copy.write_bytes(data)
        parsed = json.loads(data)
        manifest["checkpoint"] = {"source": str(checkpoint.resolve()),
                                  "sha256": sha(checkpoint_copy), "cycle": parsed.get("cycle")}
    if live_db is not None:
        started = time.monotonic()
        source_uri = live_db.resolve().as_uri() + "?mode=ro"
        source = sqlite3.connect(source_uri, uri=True)
        destination = sqlite3.connect(out / "live-backup.db")
        try:
            def progress(status, remaining, total):
                if time.monotonic() - started > 120:
                    raise TimeoutError("live SQLite backup exceeded 120 seconds; partial copy retained")
            source.backup(destination, pages=1024, progress=progress, sleep=0.01)
            check = destination.execute("PRAGMA quick_check").fetchall()
            if check != [("ok",)]:
                raise RuntimeError("copied database quick_check failed: " + repr(check))
            head = destination.execute("SELECT seq,checksum FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            manifest["database"] = {"source": str(live_db.resolve()), "quick_check": "ok",
                                    "journal_head": head, "backup_seconds": time.monotonic() - started}
        finally:
            destination.close()
            source.close()
        manifest["database"]["sha256"] = sha(out / "live-backup.db")
        print("SQLite online backup verified; independent checkpoint remains unpaired", flush=True)
    if manifest["errors"]:
        manifest["coverage"] = "partial; inspect errors"
    else:
        manifest["coverage"] = "complete within stated evidence scope"
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    with zipfile.ZipFile(source_zip) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("source archive failed CRC verification")
    with zipfile.ZipFile(out / "evidence.zip") as archive:
        if archive.testzip() is not None:
            raise RuntimeError("evidence archive failed CRC verification")
    print(json.dumps({"revision": manifest["revision"], "out": str(out),
                      "tracked_files": len(manifest["tracked_files"]),
                      "evidence_files": len(manifest["evidence_files"]),
                      "coverage": manifest["coverage"]}), flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--live-db", type=Path)
    parser.add_argument("--checkpoint", type=Path)
    args = parser.parse_args()
    capture(args.out, live_db=args.live_db, checkpoint=args.checkpoint)


if __name__ == "__main__":
    main()
