"""Small Win32 process/desktop owner for hidden route launches.

No desktop switching or input is performed here.  The caller must close the
returned process owner, including when it intentionally leaves the child open.
"""
from __future__ import annotations

import ctypes
from contextlib import contextmanager
from ctypes import wintypes as w
import math
from pathlib import Path
import subprocess


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [
        ("cb", w.DWORD), ("lpReserved", w.LPWSTR), ("lpDesktop", w.LPWSTR),
        ("lpTitle", w.LPWSTR), ("dwX", w.DWORD), ("dwY", w.DWORD),
        ("dwXSize", w.DWORD), ("dwYSize", w.DWORD), ("dwXCountChars", w.DWORD),
        ("dwYCountChars", w.DWORD), ("dwFillAttribute", w.DWORD),
        ("dwFlags", w.DWORD), ("wShowWindow", w.WORD), ("cbReserved2", w.WORD),
        ("lpReserved2", ctypes.POINTER(w.BYTE)), ("hStdInput", w.HANDLE),
        ("hStdOutput", w.HANDLE), ("hStdError", w.HANDLE),
    ]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", w.HANDLE), ("hThread", w.HANDLE),
                ("dwProcessId", w.DWORD), ("dwThreadId", w.DWORD)]


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
DESKTOP_ACCESS = 0x0001 | 0x0002 | 0x0040 | 0x0080


def _prototype(dll, name, args, result):
    function = getattr(dll, name)
    function.argtypes = args
    function.restype = result
    return function


_open_desktop = _prototype(_user32, "OpenDesktopW", [w.LPCWSTR, w.DWORD, w.BOOL, w.DWORD], w.HANDLE)
_create_desktop = _prototype(_user32, "CreateDesktopW", [w.LPCWSTR, w.LPCWSTR, ctypes.c_void_p, w.DWORD, w.DWORD, ctypes.c_void_p], w.HANDLE)
_close_desktop = _prototype(_user32, "CloseDesktop", [w.HANDLE], w.BOOL)
_create_process = _prototype(_kernel32, "CreateProcessW", [w.LPCWSTR, w.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, w.BOOL, w.DWORD, ctypes.c_void_p, w.LPCWSTR, ctypes.POINTER(STARTUPINFOW), ctypes.POINTER(PROCESS_INFORMATION)], w.BOOL)
_close_handle = _prototype(_kernel32, "CloseHandle", [w.HANDLE], w.BOOL)
_wait = _prototype(_kernel32, "WaitForSingleObject", [w.HANDLE, w.DWORD], w.DWORD)
_exit_code = _prototype(_kernel32, "GetExitCodeProcess", [w.HANDLE, ctypes.POINTER(w.DWORD)], w.BOOL)
_terminate = _prototype(_kernel32, "TerminateProcess", [w.HANDLE, w.UINT], w.BOOL)
WNDENUMPROC = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
_enum_desktop_windows = _prototype(_user32, "EnumDesktopWindows", [w.HANDLE, WNDENUMPROC, w.LPARAM], w.BOOL)
_enum_windows = _prototype(_user32, "EnumWindows", [WNDENUMPROC, w.LPARAM], w.BOOL)


def _error(operation):
    code = ctypes.get_last_error()
    return ctypes.WinError(code, f"{operation}: {ctypes.FormatError(code)}")


def enum_windows_for_desktop(desktop_handle=None) -> list[int]:
    hwnds = []
    callback_errors = []

    @WNDENUMPROC
    def collect(hwnd, _lparam):
        try:
            hwnds.append(int(hwnd))
            return 1
        except BaseException as error:
            callback_errors.append(error)
            return 0

    ctypes.set_last_error(0)
    if desktop_handle is None:
        success = _enum_windows(collect, 0)
        operation = "EnumWindows"
    else:
        if not desktop_handle:
            raise ValueError("A named desktop requires a non-null handle; refusing Default desktop fallback")
        success = _enum_desktop_windows(desktop_handle, collect, 0)
        operation = f"EnumDesktopWindows(handle={int(desktop_handle):#x})"
    error = ctypes.get_last_error()
    if callback_errors:
        raise callback_errors[0]
    if not success:
        # Modern Windows returns FALSE/ERROR_SUCCESS for a valid empty desktop.
        # No callback stopped this enumeration. Keep waiting for its first window.
        # INVALID_HANDLE (6), ACCESS_DENIED (5), and all other real errors remain
        # fatal; never retry them by enumerating the caller's desktop instead.
        if error == 0 and not hwnds:
            return []
        raise ctypes.WinError(error, f"{operation} failed (winerror={error}); refusing Default desktop fallback: {ctypes.FormatError(error)}")
    return hwnds


def validate_desktop_name(name: str) -> str:
    # This helper creates desktops in the current window station only.
    if not name or "\\" in name or "\0" in name:
        raise ValueError("desktop_name must be a nonempty desktop name, without a window-station prefix")
    return name


def open_desktop(name: str):
    validate_desktop_name(name)
    handle = _open_desktop(name, 0, False, DESKTOP_ACCESS)
    if not handle:
        raise _error(f"OpenDesktopW({name!r}); refusing Default desktop fallback")
    return handle


def create_desktop(name: str):
    validate_desktop_name(name)
    # CreateDesktopW also opens an existing desktop with this name.
    handle = _create_desktop(name, None, None, 0, DESKTOP_ACCESS, None)
    if not handle:
        raise _error(f"CreateDesktopW({name!r}); refusing Default desktop fallback")
    return handle


def close_desktop(handle) -> None:
    if handle and not _close_desktop(handle):
        raise _error("CloseDesktop")


@contextmanager
def desktop_scope(name: str | None, *, create: bool = False):
    """Keep caller access to remote HWNDs alive through all route operations.

    Attach-only callers must leave create=False. This never changes the thread's
    desktop or the visible input desktop. Reopening after the last handle closed
    requires window enumeration again before using a previously seen HWND.
    """
    handle = None
    try:
        if name is not None:
            handle = create_desktop(name) if create else open_desktop(name)
        yield handle
    finally:
        close_desktop(handle)


class DesktopProcess:
    """Minimal Popen-like owner; close() releases handles, not the child."""

    def __init__(self, process_handle, pid, desktop_handle, args):
        self._handle = process_handle
        self._desktop_handle = desktop_handle
        self.pid = pid
        self.args = args
        self.returncode = None

    def poll(self):
        if self.returncode is not None:
            return self.returncode
        if not self._handle:
            raise ValueError("Process owner is closed")
        status = _wait(self._handle, 0)
        if status == 0x102:  # WAIT_TIMEOUT
            return None
        if status != 0:
            raise _error("WaitForSingleObject")
        code = w.DWORD()
        if not _exit_code(self._handle, ctypes.byref(code)):
            raise _error("GetExitCodeProcess")
        self.returncode = int(code.value)
        return self.returncode

    def wait(self, timeout=None):
        if self.returncode is not None:
            return self.returncode
        if not self._handle:
            raise ValueError("Process owner is closed")
        milliseconds = 0xFFFFFFFF if timeout is None else min(0xFFFFFFFE, max(0, math.ceil(timeout * 1000)))
        status = _wait(self._handle, milliseconds)
        if status == 0x102:
            raise subprocess.TimeoutExpired(self.args, timeout)
        if status != 0:
            raise _error("WaitForSingleObject")
        return self.poll()

    def terminate(self):
        if self.poll() is None and not _terminate(self._handle, 1):
            # The process may have exited between poll and TerminateProcess.
            if self.poll() is None:
                raise _error("TerminateProcess")

    kill = terminate

    def close(self):
        try:
            if self._handle:
                if not _close_handle(self._handle):
                    raise _error("CloseHandle(process)")
                self._handle = None
        finally:
            if self._desktop_handle:
                close_desktop(self._desktop_handle)
                self._desktop_handle = None

    def __del__(self):
        try:
            self.close()
        except Exception:
            pass


def launch_process(args: list[str], cwd: str | Path, desktop_name: str | None = None):
    if desktop_name is None:
        return subprocess.Popen(args, cwd=str(cwd), startupinfo=None)
    desktop = create_desktop(desktop_name)
    info = PROCESS_INFORMATION()
    try:
        startup = STARTUPINFOW()
        startup.cb = ctypes.sizeof(startup)
        startup.lpDesktop = desktop_name
        command = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
        # No inherited handles, console, window-station switch, or foreground input.
        # The environment is inherited, and cwd matches the normal Popen path.
        if not _create_process(args[0], command, None, None, False, 0x08000000,
                               None, str(cwd), ctypes.byref(startup), ctypes.byref(info)):
            raise _error(f"CreateProcessW({args[0]!r}, desktop={desktop_name!r})")
        if not _close_handle(info.hThread):
            raise _error("CloseHandle(thread)")
        info.hThread = None
        process = DesktopProcess(info.hProcess, int(info.dwProcessId), desktop, args)
        info.hProcess = None
        desktop = None
        return process
    except BaseException:
        # A child created before a subsequent failure must not be left running.
        if info.hProcess:
            _terminate(info.hProcess, 1)
            _wait(info.hProcess, 5000)
        raise
    finally:
        if info.hThread:
            _close_handle(info.hThread)
        if info.hProcess:
            _close_handle(info.hProcess)
        close_desktop(desktop)
