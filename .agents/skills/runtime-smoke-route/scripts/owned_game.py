"""Own a private Windows test job across a launcher exiting and restarting its executable.

A new game starts suspended on the selected desktop. Bind its job before the
first instruction, then resume it. Never attach an existing process by name.
"""
from __future__ import annotations
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import subprocess
import time
import uuid

import pywintypes
import win32api
import win32con
import win32job
import winerror
import win32process

from windows_desktop_process import create_desktop, close_desktop

_kernel = c.WinDLL("kernel32", use_last_error=True)
_query_name = _kernel.QueryFullProcessImageNameW
_query_name.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
_query_name.restype = w.BOOL


def image_path(handle):
    size = w.DWORD(32768)
    name = c.create_unicode_buffer(size.value)
    if not _query_name(int(handle), 0, name, c.byref(size)):
        raise c.WinError(c.get_last_error())
    return Path(name.value).resolve()


class GameJob:
    """Minimal Popen interface whose lifetime covers the test job, not just its first PID."""
    def __init__(self, args, cwd, desktop_name):
        self.args = args
        self.image = Path(args[0]).resolve(strict=True)
        self.returncode = None
        self.job = self.initial = self._desktop_handle = None
        self.seen = set()
        thread = None
        try:
            self._desktop_handle = create_desktop(desktop_name)
            self.job = win32job.CreateJobObject(None, "VNForge_" + uuid.uuid4().hex)
            if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
                self.job.Close()
                self.job = None
                raise RuntimeError("Job already existed")
            level = win32job.JobObjectExtendedLimitInformation
            settings = win32job.QueryInformationJobObject(self.job, level)
            settings["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            win32job.SetInformationJobObject(self.job, level, settings)
            startup = win32process.STARTUPINFO()
            startup.lpDesktop = desktop_name
            flags = win32con.CREATE_SUSPENDED | subprocess.CREATE_NO_WINDOW
            self.initial, thread, self.pid, _ = win32process.CreateProcess(
                str(self.image), subprocess.list2cmdline(args), None, None, False, flags,
                None, str(cwd), startup)
            win32job.AssignProcessToJobObject(self.job, self.initial)
            if not self.owns_pid(self.pid):
                raise RuntimeError("Cannot verify ownership of the test process")
            if win32process.ResumeThread(thread) != 1:
                raise RuntimeError("Failed to start the owned test process")
        except BaseException:
            try:
                if self.initial:
                    win32api.TerminateProcess(self.initial, 1)
            finally:
                self.close()
            raise
        finally:
            if thread:
                thread.Close()

    def members(self):
        return tuple(win32job.QueryInformationJobObject(self.job, win32job.JobObjectBasicProcessIdList))

    def owns_pid(self, pid):
        if not pid or not self.job or pid not in self.members():
            return False
        try:
            proc = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            try:
                if not win32job.IsProcessInJob(proc, self.job) or image_path(proc) != self.image:
                    return False
            finally:
                proc.Close()
        except (OSError, pywintypes.error):
            if pid in self.members():
                raise
            return False
        self.seen.add(pid)
        return True

    def game_pids(self):
        return tuple(pid for pid in self.members() if self.owns_pid(pid))

    def poll(self):
        if self.returncode is None and not self.members():
            self.returncode = win32process.GetExitCodeProcess(self.initial)
        return self.returncode

    def wait(self, timeout=None):
        deadline = None if timeout is None else time.monotonic() + timeout
        while self.poll() is None:
            if deadline is not None and time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(self.args, timeout)
            time.sleep(.025)
        return self.returncode

    def terminate(self):
        if self.job and self.poll() is None:
            win32job.TerminateJobObject(self.job, 1)

    kill = terminate

    def close(self):
        for attr in ("job", "initial"):
            handle = getattr(self, attr)
            if handle:
                handle.Close()
                setattr(self, attr, None)
        if self._desktop_handle:
            close_desktop(self._desktop_handle)
            self._desktop_handle = None


def owned_pids(process):
    if isinstance(process, GameJob):
        return process.game_pids()
    return (process.pid,) if process.poll() is None else ()
