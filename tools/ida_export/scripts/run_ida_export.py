#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

def find_repo_root(start: Path) -> Path:
    for candidate in (start, *start.parents):
        if (candidate / "global_config.json").is_file():
            return candidate
    raise FileNotFoundError("could not find galgame repository root")


def resolve_ida(repo_root: Path, gui: bool, explicit_root: str | None) -> tuple[Path, Path | None]:
    if explicit_root:
        root = Path(explicit_root).expanduser().resolve()
        names = ("ida64.exe", "ida.exe") if gui else ("idat64.exe", "idat.exe")
        executable = next((root / name for name in names if (root / name).is_file()), None)
        if not executable:
            raise FileNotFoundError(f"IDA executable not found under {root}")
        plugin = Path(os.environ.get("APPDATA", "")) / "Hex-Rays" / "IDA Pro" / "plugins" / "INP.py"
        return executable, plugin if plugin.is_file() else None

    automation = repo_root / "tools" / "automation"
    sys.path.insert(0, str(automation))
    from tool_resolver import resolve_tools  # type: ignore

    tools = resolve_tools(repo_root)
    executable_id = "ida64" if gui else "idat64"
    executable_value = tools[executable_id]["path"]
    if not executable_value:
        raise FileNotFoundError(f"{executable_id} is not configured; run tool_resolver.py --json")
    plugin_value = tools["ida-no-mcp"]["path"]
    return Path(executable_value), Path(plugin_value) if plugin_value else None


def build_command(executable: Path, input_path: Path, export_dir: Path | None, gui: bool, log_file: Path | None, script_path: Path) -> list[str]:
    command = [str(executable)]
    if not gui:
        command.append("-A")
    if log_file:
        command.append(f"-L{log_file}")

    # IDA parses the -S payload a second time, so the script path needs its own
    # quotes in addition to subprocess' Windows command-line quoting.
    script_arg = f'"{script_path}"'
    if export_dir:
        script_arg += f' "{export_dir}"'
    command.append(f"-S{script_arg}")
    command.append(str(input_path))
    return command


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Run the IDA Export for AI plugin in GUI or headless mode.")
    parser.add_argument("input_path", help="Input EXE, IDB, or I64 file")
    parser.add_argument("--ida-root", help="Explicit IDA installation root; otherwise use the tool registry")
    parser.add_argument("--script", help="Explicit path to INP.py")
    parser.add_argument("--export-dir", help="Export directory. Defaults to IDA plugin behavior.")
    parser.add_argument("--gui", action="store_true", help="Use ida.exe instead of idat.exe")
    parser.add_argument("--log-file", help="Optional IDA log file")
    args = parser.parse_args(argv)

    repo_root = find_repo_root(Path(__file__).resolve())
    executable, default_script = resolve_ida(repo_root, args.gui, args.ida_root)
    input_path = Path(args.input_path).expanduser().resolve()
    script_path = Path(args.script).expanduser().resolve() if args.script else default_script
    export_dir = Path(args.export_dir).expanduser().resolve() if args.export_dir else None
    log_file = Path(args.log_file).expanduser().resolve() if args.log_file else None

    if not input_path.exists():
        raise FileNotFoundError(f"Input path not found: {input_path}")
    if not script_path or not script_path.exists():
        raise FileNotFoundError(f"INP.py not found: {script_path}")

    command = build_command(executable, input_path, export_dir, args.gui, log_file, script_path)
    print("Running:", " ".join(command))
    result = subprocess.run(command, check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
