#!/usr/bin/env python3
"""Validate Markdown shell blocks and optionally execute explicitly tagged commands."""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
from typing import Iterable


SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__"}
NON_FORMAL_DIRS = {
    "archive",
    "archives",
    "legacy",
    "data",
    "datasets",
    "vendor",
    "third_party",
    "external",
    "references",
}
SHELL_LANGS = {
    "bash",
    "sh",
    "shell",
    "zsh",
    "powershell",
    "ps1",
    "cmd",
    "bat",
    "console",
}
PYTHON_NAMES = {"python", "python3", "python.exe", "py"}
EXECUTABLE_ALLOWLIST = PYTHON_NAMES | {"rscript"}
DENIED_EXECUTION_TOKENS = {
    "install",
    "uninstall",
    "download",
    "delete",
    "remove-item",
    "rm",
    "rmdir",
    "del",
    "curl",
    "wget",
    "invoke-webrequest",
    "ssh",
    "scp",
    "sftp",
    "push",
    "publish",
    "train",
}
DANGEROUS_NAME_FRAGMENTS = {
    "train",
    "download",
    "prepare",
    "publish",
    "deploy",
    "delete",
    "remove",
    "upload",
}


@dataclass(frozen=True)
class CodeBlock:
    path: str
    line: int
    language: str
    content: str
    tagged: bool


@dataclass(frozen=True)
class Problem:
    severity: str
    path: str
    line: int
    message: str


def markdown_files(root: Path, all_markdown: bool) -> Iterable[Path]:
    for path in root.rglob("*.md"):
        parts = path.relative_to(root).parts
        if any(part in SKIP_DIRS for part in parts):
            continue
        if not all_markdown:
            if any(part.lower() in NON_FORMAL_DIRS for part in parts[:-1]):
                continue
            name = path.name.lower()
            formal = (
                len(parts) == 1
                and (
                    name in {"readme.md", "skill.md"}
                    or any(token in name for token in ("report", "reproduction", "delivery", "result"))
                )
            ) or parts[0].lower() == "docs"
            if not formal:
                continue
        if path.is_file():
            yield path


def extract_blocks(path: Path, root: Path) -> tuple[list[CodeBlock], list[Problem]]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    rel = path.relative_to(root).as_posix()
    blocks: list[CodeBlock] = []
    problems: list[Problem] = []
    index = 0
    pending_tag = False
    while index < len(lines):
        stripped = lines[index].strip()
        if stripped == "<!-- delivery-check: run -->":
            pending_tag = True
            index += 1
            continue
        match = re.match(r"^\s*(```+|~~~+)\s*([A-Za-z0-9_-]*)\s*$", lines[index])
        if not match:
            if stripped:
                pending_tag = False
            index += 1
            continue
        fence = match.group(1)
        language = match.group(2).lower()
        start = index + 1
        body: list[str] = []
        index += 1
        while index < len(lines) and not re.match(
            rf"^\s*{re.escape(fence[0])}{{{len(fence)},}}\s*$", lines[index]
        ):
            body.append(lines[index])
            index += 1
        if index >= len(lines):
            problems.append(Problem("ERROR", rel, start, "unclosed fenced code block"))
            break
        if language in SHELL_LANGS:
            blocks.append(CodeBlock(rel, start + 1, language, "\n".join(body), pending_tag))
        pending_tag = False
        index += 1
    return blocks, problems


def logical_commands(block: CodeBlock) -> list[tuple[int, str]]:
    commands: list[tuple[int, str]] = []
    buffer = ""
    start_line = block.line
    continuation = "`" if block.language in {"powershell", "ps1"} else "\\"
    for offset, raw in enumerate(block.content.splitlines()):
        line_number = block.line + offset
        stripped = raw.strip()
        if not stripped or stripped.startswith(("#", "REM ", "::")):
            continue
        if stripped.startswith("PS> "):
            stripped = stripped[4:]
        elif stripped.startswith("$ "):
            stripped = stripped[2:]
        if not buffer:
            start_line = line_number
        if stripped.endswith(continuation):
            buffer += stripped[: -len(continuation)].rstrip() + " "
            continue
        buffer += stripped
        commands.append((start_line, buffer.strip()))
        buffer = ""
    if buffer:
        commands.append((start_line, buffer.strip()))
    return commands


def split_command(command: str, powershell: bool) -> list[str]:
    try:
        return shlex.split(command, posix=not powershell)
    except ValueError:
        return []


def clean_token(token: str) -> str:
    return token.strip("'\"").replace("\\", "/")


def contains_placeholder(command: str) -> bool:
    return bool(re.search(r"<[^>]+>|\$\{[^}]+\}|\{\{[^}]+\}\}", command))


def validate_block(block: CodeBlock, root: Path) -> list[Problem]:
    problems: list[Problem] = []
    is_powershell = block.language in {"powershell", "ps1"}
    for offset, line in enumerate(block.content.splitlines()):
        line_number = block.line + offset
        if re.search(r"\s\+\s+--[A-Za-z0-9]", line):
            problems.append(
                Problem("ERROR", block.path, line_number, "broken '+ --arg' command continuation")
            )
        if re.search(r"(?i)\.{1,2}venv(?:scripts|bin)(?:activate|activate\.ps1)", line.replace(" ", "")):
            problems.append(
                Problem("ERROR", block.path, line_number, "virtualenv activation path is missing separators")
            )
        if is_powershell and line.rstrip().endswith("\\"):
            problems.append(
                Problem("ERROR", block.path, line_number, "PowerShell continuation must use a backtick, not backslash")
            )
        if not is_powershell and line.rstrip().endswith("`"):
            problems.append(
                Problem("ERROR", block.path, line_number, "POSIX shell continuation must use backslash, not backtick")
            )

    for line_number, command in logical_commands(block):
        tokens = split_command(command, is_powershell)
        if not tokens:
            problems.append(Problem("ERROR", block.path, line_number, "command cannot be parsed"))
            continue
        executable = Path(clean_token(tokens[0])).name.lower()
        if executable not in PYTHON_NAMES:
            continue
        cursor = 1
        if executable == "py" and cursor < len(tokens) and re.fullmatch(r"-\d(?:\.\d+)?", clean_token(tokens[cursor])):
            cursor += 1
        while cursor < len(tokens) and clean_token(tokens[cursor]) in {"-u", "-B", "-E", "-s", "-S"}:
            cursor += 1
        if cursor >= len(tokens) or clean_token(tokens[cursor]) in {"-c", "-m", "-"}:
            continue
        script = clean_token(tokens[cursor])
        if not script.lower().endswith((".py", ".pyw")) or contains_placeholder(script):
            continue
        script_path = (root / script).resolve()
        try:
            script_path.relative_to(root)
        except ValueError:
            problems.append(Problem("ERROR", block.path, line_number, "Python script resolves outside repository"))
            continue
        if not script_path.is_file():
            problems.append(
                Problem("ERROR", block.path, line_number, f"referenced Python script is missing: {script}")
            )
    return problems


def execute_tagged(block: CodeBlock, root: Path, timeout: float) -> list[Problem]:
    if not block.tagged:
        return []
    problems: list[Problem] = []
    is_powershell = block.language in {"powershell", "ps1"}
    for line_number, command in logical_commands(block):
        if contains_placeholder(command):
            problems.append(Problem("ERROR", block.path, line_number, "tagged command contains placeholders"))
            continue
        tokens = split_command(command, is_powershell)
        if not tokens:
            continue
        executable = Path(clean_token(tokens[0])).name.lower()
        lowered = {clean_token(token).lower() for token in tokens}
        dangerous_name = any(
            fragment in Path(token).name.lower()
            for token in lowered
            for fragment in DANGEROUS_NAME_FRAGMENTS
        )
        if executable not in EXECUTABLE_ALLOWLIST or lowered & DENIED_EXECUTION_TOKENS or dangerous_name:
            problems.append(
                Problem("ERROR", block.path, line_number, "tagged command is outside the safe execution allowlist")
            )
            continue
        argv = [clean_token(token) for token in tokens]
        if executable in PYTHON_NAMES:
            argv[0] = sys.executable
            if executable == "py" and len(argv) > 1 and re.fullmatch(r"-\d(?:\.\d+)?", argv[1]):
                argv.pop(1)
        try:
            completed = subprocess.run(
                argv,
                cwd=root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            problems.append(Problem("ERROR", block.path, line_number, f"tagged command failed to start: {exc}"))
            continue
        if completed.returncode != 0:
            problems.append(
                Problem("ERROR", block.path, line_number, f"tagged command exited with {completed.returncode}")
            )
    return problems


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--all-markdown", action="store_true", help="Also scan archive, vendor, data, and reference Markdown")
    parser.add_argument("--execute-tagged", action="store_true")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--json-output", type=Path)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    root = args.repo.expanduser().resolve()
    if not root.is_dir():
        print(f"[FAIL] repository directory does not exist: {root}", file=sys.stderr)
        return 2
    blocks: list[CodeBlock] = []
    problems: list[Problem] = []
    for path in markdown_files(root, args.all_markdown):
        try:
            found, extraction_problems = extract_blocks(path, root)
        except UnicodeDecodeError:
            rel = path.relative_to(root).as_posix()
            problems.append(Problem("ERROR", rel, 1, "Markdown is not valid UTF-8"))
            continue
        blocks.extend(found)
        problems.extend(extraction_problems)
    for block in blocks:
        problems.extend(validate_block(block, root))
        if args.execute_tagged:
            problems.extend(execute_tagged(block, root, args.timeout))
    report = {
        "schema_version": 1,
        "blocks_checked": len(blocks),
        "tagged_blocks": sum(block.tagged for block in blocks),
        "executed_tagged_blocks": sum(block.tagged for block in blocks) if args.execute_tagged else 0,
        "problems": [asdict(item) for item in problems],
    }
    if args.json_output:
        args.json_output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for problem in problems:
        print(f"[{problem.severity}] {problem.path}:{problem.line}: {problem.message}")
    if problems:
        print(f"Documentation command check: FAIL ({len(problems)} problem(s))")
        return 1
    print(f"Documentation command check: PASS ({len(blocks)} shell block(s))")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
