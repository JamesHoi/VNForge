#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from typing import Any


SIMPLE_XVOLKOLAK_PACKERS = ("upx", "aspack", "nspack", "mpress", "mew", "upack", "fsg")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def decode_output(data: bytes) -> str:
    for encoding in ("utf-8", "cp936", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            pass
    return data.decode("utf-8", errors="replace")


def run_tool(executable: Path, arguments: list[str]) -> dict[str, Any]:
    result = subprocess.run(
        [str(executable), *arguments],
        cwd=executable.parent,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    return {
        "tool": executable.name,
        "arguments": arguments,
        "exit_code": result.returncode,
        "output": decode_output(result.stdout).strip(),
    }


def inspect_pe(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    result: dict[str, Any] = {"valid": False, "size": len(data), "errors": []}
    errors: list[str] = result["errors"]
    if len(data) < 0x40 or data[:2] != b"MZ":
        errors.append("missing DOS MZ header")
        return result
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if pe_offset < 0x40 or pe_offset + 24 > len(data):
        errors.append("invalid PE header offset")
        return result
    if data[pe_offset : pe_offset + 4] != b"PE\0\0":
        errors.append("missing PE signature")
        return result

    machine, section_count, timestamp, _, _, optional_size, characteristics = struct.unpack_from(
        "<HHIIIHH", data, pe_offset + 4
    )
    optional_offset = pe_offset + 24
    if optional_offset + optional_size > len(data) or optional_size < 64:
        errors.append("truncated optional header")
        return result
    magic = struct.unpack_from("<H", data, optional_offset)[0]
    if magic == 0x10B:
        kind = "PE32"
        image_base = struct.unpack_from("<I", data, optional_offset + 28)[0]
    elif magic == 0x20B:
        kind = "PE32+"
        image_base = struct.unpack_from("<Q", data, optional_offset + 24)[0]
    else:
        errors.append(f"unknown optional-header magic 0x{magic:04x}")
        return result
    entry_rva = struct.unpack_from("<I", data, optional_offset + 16)[0]
    size_of_image = struct.unpack_from("<I", data, optional_offset + 56)[0]
    section_table_end = optional_offset + optional_size + section_count * 40
    if not 1 <= section_count <= 96:
        errors.append(f"implausible section count {section_count}")
    if section_table_end > len(data):
        errors.append("truncated section table")
    if size_of_image == 0 or entry_rva >= size_of_image:
        errors.append("entry RVA is outside image")

    result.update(
        {
            "valid": not errors,
            "kind": kind,
            "machine": f"0x{machine:04x}",
            "sections": section_count,
            "timestamp": timestamp,
            "characteristics": f"0x{characteristics:04x}",
            "image_base": f"0x{image_base:x}",
            "entry_rva": f"0x{entry_rva:x}",
            "size_of_image": size_of_image,
        }
    )
    return result


def scan_signals(text: str) -> list[dict[str, str]]:
    signals: list[dict[str, str]] = []
    pattern = re.compile(
        r"^\s*(?P<kind>(?:\(Heur\))?(?:Packer|Protector|Protection|Cryptor)):\s*(?P<value>.+?)\s*$",
        re.IGNORECASE,
    )
    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            signals.append({"kind": match.group("kind"), "value": match.group("value")})
    return signals


def explicit_signal(signals: list[dict[str, str]]) -> bool:
    return any(not item["kind"].casefold().startswith("(heur)") for item in signals)


def choose_engine(signals: list[dict[str, str]], requested: str) -> str | None:
    if requested != "auto":
        return requested
    joined = " ".join(item["value"] for item in signals).casefold()
    if any(name in joined for name in SIMPLE_XVOLKOLAK_PACKERS):
        return "xvolkolak"
    return None


def resolve_registered_tools(repo_root: Path, project_root: Path | None) -> dict[str, Path | None]:
    automation = repo_root / "tools" / "automation"
    sys.path.insert(0, str(automation))
    try:
        from tool_resolver import resolve_tools  # type: ignore
    finally:
        sys.path.pop(0)
    resolved = resolve_tools(repo_root, project_root)
    result: dict[str, Path | None] = {}
    for tool_id in ("detect-it-easy", "xvolkolak"):
        value = resolved.get(tool_id, {}).get("path")
        result[tool_id] = Path(value) if value else None
    return result


def tool_identity(repo_root: Path, tool_id: str, executable: Path | None) -> dict[str, Any]:
    if executable is None:
        return {"logical_id": tool_id, "available": False}
    identity: dict[str, Any] = {
        "logical_id": tool_id,
        "available": True,
        "executable": executable.name,
        "sha256": sha256(executable),
    }
    try:
        relative = executable.resolve().relative_to((repo_root / "tools").resolve())
        identity["repo_path"] = relative.as_posix()
        registry = json.loads((repo_root / "tools" / "tools.sources.json").read_text(encoding="utf-8-sig"))
        matches = []
        for item in registry.get("tools", []):
            prefix = Path(str(item.get("path", "")))
            try:
                relative.relative_to(prefix)
            except ValueError:
                continue
            matches.append((len(prefix.parts), item))
        if matches:
            source = max(matches, key=lambda pair: pair[0])[1]
            identity["version"] = source.get("version") or source.get("revision")
            identity["upstream"] = source.get("upstream")
    except (OSError, ValueError, json.JSONDecodeError):
        pass
    return identity


def write_log(path: Path, record: dict[str, Any]) -> None:
    command = " ".join([record["tool"], *record["arguments"]])
    path.write_text(
        f"command: {command}\nexit_code: {record['exit_code']}\n\n{record['output']}\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Detect packing and prepare a PE unpack candidate")
    parser.add_argument("input", type=Path)
    parser.add_argument("--repo-root", required=True, type=Path)
    parser.add_argument("--project-root", type=Path)
    parser.add_argument("--work-dir", required=True, type=Path)
    parser.add_argument("--unpack", action="store_true")
    parser.add_argument("--engine", choices=("auto", "xvolkolak"), default="auto")
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    project_root = args.project_root.resolve() if args.project_root else None
    input_path = args.input.resolve(strict=True)
    if not input_path.is_file():
        parser.error(f"input is not a file: {input_path}")
    work_dir = args.work_dir.resolve()
    if work_dir.exists() and any(work_dir.iterdir()):
        parser.error(f"work directory must be absent or empty: {work_dir}")
    work_dir.mkdir(parents=True, exist_ok=True)

    tools = resolve_registered_tools(repo_root, project_root)
    diec = tools["detect-it-easy"]
    xvlkc = tools["xvolkolak"]
    if not diec or not xvlkc:
        missing = [name for name in ("detect-it-easy", "xvolkolak") if not tools[name]]
        parser.error("missing required logical tools: " + ", ".join(missing))

    copied = work_dir / f"{input_path.stem}.input{input_path.suffix}"
    shutil.copy2(input_path, copied)
    die_scan = run_tool(diec, ["-d", "-u", str(copied)])
    xvolkolak_scan = run_tool(xvlkc, ["-S", str(copied)])
    write_log(work_dir / "detect-it-easy.txt", die_scan)
    write_log(work_dir / "xvolkolak-scan.txt", xvolkolak_scan)
    if die_scan["exit_code"] != 0 or xvolkolak_scan["exit_code"] != 0:
        print("detector failed; inspect saved logs", file=sys.stderr)
        return 2

    signals = scan_signals(die_scan["output"] + "\n" + xvolkolak_scan["output"])
    explicit = explicit_signal(signals)
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "source_name": input_path.name,
        "copied_input": copied.name,
        "input_sha256": sha256(copied),
        "input_pe": inspect_pe(copied),
        "tools": {
            tool_id: tool_identity(repo_root, tool_id, executable)
            for tool_id, executable in tools.items()
        },
        "signals": signals,
        "packer_or_protector_detected": explicit,
        "requested_engine": args.engine,
        "candidate": None,
        "decision": "use-original" if not explicit else "unpack-required-before-static-analysis",
    }

    if args.unpack:
        engine = choose_engine(signals, args.engine)
        manifest["selected_engine"] = engine
        if engine is None:
            manifest["decision"] = "blocked-unknown-or-unsupported-packer"
        else:
            before = {path.resolve() for path in work_dir.iterdir()}
            unpack = run_tool(xvlkc, [str(copied)])
            created = [
                path
                for path in work_dir.iterdir()
                if path.resolve() not in before and path.is_file() and ".unp." in path.name.casefold()
            ]
            candidate = created[0] if len(created) == 1 else None
            write_log(work_dir / "unpack.txt", unpack)
            if unpack["exit_code"] != 0 or candidate is None or not candidate.is_file():
                manifest["decision"] = "blocked-unpacker-failed"
            else:
                candidate_scan = run_tool(diec, ["-d", "-u", str(candidate)])
                write_log(work_dir / "detect-it-easy-candidate.txt", candidate_scan)
                candidate_pe = inspect_pe(candidate)
                candidate_signals = scan_signals(candidate_scan["output"])
                manifest["candidate"] = {
                    "name": candidate.name,
                    "sha256": sha256(candidate),
                    "pe": candidate_pe,
                    "signals": candidate_signals,
                    "detector_exit_code": candidate_scan["exit_code"],
                }
                if candidate_scan["exit_code"] != 0 or not candidate_pe["valid"]:
                    manifest["decision"] = "reject-structurally-invalid-candidate"
                elif explicit_signal(candidate_signals):
                    manifest["decision"] = "reject-packer-or-protector-still-detected"
                else:
                    manifest["decision"] = "candidate-needs-sandbox-runtime-validation"

    manifest_path = work_dir / "preflight.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"manifest": str(manifest_path), "decision": manifest["decision"]}, ensure_ascii=False))
    return 0 if not str(manifest["decision"]).startswith(("blocked", "reject")) else 2


if __name__ == "__main__":
    raise SystemExit(main())
