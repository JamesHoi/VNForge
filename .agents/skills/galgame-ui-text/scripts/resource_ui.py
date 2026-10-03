"""Read Win32 MENU/MENUEX and DIALOG/DIALOGEX templates, without rewriting PEs."""
from __future__ import annotations

import struct
from typing import Any


class ResourceFormatError(ValueError):
    pass


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def read(self, fmt: str) -> tuple:
        size = struct.calcsize("<" + fmt)
        if self.pos + size > len(self.data):
            raise ResourceFormatError(f"truncated field at 0x{self.pos:X}")
        result = struct.unpack_from("<" + fmt, self.data, self.pos)
        self.pos += size
        return result

    def skip(self, size: int) -> None:
        if size < 0 or self.pos + size > len(self.data):
            raise ResourceFormatError(f"invalid length {size} at 0x{self.pos:X}")
        self.pos += size

    def align(self, width: int = 4) -> None:
        self.skip((-self.pos) % width)

    def text(self) -> tuple[int, str]:
        start = self.pos
        while self.read("H")[0]:
            pass
        try:
            return start, self.data[start:self.pos - 2].decode("utf-16le")
        except UnicodeDecodeError as error:
            raise ResourceFormatError(f"invalid UTF-16 at 0x{start:X}") from error

    def name(self) -> tuple[int, str | int]:
        start = self.pos
        first = self.read("H")[0]
        if first == 0xFFFF:
            return start, self.read("H")[0]
        self.pos = start
        return self.text()


def menu_entries(blob: bytes) -> list[dict[str, Any]]:
    reader = Reader(blob)
    version, offset = reader.read("HH")
    if version not in (0, 1):
        raise ResourceFormatError(f"unsupported MENU version {version}")
    if version == 1 and offset < 4:
        raise ResourceFormatError("MENUEX header omits help ID")
    menu_help_id = reader.read("I")[0] if version else None
    reader.skip(offset - 4 if version else offset)
    entries: list[dict[str, Any]] = []

    def level(parent: list[int], depth: int = 0) -> None:
        if depth > 64:
            raise ResourceFormatError("menu nesting exceeds 64 levels")
        index = 0
        while True:
            path = parent + [index]
            if version == 1:
                reader.align()
                item_type, state, command_id, flags = reader.read("IIIH")
                popup = bool(flags & 1)
            else:
                flags = reader.read("H")[0]
                popup = bool(flags & 0x10)
                command_id = None if popup else reader.read("H")[0]
                item_type, state = flags, flags
            relative, source = reader.text()
            help_id = None
            if version == 1 and popup:
                reader.align()
                help_id = reader.read("I")[0]
            entries.append({
                "identity": "path/" + ".".join(map(str, path)),
                "relative": relative, "source": source,
                "template_format": "menuex" if version else "menu",
                "menu_path": path, "command_id": command_id,
                "is_popup": popup, "flags": flags,
                "item_type": item_type, "state": state, "help_id": help_id,
                "menu_help_id": menu_help_id,
                "translatable": bool(source) and not bool(item_type & 0x800),
            })
            if popup:
                level(path, depth + 1)
            if flags & 0x80:
                return
            index += 1

    level([])
    return entries


def dialog_entries(blob: bytes) -> list[dict[str, Any]]:
    reader = Reader(blob)
    version, signature = reader.read("HH")
    extended = signature == 0xFFFF
    reader.pos = 0
    if extended:
        if version != 1:
            raise ResourceFormatError(f"unsupported DIALOGEX version {version}")
        _, _, help_id, ex_style, style, count, x, y, cx, cy = reader.read("HHIIIHhhhh")
    else:
        style, ex_style, count, x, y, cx, cy = reader.read("IIHhhhh")
        help_id = None
    _, menu = reader.name()
    _, window_class = reader.name()
    relative, title = reader.text()
    template_format = "dialogex" if extended else "dialog"
    dialog: dict[str, Any] = {
        "identity": "caption", "relative": relative, "source": title,
        "template_format": template_format, "control_id": None,
        "style": style, "ex_style": ex_style, "help_id": help_id,
        "bounds_dlu": [x, y, cx, cy], "window_class": window_class,
        "menu": menu, "control_count": count, "translatable": bool(title),
    }
    if style & 0x40:  # DS_SETFONT (also present in DS_SHELLFONT)
        point_size = reader.read("H")[0]
        font: dict[str, Any] = {"point_size": point_size}
        if extended:
            font["weight"], font["italic"], font["charset"] = reader.read("HBB")
        _, font["typeface"] = reader.text()
        dialog["font"] = font
    entries = [dialog]
    for index in range(count):
        reader.align()
        if extended:
            help_id, ex_style, style, x, y, cx, cy, control_id = reader.read("IIIhhhhI")
        else:
            style, ex_style, x, y, cx, cy, control_id = reader.read("IIhhhhH")
            help_id = None
        _, window_class = reader.name()
        relative, title = reader.name()
        extra_size = reader.read("H")[0]
        # Standard size includes its WORD; DIALOGEX extraCount excludes it.
        if extra_size:
            reader.skip(extra_size if extended else extra_size - 2)
        source = title if isinstance(title, str) else ""
        entries.append({
            "identity": f"control/{control_id}/index/{index}",
            "relative": relative, "source": source,
            "template_format": template_format, "control_id": control_id,
            "control_index": index, "window_class": window_class,
            "title_ordinal": title if isinstance(title, int) else None,
            "style": style, "ex_style": ex_style, "help_id": help_id,
            "bounds_dlu": [x, y, cx, cy], "creation_data_size": extra_size,
            "translatable": bool(source),
        })
    return entries
