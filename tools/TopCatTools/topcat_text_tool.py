#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import shutil
import struct
from dataclasses import dataclass
from pathlib import Path


JP_VISIBLE_RE = re.compile(r"[ぁ-んァ-ヶ一-龯]")
STAR_SRC_RE = re.compile(r"^★★0x([0-9A-Fa-f]+)★★\s?(.*)$")
STAR_DST_RE = re.compile(r"^☆☆0x([0-9A-Fa-f]+)☆☆\s?(.*)$")


@dataclass
class StringRecord:
    record_offset: int
    record_size: int
    record_id: int
    text_offset: int
    text_size: int
    text: str


@dataclass
class TcdDirRecord:
    file_count: int
    names_offset: int
    first_index: int
    reserved: int


@dataclass
class TcdSectionRecord:
    slot: int
    extension: str
    dir_count: int
    dir_name_length: int
    file_count: int
    file_name_length: int
    extra1: int
    extra2: int
    key: int
    dir_names: list[str]
    dirs: list[TcdDirRecord]
    file_names: list[str]
    entry_names: list[str]
    entry_bytes: list[bytes]
    index_tail: bytes


def rotr1(value: int) -> int:
    return ((value >> 1) | ((value & 1) << 7)) & 0xFF


def rotl1(value: int) -> int:
    return ((value << 1) | (value >> 7)) & 0xFF


def unpack_lz(data: bytes, expected_size: int) -> bytes:
    output = bytearray()
    src = 0
    bits = 2
    while src < len(data) and len(output) < expected_size:
        bits >>= 1
        if bits == 1:
            if src >= len(data):
                break
            bits = data[src]
            src += 1
            bits |= 0x100
        if bits & 1:
            if src >= len(data):
                break
            output.append(data[src])
            src += 1
        else:
            if src + 1 >= len(data):
                break
            token0 = data[src]
            token1 = data[src + 1]
            src += 2
            offset = (token1 << 4) | (token0 >> 4)
            count = (token0 & 0x0F) + 3
            for _ in range(count):
                if offset <= 0 or offset > len(output):
                    output.append(0)
                else:
                    output.append(output[-offset])
                if len(output) >= expected_size:
                    break
    return bytes(output[:expected_size])


def pack_lz(data: bytes) -> bytes:
    window = {}
    src = 0
    out = bytearray()
    while src < len(data):
        flag_pos = len(out)
        out.append(0)
        flags = 0
        mask = 1
        for _ in range(8):
            if src >= len(data):
                break
            best_len = 0
            best_offset = 0
            if src + 2 < len(data):
                key = data[src:src + 3]
                for pos in reversed(window.get(key, ())):
                    offset = src - pos
                    if offset <= 0 or offset > 0xFFF:
                        continue
                    length = 3
                    max_len = min(18, len(data) - src)
                    while length < max_len and data[pos + length] == data[src + length]:
                        length += 1
                    if length > best_len:
                        best_len = length
                        best_offset = offset
                    if length == 18:
                        break
            if best_len >= 3:
                token0 = ((best_offset & 0x0F) << 4) | (best_len - 3)
                token1 = best_offset >> 4
                out.append(token0)
                out.append(token1)
                consumed = best_len
            else:
                flags |= mask
                out.append(data[src])
                consumed = 1
            for idx in range(consumed):
                if src + idx + 2 < len(data):
                    key = data[src + idx:src + idx + 3]
                    positions = window.setdefault(key, [])
                    positions.append(src + idx)
                    if len(positions) > 64:
                        del positions[: len(positions) - 64]
            src += consumed
            mask <<= 1
        out[flag_pos] = flags
    return bytes(out)


def decode_script(raw: bytes) -> bytes:
    if len(raw) < 4:
        raise ValueError("script too small")
    plain_size = int.from_bytes(raw[:4], "little")
    unpacked = unpack_lz(raw[4:], plain_size)
    if len(unpacked) != plain_size:
        raise ValueError(f"decode size mismatch: expect {plain_size}, got {len(unpacked)}")
    return bytes(rotr1(value) for value in unpacked)


def encode_script(plain: bytes) -> bytes:
    encrypted = bytes(rotl1(value) for value in plain)
    packed = pack_lz(encrypted)
    return len(plain).to_bytes(4, "little") + packed


def safe_copy_replace(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.unlink()
    shutil.copy2(src, dst)


def decode_fixed_names(buffer: bytes, name_length: int) -> list[str]:
    names: list[str] = []
    for offset in range(0, len(buffer), name_length):
        chunk = buffer[offset:offset + name_length]
        names.append(chunk.split(b"\0", 1)[0].decode("cp932"))
    return names


def encode_fixed_names(names: list[str], name_length: int, key: int) -> bytes:
    output = bytearray()
    for name in names:
        encoded = name.encode("cp932")
        if len(encoded) >= name_length:
            raise ValueError(f"name too long for fixed field ({name_length}): {name}")
        padded = encoded + b"\0" * (name_length - len(encoded))
        output.extend(((value + key) & 0xFF) for value in padded)
    return bytes(output)


def parse_tcd3_archive(archive_path: Path) -> tuple[bytes, int, list[TcdSectionRecord | None]]:
    data = archive_path.read_bytes()
    if data[:4] != b"TCD3":
        raise ValueError(f"unsupported archive magic in {archive_path}")
    total_count = int.from_bytes(data[4:8], "little")
    section_extensions = [".TCT", ".TSF", ".SPD", ".OGG", ".WAV"]
    raw_headers = [struct.unpack_from("<8I", data, 8 + slot * 0x20) for slot in range(len(section_extensions))]
    index_offsets = sorted(value[1] for value in raw_headers if value[1])
    sections: list[TcdSectionRecord | None] = []

    for slot, extension in enumerate(section_extensions):
        values = raw_headers[slot]
        data_size, index_offset, dir_count, dir_name_length, file_count, file_name_length, extra1, extra2 = values
        if index_offset == 0:
            sections.append(None)
            continue

        pos = index_offset
        dir_names_raw = data[pos:pos + dir_count * dir_name_length]
        pos += len(dir_names_raw)
        key = dir_names_raw[dir_name_length - 1]
        dir_names = decode_fixed_names(bytes((value - key) & 0xFF for value in dir_names_raw), dir_name_length)

        dirs: list[TcdDirRecord] = []
        for _ in range(dir_count):
            file_count_i, names_offset, first_index, reserved = struct.unpack_from("<4I", data, pos)
            pos += 16
            dirs.append(TcdDirRecord(file_count_i, names_offset, first_index, reserved))

        file_names_raw = data[pos:pos + file_count * file_name_length]
        pos += len(file_names_raw)
        file_names = decode_fixed_names(bytes((value - key) & 0xFF for value in file_names_raw), file_name_length)

        offsets = list(struct.unpack_from(f"<{file_count + 1}I", data, pos))
        tail_start = pos + (file_count + 1) * 4
        next_offsets = [value for value in index_offsets if value > index_offset]
        tail_end = next_offsets[0] if next_offsets else len(data)
        index_tail = data[tail_start:tail_end]
        entry_names: list[str] = []
        entry_bytes: list[bytes] = []
        dir_name_offset = 0
        for dir_record in dirs:
            dir_name = dir_names[dir_name_offset]
            dir_name_offset += 1
            name_index = dir_record.names_offset // file_name_length
            for file_index in range(dir_record.file_count):
                entry_index = dir_record.first_index + file_index
                file_name = file_names[name_index + file_index]
                entry_name = f"{dir_name}/{file_name}" if dir_name else file_name
                entry_names.append(entry_name)
                entry_bytes.append(data[offsets[entry_index]:offsets[entry_index + 1]])

        sections.append(
            TcdSectionRecord(
                slot=slot,
                extension=extension,
                dir_count=dir_count,
                dir_name_length=dir_name_length,
                file_count=file_count,
                file_name_length=file_name_length,
                extra1=extra1,
                extra2=extra2,
                key=key,
                dir_names=dir_names,
                dirs=dirs,
                file_names=file_names,
                entry_names=entry_names,
                entry_bytes=entry_bytes,
                index_tail=index_tail,
            )
        )

    return data[:8], total_count, sections


def build_tcd3_archive(header_prefix: bytes, total_count: int, sections: list[TcdSectionRecord | None]) -> bytes:
    header_size = 8 + 5 * 0x20
    cursor = header_size
    section_headers: list[tuple[int, int, int, int, int, int, int, int]] = []
    payload = bytearray()

    for section in sections:
        if section is None:
            section_headers.append((0, 0, 0, 0, 0, 0, 0, 0))
            continue

        offsets = [cursor]
        for entry_bytes in section.entry_bytes:
            payload.extend(entry_bytes)
            cursor += len(entry_bytes)
            offsets.append(cursor)

        index_offset = cursor
        dir_names_blob = encode_fixed_names(section.dir_names, section.dir_name_length, section.key)
        file_names_blob = encode_fixed_names(section.file_names, section.file_name_length, section.key)
        index_blob = bytearray()
        index_blob.extend(dir_names_blob)
        for dir_record in section.dirs:
            index_blob.extend(
                struct.pack(
                    "<4I",
                    dir_record.file_count,
                    dir_record.names_offset,
                    dir_record.first_index,
                    dir_record.reserved,
                )
            )
        index_blob.extend(file_names_blob)
        index_blob.extend(struct.pack(f"<{len(offsets)}I", *offsets))
        index_blob.extend(section.index_tail)
        payload.extend(index_blob)
        cursor += len(index_blob)

        section_headers.append(
            (
                offsets[-1] - offsets[0],
                index_offset,
                section.dir_count,
                section.dir_name_length,
                section.file_count,
                section.file_name_length,
                section.extra1,
                section.extra2,
            )
        )

    archive = bytearray(header_size)
    archive[:8] = header_prefix[:4] + total_count.to_bytes(4, "little")
    for slot, values in enumerate(section_headers):
        struct.pack_into("<8I", archive, 8 + slot * 0x20, *values)
    archive.extend(payload)
    return bytes(archive)


def repack_tcd3_archive(
    archive_path: Path,
    scripts_dir: Path,
    out_path: Path,
    deploy_path: Path | None = None,
    replacement_names: set[str] | None = None,
    section_extensions: set[str] | None = None,
) -> tuple[int, int]:
    header_prefix, total_count, sections = parse_tcd3_archive(archive_path)
    replaced = 0
    missing = 0

    selected_extensions = {value.upper() for value in (section_extensions or {".TCT", ".TSF"})}
    for section in sections:
        if section is None or section.extension.upper() not in selected_extensions:
            continue
        for index, entry_name in enumerate(section.entry_names):
            replacement_path = scripts_dir / Path(entry_name)
            if not replacement_path.exists():
                replacement_path = scripts_dir / Path(entry_name).name
            folded_entry = entry_name.replace("\\", "/").casefold()
            folded_name = Path(entry_name).name.casefold()
            selected = replacement_names is None or folded_entry in replacement_names or folded_name in replacement_names
            if selected and replacement_path.exists():
                section.entry_bytes[index] = replacement_path.read_bytes()
                replaced += 1
            else:
                missing += 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(build_tcd3_archive(header_prefix, total_count, sections))
    if deploy_path:
        safe_copy_replace(out_path, deploy_path)
    return replaced, missing


def extract_tcd3_scripts(archive_path: Path, out_dir: Path) -> int:
    """Extract the encoded script entries from a TCD3 archive as a trusted rebuild baseline."""
    _, _, sections = parse_tcd3_archive(archive_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    seen_names: set[str] = set()
    extracted = 0

    for section in sections:
        if section is None or section.extension not in {".TCT", ".TSF"}:
            continue
        for entry_name, entry_bytes in zip(section.entry_names, section.entry_bytes):
            output_name = Path(entry_name).name
            folded_name = output_name.casefold()
            if folded_name in seen_names:
                raise ValueError(f"duplicate script basename in archive: {output_name}")
            seen_names.add(folded_name)
            (out_dir / output_name).write_bytes(entry_bytes)
            extracted += 1

    return extracted


def is_visible_text(text: str) -> bool:
    return bool(JP_VISIBLE_RE.search(text))


def iter_string_records(plain: bytes) -> list[StringRecord]:
    records: list[StringRecord] = []
    offset = 0
    end = len(plain) - 7
    while offset <= end:
        record_size = int.from_bytes(plain[offset:offset + 2], "little")
        if 7 <= record_size <= 0x400 and offset + record_size <= len(plain) and plain[offset + 4] == 0x66:
            text_size = int.from_bytes(plain[offset + 5:offset + 7], "little")
            text_offset = offset + 7
            text_end = text_offset + text_size
            if text_size > 0 and text_end <= offset + record_size:
                text_bytes = plain[text_offset:text_end]
                try:
                    text = text_bytes.decode("cp932")
                except UnicodeDecodeError:
                    text = ""
                if text and is_visible_text(text):
                    record_id = int.from_bytes(plain[offset + 2:offset + 4], "little")
                    records.append(
                        StringRecord(
                            record_offset=offset,
                            record_size=record_size,
                            record_id=record_id,
                            text_offset=text_offset,
                            text_size=text_size,
                            text=text,
                        )
                    )
                    offset += record_size
                    continue
        offset += 1
    return records


def export_star_file(raw_path: Path, out_path: Path) -> int:
    plain = decode_script(raw_path.read_bytes())
    records = iter_string_records(plain)
    lines = [f"# file: {raw_path.name}", f"# strings: {len(records)}", ""]
    for record in records:
        tag = f"0x{record.text_offset:08X}"
        lines.append(f"★★{tag}★★ {record.text}")
        lines.append(f"☆☆{tag}☆☆ {record.text}")
        lines.append("")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return len(records)


def load_translations(star_path: Path) -> dict[int, str]:
    translations: dict[int, str] = {}
    pending: dict[int, str] = {}
    for line in star_path.read_text(encoding="utf-8").splitlines():
        src_match = STAR_SRC_RE.match(line)
        if src_match:
            pending[int(src_match.group(1), 16)] = src_match.group(2)
            continue
        dst_match = STAR_DST_RE.match(line)
        if dst_match:
            offset = int(dst_match.group(1), 16)
            text = dst_match.group(2)
            if offset in pending and text != pending[offset]:
                translations[offset] = text
    return translations


def import_star_file(raw_path: Path, star_path: Path, out_path: Path, text_encoding: str, pad_byte: bytes) -> tuple[int, int]:
    plain = bytearray(decode_script(raw_path.read_bytes()))
    records = {record.text_offset: record for record in iter_string_records(plain)}
    translations = load_translations(star_path)
    changed = 0
    skipped = 0

    for text_offset, translated_text in translations.items():
        record = records.get(text_offset)
        if record is None:
            skipped += 1
            continue
        encoded = translated_text.encode(text_encoding)
        if len(encoded) > record.text_size:
            raise ValueError(
                f"{raw_path.name} @ 0x{text_offset:08X} overflow: {len(encoded)} > {record.text_size}"
            )
        if len(encoded) < record.text_size:
            encoded = encoded + pad_byte * (record.text_size - len(encoded))
        start = record.text_offset
        end = start + record.text_size
        if plain[start:end] != encoded:
            plain[start:end] = encoded
            changed += 1

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(encode_script(bytes(plain)))
    return changed, skipped


def command_export(args: argparse.Namespace) -> int:
    scripts_dir = Path(args.scripts_dir)
    out_dir = Path(args.out_dir)
    total_files = 0
    total_strings = 0
    for raw_path in sorted(path for path in scripts_dir.iterdir() if path.is_file()):
        total_strings += export_star_file(raw_path, out_dir / f"{raw_path.name}.txt")
        total_files += 1
    print(f"exported {total_files} files, {total_strings} strings")
    return 0


def command_extract_scripts(args: argparse.Namespace) -> int:
    extracted = extract_tcd3_scripts(Path(args.archive_path), Path(args.out_dir))
    print(f"extracted {extracted} script entries from archive")
    return 0


def command_import(args: argparse.Namespace) -> int:
    scripts_dir = Path(args.scripts_dir)
    star_dir = Path(args.star_dir)
    out_dir = Path(args.out_dir)
    deploy_dir = Path(args.deploy_dir) if args.deploy_dir else None
    pad_byte = b" "

    total_changed = 0
    total_skipped = 0
    total_files = 0
    changed_files: list[str] = []

    for raw_path in sorted(path for path in scripts_dir.iterdir() if path.is_file()):
        star_path = star_dir / f"{raw_path.name}.txt"
        if not star_path.exists():
            continue
        out_path = out_dir / raw_path.name
        changed, skipped = import_star_file(raw_path, star_path, out_path, args.encoding, pad_byte)
        total_files += 1
        total_changed += changed
        total_skipped += skipped
        if changed:
            changed_files.append(raw_path.name)
        if deploy_dir and changed:
            safe_copy_replace(out_path, deploy_dir / raw_path.name)

    if args.manifest:
        manifest_path = Path(args.manifest)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "files": changed_files,
                    "changed_string_count": total_changed,
                    "skipped_entry_count": total_skipped,
                },
                ensure_ascii=False,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

    print(
        f"imported {total_files} files, changed {total_changed} strings, skipped {total_skipped} entries"
    )
    return 0


def command_pack_archive(args: argparse.Namespace) -> int:
    replacement_names = None
    if args.manifest:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
        replacement_names = {str(name).casefold() for name in manifest.get("files", [])}
    replaced, missing = repack_tcd3_archive(
        archive_path=Path(args.archive_path),
        scripts_dir=Path(args.scripts_dir),
        out_path=Path(args.out_path),
        deploy_path=Path(args.deploy_path) if args.deploy_path else None,
        replacement_names=replacement_names,
        section_extensions={value.strip() for value in args.extensions.split(",") if value.strip()},
    )
    print(f"packed archive with {replaced} replacements, kept {missing} original entries")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TopCat TCD3 text export/import helper")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path.cwd(),
        help="base directory for relative input/output paths (default: current directory)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    extract_parser = subparsers.add_parser(
        "extract-scripts",
        help="Extract encoded TCT/TSF script entries directly from the original TCD3 archive",
    )
    extract_parser.add_argument("--archive-path", default=r"01_Game\DATA2.TCD")
    extract_parser.add_argument("--out-dir", default=r"04_Workspace\archive_raw_txt")
    extract_parser.set_defaults(func=command_extract_scripts)

    export_parser = subparsers.add_parser("export", help="Export visible script strings to star-marked UTF-8 text")
    export_parser.add_argument("--scripts-dir", default=r"04_Workspace\archive_raw_txt")
    export_parser.add_argument("--out-dir", default=r"08_Asset\extract_txt\data\txt")
    export_parser.set_defaults(func=command_export)

    import_parser = subparsers.add_parser("import", help="Import translated star-marked text and rebuild loose script files")
    import_parser.add_argument("--scripts-dir", default=r"04_Workspace\archive_raw_txt")
    import_parser.add_argument("--star-dir", default=r"08_Asset\extract_txt\data\txt")
    import_parser.add_argument("--out-dir", default=r"08_Asset\data\txt")
    import_parser.add_argument("--deploy-dir", default="")
    import_parser.add_argument("--encoding", default="gbk")
    import_parser.add_argument("--manifest", default=r"08_Asset\data\text_changed_manifest.json")
    import_parser.set_defaults(func=command_import)

    pack_parser = subparsers.add_parser("pack-archive", help="Repack DATA2.TCD with rebuilt script files")
    pack_parser.add_argument("--archive-path", default=r"01_Game\DATA2.TCD")
    pack_parser.add_argument("--scripts-dir", default=r"08_Asset\data\txt")
    pack_parser.add_argument("--out-path", default=r"08_Asset\data\DATA2.TCD")
    pack_parser.add_argument("--deploy-path", default="")
    pack_parser.add_argument("--manifest", default="")
    pack_parser.add_argument("--extensions", default=".TCT,.TSF")
    pack_parser.set_defaults(func=command_pack_archive)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    project_root = args.project_root.expanduser().resolve()
    for name in (
        "archive_path", "deploy_dir", "deploy_path", "manifest", "out_dir", "out_path",
        "scripts_dir", "star_dir",
    ):
        value = getattr(args, name, "")
        if not value:
            continue
        path = Path(value).expanduser()
        setattr(args, name, str(path if path.is_absolute() else project_root / path))
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
