"""Only synthetic hidden desktop fixtures. Optional --silent-check plays PCM zeroes."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
import uuid
from unittest import mock

from owned_game import GameJob
from windows_desktop_process import desktop_scope
from route_audio import owns_session, launch_for_route, route_scope
import win32job
import win32api
import win32event


def launch_child(destination, mode):
    if mode == "audio":
        cmd = [sys.executable, "-B", str(Path(__file__).with_name("test_route_audio.py")), "--child"]
    else:
        from test_windows_desktop_process import CHILD
        cmd = [sys.executable, "-B", "-c", CHILD, str(destination), "--gui"]
    child = subprocess.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW)
    Path(str(destination) + ".pid").write_text(str(child.pid))


def args(dest, mode):
    return [sys.executable, "-B", str(Path(__file__).resolve()), "--parent", str(dest), mode]


class JobTests(unittest.TestCase):
    def test_relaunch_stays_owned_after_parent_exit(self):
        from probe_capture import wait_owned
        desktop = "Capture_" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory() as tmp, desktop_scope(desktop, create=True) as handle:
            path = Path(tmp) / "info.json"
            p = GameJob(args(path, "gui"), tmp, desktop)
            monitor = None
            try:
                info = wait_owned(p, handle, 10, {})
                pid = int(Path(str(path) + ".pid").read_text())
                self.assertNotEqual(pid, p.pid)
                self.assertEqual(info.process_id, pid)
                self.assertEqual(json.loads(path.read_text())["desktop"], desktop)
                self.assertIsNone(p.poll())
                self.assertTrue(owns_session(p, 0, pid))
                self.assertFalse(owns_session(p, 0, os.getpid()))
                self.assertFalse(p.owns_pid(os.getpid()))
                self.assertNotIn(p.pid, p.members())
                monitor = win32api.OpenProcess(0x100000, False, pid)
            finally:
                p.close()
            try:
                self.assertEqual(win32event.WaitForSingleObject(monitor, 5000), 0)
            finally:
                monitor.Close()

    def test_failed_assignment_does_not_run_payload(self):
        desktop = "Capture_" + uuid.uuid4().hex
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "unexpected.json"
            with mock.patch.object(win32job, "AssignProcessToJobObject", side_effect=OSError("denied")):
                with self.assertRaisesRegex(OSError, "denied"):
                    GameJob(args(path, "gui"), tmp, desktop)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_foreign_image_is_not_an_owned_audio_session(self):
        class Fixture:
            def poll(self): return None
            def owns_pid(self, pid): return False
            def members(self): return (310,)
        with self.assertRaisesRegex(RuntimeError, "Different executable"):
            owns_session(Fixture(), 0, 310)
        self.assertFalse(owns_session(Fixture(), 0, 311))


class ProbeVerdictTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(pid=11, samples=[dict(status="usable", pid=12)],
                         audio=dict(status="verified", registered=True, armed_before_launch=True,
                                    remaining_pids=[], owned_pids=[11, 12], errors=[],
                                    sessions=[dict(pid=12, muted=True, checks=2,
                                                   restored_after_process_exit=True)]))

    def check_verdict(self, reason=None):
        from probe_capture import assess_samples
        assess_samples(self.data, len(self.data["samples"]))
        self.assertEqual(self.data["status"], "blocked" if reason else "sampled")
        self.assertEqual(self.data["blocking_reasons"], [reason] if reason else [])

    def test_only_the_launcher_was_muted(self):
        self.check_verdict()
        self.data["audio"]["sessions"][0]["pid"] = 11
        self.check_verdict("window_audio_pid_mismatch")

    def test_dialog_and_engine_preview_never_replace_client_frames(self):
        self.data["samples"][0]["window_class"] = "#32770"
        self.data["diagnostics"] = {"frames": [{"valid": True}]}
        self.check_verdict("incomplete_client_frames")
        self.assertEqual(self.data["usable"], 0)

    def test_live_descendant_or_unverified_restore_blocks_result(self):
        self.data["audio"]["remaining_pids"] = [12]
        self.check_verdict("unverified_mute")
        self.data["audio"]["remaining_pids"] = []
        self.data["audio"]["sessions"][0]["restored_after_process_exit"] = False
        self.check_verdict("unverified_mute")

    def test_change_only_required_for_a_moving_route(self):
        self.data["samples"].extend([dict(status="usable", pid=12, changed=value)
                                     for value in (True, False)])
        self.check_verdict()
        self.data["require_change"] = True
        self.check_verdict("expected_change_missing")


def check_audio():
    desktop = "Capture_" + uuid.uuid4().hex
    with tempfile.TemporaryDirectory() as tmp, desktop_scope(desktop, create=True):
        dest = Path(tmp) / "child"
        with route_scope(Path(sys.executable)) as guard:
            p = launch_for_route(GameJob, args(dest, "audio"), tmp, desktop)
            p.wait(timeout=15)
            pid = int(Path(str(dest) + ".pid").read_text())
        result = guard.record
        assert result["status"] == "verified" and not result["remaining_pids"], result
        assert set(result["owned_pids"]) == {pid, p.pid}, result
        assert pid != p.pid and result["sessions"]
        assert all(item["pid"] == pid and item["muted"] and item["checks"] > 1 and
                   item["restored_after_process_exit"] for item in result["sessions"]), result


if __name__ == "__main__":
    if sys.argv[1:2] == ["--parent"]:
        launch_child(Path(sys.argv[2]), sys.argv[3])
    elif sys.argv[1:] == ["--silent-check"]:
        check_audio()
    else:
        unittest.main()
