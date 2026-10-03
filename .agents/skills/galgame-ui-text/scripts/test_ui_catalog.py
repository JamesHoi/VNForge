"""Self-authored templates only: structural extraction and safe handoff invariants."""
from __future__ import annotations

import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from pe_ui_catalog import extract_resources, string_table_entries
from resource_ui import ResourceFormatError, dialog_entries, menu_entries
import trace_ui
from ui_pairs import import_pairs, merge_entries, render_pairs


def words(text: str) -> bytes:
    return (text + "\0").encode("utf-16le")


def align(data: bytes) -> bytes:
    return data + b"\0" * (-len(data) % 4)


def standard_menu(label: str = "File") -> bytes:
    return (struct.pack("<HHH", 0, 0, 0x10) + words(label)
            + struct.pack("<HH", 0, 101) + words("開\tCtrl+O")
            + struct.pack("<H", 0x90) + words("More")
            + struct.pack("<HH", 0x80, 102) + words("Close")
            + struct.pack("<HH", 0x80, 200) + words("Help"))


def extended_menu() -> bytes:
    data = struct.pack("<HHI", 1, 4, 90)
    data += struct.pack("<IIIH", 0, 0, 1000, 0x81) + words("Root")
    data = align(data) + struct.pack("<I", 91)
    data += struct.pack("<IIIH", 0, 8, 0x10001, 0) + words("Checked")
    data = align(data) + struct.pack("<IIIH", 0x800, 0, 0, 0x80) + words("")
    return data


def standard_dialog() -> bytes:
    data = struct.pack("<IIHhhhh", 0x40, 0, 2, 1, 2, 80, 40)
    data += struct.pack("<HH", 0, 0) + words("Title")
    data += struct.pack("<H", 9) + words("Font Name")
    data = align(data) + struct.pack("<IIhhhhH", 0, 0, 2, 3, 20, 10, 1)
    data += struct.pack("<HH", 0xFFFF, 0x80) + words("はい")
    data += struct.pack("<HH", 4, 0x1234)  # standard count includes size WORD
    data = align(data) + struct.pack("<IIhhhhH", 0, 0, 3, 4, 10, 10, 0xFFFF)
    data += struct.pack("<HHHHH", 0xFFFF, 0x82, 0xFFFF, 123, 0)
    return data


def extended_dialog() -> bytes:
    data = struct.pack("<HHIIIHhhhh", 1, 0xFFFF, 99, 0, 0x40, 2, 1, 2, 90, 45)
    data += struct.pack("<HH", 0, 0) + words("Extended")
    data += struct.pack("<HHBB", 10, 400, 0, 128) + words("Font Name")
    for index in range(2):
        data = align(data) + struct.pack("<IIIhhhhI", 10, 0, 0, 1, 2, 20, 10, 0xFFFFFFFF)
        data += struct.pack("<HH", 0xFFFF, 0x82) + words(" Label " + str(index))
        data += struct.pack("<H", 3) + b"abc"  # extended count excludes size WORD
    return data


class FixturePE:
    def __init__(self, resource_type: int, resources: list[tuple[int | str, bytes]]):
        names = []
        self.blobs = {}
        for index, (resource_id, blob) in enumerate(resources):
            self.blobs[index] = blob
            data = SimpleNamespace(struct=SimpleNamespace(OffsetToData=index, Size=len(blob)))
            language = SimpleNamespace(id=1041, data=data)
            names.append(SimpleNamespace(name=resource_id if isinstance(resource_id, str) else None,
                                         id=resource_id if isinstance(resource_id, int) else None,
                                         directory=SimpleNamespace(entries=[language])))
        self.DIRECTORY_ENTRY_RESOURCE = SimpleNamespace(entries=[SimpleNamespace(
            name=None, id=resource_type, directory=SimpleNamespace(entries=names))])

    def get_data(self, rva, size):
        return self.blobs[rva][:size]

    def get_offset_from_rva(self, rva):
        return 4096 + rva * 4096


class ResourceTests(unittest.TestCase):
    def test_standard_menu_hierarchy_and_length_independent_keys(self):
        records = menu_entries(standard_menu())
        self.assertEqual([r["menu_path"] for r in records], [[0], [0, 0], [0, 1], [0, 1, 0], [1]])
        self.assertEqual(records[1]["command_id"], 101)
        self.assertEqual(records[1]["source"], "開\tCtrl+O")
        self.assertIsNone(records[0]["command_id"])
        long_records = menu_entries(standard_menu("A substantially longer caption"))
        self.assertEqual([r["identity"] for r in records], [r["identity"] for r in long_records])
        self.assertNotEqual(records[1]["relative"], long_records[1]["relative"])

    def test_extended_menu_ids_and_separators(self):
        records = menu_entries(extended_menu())
        self.assertEqual(records[0]["command_id"], 1000)
        self.assertEqual(records[0]["help_id"], 91)
        self.assertTrue(all(record["menu_help_id"] == 90 for record in records))
        changed = extended_menu()[:4] + struct.pack("<I", 0xAABBCCDD) + extended_menu()[8:]
        self.assertEqual(menu_entries(changed)[0]["menu_help_id"], 0xAABBCCDD)
        self.assertEqual(records[1]["command_id"], 0x10001)
        self.assertEqual(records[1]["state"], 8)
        self.assertFalse(records[2]["translatable"])

    def test_standard_dialog_controls_font_and_ordinals(self):
        records = dialog_entries(standard_dialog())
        self.assertEqual(len(records), 3)
        self.assertEqual(records[0]["font"]["typeface"], "Font Name")
        self.assertEqual(records[1]["source"], "はい")
        self.assertEqual(records[1]["creation_data_size"], 4)
        self.assertEqual(records[2]["title_ordinal"], 123)
        self.assertFalse(records[2]["translatable"])

    def test_extended_dialog_duplicate_static_ids(self):
        records = dialog_entries(extended_dialog())
        self.assertEqual(records[0]["font"]["charset"], 128)
        self.assertEqual(records[2]["source"], " Label 1")
        self.assertEqual(records[1]["control_id"], 0xFFFFFFFF)
        self.assertNotEqual(records[1]["identity"], records[2]["identity"])

    def test_malformed_resources_fail_instead_of_scanning_garbage(self):
        for parser, blob in ((menu_entries, standard_menu()), (menu_entries, extended_menu()),
                             (dialog_entries, standard_dialog()), (dialog_entries, extended_dialog())):
            with self.subTest(parser=parser.__name__, size=len(blob)):
                with self.assertRaises(ResourceFormatError):
                    parser(blob[:-1])
        with self.assertRaises(ResourceFormatError):
            menu_entries(struct.pack("<HH", 2, 0))

    def test_named_resource_keys_never_alias_ordinals_or_path_parts(self):
        names = [101, "101", "part/name", "part%2Fname", "名前"]
        errors = []
        records = extract_resources(FixturePE(4, [(name, standard_menu()) for name in names]), errors)
        self.assertEqual(errors, [])
        self.assertEqual(len({entry["key"] for entry in records}), len(records))
        keys = [records[index * 5]["key"] for index in range(len(names))]
        self.assertEqual(keys[:2], ["pe:menu/1041/101/path/0", "pe:menu/1041/name/101/path/0"])
        self.assertIn("name/part%2Fname/", keys[2])
        self.assertIn("name/part%252Fname/", keys[3])
        self.assertIn("name/%E5%90%8D%E5%89%8D/", keys[4])
        old = dict(records[5], key="pe:menu/1041/101/path/0")
        with self.assertRaises(ValueError):
            merge_entries([old], records[5:10])
        with self.assertRaises(ValueError):
            merge_entries([old], records)  # Old named key must not bind to numeric 101.

    def test_string_tables_are_complete_and_strict_utf16(self):
        valid = struct.pack("<H", 3) + " A ".encode("utf-16le") + b"\0\0" * 15
        self.assertEqual(list(string_table_entries(valid, 2)), [(16, 2, " A ")])
        for malformed in (valid[:-1], struct.pack("<HHH", 1, ord("A"), 100),
                          struct.pack("<HH", 1, 0xD800) + b"\0\0" * 15):
            with self.subTest(blob=malformed):
                with self.assertRaises(ResourceFormatError):
                    list(string_table_entries(malformed, 2))
                errors = []
                self.assertEqual(extract_resources(FixturePE(6, [(2, malformed)]), errors), [])
                self.assertEqual(len(errors), 1)
                self.assertEqual(errors[0]["resource_type"], "string")


class PairTests(unittest.TestCase):
    def setUp(self):
        self.entries = [{"key": "pe:string/1041/7", "source_type": "pe-resource",
                         "source": "Open\tCtrl+O\r\ndata\\path", "translation": "打开\tCtrl+O\r\ndata\\path"}]

    def test_multiline_paths_and_control_characters_roundtrip(self):
        text = render_pairs(self.entries)
        self.assertEqual(len(text.splitlines()), 4)
        self.assertEqual(import_pairs(text, self.entries)[self.entries[0]["key"]], self.entries[0]["translation"])

    def test_source_unknown_duplicate_and_missing_key_rejected(self):
        text = render_pairs(self.entries)
        mutations = [text.replace("Open", "Changed"), text.replace("/7", "/8"),
                     text + text, text.split("☆☆")[0], text.replace("\\r", "\\q")]
        for bad in mutations:
            with self.subTest(text=bad):
                with self.assertRaises(ValueError):
                    import_pairs(bad, self.entries)

    def test_reextract_preserves_targets_metadata_and_runtime_entries(self):
        prior = [dict(self.entries[0], reviewed=True), {"key": "runtime:x", "source_type": "runtime-api", "source": "Title", "translation": "标题"}]
        merged = merge_entries(prior, [dict(self.entries[0], translation="")])
        self.assertEqual(merged[0]["translation"], self.entries[0]["translation"])
        self.assertTrue(merged[0]["reviewed"])
        self.assertEqual(merged[1]["translation"], "标题")
        with self.assertRaises(ValueError):
            merge_entries(prior, [dict(self.entries[0], source="Different")])
        with self.assertRaises(ValueError):
            merge_entries(prior, [])

    def test_legacy_unescaped_backslash_remains_literal(self):
        entry = {"key": "old", "source": "data\\new", "translation": ""}
        text = "\n".join(["# Generated UI catalog.", "★★old★★ data\\new", "☆☆old☆☆ data\\new"])
        with self.assertRaises(ValueError):
            import_pairs(text, [entry])
        self.assertEqual(import_pairs(text, [entry], allow_legacy=True)["old"], "data\\new")

    def test_missing_format_header_cannot_change_target_escape_meaning(self):
        entries = [{"key": "plain", "source": "Open", "translation": "first\nsecond"}]
        text = render_pairs(entries)
        for malformed in (text.split("\n", 1)[1], text.replace("star-pair v2", "star-pair v3")):
            with self.assertRaises(ValueError):
                import_pairs(malformed, entries)
            with self.assertRaises(ValueError):
                import_pairs(malformed, entries, allow_legacy=True)

    def test_cli_target_import_and_invalid_input_preserves_outputs(self):
        with tempfile.TemporaryDirectory(prefix="ui-catalog-test-") as temp:
            folder = Path(temp)
            catalog, text = folder / "catalog.json", folder / "ui.txt"
            catalog.write_text(json.dumps({"schema_version": 2, "entries": [dict(self.entries[0], translation="")]}), encoding="utf-8")
            text.write_text(render_pairs(self.entries), encoding="utf-8")
            command = [sys.executable, str(Path(__file__).with_name("pe_ui_catalog.py")),
                       "--catalog", str(catalog), "--text", str(text), "--import-text"]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(catalog.read_text(encoding="utf-8"))["entries"][0]["translation"], self.entries[0]["translation"])
            text.write_text(text.read_text(encoding="utf-8").replace("Open", "Changed"), encoding="utf-8")
            before = catalog.read_bytes(), text.read_bytes()
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((catalog.read_bytes(), text.read_bytes()), before)

    def test_cli_legacy_upgrade_preserves_keys_and_requires_explicit_version(self):
        with tempfile.TemporaryDirectory(prefix="ui-catalog-legacy-test-") as temp:
            catalog, text = Path(temp) / "catalog.json", Path(temp) / "ui.txt"
            entry = {"key": "old-offset-key", "source": "data\\new", "translation": ""}
            legacy_text = "\n".join(["# Generated UI catalog.", "★★old-offset-key★★ data\\new",
                                     "☆☆old-offset-key☆☆ data\\new"])
            command = [sys.executable, str(Path(__file__).with_name("pe_ui_catalog.py")),
                       "--catalog", str(catalog), "--text", str(text), "--import-text"]
            for version in (None, 2, 99):
                original = {"entries": [entry]}
                if version is not None:
                    original["schema_version"] = version
                catalog.write_text(json.dumps(original), encoding="utf-8")
                text.write_text(legacy_text, encoding="utf-8")
                before = catalog.read_bytes(), text.read_bytes()
                result = subprocess.run(command, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual((catalog.read_bytes(), text.read_bytes()), before)
            catalog.write_text(json.dumps({"schema_version": 1, "entries": [entry]}), encoding="utf-8")
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            upgraded = json.loads(catalog.read_text(encoding="utf-8"))
            self.assertEqual(upgraded["schema_version"], 1)
            self.assertEqual(upgraded["text_format_version"], 2)
            self.assertEqual(upgraded["entries"][0], dict(entry, translation="data\\new"))
            self.assertEqual(import_pairs(text.read_text(encoding="utf-8"), [entry])[entry["key"]], "data\\new")
            text.write_text(legacy_text, encoding="utf-8")
            before = catalog.read_bytes(), text.read_bytes()
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((catalog.read_bytes(), text.read_bytes()), before)


class TraceLifecycleTests(unittest.TestCase):
    def run_trace(self, device, folder, *flags):
        argv = ["trace_ui.py", "--output", str(folder / "trace.jsonl"), "--duration", "0.001", *flags]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(trace_ui.frida, "get_local_device", return_value=device):
            return trace_ui.main()

    def test_failed_spawn_initialization_kills_even_with_keep_open(self):
        for stage in ("attach", "create_script", "load", "resume"):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory(prefix="ui-trace-test-") as temp:
                device = mock.Mock()
                device.spawn.return_value = 1234
                session = device.attach.return_value
                failures = {"attach": device.attach, "create_script": session.create_script,
                            "load": session.create_script.return_value.load, "resume": device.resume}
                failures[stage].side_effect = RuntimeError(stage)
                with self.assertRaisesRegex(RuntimeError, stage):
                    self.run_trace(device, Path(temp), "--exe", "fixture.exe", "--keep-open")
                device.kill.assert_called_once_with(1234)
                if stage != "attach":
                    session.detach.assert_called_once()

    def test_successful_keep_open_and_external_process_are_not_killed(self):
        with tempfile.TemporaryDirectory(prefix="ui-trace-test-") as temp:
            for flags in (("--exe", "fixture.exe", "--keep-open"), ("--pid", "4321")):
                device = mock.Mock()
                device.spawn.return_value = 1234
                self.assertEqual(self.run_trace(device, Path(temp), *flags), 0)
                device.kill.assert_not_called()
                device.attach.return_value.detach.assert_called_once()
            device = mock.Mock()
            device.attach.side_effect = RuntimeError("attach")
            with self.assertRaises(RuntimeError):
                self.run_trace(device, Path(temp), "--pid", "4321")
            device.kill.assert_not_called()

    def test_normal_spawn_cleanup_and_missing_input(self):
        with tempfile.TemporaryDirectory(prefix="ui-trace-test-") as temp:
            folder = Path(temp)
            device = mock.Mock()
            device.spawn.return_value = 1234
            self.assertEqual(self.run_trace(device, folder, "--exe", "fixture.exe"), 0)
            device.kill.assert_called_once_with(1234)
            device.reset_mock()
            with self.assertRaises(FileNotFoundError):
                self.run_trace(device, folder, "--exe", "fixture.exe", "--script", str(folder / "absent.js"))
            device.spawn.assert_not_called()


if __name__ == "__main__":
    unittest.main()
