#!/usr/bin/env python3
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape


PROJECT_TEMPLATE = """<?xml encoding="utf-16"?>
<>
\t<InputFile>{input_exe}</InputFile>
\t<OutputFile>{output_exe}</OutputFile>
\t<Files>
\t\t<Enabled>true</Enabled>
\t\t<DeleteExtractedOnExit>{delete_extracted_on_exit}</DeleteExtractedOnExit>
\t\t<CompressFiles>{compress_files}</CompressFiles>
\t\t<Files>
\t\t\t<File>
\t\t\t\t<Type>3</Type>
\t\t\t\t<Name>%DEFAULT FOLDER%</Name>
\t\t\t\t<Action>0</Action>
\t\t\t\t<OverwriteDateTime>false</OverwriteDateTime>
\t\t\t\t<OverwriteAttributes>false</OverwriteAttributes>
\t\t\t\t<Files>{files}</Files>
\t\t\t</File>
\t\t</Files>
\t</Files>
\t<Registries>
\t\t<Enabled>false</Enabled>
\t\t<Registries>
\t\t\t<Registry><Type>1</Type><Virtual>true</Virtual><Name>Classes</Name><ValueType>0</ValueType><Value/><Registries/></Registry>
\t\t\t<Registry><Type>1</Type><Virtual>true</Virtual><Name>User</Name><ValueType>0</ValueType><Value/><Registries/></Registry>
\t\t\t<Registry><Type>1</Type><Virtual>true</Virtual><Name>Machine</Name><ValueType>0</ValueType><Value/><Registries/></Registry>
\t\t\t<Registry><Type>1</Type><Virtual>true</Virtual><Name>Users</Name><ValueType>0</ValueType><Value/><Registries/></Registry>
\t\t\t<Registry><Type>1</Type><Virtual>true</Virtual><Name>Config</Name><ValueType>0</ValueType><Value/><Registries/></Registry>
\t\t</Registries>
\t</Registries>
\t<Packaging>
\t\t<Enabled>false</Enabled>
\t</Packaging>
\t<Options>
\t\t<ShareVirtualSystem>{share_virtual_system}</ShareVirtualSystem>
\t\t<MapExecutableWithTemporaryFile>{map_executable_with_temporary_file}</MapExecutableWithTemporaryFile>
\t\t<AllowRunningOfVirtualExeFiles>{allow_running_of_virtual_exe_files}</AllowRunningOfVirtualExeFiles>
\t</Options>
</>
"""


FILE_TEMPLATE = """<File>
\t<Type>2</Type>
\t<Name>{file_name}</Name>
\t<File>{file_path}</File>
\t<ActiveX>false</ActiveX>
\t<ActiveXInstall>false</ActiveXInstall>
\t<Action>0</Action>
\t<OverwriteDateTime>false</OverwriteDateTime>
\t<OverwriteAttributes>false</OverwriteAttributes>
\t<PassCommandLine>false</PassCommandLine>
</File>"""


DIR_TEMPLATE = """<File>
\t<Type>3</Type>
\t<Name>{dir_name}</Name>
\t<Action>0</Action>
\t<OverwriteDateTime>false</OverwriteDateTime>
\t<OverwriteAttributes>false</OverwriteAttributes>
\t<Files>{files}</Files>
</File>"""


def xml_text(value: str) -> str:
    return escape(value, {'"': "&quot;", "'": "&apos;"})


def render_tree(path: Path) -> str:
    children = sorted(path.iterdir(), key=lambda item: (item.is_file(), item.name.lower()))
    rendered: list[str] = []
    for child in children:
        if child.is_dir():
            nested = render_tree(child)
            rendered.append(
                DIR_TEMPLATE.format(
                    dir_name=xml_text(child.name),
                    files=nested,
                )
            )
            continue
        rendered.append(
            FILE_TEMPLATE.format(
                file_name=xml_text(child.name),
                file_path=xml_text(str(child.resolve())),
            )
        )
    return "".join(rendered)


def build_project_text(
    input_exe: Path,
    output_exe: Path,
    stage_root: Path,
    compress_files: bool,
    delete_extracted_on_exit: bool,
    share_virtual_system: bool,
    map_executable_with_temporary_file: bool,
    allow_running_of_virtual_exe_files: bool,
) -> str:
    files_xml = render_tree(stage_root)
    return PROJECT_TEMPLATE.format(
        input_exe=xml_text(str(input_exe.resolve())),
        output_exe=xml_text(str(output_exe.resolve())),
        delete_extracted_on_exit=str(delete_extracted_on_exit).lower(),
        compress_files=str(compress_files).lower(),
        files=files_xml,
        share_virtual_system=str(share_virtual_system).lower(),
        map_executable_with_temporary_file=str(map_executable_with_temporary_file).lower(),
        allow_running_of_virtual_exe_files=str(allow_running_of_virtual_exe_files).lower(),
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Generate an Enigma Virtual Box project from a staged runtime tree and build a single EXE release.")
    parser.add_argument("--input-exe", required=True, help="SetDll-patched input EXE")
    parser.add_argument("--stage-root", required=True, help="Directory containing files to embed beside %%DEFAULT FOLDER%%")
    parser.add_argument("--output-exe", required=True, help="Final packed EXE path")
    parser.add_argument("--project", required=True, help="Generated .evb project path")
    parser.add_argument("--enigmavbconsole", default=str(Path(__file__).resolve().parents[1] / "enigmavbconsole.exe"))
    parser.add_argument("--compress-files", action="store_true", help="Enable Enigma file compression")
    parser.add_argument("--delete-extracted-on-exit", action="store_true", help="Enable delete-on-exit for extracted files")
    parser.add_argument("--share-virtual-system", action="store_true", help="Share the virtual file system with child processes")
    parser.add_argument("--map-executable-with-temporary-file", action="store_true")
    parser.add_argument("--allow-running-of-virtual-exe-files", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Generate the .evb project but do not run Enigma")
    args = parser.parse_args(argv)

    input_exe = Path(args.input_exe).expanduser().resolve()
    stage_root = Path(args.stage_root).expanduser().resolve()
    output_exe = Path(args.output_exe).expanduser().resolve()
    project_path = Path(args.project).expanduser().resolve()
    console_exe = Path(args.enigmavbconsole).expanduser().resolve()

    if not input_exe.exists():
        raise FileNotFoundError(f"Input EXE not found: {input_exe}")
    if not stage_root.exists() or not stage_root.is_dir():
        raise FileNotFoundError(f"Stage root not found: {stage_root}")
    if not any(stage_root.rglob("*")):
        raise RuntimeError(f"Stage root is empty: {stage_root}")
    if not console_exe.exists():
        raise FileNotFoundError(f"Enigma console not found: {console_exe}")

    output_exe.parent.mkdir(parents=True, exist_ok=True)
    project_path.parent.mkdir(parents=True, exist_ok=True)

    project_text = build_project_text(
        input_exe=input_exe,
        output_exe=output_exe,
        stage_root=stage_root,
        compress_files=args.compress_files,
        delete_extracted_on_exit=args.delete_extracted_on_exit,
        share_virtual_system=args.share_virtual_system,
        map_executable_with_temporary_file=args.map_executable_with_temporary_file,
        allow_running_of_virtual_exe_files=args.allow_running_of_virtual_exe_files,
    )
    project_path.write_text(project_text, encoding="utf-16")
    print(f"Wrote EVB project: {project_path}")

    if args.dry_run:
        return 0

    command = [str(console_exe), str(project_path)]
    print("Running:", " ".join(command))
    result = subprocess.run(command, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"Enigma Virtual Box failed with exit code {result.returncode}")
    if not output_exe.exists():
        raise FileNotFoundError(f"Packed EXE was not created: {output_exe}")
    print(f"Built release EXE: {output_exe}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
