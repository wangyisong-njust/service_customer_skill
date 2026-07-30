#!/usr/bin/env python3
"""Verify paths, byte sizes, and SHA256 values in a delivery manifest."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import subprocess
import sys


def sha256sum(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def resolve_member(root: Path, member: str) -> Path:
    pure = PurePosixPath(member)
    if pure.is_absolute() or ".." in pure.parts:
        raise ValueError(f"unsafe manifest path: {member}")
    resolved = (root / Path(*pure.parts)).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError(f"manifest path escapes repository: {member}") from exc
    return resolved


def tracked_paths(root: Path) -> set[str] | None:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), "ls-files"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if completed.returncode != 0:
        return None
    return {line.strip().replace("\\", "/") for line in completed.stdout.splitlines() if line.strip()}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--check-tracked", action="store_true", help="Fail when tracked files are absent from manifest")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    root = args.repo.expanduser().resolve()
    manifest_path = args.manifest.expanduser().resolve()
    if not root.is_dir() or not manifest_path.is_file():
        print("[FAIL] repository or manifest path is missing", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"[FAIL] cannot read manifest: {exc}", file=sys.stderr)
        return 2
    if manifest.get("schema_version") != 2:
        print(f"[FAIL] unsupported schema_version: {manifest.get('schema_version')}")
        return 2

    errors: list[str] = []
    declared: set[str] = set()
    for section in ("files", "artifacts"):
        entries = manifest.get(section)
        if not isinstance(entries, list):
            errors.append(f"{section} must be a list")
            continue
        for entry in entries:
            try:
                member = str(entry["path"])
                expected_bytes = int(entry["bytes"])
                expected_sha = str(entry["sha256"]).lower()
                path = resolve_member(root, member)
            except (KeyError, TypeError, ValueError) as exc:
                errors.append(f"invalid {section} entry: {exc}")
                continue
            if member in declared:
                errors.append(f"duplicate path: {member}")
                continue
            declared.add(member)
            if not path.is_file():
                errors.append(f"missing: {member}")
                continue
            actual_bytes = path.stat().st_size
            if actual_bytes != expected_bytes:
                errors.append(f"size mismatch: {member} expected={expected_bytes} actual={actual_bytes}")
                continue
            actual_sha = sha256sum(path)
            if actual_sha != expected_sha:
                errors.append(f"SHA256 mismatch: {member}")

    if args.check_tracked:
        tracked = tracked_paths(root)
        if tracked is None:
            errors.append("cannot enumerate tracked files")
        else:
            manifest_rel = None
            try:
                manifest_rel = manifest_path.relative_to(root).as_posix()
            except ValueError:
                pass
            if manifest_rel:
                tracked.discard(manifest_rel)
            for path in sorted(tracked - declared):
                errors.append(f"tracked file absent from manifest: {path}")

    for error in errors:
        print(f"[FAIL] {error}")
    if errors:
        print(f"Manifest verification: FAIL ({len(errors)} error(s))")
        return 1
    print(f"Manifest verification: PASS ({len(declared)} path(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
