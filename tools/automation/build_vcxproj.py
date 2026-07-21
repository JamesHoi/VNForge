#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def find_vswhere() -> Path | None:
    base = os.environ.get("ProgramFiles(x86)") or os.environ.get("ProgramFiles")
    if not base:
        return None
    candidate = Path(base) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    return candidate if candidate.exists() else None


def find_msbuild(explicit: str | None) -> Path:
    if explicit:
        path = Path(explicit).expanduser().resolve()
        if path.exists():
            return path
        raise FileNotFoundError(f"MSBuild not found: {path}")

    via_path = shutil.which("msbuild")
    if via_path:
        return Path(via_path).resolve()

    vswhere = find_vswhere()
    if vswhere:
        result = subprocess.run(
            [
                str(vswhere),
                "-latest",
                "-products",
                "*",
                "-requires",
                "Microsoft.Component.MSBuild",
                "-find",
                r"MSBuild\**\Bin\MSBuild.exe",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        paths = [line.strip() for line in result.stdout.splitlines() if line.strip()]
        if paths:
            return Path(paths[0]).resolve()

    raise FileNotFoundError("Could not locate MSBuild.exe")


def sanitized_environment() -> dict[str, str]:
    """Return a Windows-safe environment without case-duplicate keys.

    Some launchers expose both ``Path`` and ``PATH`` in the raw environment.
    .NET Framework's MSBuild process launcher rejects that environment because
    its child-process dictionary is case-insensitive.
    """
    result: dict[str, str] = {}
    seen: set[str] = set()
    for key, value in os.environ.items():
        folded = key.upper()
        if folded in seen:
            continue
        seen.add(folded)
        result["Path" if folded == "PATH" else key] = value
    return result


def run_build(msbuild: Path, vcxproj: Path, configuration: str, platform: str, target: str, log_file: Path | None) -> int:
    command = [
        str(msbuild),
        str(vcxproj),
        f"/t:{target}",
        f"/p:Configuration={configuration};Platform={platform}",
        "/m",
    ]
    result = subprocess.run(
        command,
        env=sanitized_environment(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )

    if result.stdout:
        print(result.stdout, end="")
    if result.stderr:
        print(result.stderr, end="", file=sys.stderr)

    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        log_file.write_text(result.stdout + result.stderr, encoding="utf-8")

    return result.returncode


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Build a Visual C++ project with MSBuild.")
    parser.add_argument("vcxproj", help="Path to the .vcxproj file")
    parser.add_argument("--configuration", default="Debug", help="MSBuild configuration name")
    parser.add_argument("--platform", default="Win32", help="MSBuild platform name")
    parser.add_argument("--target", default="Build", help="MSBuild target")
    parser.add_argument("--msbuild", help="Explicit MSBuild.exe path")
    parser.add_argument("--log-file", help="Optional file to store combined build output")
    args = parser.parse_args(argv)

    vcxproj = Path(args.vcxproj).expanduser().resolve()
    if not vcxproj.exists():
        raise FileNotFoundError(f"Project not found: {vcxproj}")

    msbuild = find_msbuild(args.msbuild)
    log_file = Path(args.log_file).expanduser().resolve() if args.log_file else None

    print(f"Using MSBuild: {msbuild}")
    print(f"Building: {vcxproj}")
    return run_build(msbuild, vcxproj, args.configuration, args.platform, args.target, log_file)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
