#!/usr/bin/env python3
"""Build a portable SHA256 delivery manifest without embedding local absolute paths."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess
import sys
from typing import Iterable
from urllib.parse import urlsplit, urlunsplit


SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    "data",
    "datasets",
    "outputs",
    "results",
    "checkpoints",
    "logs",
    "archive",
}
DELIVERY_DIRS = {"src", "scripts", "configs", "docs", "tests", "agents", "references", "assets"}
ROOT_SUFFIXES = {
    ".md",
    ".py",
    ".r",
    ".m",
    ".jl",
    ".sh",
    ".ps1",
    ".bat",
    ".cmd",
    ".yaml",
    ".yml",
    ".toml",
    ".json",
    ".txt",
    ".lock",
}
EVIDENCE_LEVELS = {
    "PASS_STATIC",
    "PASS_SMOKE",
    "PASS_FULL",
    "PASS_ACCEPTED_ARTIFACT",
    "NOT_RUN",
    "BLOCKED",
    "FAIL",
}
GENERATED_NAMES = {
    "delivery-audit.json",
    "delivery-audit.md",
    "delivery-manifest.json",
    "doc-command-check.json",
}


def sha256sum(path: Path, chunk_size: int = 8 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(root: Path, *args: str) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)
    return completed.returncode, completed.stdout.strip() or completed.stderr.strip()


def sanitize_remote(remote: str) -> str:
    value = remote.strip()
    if not value or value.startswith("fatal:"):
        return "not recorded"
    if "://" in value:
        parsed = urlsplit(value)
        if not parsed.hostname:
            return "remote omitted"
        host = parsed.hostname
        if parsed.port:
            host += f":{parsed.port}"
        return urlunsplit((parsed.scheme, host, parsed.path, "", ""))
    if "@" in value and ":" in value.split("@", 1)[1]:
        return value.split("@", 1)[1]
    if Path(value).is_absolute() or re.match(r"^[A-Za-z]:[\\/]", value):
        return "local remote omitted"
    return value


def tracked_files(root: Path) -> list[Path] | None:
    code, output = git(root, "ls-files")
    if code != 0:
        return None
    return [root / line for line in output.splitlines() if line]


def delivery_files(root: Path) -> Iterable[Path]:
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in parts):
            continue
        if path.name.lower() in GENERATED_NAMES:
            continue
        if len(parts) == 1 and (path.suffix.lower() in ROOT_SUFFIXES or path.name == "Dockerfile"):
            yield path
        elif parts[0] in DELIVERY_DIRS:
            yield path


def all_files(root: Path) -> Iterable[Path]:
    for path in root.rglob("*"):
        if path.is_file() and ".git" not in path.relative_to(root).parts:
            yield path


def expand_includes(root: Path, patterns: list[str]) -> Iterable[Path]:
    for pattern in patterns:
        for path in root.glob(pattern):
            if path.is_file():
                yield path


def safe_relative(path: Path, root: Path) -> str:
    resolved = path.expanduser().resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError(f"manifest paths must stay inside repository: {path}") from exc


def file_record(path: Path, root: Path) -> dict[str, object]:
    return {
        "path": safe_relative(path, root),
        "bytes": path.stat().st_size,
        "sha256": sha256sum(path),
    }


def parse_metadata(values: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for value in values:
        if "=" not in value:
            raise ValueError(f"metadata must use key=value: {value}")
        key, item = value.split("=", 1)
        key = key.strip()
        if not key:
            raise ValueError("metadata key cannot be empty")
        result[key] = item.strip()
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--scope", choices=("tracked", "delivery", "all"), default="tracked")
    parser.add_argument("--include", action="append", default=[], help="Additional repository-relative glob")
    parser.add_argument("--artifact", type=Path, action="append", default=[], help="Git-ignored artifact inside repository")
    parser.add_argument("--evidence-level", choices=sorted(EVIDENCE_LEVELS), default="PASS_STATIC")
    parser.add_argument("--metadata", action="append", default=[], help="Additional key=value provenance fact")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    root = args.repo.expanduser().resolve()
    output = args.output.expanduser()
    if not output.is_absolute():
        output = (Path.cwd() / output).resolve()
    if not root.is_dir():
        print(f"[FAIL] repository directory does not exist: {root}", file=sys.stderr)
        return 2
    try:
        if args.scope == "tracked":
            selected = tracked_files(root)
            if selected is None:
                print("[WARN] not a Git repository; falling back to delivery scope")
                selected = list(delivery_files(root))
        elif args.scope == "delivery":
            selected = list(delivery_files(root))
        else:
            selected = list(all_files(root))
        selected.extend(expand_includes(root, args.include))
        output_resolved = output.resolve()
        selected = sorted(
            {path.resolve() for path in selected if path.is_file() and path.resolve() != output_resolved},
            key=lambda path: safe_relative(path, root).lower(),
        )
        artifacts = sorted(
            {path.expanduser().resolve() for path in args.artifact},
            key=lambda path: safe_relative(path, root).lower(),
        )
        missing_artifacts = [path for path in artifacts if not path.is_file()]
        if missing_artifacts:
            raise FileNotFoundError(f"artifact is missing: {missing_artifacts[0]}")
        metadata = parse_metadata(args.metadata)
    except (OSError, ValueError) as exc:
        print(f"[FAIL] {exc}", file=sys.stderr)
        return 2

    git_code, git_root = git(root, "rev-parse", "--show-toplevel")
    source: dict[str, object] = {"is_git_repository": git_code == 0}
    if git_code == 0:
        _, branch = git(root, "branch", "--show-current")
        _, commit = git(root, "rev-parse", "HEAD")
        _, status = git(root, "status", "--short")
        _, origin = git(root, "remote", "get-url", "origin")
        source.update(
            {
                "branch": branch,
                "commit": commit,
                "dirty": bool(status),
                "origin": sanitize_remote(origin),
                "repository_root_name": Path(git_root).name,
            }
        )

    manifest = {
        "schema_version": 2,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "evidence_level": args.evidence_level,
        "source": source,
        "runtime_that_built_manifest": {
            "platform": platform.platform(),
            "python": platform.python_version(),
        },
        "metadata": metadata,
        "files": [file_record(path, root) for path in selected],
        "artifacts": [file_record(path, root) for path in artifacts],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Manifest written: {output} "
        f"({len(manifest['files'])} file(s), {len(manifest['artifacts'])} artifact(s))"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
