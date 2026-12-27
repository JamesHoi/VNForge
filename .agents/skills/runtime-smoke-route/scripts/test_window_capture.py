"""Synthetic RGB fixtures. No game data, audio or desktop access."""
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock

from PIL import Image, ImageDraw
import window_capture as wc


def scene(color="teal", size=(800, 600)):
    frame = Image.new("RGB", size, color)
    draw = ImageDraw.Draw(frame)
    draw.rectangle((55, 32, 713, 452), fill="#182f60")
    for x in range(114, 690, 20):
        draw.rectangle((x, 219, x+9, 243), fill="#fffcc5")
    return frame


class FrameTests(unittest.TestCase):
    def reject(self, image, expected):
        status = wc.evaluate(image)
        self.assertFalse(status["valid"], status)
        self.assertEqual(status["reason"], expected)

    @unittest.skipUnless(sys.platform == "win32", "uses the Windows probe wrapper")
    def test_preview_is_separate_from_presentation(self):
        import tempfile
        from probe_capture import collect_previews, probe
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            output = path / "result"
            output.mkdir()
            scene().save(path / "vnf-preview-1.bmp")
            Image.new("RGB", (800,600), "white").save(path / "vnf-preview-2.bmp")
            (path / "vnf-preview-3.bmp").write_bytes(b"not an image")
            data = collect_previews(path, output)
            self.assertIs(data["presentation_proven"], False)
            self.assertEqual([s["valid"] for s in data["frames"]], [True,False,False])
            self.assertEqual(len(list(output.glob("*.png"))), 1)
            stub = path / "stub"
            stub.write_bytes(b"dummy")
            with self.assertRaisesRegex(ValueError, "stale previews"):
                probe(stub, path / "stale", read_kag_previews=True)
            self.assertFalse((path / "stale").exists())

    def test_flat_and_near_flat(self):
        for color, reason in (("black","black"),("white","white"),("#346799","flat"),
                              ("#fffefd","white"),("#000203","black")):
            self.reject(Image.new("RGB", (480,320), color), reason)

    def test_transparent_and_tiny(self):
        self.reject(Image.new("RGBA",(600,480)), "transparent")
        self.reject(scene(size=(30,21)), "too-small")
        self.reject(None, "no-bitmap")

    def test_border_only(self):
        f = Image.new("RGB",(800,600))
        ImageDraw.Draw(f).rectangle((0,0,799,599), outline="#50fff0",width=2)
        self.reject(f, "black")

    def test_partial_dpi(self):
        frame = Image.new("RGB",(1000,750))
        frame.paste(scene(), (0,0))
        self.reject(frame, "partial-client")
        line = Image.new("RGB",frame.size)
        ImageDraw.Draw(line).line([(0,590),(800,590),(800,0)],fill="#4ecfef",width=2)
        self.assertFalse(wc.evaluate(line)["valid"])

    def test_valid_dark_content(self):
        f = Image.new("RGB",(800,600))
        d = ImageDraw.Draw(f)
        d.text((130,431),"A quiet evening in the mountains.",fill="white")
        self.assertTrue(wc.evaluate(f)["valid"])

    def test_dont_reject_normal_still(self):
        self.assertTrue(wc.evaluate(scene(), previous=scene())["valid"])
        self.assertEqual(wc.evaluate(scene(),previous=scene(),expect_change=True)["reason"],
                         "no-confirmed-change")

    def test_cursor_is_not_a_scene_change(self):
        f = scene()
        ImageDraw.Draw(f).rectangle((48,48,63,63),fill="yellow")
        self.assertFalse(wc.evaluate(f,previous=scene(),expect_change=True)["valid"])
        self.assertTrue(wc.evaluate(scene("red"),previous=scene(),expect_change=True)["valid"])

    def test_reference_shape(self):
        self.assertEqual(wc.evaluate(scene(),previous=scene(size=(640,480)),expect_change=True)["reason"],
                         "reference-size-mismatch")
        with self.assertRaises(ValueError):
            wc.choose(Mock(), expect_change=True)
        with self.assertRaises(ValueError):
            wc.choose(Mock(), previous=Image.new("RGB",(640,480)))

    def test_timeout_black_retry(self):
        probe = Mock(side_effect=[subprocess.TimeoutExpired(["worker"],1),Image.new("RGB",(800,600)),scene()])
        f, report = wc.choose(probe, methods=["first","second"], tries=2, interval=0)
        self.assertEqual(report["method"],"first")
        self.assertEqual([p["reason"] for p in report["attempts"]],["timeout","black","usable"])
        self.assertEqual(report["attempts"][-1]["sample"],2)

    def test_no_fallback_to_desktop(self):
        probe = Mock(side_effect=[OSError("blocked"), None])
        with self.assertRaises(wc.Unavailable) as ctx:
            wc.choose(probe,methods=["x","y"],tries=1)
        self.assertEqual(len(ctx.exception.report["attempts"]),2)
        self.assertFalse(any("ImageGrab" in Path(wc.__file__).with_name(f).read_text(encoding="utf-8")
                             for f in ("window_capture.py","windows_route_smoke.py")))

    def test_backend_competition(self):
        still, new = scene(), scene("red")
        f, report = wc.choose(Mock(side_effect=[still,new]), methods=["stale","changed"],
                              previous=still, expect_change=True, tries=1)
        self.assertEqual(report["method"],"changed")
        self.assertIs(f,new)
        self.assertEqual(report["attempts"][0]["reason"],"no-confirmed-change")

    def test_request_missing_or_wrong_pid(self):
        if sys.platform != "win32":
            self.skipTest("Win32 only")
        with self.assertRaises(OSError):
            wc.require_owner(0,os.getpid())


if __name__ == "__main__":
    unittest.main()
