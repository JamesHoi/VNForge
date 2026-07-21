#!/usr/bin/env python3
from __future__ import annotations

import argparse
import struct
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
BUILD_SCRIPT = REPO_ROOT / "tools" / "automation" / "build_vcxproj.py"
SETDLL_VCXPROJ = REPO_ROOT / "tools" / "SetDll" / "SetDll.vcxproj"


def find_setdll(explicit: str | None) -> Path | None:
    if explicit:
        path = Path(explicit).expanduser().resolve()
        return path if path.exists() else None

    candidates = [
        REPO_ROOT / "tools" / "SetDll" / "Release" / "SetDll.exe",
        REPO_ROOT / "tools" / "SetDll" / "Debug" / "SetDll.exe",
        REPO_ROOT / "tools" / "Binaries" / "MyTools" / "setdll.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return None


def build_setdll() -> Path:
    result = subprocess.run(
        [
            sys.executable,
            str(BUILD_SCRIPT),
            str(SETDLL_VCXPROJ),
            "--configuration",
            "Release",
            "--platform",
            "Win32",
        ],
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("Failed to build SetDll.vcxproj")

    built = REPO_ROOT / "tools" / "SetDll" / "Release" / "SetDll.exe"
    if not built.exists():
        raise FileNotFoundError(f"Expected SetDll.exe after build: {built}")
    return built.resolve()


def list_imported_dlls(target_exe: Path) -> list[str]:
    data = target_exe.read_bytes()
    if data[:2] != b"MZ":
        return []

    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe_offset : pe_offset + 4] != b"PE\x00\x00":
        return []

    file_header_offset = pe_offset + 4
    number_of_sections = struct.unpack_from("<H", data, file_header_offset + 2)[0]
    size_of_optional_header = struct.unpack_from("<H", data, file_header_offset + 16)[0]
    optional_header_offset = file_header_offset + 20
    magic = struct.unpack_from("<H", data, optional_header_offset)[0]
    if magic == 0x10B:
        data_directory_offset = optional_header_offset + 96
    elif magic == 0x20B:
        data_directory_offset = optional_header_offset + 112
    else:
        return []

    import_rva = struct.unpack_from("<I", data, data_directory_offset + 8)[0]
    if not import_rva:
        return []

    section_offset = optional_header_offset + size_of_optional_header
    sections: list[tuple[int, int, int, int]] = []
    for index in range(number_of_sections):
        current = section_offset + index * 40
        virtual_size, virtual_address, size_of_raw_data, pointer_to_raw_data = struct.unpack_from(
            "<IIII", data, current + 8
        )
        sections.append((virtual_address, max(virtual_size, size_of_raw_data), pointer_to_raw_data, size_of_raw_data))

    def rva_to_offset(rva: int) -> int | None:
        for virtual_address, virtual_size, pointer_to_raw_data, _size_of_raw_data in sections:
            if virtual_address <= rva < virtual_address + virtual_size:
                return pointer_to_raw_data + (rva - virtual_address)
        return None

    imports: list[str] = []
    descriptor_offset = rva_to_offset(import_rva)
    if descriptor_offset is None:
        return imports

    while True:
        original_first_thunk, _time_date_stamp, _forwarder_chain, name_rva, first_thunk = struct.unpack_from(
            "<IIIII", data, descriptor_offset
        )
        if not any((original_first_thunk, name_rva, first_thunk)):
            break
        name_offset = rva_to_offset(name_rva)
        if name_offset is not None:
            end = data.find(b"\x00", name_offset)
            if end != -1:
                imports.append(data[name_offset:end].decode("ascii", errors="ignore"))
        descriptor_offset += 20
    return imports


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Copy a patch DLL beside an EXE and apply SetDll.")
    parser.add_argument("target_exe", help="Path to the target EXE")
    parser.add_argument("patch_dll", help="Path to the patch DLL to deploy")
    parser.add_argument("--setdll-exe", help="Explicit SetDll.exe path")
    parser.add_argument("--build-if-missing", action="store_true", help="Build SetDll if no executable is available")
    parser.add_argument("--dll-name", help="Optional output DLL basename beside the target EXE")
    parser.add_argument("--force-setdll", action="store_true", help="Re-run SetDll even if a backup suggests this EXE was already rewritten")
    args = parser.parse_args(argv)

    target_exe = Path(args.target_exe).expanduser().resolve()
    patch_dll = Path(args.patch_dll).expanduser().resolve()
    if not target_exe.exists():
        raise FileNotFoundError(f"Target EXE not found: {target_exe}")
    if not patch_dll.exists():
        raise FileNotFoundError(f"Patch DLL not found: {patch_dll}")

    setdll = find_setdll(args.setdll_exe)
    if not setdll:
        if not args.build_if_missing:
            raise FileNotFoundError("SetDll.exe not found. Re-run with --build-if-missing.")
        setdll = build_setdll()

    output_name = args.dll_name or "Patch.dll"
    deployed_dll = target_exe.parent / output_name
    if patch_dll != deployed_dll:
        shutil.copy2(patch_dll, deployed_dll)

    backup_exe = target_exe.with_name(target_exe.name + "~")
    if backup_exe.exists() and not args.force_setdll:
        imported_names = {name.lower() for name in list_imported_dlls(target_exe)}
        if deployed_dll.name.lower() in imported_names:
            print(f"Detected existing SetDll backup, skipping EXE rewrite: {backup_exe}")
            print(f"Refreshed patch DLL only: {deployed_dll}")
            return 0
        print(f"Existing SetDll backup found but EXE does not reference {deployed_dll.name}; restoring original EXE and reapplying SetDll")
        shutil.copy2(backup_exe, target_exe)

    # SetDll writes the /d: argument verbatim into the PE import table. Run it
    # from the target directory with basenames so the patched EXE stays portable.
    command = [str(setdll), f"/d:{deployed_dll.name}", target_exe.name]
    print("Running:", " ".join(command))
    result = subprocess.run(command, cwd=str(target_exe.parent), check=False)
    if result.returncode != 0:
        raise RuntimeError(f"SetDll failed with exit code {result.returncode}")

    print(f"Deployed patch DLL: {deployed_dll}")
    print(f"Patched target EXE: {target_exe}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
