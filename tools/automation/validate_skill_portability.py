#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


TEXT_SUFFIXES = {
    ".md", ".py", ".json", ".yaml", ".yml", ".ps1", ".js", ".ts", ".txt",
}


@dataclass(frozen=True)
class Rule:
    name: str
    pattern: re.Pattern[str]
    message: str


RULES = (
    Rule(
        "concrete-game-id",
        re.compile(r"\bGame\d+\b", re.IGNORECASE),
        "move concrete game identifiers to <PROJECT_ROOT>",
    ),
    Rule(
        "concrete-project-path",
        re.compile(r"\bprojects[\\/](?![<{$*\[])[^\s`\"']+", re.IGNORECASE),
        "use <PROJECT_ROOT> or projects/<GameXX> instead of a concrete project path",
    ),
    Rule(
        "windows-absolute-path",
        re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]:[\\/]"),
        "resolve machine paths through logical tool IDs or local config",
    ),
    Rule(
        "unc-path",
        re.compile(r"\\\\[A-Za-z0-9_.-]+[\\/]"),
        "do not embed UNC machine paths in repository skills",
    ),
    Rule(
        "user-home-path",
        re.compile(r"/(?:home|Users|root)/", re.IGNORECASE),
        "do not embed a user home path in repository skills",
    ),
    Rule(
        "legacy-root-name",
        re.compile(r"\b(?:00_Global_Tools|01_Projects|02_Memory)\b", re.IGNORECASE),
        "use the portable repository v2 layout",
    ),
    Rule(
        "personal-identifier",
        re.compile(r"\bJamesHoi\b", re.IGNORECASE),
        "remove personal machine or account identifiers",
    ),
)


def check_text(text: str) -> list[tuple[int, Rule, str]]:
    issues: list[tuple[int, Rule, str]] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        for rule in RULES:
            if rule.pattern.search(line):
                issues.append((line_number, rule, line.strip()))
    return issues


def iter_skill_files(skill_root: Path):
    for path in sorted(skill_root.rglob("*")):
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def self_test() -> None:
    forbidden = (
        "projects/Game42_Title/05_RE_Analysis/report.json",
        r"C:\\Users\\someone\\tool.exe",
        r"\\server\\share\\tool.exe",
        "/home/someone/tool",
        "02_Memory/TODO.md",
    )
    allowed = (
        "projects/<GameXX>/",
        "<PROJECT_ROOT>/05_RE_Analysis/report.json",
        "<GALGAME_ROOT>/tools/",
        "https://example.com/path",
        r'relative.replace("\\", "/")',
    )
    if any(not check_text(value) for value in forbidden):
        raise AssertionError("a forbidden portability fixture was not detected")
    if any(check_text(value) for value in allowed):
        raise AssertionError("an allowed portability fixture was rejected")


def main() -> int:
    parser = argparse.ArgumentParser(description="Reject project- or machine-bound repository skills")
    parser.add_argument("skill_root", nargs="?", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()

    if args.self_test:
        self_test()
        print("OK: portability validator self-test")

    repo_root = Path(__file__).resolve().parents[2]
    skill_root = (args.skill_root or repo_root / ".agents" / "skills").resolve()
    if not skill_root.is_dir():
        print(f"ERROR: skill root does not exist: {skill_root}", file=sys.stderr)
        return 2

    violations = []
    for path in iter_skill_files(skill_root):
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            continue
        for line_number, rule, excerpt in check_text(text):
            violations.append((path, line_number, rule, excerpt))

    if violations:
        for path, line_number, rule, excerpt in violations:
            relative = path.relative_to(skill_root)
            print(
                f"ERROR: {relative}:{line_number}: {rule.name}: {rule.message}: {excerpt}",
                file=sys.stderr,
            )
        return 2

    print(f"OK: {skill_root}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
