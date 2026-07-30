#!/usr/bin/env python3
"""Cross-platform, read-only delivery audit for project repositories."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Iterable
from urllib.parse import urlsplit, urlunsplit


SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
}
ARCHIVE_DIRS = {"archive", "archives", "legacy", "legacy_docs", "deprecated"}
VENDOR_DIRS = {"vendor", "third_party", "external"}
TEMP_NAMES = {
    "old",
    "tmp",
    "temp",
    "backup",
    "draft",
    "unused",
    "debug",
}
TEXT_SUFFIXES = {
    ".md",
    ".txt",
    ".py",
    ".r",
    ".m",
    ".jl",
    ".sh",
    ".bash",
    ".ps1",
    ".bat",
    ".cmd",
    ".yaml",
    ".yml",
    ".toml",
    ".json",
    ".ini",
    ".cfg",
    ".env",
    ".xml",
    ".tex",
    ".csv",
    ".tsv",
}
ENVIRONMENT_NAMES = {
    "requirements.txt",
    "environment.yml",
    "environment.yaml",
    "pyproject.toml",
    "poetry.lock",
    "uv.lock",
    "renv.lock",
    "description",
    "packrat.lock",
    "dockerfile",
}
SECRET_FILE_PATTERNS = (
    re.compile(r"(^|/)\.env$", re.IGNORECASE),
    re.compile(r"(^|/)(token|credentials?)\.json$", re.IGNORECASE),
    re.compile(r"\.(pem|p12|pfx|key)$", re.IGNORECASE),
    re.compile(r"(^|/)(id_rsa|id_ed25519)$", re.IGNORECASE),
)
SECRET_CONTENT_PATTERNS = (
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("GitHub token", re.compile(r"\b(?:ghp|github_pat)_[A-Za-z0-9_]{20,}\b")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
)
ABSOLUTE_PATH_PATTERNS = (
    re.compile(r"(?<![A-Za-z0-9_])/Users/[^/\s]+/"),
    re.compile(r"(?<![A-Za-z0-9_])/home/[^/\s]+/"),
    re.compile(r"(?i)\b[A-Z]:\\Users\\[^\\\s]+\\"),
    re.compile(r"(?i)\b[A-Z]:\\(?:work|project|projects)\\"),
)


@dataclass(frozen=True)
class Finding:
    severity: str
    category: str
    path: str
    line: int | None
    message: str


def relative_posix(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def iter_files(root: Path) -> Iterable[Path]:
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file():
            yield path


def read_text(path: Path) -> tuple[str | None, str | None]:
    if path.stat().st_size > 4 * 1024 * 1024:
        return None, None
    data = path.read_bytes()
    for encoding in ("utf-8", "utf-8-sig"):
        try:
            return data.decode(encoding), None
        except UnicodeDecodeError:
            pass
    if b"\x00" in data[:4096]:
        return None, None
    return data.decode("utf-8", errors="replace"), "not valid UTF-8"


def is_formal_markdown(rel: str, scan_all: bool) -> bool:
    lower = rel.lower()
    parts = set(Path(rel).parts)
    if Path(rel).suffix.lower() != ".md":
        return False
    if parts & ARCHIVE_DIRS or parts & VENDOR_DIRS:
        return False
    if scan_all:
        return True
    name = Path(rel).name.lower()
    return (
        name == "readme.md"
        or lower.startswith("docs/")
        or any(token in name for token in ("report", "reproduction", "delivery", "result"))
    )


def git_output(root: Path, *args: str) -> tuple[int, str]:
    try:
        completed = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        return 127, str(exc)
    return completed.returncode, completed.stdout.strip() or completed.stderr.strip()


def sanitize_remote(remote: str) -> str | None:
    value = remote.strip()
    if not value or value.startswith("fatal:"):
        return None
    if "://" in value:
        parsed = urlsplit(value)
        if not parsed.hostname:
            return "remote omitted"
        host = parsed.hostname
        if parsed.port:
            host += f":{parsed.port}"
        return urlunsplit((parsed.scheme, host, parsed.path, "", ""))
    if re.match(r"^[^@\s]+@[^:\s]+:.+$", value):
        return value.split("@", 1)[1]
    if Path(value).is_absolute() or re.match(r"^[A-Za-z]:[\\/]", value):
        return "local remote omitted"
    return value


def audit(root: Path, large_file_mib: float, scan_all_markdown: bool) -> dict[str, object]:
    findings: list[Finding] = []
    inventory = {
        "files": 0,
        "bytes": 0,
        "markdown": [],
        "environment_files": [],
        "large_files": [],
    }

    for path in iter_files(root):
        rel = relative_posix(path, root)
        size = path.stat().st_size
        inventory["files"] += 1
        inventory["bytes"] += size
        if path.suffix.lower() == ".md":
            inventory["markdown"].append(rel)
        if path.name.lower() in ENVIRONMENT_NAMES:
            inventory["environment_files"].append(rel)
        if size >= large_file_mib * 1024 * 1024:
            inventory["large_files"].append({"path": rel, "bytes": size})
            findings.append(
                Finding("P1", "large-file", rel, None, f"file is {size / 1024**2:.1f} MiB")
            )

        normalized = "/" + rel
        if any(pattern.search(normalized) for pattern in SECRET_FILE_PATTERNS):
            if not rel.lower().endswith((".env.example", ".env.template")):
                findings.append(
                    Finding("P0", "secret-file", rel, None, "potential secret-bearing file")
                )

        if path.suffix.lower() not in TEXT_SUFFIXES and path.name.lower() not in ENVIRONMENT_NAMES:
            continue
        text, encoding_issue = read_text(path)
        if text is None:
            continue
        if encoding_issue:
            findings.append(Finding("P1", "encoding", rel, None, encoding_issue))

        formal_markdown = is_formal_markdown(rel, scan_all_markdown)
        for line_number, line in enumerate(text.splitlines(), start=1):
            if formal_markdown and "客户" in line:
                findings.append(
                    Finding(
                        "P1",
                        "internal-wording",
                        rel,
                        line_number,
                        "formal first-party documentation contains internal wording",
                    )
                )

            scanner_definition = rel == "scripts/audit_repo.py" and "re.compile" in line
            if not scanner_definition and any(pattern.search(line) for pattern in ABSOLUTE_PATH_PATTERNS):
                findings.append(
                    Finding(
                        "P0" if formal_markdown else "P1",
                        "personal-path",
                        rel,
                        line_number,
                        "personal or machine-specific absolute path",
                    )
                )

            if rel != "scripts/audit_repo.py":
                for label, pattern in SECRET_CONTENT_PATTERNS:
                    if pattern.search(line):
                        findings.append(
                            Finding("P0", "secret-content", rel, line_number, f"potential {label}")
                        )

    for directory in root.rglob("*"):
        if not directory.is_dir():
            continue
        rel_parts = directory.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        name = directory.name.lower()
        if name in TEMP_NAMES or name.endswith(("_old", "_bak", "-old", "-backup")):
            findings.append(
                Finding("P2", "candidate-cleanup", relative_posix(directory, root), None, "review before retaining, archiving, or removing")
            )

    git_code, git_root = git_output(root, "rev-parse", "--show-toplevel")
    git_info: dict[str, object] = {"is_repository": git_code == 0}
    if git_code == 0:
        _, branch = git_output(root, "branch", "--show-current")
        _, commit = git_output(root, "rev-parse", "HEAD")
        _, status = git_output(root, "status", "--short")
        _, remote = git_output(root, "remote", "get-url", "origin")
        git_info.update(
            {
                "repository_root_name": Path(git_root).name,
                "branch": branch,
                "commit": commit,
                "dirty": bool(status),
                "status": status.splitlines() if status else [],
                "origin": sanitize_remote(remote),
            }
        )
    else:
        findings.append(Finding("P1", "provenance", ".", None, "not a Git repository"))

    is_skill_bundle = (root / "SKILL.md").is_file()
    if not inventory["environment_files"] and not is_skill_bundle:
        findings.append(Finding("P1", "environment", ".", None, "no recognized environment description"))

    counts = {severity: 0 for severity in ("P0", "P1", "P2")}
    for finding in findings:
        counts[finding.severity] += 1
    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "repository_root_name": root.name,
        "git": git_info,
        "inventory": inventory,
        "counts": counts,
        "findings": [asdict(item) for item in findings],
    }


def render_markdown(report: dict[str, object]) -> str:
    counts = report["counts"]
    inventory = report["inventory"]
    lines = [
        "# Delivery audit",
        "",
        f"- Files: {inventory['files']}",
        f"- Bytes: {inventory['bytes']}",
        f"- Findings: P0={counts['P0']}, P1={counts['P1']}, P2={counts['P2']}",
        "",
        "| Severity | Category | Location | Finding |",
        "| --- | --- | --- | --- |",
    ]
    for item in report["findings"]:
        location = item["path"]
        if item["line"] is not None:
            location += f":{item['line']}"
        message = str(item["message"]).replace("|", "\\|")
        lines.append(f"| {item['severity']} | {item['category']} | `{location}` | {message} |")
    if not report["findings"]:
        lines.append("| — | — | — | No findings |")
    return "\n".join(lines) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--large-file-mib", type=float, default=50.0)
    parser.add_argument("--scan-all-markdown", action="store_true")
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--markdown-output", type=Path)
    parser.add_argument("--fail-on", choices=("none", "P0", "P1"), default="none")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    root = args.repo.expanduser().resolve()
    if not root.is_dir():
        print(f"[FAIL] repository directory does not exist: {root}", file=sys.stderr)
        return 2
    report = audit(root, args.large_file_mib, args.scan_all_markdown)
    if args.json_output:
        args.json_output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.markdown_output:
        args.markdown_output.write_text(render_markdown(report), encoding="utf-8")
    counts = report["counts"]
    print(f"Audit complete: P0={counts['P0']} P1={counts['P1']} P2={counts['P2']}")
    if args.fail_on == "P0" and counts["P0"]:
        return 1
    if args.fail_on == "P1" and (counts["P0"] or counts["P1"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
