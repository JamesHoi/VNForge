from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from star_txt import StarRecord, StarTxtError, validate_path, validate_star_file, write_star_file


class StarTxtTests(unittest.TestCase):
    def test_write_and_validate_initialized_handoff(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "script.txt"
            result = write_star_file(
                [StarRecord("SCENE.ISM:00001234", "桜の花びら。")],
                output,
                header="Translator handoff",
            )
            self.assertEqual(1, result["record_count"])
            self.assertEqual(1, validate_star_file(output, require_initialized=True))

    def test_edited_target_is_valid_but_not_initialized(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "script.txt"
            write_star_file([StarRecord("id-1", "原文", "译文")], output)
            self.assertEqual(1, validate_star_file(output))
            with self.assertRaises(StarTxtError):
                validate_star_file(output, require_initialized=True)

    def test_reject_mismatched_pair(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "bad.txt"
            output.write_text("★★id-1★★ source\n☆☆id-2☆☆ source\n", encoding="utf-8")
            with self.assertRaises(StarTxtError):
                validate_star_file(output)

    def test_same_local_key_in_different_files_is_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            write_star_file([StarRecord("0x00000010", "A")], root / "a.txt")
            write_star_file([StarRecord("0x00000010", "B")], root / "b.txt")
            result = validate_path(root, require_initialized=True)
            self.assertEqual(2, result["file_count"])
            self.assertEqual(2, result["record_count"])


if __name__ == "__main__":
    unittest.main()
