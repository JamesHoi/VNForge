"""Windows-only regression fixtures: no game, desktop switching, focus, or input.

The GUI fixture creates a delayed ordinary window only on a named hidden desktop.

Run: python -m unittest discover -s <this-directory> -p test_windows_desktop_process.py -v
"""
from __future__ import annotations

import ast
import ctypes
from ctypes import wintypes as w
import contextlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock
import uuid

import windows_desktop_process as desktop


CHILD = r'''
import ctypes, ctypes.wintypes as w, json, os, sys, time
u = ctypes.WinDLL("user32", use_last_error=True)
k = ctypes.WinDLL("kernel32", use_last_error=True)
u.GetThreadDesktop.argtypes = [w.DWORD]
u.GetThreadDesktop.restype = w.HANDLE
k.GetCurrentThreadId.restype = w.DWORD
u.GetUserObjectInformationW.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
u.GetUserObjectInformationW.restype = w.BOOL
handle = u.GetThreadDesktop(k.GetCurrentThreadId())
buf = ctypes.create_unicode_buffer(512)
size = w.DWORD()
if not u.GetUserObjectInformationW(handle, 2, buf, ctypes.sizeof(buf), ctypes.byref(size)):
    raise ctypes.WinError(ctypes.get_last_error())
with open(sys.argv[1], "w", encoding="utf-8") as stream:
    json.dump({"desktop": buf.value, "cwd": os.getcwd(), "args": sys.argv[2:]}, stream)
if "--hold" in sys.argv:
    time.sleep(30)
if "--gui" in sys.argv:
    u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.HMENU, w.HINSTANCE, ctypes.c_void_p]
    u.CreateWindowExW.restype = w.HWND
    u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
    u.ShowWindow.restype = w.BOOL
    u.PeekMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT]
    u.PeekMessageW.restype = w.BOOL
    u.TranslateMessage.argtypes = [ctypes.POINTER(w.MSG)]
    u.DispatchMessageW.argtypes = [ctypes.POINTER(w.MSG)]
    u.DispatchMessageW.restype = w.LPARAM
    u.DestroyWindow.argtypes = [w.HWND]
    overlay = None
    if "--overlay" in sys.argv:
        wndproc_type = ctypes.WINFUNCTYPE(w.LPARAM, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", w.UINT), ("lpfnWndProc", wndproc_type),
                        ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                        ("hInstance", w.HINSTANCE), ("hIcon", w.HANDLE), ("hCursor", w.HANDLE),
                        ("hbrBackground", w.HANDLE), ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]
        u.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        u.DefWindowProcW.restype = w.LPARAM
        wndproc = wndproc_type(u.DefWindowProcW)
        klass = WNDCLASSW()
        klass.lpfnWndProc = wndproc
        klass.lpszClassName = "UAC_InputIndicatorOverlayWnd"
        u.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
        u.RegisterClassW.restype = w.ATOM
        if not u.RegisterClassW(ctypes.byref(klass)):
            raise ctypes.WinError(ctypes.get_last_error())
        overlay = u.CreateWindowExW(0, klass.lpszClassName, "Codex OS overlay fixture", 0x80000000, 0, 0, 63, 63, None, None, None, None)
        if not overlay:
            raise ctypes.WinError(ctypes.get_last_error())
        u.ShowWindow(overlay, 5)
    time.sleep(1)
    hwnd = u.CreateWindowExW(0, "STATIC", "Codex delayed GUI fixture", 0x00CF0000, 20, 20, 320, 180, None, None, None, None)
    if not hwnd:
        raise ctypes.WinError(ctypes.get_last_error())
    u.ShowWindow(hwnd, 5)
    small = None
    if overlay:
        small = u.CreateWindowExW(0, "STATIC", "Codex small utility fixture", 0x80000000, 0, 0, 50, 50, None, None, None, None)
        u.ShowWindow(small, 5)
    with open(sys.argv[1], "w", encoding="utf-8") as stream:
        json.dump({"desktop": buf.value, "hwnd": hwnd, "overlay": overlay, "small": small}, stream)
    message = w.MSG()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        while u.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
            u.TranslateMessage(ctypes.byref(message))
            u.DispatchMessageW(ctypes.byref(message))
        time.sleep(0.02)
    u.DestroyWindow(hwnd)
    if small:
        u.DestroyWindow(small)
    if overlay:
        u.DestroyWindow(overlay)
'''


def current_desktop_name():
    get_thread = desktop._prototype(desktop._user32, "GetThreadDesktop", [w.DWORD], w.HANDLE)
    get_tid = desktop._prototype(desktop._kernel32, "GetCurrentThreadId", [], w.DWORD)
    get_info = desktop._prototype(desktop._user32, "GetUserObjectInformationW",
                                  [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)], w.BOOL)
    buf = ctypes.create_unicode_buffer(512)
    size = w.DWORD()
    if not get_info(get_thread(get_tid()), 2, buf, ctypes.sizeof(buf), ctypes.byref(size)):
        raise ctypes.WinError(ctypes.get_last_error())
    return buf.value


def handle_count():
    current = desktop._prototype(desktop._kernel32, "GetCurrentProcess", [], w.HANDLE)
    count = desktop._prototype(desktop._kernel32, "GetProcessHandleCount", [w.HANDLE, ctypes.POINTER(w.DWORD)], w.BOOL)
    value = w.DWORD()
    if not count(current(), ctypes.byref(value)):
        raise ctypes.WinError(ctypes.get_last_error())
    return value.value


def handle_is_closed(handle):
    get_info = desktop._prototype(desktop._kernel32, "GetHandleInformation", [w.HANDLE, ctypes.POINTER(w.DWORD)], w.BOOL)
    flags = w.DWORD()
    ctypes.set_last_error(0)
    result = get_info(handle, ctypes.byref(flags))
    return not result and ctypes.get_last_error() == 6  # ERROR_INVALID_HANDLE


def route_functions():
    # Load only the integration functions, without OCR/input library side effects.
    path = Path(__file__).with_name("windows_route_smoke.py")
    names = {"launch_game", "wait_for_launched_window", "ensure_running_window",
             "attach_record_target", "find_window", "smoke_test", "main", "run_command", "find_window_for_pid",
             "user32", "kernel32", "get_window_text", "get_window_rect", "is_window_visible",
             "get_process_id", "get_class_name", "get_process_name", "get_client_size"}
    tree = ast.parse(path.read_text(encoding="utf-8"))
    selected = [ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0)]
    selected += [node for node in tree.body if (isinstance(node, ast.FunctionDef) and node.name in names)
                 or (isinstance(node, ast.ClassDef) and node.name == "WindowInfo")
                 or (isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "IGNORE_WINDOW_CLASSES" for t in node.targets))]
    module = ast.fix_missing_locations(ast.Module(body=selected, type_ignores=[]))
    namespace = {"Path": Path, "subprocess": subprocess, "DesktopProcess": desktop.DesktopProcess,
                 "ctypes": ctypes, "time": time, "dataclass": dataclass,
                 "enum_windows_for_desktop": desktop.enum_windows_for_desktop,
                 "desktop_scope": desktop.desktop_scope,
                 "launch_process": desktop.launch_process, "open_desktop": desktop.open_desktop,
                 "close_desktop": desktop.close_desktop, "validate_desktop_name": desktop.validate_desktop_name}
    exec(compile(module, str(path), "exec"), namespace)
    return namespace


class DesktopLaunchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="route desktop fixture ")
        self.root = Path(self.tmp.name)
        self.child = self.root / "report desktop.py"
        self.child.write_text(CHILD, encoding="utf-8")
        self.output = self.root / "result.json"
        self.name = "CodexRouteFixture_" + uuid.uuid4().hex
        self.pythonw = Path(sys.executable).with_name("pythonw.exe")
        if not self.pythonw.exists():
            self.skipTest("pythonw.exe is required to avoid displaying any console")
        self.args = [str(self.pythonw), str(self.child), str(self.output), "spaces and 汉字", 'embedded"quote']
        self.parent_desktop = current_desktop_name()

    def tearDown(self):
        self.tmp.cleanup()

    def read_output(self):
        result = json.loads(self.output.read_text(encoding="utf-8"))
        self.assertEqual(result["cwd"], str(self.root))
        self.assertEqual(result["args"], self.args[3:])
        self.assertEqual(current_desktop_name(), self.parent_desktop)
        return result

    def assert_desktop_closed(self):
        with self.assertRaises(OSError):
            desktop.open_desktop(self.name)

    def test_reproduce_ignored_subprocess_lpDesktop(self):
        handle = desktop.create_desktop(self.name)
        try:
            startup = subprocess.STARTUPINFO()
            startup.lpDesktop = self.name
            with subprocess.Popen(self.args, cwd=self.root, startupinfo=startup) as child:
                self.assertEqual(child.wait(timeout=10), 0)
            actual = self.read_output()["desktop"]
            self.assertEqual(actual, self.parent_desktop)
            self.assertNotEqual(actual, self.name)
            print(f"Legacy reproduction: requested={self.name}, actual={actual}")
        finally:
            desktop.close_desktop(handle)

    def test_empty_desktop_then_delayed_gui_attaches_by_pid(self):
        route = route_functions()
        process = desktop.launch_process(self.args + ["--gui"], self.root, self.name)
        try:
            # No window exists until the child waits a full second.
            ctypes.set_last_error(5)  # A stale caller error must not poison an empty result.
            self.assertEqual(desktop.enum_windows_for_desktop(process._desktop_handle), [])
            started = time.monotonic()
            window = route["find_window_for_pid"](process.pid, "Codex delayed GUI fixture", 10, process._desktop_handle)
            elapsed = time.monotonic() - started
            self.assertEqual(window.process_id, process.pid)
            self.assertEqual(window.title, "Codex delayed GUI fixture", repr(window))
            self.assertGreater(elapsed, 0.5)
            self.assertIsNone(process.poll())
            self.assertEqual(current_desktop_name(), self.parent_desktop)
            self.assertIn(window.hwnd, desktop.enum_windows_for_desktop(process._desktop_handle))
            report = json.loads(self.output.read_text(encoding="utf-8"))
            self.assertEqual(report["desktop"], self.name)
            self.assertEqual(report["hwnd"], window.hwnd)
            print(f"Delayed GUI attached: pid={process.pid}, desktop={self.name}, elapsed={elapsed:.2f}s")
        finally:
            process.terminate()
            process.wait(timeout=5)
            process.close()
        self.assert_desktop_closed()

    def test_cross_desktop_hwnd_requires_caller_desktop_handle(self):
        route = route_functions()
        get_rect = desktop._prototype(desktop._user32, "GetClientRect", [w.HWND, ctypes.POINTER(w.RECT)], w.BOOL)
        process = desktop.launch_process(self.args + ["--gui"], self.root, self.name)
        reopened = None
        try:
            window = route["find_window_for_pid"](process.pid, "Codex delayed GUI fixture", 10, process._desktop_handle)
            rect = w.RECT()
            self.assertTrue(get_rect(window.hwnd, ctypes.byref(rect)))
            desktop.close_desktop(process._desktop_handle)
            process._desktop_handle = None
            ctypes.set_last_error(0)
            without_handle = bool(get_rect(window.hwnd, ctypes.byref(rect)))
            error = ctypes.get_last_error()
            self.assertFalse(without_handle)
            self.assertEqual(error, 1400)
            self.assertIsNone(process.poll())
            reopened = desktop.open_desktop(self.name)
            self.assertIn(window.hwnd, desktop.enum_windows_for_desktop(reopened))
            self.assertTrue(get_rect(window.hwnd, ctypes.byref(rect)))
            self.assertGreater(rect.right, 0)
            print(f"Live HWND access: last caller desktop handle closed -> winerror={error}; reopened -> usable")
        finally:
            desktop.close_desktop(reopened)
            process.terminate()
            process.wait(timeout=5)
            process.close()

    def test_pid_selection_skips_early_overlay_and_prefers_main_client_area(self):
        route = route_functions()
        process = desktop.launch_process(self.args + ["--gui", "--overlay"], self.root, self.name)
        try:
            started = time.monotonic()
            # No title filter: the main window must win by class/client selection.
            window = route["find_window_for_pid"](process.pid, None, 10, process._desktop_handle)
            self.assertEqual(window.title, "Codex delayed GUI fixture", repr(window))
            self.assertGreater(time.monotonic() - started, 0.5)
            report = json.loads(self.output.read_text(encoding="utf-8"))
            self.assertNotEqual(window.hwnd, report["overlay"])
            self.assertNotEqual(window.hwnd, report["small"])
            self.assertIn(report["overlay"], desktop.enum_windows_for_desktop(process._desktop_handle))
        finally:
            process.terminate()
            process.wait(timeout=5)
            process.close()

    def test_cli_scope_keeps_real_hwnd_valid_through_capture_and_error(self):
        import argparse
        get_rect = desktop._prototype(desktop._user32, "GetClientRect", [w.HWND, ctypes.POINTER(w.RECT)], w.BOOL)
        open_process = desktop._prototype(desktop._kernel32, "OpenProcess", [w.DWORD, w.BOOL, w.DWORD], w.HANDLE)
        for fail_capture in (False, True):
            with self.subTest(fail_capture=fail_capture):
                route = route_functions()
                process = desktop.launch_process(self.args + ["--gui"], self.root, self.name)
                # Separate process handle for fixture cleanup after attachment
                # releases the launch owner. This does not hold a desktop handle.
                monitor_handle = open_process(0x100000 | 0x1000 | 1, False, process.pid)
                self.assertTrue(monitor_handle)
                monitor = desktop.DesktopProcess(monitor_handle, process.pid, None, self.args)
                captured = []
                route.update(argparse=argparse, DEFAULT_RECORDING=Path("fixture.json"), DEFAULT_OUTPUT_DIR=self.root,
                             launch_game=mock.Mock(return_value=process), ensure_parent=mock.Mock())

                def capture(info):
                    rect = w.RECT()
                    self.assertTrue(get_rect(info.hwnd, ctypes.byref(rect)))
                    self.assertGreater(rect.right, 0)
                    captured.append(info)
                    if fail_capture:
                        raise RuntimeError("fixture capture error")
                    return mock.Mock(save=lambda _path: self.assertTrue(get_rect(info.hwnd, ctypes.byref(rect))))

                route["capture_window_image"] = capture
                command = ["capture", "--exe", str(self.pythonw), "--desktop-name", self.name]
                try:
                    if fail_capture:
                        with self.assertRaisesRegex(RuntimeError, "fixture capture error"):
                            route["main"](command)
                    else:
                        self.assertEqual(route["main"](command), 0)
                    self.assertEqual(len(captured), 1)
                    self.assertIsNone(process._desktop_handle)
                    self.assertIsNone(monitor.poll())
                    rect = w.RECT()
                    ctypes.set_last_error(0)
                    self.assertFalse(get_rect(captured[0].hwnd, ctypes.byref(rect)))
                    self.assertEqual(ctypes.get_last_error(), 1400)
                finally:
                    monitor.terminate()
                    monitor.wait(timeout=5)
                    monitor.close()
                    process.close()
                self.assert_desktop_closed()

    def test_cli_attach_scope_never_creates_missing_desktop(self):
        import argparse
        route = route_functions()
        route.update(argparse=argparse, DEFAULT_RECORDING=Path("fixture.json"), DEFAULT_OUTPUT_DIR=self.root)
        route["run_command"] = mock.Mock()
        with mock.patch.object(desktop, "create_desktop") as create:
            with self.assertRaises(OSError):
                route["main"](["capture", "--desktop-name", self.name, "--window-title", "fixture"])
            create.assert_not_called()
        route["run_command"].assert_not_called()

    def test_invalid_and_access_denied_desktops_keep_exact_winerror(self):
        handle = desktop.create_desktop(self.name)
        desktop.close_desktop(handle)
        with mock.patch.object(desktop, "_enum_windows") as default_enum:
            with self.assertRaises(OSError) as invalid:
                desktop.enum_windows_for_desktop(handle)
            self.assertEqual(invalid.exception.winerror, 6)
            default_enum.assert_not_called()

        # Deterministic API error injection; do not change host desktop ACLs.
        def access_denied(*_args):
            ctypes.set_last_error(5)
            return 0

        with mock.patch.object(desktop, "_enum_desktop_windows", side_effect=access_denied), \
             mock.patch.object(desktop, "_enum_windows") as default_enum:
            with self.assertRaises(OSError) as denied:
                desktop.enum_windows_for_desktop(123)
            self.assertEqual(denied.exception.winerror, 5)
            self.assertIn("winerror=5", str(denied.exception))
            default_enum.assert_not_called()

    def test_hidden_child_uses_requested_desktop_and_handles_close(self):
        process = desktop.launch_process(self.args, self.root, self.name)
        owned_handle = process._handle
        try:
            self.assertEqual(process.wait(timeout=10), 0)
            self.assertEqual(self.read_output()["desktop"], self.name)
        finally:
            process.close()
        process.close()  # idempotent owner cleanup
        self.assertTrue(handle_is_closed(owned_handle))
        self.assert_desktop_closed()

    def test_no_desktop_preserves_subprocess_and_parent_desktop(self):
        process = desktop.launch_process(self.args, self.root)
        self.assertIsInstance(process, subprocess.Popen)
        with process:
            self.assertEqual(process.wait(timeout=10), 0)
        self.assertEqual(self.read_output()["desktop"], self.parent_desktop)

    def test_create_process_failure_closes_desktop(self):
        with mock.patch.object(desktop, "_close_desktop", wraps=desktop._close_desktop) as closed:
            with self.assertRaises(OSError):
                desktop.launch_process([str(self.root / "absent.exe")], self.root, self.name)
            closed.assert_called_once()
        self.assert_desktop_closed()

    def test_post_creation_failure_closes_process_thread_and_desktop(self):
        handles = []
        original_create = desktop._create_process

        def remember_create(*args):
            result = original_create(*args)
            if result:
                info = ctypes.cast(args[-1], ctypes.POINTER(desktop.PROCESS_INFORMATION)).contents
                handles.extend([info.hProcess, info.hThread])
            return result

        with mock.patch.object(desktop, "_create_process", side_effect=remember_create), \
             mock.patch.object(desktop, "_close_handle", wraps=desktop._close_handle) as closed, \
             mock.patch.object(desktop, "DesktopProcess", side_effect=RuntimeError("owner fixture failure")):
            with self.assertRaisesRegex(RuntimeError, "owner fixture failure"):
                desktop.launch_process(self.args + ["--hold"], self.root, self.name)
            self.assertEqual(len(handles), 2)
            for handle in handles:
                closed.assert_any_call(handle)
        for handle in handles:
            self.assertTrue(handle_is_closed(handle))
        self.assert_desktop_closed()

    def test_window_attachment_failure_terminates_child_and_releases_handles(self):
        route = route_functions()
        process = desktop.launch_process(self.args + ["--hold"], self.root, self.name)
        owned_handle = process._handle
        route["find_window_for_pid"] = mock.Mock(side_effect=SystemExit("fixture: no window"))
        with self.assertRaisesRegex(SystemExit, "fixture: no window"):
            route["wait_for_launched_window"](process, None, 0.1, self.name)
        self.assertIsNotNone(process.returncode)
        self.assertIsNone(process._handle)
        self.assertIsNone(process._desktop_handle)
        self.assertTrue(handle_is_closed(owned_handle))
        self.assert_desktop_closed()

    def test_repeated_launch_and_failure_have_no_handle_growth(self):
        def cycle():
            process = desktop.launch_process(self.args, self.root, self.name)
            try:
                self.assertEqual(process.wait(timeout=10), 0)
            finally:
                process.close()
            with self.assertRaises(OSError):
                desktop.launch_process([str(self.root / "absent.exe")], self.root, self.name)
            self.assert_desktop_closed()

        cycle()  # Win32 may lazily initialize process-wide objects on first use.
        before = handle_count()
        for _ in range(5):
            cycle()
        self.assertEqual(handle_count(), before)

    def test_missing_named_desktop_fails_without_default_lookup(self):
        route = route_functions()
        route["wait_for_window"] = mock.Mock()
        route["resolve_window_title"] = lambda *_: "fixture"
        with self.assertRaisesRegex(OSError, "refusing Default desktop fallback"):
            route["ensure_running_window"]("fixture", None, None, 0.1, self.name)
        route["wait_for_window"].assert_not_called()
        with self.assertRaisesRegex(ValueError, "title or launched process"):
            route["find_window"](None, desktop_handle=123)

    def test_replay_forwards_requested_desktop_to_launch(self):
        import argparse
        route = route_functions()
        route.update(argparse=argparse, DEFAULT_RECORDING=Path("fixture.json"), DEFAULT_OUTPUT_DIR=self.root)
        route["ensure_running_window"] = mock.Mock(return_value=object())
        route["replay_events"] = mock.Mock()
        self.assertEqual(route["main"](["replay", "--exe", str(self.pythonw), "--desktop-name", self.name]), 0)
        self.assertEqual(route["ensure_running_window"].call_args.kwargs["desktop_name"], self.name)

    def test_explicit_empty_desktop_never_launches_default(self):
        with mock.patch.object(desktop.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(ValueError, "nonempty desktop name"):
                desktop.launch_process(self.args, self.root, "")
            popen.assert_not_called()

        import argparse
        route = route_functions()
        route.update(argparse=argparse, DEFAULT_RECORDING=Path("fixture.json"), DEFAULT_OUTPUT_DIR=self.root)
        route["ensure_running_window"] = mock.Mock()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            route["main"](["replay", "--exe", str(self.pythonw), "--desktop-name", ""])
        self.assertEqual(error.exception.code, 2)
        route["ensure_running_window"].assert_not_called()

    def test_smoke_failure_closes_only_owned_non_kept_window(self):
        # No real windows or input: verify ownership and the initial_info fallback.
        for stage in ("ready", "replay"):
            for owned, keep_open, should_close in ((True, False, True), (False, False, False), (True, True, False)):
                with self.subTest(stage=stage, owned=owned, keep_open=keep_open):
                    route = route_functions()
                    window = object()
                    route.update(ensure_dir=mock.Mock(), ensure_running_window=mock.Mock(return_value=window),
                                 force_close_window=mock.Mock(), wait_for_window=mock.Mock(return_value=window),
                                 replay_events=mock.Mock(side_effect=RuntimeError("fixture replay failure")),
                                 wait_for_window_stable=mock.Mock(side_effect=RuntimeError("fixture ready failure")))
                    with self.assertRaisesRegex(RuntimeError, "fixture .* failure"):
                        route["smoke_test"](
                            recording=Path("fixture.json") if stage == "replay" else None,
                            window_title="fixture", expected=None, settle_seconds=0, startup_delay=0,
                            exe_path=Path("fixture.exe") if owned else None, window_timeout=1,
                            output_dir=self.root, input_mode="postmessage", min_confidence=0.35,
                            click_burst=1, click_hold_ms=0, click_interval_ms=0, ready_timeout=0,
                            ready_stable_seconds=0, min_client_width=1, min_client_height=1,
                            min_event_delay_ms=0, min_click_delay_ms=0, desktop_name=None, keep_open=keep_open,
                        )
                    if should_close:
                        route["force_close_window"].assert_called_once_with(window)
                    else:
                        route["force_close_window"].assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
