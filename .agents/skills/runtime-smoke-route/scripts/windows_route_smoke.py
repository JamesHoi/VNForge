#!/usr/bin/env python3
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes
import json
import subprocess
import sys
import time
import warnings
from dataclasses import asdict, dataclass
from pathlib import Path

from PIL import Image
from owned_game import GameJob
from pynput import keyboard, mouse
from pywinauto.application import Application
from rapidocr_onnxruntime import RapidOCR
from windows_desktop_process import DesktopProcess, close_desktop, create_desktop, desktop_scope, enum_windows_for_desktop, launch_process, open_desktop, validate_desktop_name

warnings.filterwarnings(
    "ignore",
    message=r"32-bit application should be automated using 32-bit Python.*",
    category=UserWarning,
)

DEFAULT_RECORDING = Path("04_Workspace") / "ocr_state" / "entry_recording.json"
DEFAULT_OUTPUT_DIR = Path("08_Asset") / "ocr"
DEFAULT_DESKTOP_NAME = "CodexSmokeDesktop"
ROUTE_AUDIO_GUARD_VERSION = 1
STOP_KEY = keyboard.Key.f8
IGNORE_WINDOW_CLASSES = {
    "CASCADIA_HOSTING_WINDOW_CLASS",
    "VirtualConsoleClass",
    "ConsoleWindowClass",
    "UAC_InputIndicatorOverlayWnd",
    "UAC Input Indicator",
}
IGNORE_PROCESS_NAMES = {
    "windowsterminal",
    "wt",
    "cmd",
    "powershell",
    "pwsh",
    "conemu",
    "conemuc64",
    "mintty",
    "bash",
    "sh",
    "python",
}

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_CLOSE = 0x0010
MK_LBUTTON = 0x0001
MK_RBUTTON = 0x0002
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
KEYEVENTF_KEYUP = 0x0002
VK_MENU = 0x12
SW_RESTORE = 9
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_SHOWWINDOW = 0x0040
PROCESS_TERMINATE = 0x0001
DESKTOP_CREATEWINDOW = 0x0002
DESKTOP_ENUMERATE = 0x0040
DESKTOP_WRITEOBJECTS = 0x0080
DESKTOP_READOBJECTS = 0x0001
DESKTOP_SWITCHDESKTOP = 0x0100
DESKTOP_ACCESS = (
    DESKTOP_CREATEWINDOW
    | DESKTOP_ENUMERATE
    | DESKTOP_WRITEOBJECTS
    | DESKTOP_READOBJECTS
    | DESKTOP_SWITCHDESKTOP
)


@dataclass
class WindowInfo:
    hwnd: int
    title: str
    left: int
    top: int
    right: int
    bottom: int
    class_name: str = ""
    process_name: str = ""
    process_id: int = 0


@dataclass
class RecordedEvent:
    delay: float
    kind: str
    payload: dict


def enable_dpi_awareness() -> None:
    user32 = ctypes.windll.user32
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass


enable_dpi_awareness()


def ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def ensure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


def user32():
    return ctypes.windll.user32


def kernel32():
    return ctypes.windll.kernel32


def get_window_text(hwnd: int) -> str:
    length = user32().GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32().GetWindowTextW(hwnd, buf, len(buf))
    return buf.value


def is_window_visible(hwnd: int) -> bool:
    return bool(user32().IsWindowVisible(hwnd))


def get_window_rect(hwnd: int) -> tuple[int, int, int, int]:
    rect = ctypes.wintypes.RECT()
    if not user32().GetWindowRect(hwnd, ctypes.byref(rect)):
        raise OSError(f"GetWindowRect failed: hwnd={hwnd}")
    return rect.left, rect.top, rect.right, rect.bottom


def get_client_size(hwnd: int) -> tuple[int, int]:
    rect = ctypes.wintypes.RECT()
    if not user32().GetClientRect(hwnd, ctypes.byref(rect)):
        raise OSError(f"GetClientRect failed: hwnd={hwnd}")
    return rect.right - rect.left, rect.bottom - rect.top


def is_window(hwnd: int) -> bool:
    return bool(user32().IsWindow(hwnd))


def get_class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32().GetClassNameW(hwnd, buf, len(buf))
    return buf.value


def get_process_name(hwnd: int) -> str:
    pid = ctypes.wintypes.DWORD()
    user32().GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    kernel32 = ctypes.windll.kernel32
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        name_buf = ctypes.create_unicode_buffer(260)
        size = ctypes.wintypes.DWORD(len(name_buf))
        if ctypes.windll.psapi.GetModuleBaseNameW(handle, None, name_buf, size):
            return name_buf.value
    finally:
        kernel32.CloseHandle(handle)
    return ""


def get_process_id(hwnd: int) -> int:
    pid = ctypes.wintypes.DWORD()
    user32().GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def find_window(title_substring: str | None, desktop_handle=None) -> WindowInfo:
    if not title_substring:
        if desktop_handle:
            raise ValueError("A title or launched process is required on a named desktop")
        hwnd = user32().GetForegroundWindow()
        if not hwnd:
            raise SystemExit("No foreground window found")
        title = get_window_text(hwnd)
        left, top, right, bottom = get_window_rect(hwnd)
        return WindowInfo(hwnd=hwnd, title=title, left=left, top=top, right=right, bottom=bottom)

    matches: list[WindowInfo] = []

    for hwnd in enum_windows_for_desktop(desktop_handle):
        if not is_window_visible(hwnd):
            continue
        title = get_window_text(hwnd)
        if title_substring.lower() in title.lower():
            left, top, right, bottom = get_window_rect(hwnd)
            matches.append(
                WindowInfo(
                    hwnd=int(hwnd),
                    title=title,
                    left=left,
                    top=top,
                    right=right,
                    bottom=bottom,
                    class_name=get_class_name(hwnd),
                    process_name=get_process_name(hwnd),
                    process_id=get_process_id(hwnd),
                )
            )
    if not matches:
        raise SystemExit(f'No visible window matches "{title_substring}"')
    filtered = [
        item
        for item in matches
        if item.class_name not in IGNORE_WINDOW_CLASSES
        and item.process_name.lower() not in IGNORE_PROCESS_NAMES
    ]
    if filtered:
        matches = filtered
    else:
        titles = "; ".join(f'{item.title} [{item.class_name}/{item.process_name}]' for item in matches[:5])
        raise SystemExit(
            f'Only console/terminal windows matched "{title_substring}". '
            f"Current matches: {titles}"
        )
    title_lower = title_substring.lower()

    def score(item: WindowInfo):
        area = max(0, item.right - item.left) * max(0, item.bottom - item.top)
        exact = item.title.lower() == title_lower
        starts = item.title.lower().startswith(title_lower)
        return (
            1 if exact else 0,
            1 if starts else 0,
            -len(item.title),
            area,
        )

    matches.sort(key=score, reverse=True)
    return matches[0]


def find_window_for_pid(process_id: int, title_substring: str | None, timeout_seconds: float, desktop_handle=None) -> WindowInfo:
    deadline = time.perf_counter() + max(0.1, timeout_seconds)
    title_lower = title_substring.lower() if title_substring else None
    last_candidate_error = None
    while time.perf_counter() < deadline:
        matches: list[tuple[int, WindowInfo]] = []
        for hwnd in enum_windows_for_desktop(desktop_handle):
            try:
                if not is_window_visible(hwnd) or get_process_id(hwnd) != process_id:
                    continue
                title = get_window_text(hwnd)
                if title_lower and title_lower not in title.lower():
                    continue
                class_name = get_class_name(hwnd)
                if class_name in IGNORE_WINDOW_CLASSES:
                    continue
                client_width, client_height = get_client_size(hwnd)
                if client_width <= 0 or client_height <= 0:
                    continue
                left, top, right, bottom = get_window_rect(hwnd)
                info = WindowInfo(
                    hwnd=hwnd, title=title, left=left, top=top, right=right, bottom=bottom,
                    class_name=class_name, process_name=get_process_name(hwnd), process_id=process_id,
                )
                matches.append((client_width * client_height, info))
            except OSError as error:
                # A candidate may disappear during enumeration; the desktop
                # enumeration itself remains outside this per-window retry.
                last_candidate_error = f"hwnd={hwnd:#x}: {error}"
                continue
        if matches:
            matches.sort(key=lambda candidate: (candidate[0],
                (candidate[1].right - candidate[1].left) * (candidate[1].bottom - candidate[1].top),
                -len(candidate[1].title)), reverse=True)
            return matches[0][1]
        time.sleep(0.2)
    detail = f"; last candidate error: {last_candidate_error}" if last_candidate_error else ""
    raise SystemExit(f"Timed out waiting for process window for pid={process_id}{detail}")


def find_window_by_exe(exe_path: Path, title_substring: str | None, timeout_seconds: float) -> WindowInfo:
    deadline = time.perf_counter() + max(0.1, timeout_seconds)
    last_error: BaseException | None = None
    exe_path = exe_path.resolve()
    while time.perf_counter() < deadline:
        try:
            app = Application(backend="win32").connect(path=str(exe_path), timeout=1)
            if title_substring:
                spec = app.window(title=title_substring)
            else:
                spec = app.top_window()
            spec.wait("visible", timeout=1)
            wrapper = spec.wrapper_object()
            rect = wrapper.rectangle()
            return WindowInfo(
                hwnd=int(wrapper.handle),
                title=str(wrapper.window_text()),
                left=int(rect.left),
                top=int(rect.top),
                right=int(rect.right),
                bottom=int(rect.bottom),
                class_name=str(wrapper.class_name()),
                process_name=exe_path.stem,
                process_id=int(app.process),
            )
        except Exception as exc:
            last_error = exc
            time.sleep(0.2)
    if last_error is not None:
        raise SystemExit(f"Timed out waiting for window for {exe_path}: {last_error}")
    raise SystemExit(f"Timed out waiting for window for {exe_path}")


def wait_for_window(title_substring: str | None, timeout_seconds: float, desktop_handle=None) -> WindowInfo:
    deadline = time.perf_counter() + max(0.1, timeout_seconds)
    last_error: BaseException | None = None
    while time.perf_counter() < deadline:
        try:
            return find_window(title_substring, desktop_handle=desktop_handle)
        except SystemExit as exc:
            last_error = exc
            time.sleep(0.2)
    if last_error is not None:
        raise SystemExit(str(last_error))
    raise SystemExit("Timed out waiting for target window")


def is_foreground_window(hwnd: int) -> bool:
    foreground = user32().GetForegroundWindow()
    return bool(foreground) and int(foreground) == int(hwnd)


def focus_window(info: WindowInfo, timeout_seconds: float = 2.0) -> None:
    if is_foreground_window(info.hwnd):
        return

    try:
        wrapper = Application(backend="win32").connect(
            handle=info.hwnd,
            timeout=1,
        ).window(handle=info.hwnd).wrapper_object()
        wrapper.restore()
        wrapper.set_focus()
    except Exception:
        pass
    if is_foreground_window(info.hwnd):
        time.sleep(0.05)
        return

    deadline = time.perf_counter() + max(0.1, timeout_seconds)
    while time.perf_counter() < deadline:
        foreground = user32().GetForegroundWindow()
        current_thread = ctypes.windll.kernel32.GetCurrentThreadId()
        target_thread = user32().GetWindowThreadProcessId(info.hwnd, None)
        foreground_thread = (
            user32().GetWindowThreadProcessId(foreground, None) if foreground else 0
        )
        attached_threads: list[int] = []
        try:
            for thread_id in {int(target_thread), int(foreground_thread)}:
                if thread_id and thread_id != int(current_thread):
                    if user32().AttachThreadInput(current_thread, thread_id, True):
                        attached_threads.append(thread_id)
            user32().ShowWindow(info.hwnd, SW_RESTORE)
            user32().SetWindowPos(
                info.hwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
            )
            user32().BringWindowToTop(info.hwnd)
            # A synthetic Alt press permits a foreground transition on Windows
            # versions that reject a bare SetForegroundWindow call.
            user32().keybd_event(VK_MENU, 0, 0, 0)
            user32().SetForegroundWindow(info.hwnd)
            user32().SetActiveWindow(info.hwnd)
            user32().SetFocus(info.hwnd)
            try:
                user32().SwitchToThisWindow(info.hwnd, True)
            except Exception:
                pass
            user32().SetWindowPos(
                info.hwnd,
                HWND_NOTOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW,
            )
            user32().keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)
        finally:
            for thread_id in reversed(attached_threads):
                user32().AttachThreadInput(current_thread, thread_id, False)
        if is_foreground_window(info.hwnd):
            time.sleep(0.05)
            return
        time.sleep(0.05)
    foreground = user32().GetForegroundWindow()
    raise SystemExit(
        "Failed to make the game window foreground before input "
        f"(target=0x{info.hwnd:X}, foreground=0x{int(foreground or 0):X}). "
        "Replay stopped instead of clicking another application."
    )


def child_window_from_client_point(hwnd: int, client_x: int, client_y: int) -> tuple[int, int, int]:
    target = hwnd
    target_x = client_x
    target_y = client_y
    while True:
        pt = ctypes.wintypes.POINT(target_x, target_y)
        child = user32().ChildWindowFromPointEx(target, pt, 0)
        if not child or int(child) == int(target):
            return int(target), int(target_x), int(target_y)
        screen_x, screen_y = client_to_screen(target, target_x, target_y)
        target = int(child)
        target_x, target_y = screen_to_client(target, screen_x, screen_y)


def refresh_window_info(info: WindowInfo) -> WindowInfo:
    if info.process_id and get_process_id(info.hwnd) != info.process_id:
        raise OSError("window owner changed")
    left, top, right, bottom = get_window_rect(info.hwnd)
    return WindowInfo(
        hwnd=info.hwnd,
        title=get_window_text(info.hwnd),
        left=left,
        top=top,
        right=right,
        bottom=bottom,
        class_name=get_class_name(info.hwnd),
        process_name=info.process_name or get_process_name(info.hwnd),
        process_id=info.process_id or get_process_id(info.hwnd),
    )


def refresh_or_reacquire_window(
    info: WindowInfo,
    window_title: str | None = None,
    desktop_name: str | None = None,
    timeout_seconds: float = 5.0,
) -> WindowInfo:
    if is_window(info.hwnd) and (not info.process_id or get_process_id(info.hwnd) == info.process_id):
        try:
            refreshed = refresh_window_info(info)
            get_client_size(refreshed.hwnd)
            return refreshed
        except OSError:
            pass

    desktop_handle = open_desktop(desktop_name) if desktop_name is not None else None
    try:
        title = window_title or info.title or None
        if info.process_id:
            return find_window_for_pid(info.process_id, title, timeout_seconds, desktop_handle=desktop_handle)
        return wait_for_window(title, timeout_seconds, desktop_handle=desktop_handle)
    finally:
        close_desktop(desktop_handle)


def wait_for_window_stable(
    info: WindowInfo,
    settle_timeout: float,
    stable_seconds: float,
    min_client_width: int,
    min_client_height: int,
    poll_interval: float = 0.2,
) -> WindowInfo:
    if settle_timeout <= 0 or stable_seconds <= 0:
        return refresh_window_info(info)

    deadline = time.perf_counter() + max(settle_timeout, stable_seconds)
    stable_since: float | None = None
    last_signature: tuple[int, int, int, int, int, int] | None = None
    last_info = info

    while time.perf_counter() < deadline:
        if not is_window(info.hwnd):
            raise SystemExit("Target window disappeared before replay started")
        current = refresh_window_info(info)
        client_width, client_height = get_client_size(current.hwnd)
        signature = (
            current.left,
            current.top,
            current.right,
            current.bottom,
            client_width,
            client_height,
        )
        size_ready = client_width >= min_client_width and client_height >= min_client_height
        if size_ready and signature == last_signature:
            if stable_since is None:
                stable_since = time.perf_counter()
            elif time.perf_counter() - stable_since >= stable_seconds:
                return current
        else:
            stable_since = None
            last_signature = signature
        last_info = current
        time.sleep(max(0.05, poll_interval))

    return last_info


def screen_to_client(hwnd: int, x: int, y: int) -> tuple[int, int]:
    pt = ctypes.wintypes.POINT(x, y)
    if not user32().ScreenToClient(hwnd, ctypes.byref(pt)):
        left, top, _, _ = get_client_rect_screen(hwnd)
        return x - left, y - top
    return pt.x, pt.y


def client_to_screen(hwnd: int, x: int, y: int) -> tuple[int, int]:
    pt = ctypes.wintypes.POINT(x, y)
    if not user32().ClientToScreen(hwnd, ctypes.byref(pt)):
        left, top, _, _ = get_client_rect_screen(hwnd)
        return left + x, top + y
    return pt.x, pt.y


def get_client_rect_screen(hwnd: int) -> tuple[int, int, int, int]:
    class WINDOWINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", ctypes.wintypes.DWORD),
            ("rcWindow", ctypes.wintypes.RECT),
            ("rcClient", ctypes.wintypes.RECT),
            ("dwStyle", ctypes.wintypes.DWORD),
            ("dwExStyle", ctypes.wintypes.DWORD),
            ("dwWindowStatus", ctypes.wintypes.DWORD),
            ("cxWindowBorders", ctypes.wintypes.UINT),
            ("cyWindowBorders", ctypes.wintypes.UINT),
            ("atomWindowType", ctypes.wintypes.ATOM),
            ("wCreatorVersion", ctypes.wintypes.WORD),
        ]

    info = WINDOWINFO()
    info.cbSize = ctypes.sizeof(WINDOWINFO)
    if not user32().GetWindowInfo(hwnd, ctypes.byref(info)):
        raise OSError("GetWindowInfo failed")
    return info.rcClient.left, info.rcClient.top, info.rcClient.right, info.rcClient.bottom


def capture_window_image_printwindow(info: WindowInfo) -> Image.Image | None:
    """Legacy full-window adapter. Keep coordinates compatible with old project routes."""
    import window_capture as capture
    try:
        pid = info.process_id or capture.process_identity(info.hwnd)
        with capture.target_dpi(info.hwnd):
            return capture.gdi(info.hwnd, pid, "print-full", whole=True).convert("RGBA")
    except OSError:
        return None


def capture_window_image(info: WindowInfo, desktop_name: str | None = None) -> Image.Image:
    """Bounded, validated client capture. Never read the user's desktop pixels."""
    from window_capture import route_image
    return route_image(info, desktop_name)


def normalize_key(key_obj) -> str | None:
    if key_obj == STOP_KEY:
        return "__STOP__"
    if isinstance(key_obj, keyboard.KeyCode):
        return key_obj.char
    name = getattr(key_obj, "name", None)
    if name:
        return f"Key.{name}"
    return None


def key_from_name(name: str):
    if name.startswith("Key."):
        return getattr(keyboard.Key, name.split(".", 1)[1])
    return name


def virtual_key_from_name(name: str) -> int | None:
    mapping = {
        "Key.enter": 0x0D,
        "Key.space": 0x20,
        "Key.tab": 0x09,
        "Key.esc": 0x1B,
        "Key.up": 0x26,
        "Key.down": 0x28,
        "Key.left": 0x25,
        "Key.right": 0x27,
    }
    if len(name) == 1:
        return user32().VkKeyScanW(ord(name)) & 0xFF
    return mapping.get(name)


def post_key(hwnd: int, name: str) -> None:
    vk = virtual_key_from_name(name)
    if vk is None:
        return
    user32().PostMessageW(hwnd, WM_KEYDOWN, vk, 0)
    if len(name) == 1:
        user32().PostMessageW(hwnd, WM_CHAR, ord(name), 0)
    user32().PostMessageW(hwnd, WM_KEYUP, vk, 0)


def post_click(hwnd: int, button: str, client_x: int, client_y: int) -> None:
    target_hwnd, target_x, target_y = child_window_from_client_point(hwnd, client_x, client_y)
    lparam = ((target_y & 0xFFFF) << 16) | (target_x & 0xFFFF)
    if button == "left":
        down_msg, up_msg, key_flag = WM_LBUTTONDOWN, WM_LBUTTONUP, MK_LBUTTON
    elif button == "right":
        down_msg, up_msg, key_flag = WM_RBUTTONDOWN, WM_RBUTTONUP, MK_RBUTTON
    else:
        return
    user32().PostMessageW(target_hwnd, WM_MOUSEMOVE, 0, lparam)
    user32().PostMessageW(target_hwnd, down_msg, key_flag, lparam)
    user32().PostMessageW(target_hwnd, up_msg, 0, lparam)


def close_window(hwnd: int) -> None:
    user32().PostMessageW(hwnd, WM_CLOSE, 0, 0)


def force_close_window(info: WindowInfo) -> None:
    from route_audio import stop_route_owner
    if not stop_route_owner(info.process_id):
        print("Detached without closing an unowned window")


def foreground_click(screen_x: int, screen_y: int, button: str) -> None:
    foreground_click_tuned(screen_x, screen_y, button, hold_ms=30)


def foreground_click_tuned(screen_x: int, screen_y: int, button: str, hold_ms: int) -> None:
    user32().SetCursorPos(int(screen_x), int(screen_y))
    time.sleep(0.03)
    if button == "left":
        down_flag, up_flag = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP
    elif button == "right":
        down_flag, up_flag = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    else:
        return
    user32().mouse_event(down_flag, 0, 0, 0, 0)
    time.sleep(max(0.0, hold_ms / 1000.0))
    user32().mouse_event(up_flag, 0, 0, 0, 0)


def estimate_client_geometry(
    info: WindowInfo,
    fallback_client_width: int | None = None,
    fallback_client_height: int | None = None,
    fallback_border_x: int | None = None,
    fallback_top_border: int | None = None,
) -> tuple[int, int, int, int]:
    try:
        client_width, client_height = get_client_size(info.hwnd)
        window_width = max(0, info.right - info.left)
        window_height = max(0, info.bottom - info.top)
        border_x = max(0, window_width - client_width) // 2
        non_client_y = max(0, window_height - client_height)
        top_border = max(0, non_client_y - border_x)
    except OSError:
        window_width = max(0, info.right - info.left)
        window_height = max(0, info.bottom - info.top)
        border_x = max(0, int(fallback_border_x or 0))
        top_border = max(0, int(fallback_top_border or 0))
        client_width = max(1, int(fallback_client_width or max(1, window_width - border_x * 2)))
        client_height = max(1, int(fallback_client_height or max(1, window_height - top_border - border_x)))
    return info.left + border_x, info.top + top_border, client_width, client_height


def foreground_click_pywinauto(
    info: WindowInfo,
    client_x: int,
    client_y: int,
    button: str,
    hold_ms: int,
    fallback_client_width: int | None = None,
    fallback_client_height: int | None = None,
    fallback_border_x: int | None = None,
    fallback_top_border: int | None = None,
) -> None:
    client_left, client_top, _, _ = estimate_client_geometry(
        info,
        fallback_client_width=fallback_client_width,
        fallback_client_height=fallback_client_height,
        fallback_border_x=fallback_border_x,
        fallback_top_border=fallback_top_border,
    )
    screen_x = client_left + client_x
    screen_y = client_top + client_y
    foreground_click_tuned(screen_x, screen_y, button, hold_ms)


def launch_game(exe_path: Path, desktop_name: str | None = None) -> subprocess.Popen | GameJob:
    if not exe_path.exists():
        raise SystemExit(f"EXE not found: {exe_path}")
    from route_audio import launch_for_route
    runner = GameJob if desktop_name is not None else launch_process
    return launch_for_route(runner, [str(exe_path.resolve())], exe_path.resolve().parent, desktop_name)


def wait_for_launched_window(process, title, timeout, desktop_name=None) -> WindowInfo:
    desktop_handle = None
    try:
        # Keep the creation handle alive through window discovery and audio cleanup.
        desktop_handle = open_desktop(desktop_name) if desktop_name is not None else None
        if hasattr(type(process), "game_pids"):
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline and process.poll() is None:
                pids = process.game_pids()
                if not pids:
                    time.sleep(.10)
                for pid in reversed(pids):
                    try:
                        info = find_window_for_pid(pid, title, .45, desktop_handle=desktop_handle)
                        if process.owns_pid(info.process_id):
                            return info
                    except SystemExit:
                        continue
            raise SystemExit("No window for the verified game executable in the private job")
        return find_window_for_pid(process.pid, title, timeout, desktop_handle=desktop_handle)
    except BaseException:
        # Window timeout/attachment failure must not orphan our launched child.
        process.terminate()
        process.wait(timeout=5)
        raise
    finally:
        try:
            close_desktop(desktop_handle)
        finally:
            if isinstance(process, DesktopProcess) and not getattr(process, "_route_audio", None):
                process.close()


def load_recording(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_window_title(window_title: str | None, recording: Path | None) -> str | None:
    if window_title:
        return window_title
    if recording and recording.exists():
        return load_recording(recording).get("window_title")
    return None


def ensure_running_window(
    window_title: str | None,
    recording: Path | None,
    exe_path: Path | None,
    window_timeout: float,
    desktop_name: str | None = None,
) -> WindowInfo:
    # A launched EXE's PID is the primary identity.  A recorded title may be stale
    # after a title-localization patch, so use it only for attach-only workflows.
    resolved_title = window_title if exe_path is not None else resolve_window_title(window_title, recording)
    desktop_handle = None
    if exe_path is not None:
        process = launch_game(exe_path, desktop_name=desktop_name)
        return wait_for_launched_window(process, resolved_title, window_timeout, desktop_name)
    if desktop_name is not None:
        desktop_handle = open_desktop(desktop_name)
    try:
        return wait_for_window(resolved_title, window_timeout, desktop_handle=desktop_handle)
    finally:
        close_desktop(desktop_handle)


def attach_record_target(
    window_title: str | None,
    exe_path: Path | None,
    window_timeout: float,
    desktop_name: str | None = None,
) -> WindowInfo:
    if exe_path is not None:
        print(f"Launching EXE: {exe_path}")
        process = launch_game(exe_path, desktop_name=desktop_name)
        print(f"Waiting for process window: {exe_path}")
        return wait_for_launched_window(process, window_title, window_timeout, desktop_name)
    if window_title:
        print(f'Waiting for window: "{window_title}"')
        desktop_handle = open_desktop(desktop_name) if desktop_name is not None else None
        try:
            return wait_for_window(window_title, window_timeout, desktop_handle=desktop_handle)
        finally:
            close_desktop(desktop_handle)
    if desktop_name is not None:
        raise ValueError("A title or launched process is required on a named desktop")
    return find_window(None)


def record_events(
    recording: Path,
    window_title: str | None,
    seconds_before_start: float,
    exe_path: Path | None,
    window_timeout: float,
    close_on_stop: bool,
    ready_timeout: float = 0.0,
    ready_stable_seconds: float = 0.0,
    min_client_width: int = 320,
    min_client_height: int = 240,
    desktop_name: str | None = None,
) -> Path:
    ensure_parent(recording)
    info = attach_record_target(window_title, exe_path, window_timeout, desktop_name=desktop_name)
    info = wait_for_window_stable(
        info,
        settle_timeout=ready_timeout,
        stable_seconds=ready_stable_seconds,
        min_client_width=min_client_width,
        min_client_height=min_client_height,
    )
    print(f'Attached to window: "{info.title}"')
    print(
        "Attach details: "
        f"hwnd=0x{info.hwnd:08X} pid={info.process_id} "
        f'class={info.class_name or "<unknown>"} '
        f'proc={info.process_name or "<unknown>"}'
    )
    focus_window(info)
    client_width, client_height = get_client_size(info.hwnd)
    if seconds_before_start:
        print(f"Window ready. Recording starts in {seconds_before_start:.1f}s; wait before clicking.")
        time.sleep(seconds_before_start)
    print("Recording active now. Click your route, then press F8 to stop.")

    events: list[RecordedEvent] = []
    last_time = time.perf_counter()
    stop_time: float | None = None

    def push(kind: str, payload: dict) -> None:
        nonlocal last_time
        now = time.perf_counter()
        delay = round(now - last_time, 4)
        events.append(RecordedEvent(delay=delay, kind=kind, payload=payload))
        last_time = now
        if kind == "click":
            print(
                "Captured click: "
                f"{payload.get('button', '?')} "
                f"({payload.get('client_x', '?')}, {payload.get('client_y', '?')}) "
                f"+{delay:.3f}s"
            )
        elif kind == "key":
            print(f"Captured key: {payload.get('key', '?')} +{delay:.3f}s")

    def on_click(x, y, button, pressed):
        if not pressed:
            return
        current = refresh_window_info(info)
        if not (current.left <= x <= current.right and current.top <= y <= current.bottom):
            return
        client_x, client_y = screen_to_client(current.hwnd, x, y)
        if client_x < 0 or client_y < 0:
            return
        push(
            "click",
            {
                "button": str(button).split(".")[-1],
                "client_x": int(client_x),
                "client_y": int(client_y),
                "x_ratio": round(client_x / max(1, client_width), 6),
                "y_ratio": round(client_y / max(1, client_height), 6),
            },
        )

    def on_press(key_obj):
        nonlocal stop_time
        key_name = normalize_key(key_obj)
        if not key_name:
            return
        if key_name == "__STOP__":
            stop_time = time.perf_counter()
            return False
        push("key", {"key": key_name})

    with mouse.Listener(on_click=on_click) as mouse_listener, keyboard.Listener(on_press=on_press) as keyboard_listener:
        keyboard_listener.join()
        mouse_listener.stop()

    if not events:
        if close_on_stop:
            print("Force-closing recorded window after empty capture")
            force_close_window(info)
        raise SystemExit(
            "Recorded 0 events. The wrong window was selected, or you stopped before clicking. "
            "Confirm the attached window title, then record again."
        )

    payload = {
        "schema_version": 2,
        "window_title": info.title,
        "window_rect": {
            "left": info.left,
            "top": info.top,
            "right": info.right,
            "bottom": info.bottom,
        },
        "client_size": {
            "width": client_width,
            "height": client_height,
        },
        "stop_key": "f8",
        "timeline": {
            "clock": "perf_counter",
            "delay_semantics": "inter-event-press",
            "pre_roll_seconds": max(0.0, float(seconds_before_start)),
            "tail_wait_seconds": round(
                max(0.0, (stop_time or time.perf_counter()) - last_time), 4
            ),
        },
        "events": [asdict(event) for event in events],
    }
    recording.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    if close_on_stop:
        print("Force-closing recorded window")
        force_close_window(info)
    return recording


def replay_events(
    path: Path,
    window_title: str | None,
    startup_delay: float,
    input_mode: str,
    click_burst: int,
    click_hold_ms: int,
    click_interval_ms: int,
    initial_info: WindowInfo | None = None,
    ready_timeout: float = 0.0,
    ready_stable_seconds: float = 0.0,
    min_client_width: int = 320,
    min_client_height: int = 240,
    min_event_delay_ms: int = 0,
    min_click_delay_ms: int = 0,
    desktop_name: str | None = None,
) -> WindowInfo:
    if desktop_name and input_mode != "postmessage":
        raise ValueError("A hidden desktop requires background input")
    data = load_recording(path)
    title = window_title or data["window_title"]
    desktop_handle = open_desktop(desktop_name) if desktop_name is not None else None
    try:
        info = initial_info or find_window(title, desktop_handle=desktop_handle)
    finally:
        close_desktop(desktop_handle)
    info = wait_for_window_stable(
        info,
        settle_timeout=ready_timeout,
        stable_seconds=ready_stable_seconds,
        min_client_width=min_client_width,
        min_client_height=min_client_height,
    )
    if input_mode == "foreground":
        focus_window(info)
    timeline = data.get("timeline") or {}
    recorded_pre_roll = max(0.0, float(timeline.get("pre_roll_seconds") or 0.0))
    effective_startup_delay = max(0.0, float(startup_delay), recorded_pre_roll)
    if effective_startup_delay:
        print(
            "Replay pre-roll: "
            f"{effective_startup_delay:.3f}s "
            f"(configured={max(0.0, float(startup_delay)):.3f}s, "
            f"recorded={recorded_pre_roll:.3f}s)"
        )
        time.sleep(effective_startup_delay)

    keyboard_controller = keyboard.Controller()
    recorded_client = data.get("client_size") or {}
    recorded_width = int(recorded_client.get("width") or 0)
    recorded_height = int(recorded_client.get("height") or 0)
    recorded_window = data.get("window_rect") or {}
    recorded_window_width = max(0, int(recorded_window.get("right") or 0) - int(recorded_window.get("left") or 0))
    recorded_window_height = max(0, int(recorded_window.get("bottom") or 0) - int(recorded_window.get("top") or 0))
    recorded_border_x = max(0, (recorded_window_width - recorded_width) // 2) if recorded_width else 0
    recorded_top_border = max(0, recorded_window_height - recorded_height - recorded_border_x) if recorded_height else 0

    timeline_start = time.perf_counter()
    scheduled_elapsed = 0.0
    for event_index, event in enumerate(data["events"]):
        recorded_delay = max(0.0, float(event["delay"]))
        min_delay = max(0.0, min_event_delay_ms / 1000.0)
        if event["kind"] == "click":
            min_delay = max(min_delay, max(0.0, min_click_delay_ms / 1000.0))
        scheduled_elapsed += max(recorded_delay, min_delay)

        info = refresh_or_reacquire_window(info, title, desktop_name=desktop_name)
        _, _, client_width, client_height = estimate_client_geometry(
            info,
            fallback_client_width=max(1, recorded_width) if recorded_width else None,
            fallback_client_height=max(1, recorded_height) if recorded_height else None,
            fallback_border_x=recorded_border_x,
            fallback_top_border=recorded_top_border,
        )
        remaining = timeline_start + scheduled_elapsed - time.perf_counter()
        if remaining > 0:
            time.sleep(remaining)
        elif remaining < -0.1:
            print(
                f"Replay event {event_index + 1} is {-remaining:.3f}s behind schedule; "
                "dispatching immediately"
            )
        if input_mode == "foreground":
            # Windows may deny or later revoke the initial foreground request.
            # Verify focus immediately before every real input event so replay
            # never clicks or types into the user's current application.
            focus_window(info)
        if event["kind"] == "click":
            payload = event["payload"]
            if (
                "client_x" in payload
                and "client_y" in payload
                and recorded_width == client_width
                and recorded_height == client_height
            ):
                client_x = int(payload["client_x"])
                client_y = int(payload["client_y"])
            elif "x_ratio" in payload and "y_ratio" in payload:
                client_x = int(round(float(payload["x_ratio"]) * client_width))
                client_y = int(round(float(payload["y_ratio"]) * client_height))
            elif "client_x" in payload and "client_y" in payload:
                client_x = int(payload["client_x"])
                client_y = int(payload["client_y"])
            else:
                x = info.left + int(payload["x"])
                y = info.top + int(payload["y"])
                client_x, client_y = screen_to_client(info.hwnd, x, y)
            if input_mode == "postmessage":
                post_click(info.hwnd, payload["button"], client_x, client_y)
            else:
                for burst_index in range(max(1, click_burst)):
                    foreground_click_pywinauto(
                        info,
                        client_x,
                        client_y,
                        payload["button"],
                        click_hold_ms,
                        fallback_client_width=recorded_width or client_width,
                        fallback_client_height=recorded_height or client_height,
                        fallback_border_x=recorded_border_x,
                        fallback_top_border=recorded_top_border,
                    )
                    if burst_index + 1 < max(1, click_burst):
                        time.sleep(max(0.0, click_interval_ms / 1000.0))
        elif event["kind"] == "key":
            key_name = event["payload"]["key"]
            if input_mode == "postmessage":
                post_key(info.hwnd, key_name)
            else:
                key_obj = key_from_name(key_name)
                keyboard_controller.press(key_obj)
                keyboard_controller.release(key_obj)
    tail_wait = max(0.0, float(timeline.get("tail_wait_seconds") or 0.0))
    if tail_wait:
        print(f"Replay recorded tail wait: {tail_wait:.3f}s")
        time.sleep(tail_wait)
    return info


def get_ocr_engine() -> RapidOCR:
    return RapidOCR()


def run_ocr(image_path: Path, min_confidence: float = 0.35) -> dict:
    engine = get_ocr_engine()
    result, _ = engine(str(image_path))
    items: list[dict] = []
    text_parts: list[str] = []
    for item in result or []:
        box, text, score = item
        score_value = float(score)
        if score_value < min_confidence:
            continue
        text_value = str(text).strip()
        if not text_value:
            continue
        text_parts.append(text_value)
        items.append({"text": text_value, "score": round(score_value, 4), "box": box})
    return {"text": "\n".join(text_parts), "items": items}


def save_ocr_json(output_dir: Path, base_name: str, payload: dict) -> Path:
    ensure_dir(output_dir)
    out_path = output_dir / f"{base_name}.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


def smoke_test(
    recording: Path | None,
    window_title: str | None,
    expected: str | None,
    settle_seconds: float,
    startup_delay: float,
    exe_path: Path | None,
    window_timeout: float,
    output_dir: Path,
    input_mode: str,
    min_confidence: float,
    click_burst: int,
    click_hold_ms: int,
    click_interval_ms: int,
    ready_timeout: float,
    ready_stable_seconds: float,
    min_client_width: int,
    min_client_height: int,
    min_event_delay_ms: int,
    min_click_delay_ms: int,
    desktop_name: str | None,
    keep_open: bool,
) -> int:
    ensure_dir(output_dir)
    initial_info: WindowInfo | None = None
    info: WindowInfo | None = None
    launched_by_tool = exe_path is not None
    try:
        if exe_path is not None:
            initial_info = ensure_running_window(window_title, recording, exe_path, window_timeout, desktop_name=desktop_name)
        if recording:
            info = replay_events(
                recording,
                window_title,
                startup_delay,
                input_mode,
                click_burst,
                click_hold_ms,
                click_interval_ms,
                initial_info=initial_info,
                ready_timeout=ready_timeout,
                ready_stable_seconds=ready_stable_seconds,
                min_client_width=min_client_width,
                min_client_height=min_client_height,
                min_event_delay_ms=min_event_delay_ms,
                min_click_delay_ms=min_click_delay_ms,
                desktop_name=desktop_name,
            )
        else:
            desktop_handle = open_desktop(desktop_name) if desktop_name is not None else None
            try:
                info = initial_info or wait_for_window(window_title, window_timeout, desktop_handle=desktop_handle)
            finally:
                close_desktop(desktop_handle)
            info = wait_for_window_stable(
                info,
                settle_timeout=ready_timeout,
                stable_seconds=ready_stable_seconds,
                min_client_width=min_client_width,
                min_client_height=min_client_height,
            )
            if input_mode == "foreground" and not desktop_name:
                focus_window(info)
            if startup_delay:
                time.sleep(startup_delay)
        if settle_seconds:
            time.sleep(settle_seconds)
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        screenshot_path = output_dir / f"smoke-{timestamp}.png"
        info = refresh_or_reacquire_window(info, window_title, desktop_name=desktop_name)
        image = capture_window_image(info)
        image.save(screenshot_path)
        ocr_payload = run_ocr(screenshot_path, min_confidence=min_confidence)
        ocr_payload["capture"] = image.info.get("route_capture")
        ocr_payload["window_title"] = info.title
        ocr_payload["expected"] = expected
        ocr_payload["screenshot"] = str(screenshot_path)
        ocr_json = save_ocr_json(output_dir, f"smoke-{timestamp}", ocr_payload)
        print(f"Saved screenshot: {screenshot_path}")
        print(f"Saved OCR json: {ocr_json}")
        print(ocr_payload["text"])
        if expected and expected not in ocr_payload["text"]:
            return 2
        return 0
    finally:
        cleanup_info = info or initial_info
        if launched_by_tool and not keep_open and cleanup_info is not None:
            print("Force-closing smoke-test window")
            force_close_window(cleanup_info)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Generic Windows route record/replay/smoke helper")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_record = sub.add_parser("record", help="Record click/key path; stop with F8")
    p_record.add_argument("--recording", type=Path, default=DEFAULT_RECORDING)
    p_record.add_argument("--window-title", default=None)
    p_record.add_argument("--countdown", type=float, default=2.0)
    p_record.add_argument("--exe", type=Path, default=None)
    p_record.add_argument("--window-timeout", type=float, default=60.0)
    p_record.add_argument("--keep-open", action="store_true")
    p_record.add_argument("--ready-timeout", type=float, default=0.0)
    p_record.add_argument("--ready-stable-seconds", type=float, default=0.0)
    p_record.add_argument("--min-client-width", type=int, default=320)
    p_record.add_argument("--min-client-height", type=int, default=240)
    p_record.add_argument("--desktop-name", type=validate_desktop_name, default=None)

    p_init = sub.add_parser("init-empty-recording", help="Create an empty route for games that already boot to target text")
    p_init.add_argument("--recording", type=Path, default=DEFAULT_RECORDING)
    p_init.add_argument("--window-title", required=True)

    p_replay = sub.add_parser("replay", help="Replay previously recorded path")
    p_replay.add_argument("--recording", type=Path, default=DEFAULT_RECORDING)
    p_replay.add_argument("--window-title", default=None)
    p_replay.add_argument("--startup-delay", type=float, default=1.0)
    p_replay.add_argument("--exe", type=Path, default=None)
    p_replay.add_argument("--window-timeout", type=float, default=20.0)
    p_replay.add_argument("--input-mode", choices=("foreground", "postmessage"), default="foreground")
    p_replay.add_argument("--click-burst", type=int, default=1)
    p_replay.add_argument("--click-hold-ms", type=int, default=30)
    p_replay.add_argument("--click-interval-ms", type=int, default=60)
    p_replay.add_argument("--ready-timeout", type=float, default=0.0)
    p_replay.add_argument("--ready-stable-seconds", type=float, default=0.0)
    p_replay.add_argument("--min-client-width", type=int, default=320)
    p_replay.add_argument("--min-client-height", type=int, default=240)
    p_replay.add_argument("--min-event-delay-ms", type=int, default=0)
    p_replay.add_argument("--min-click-delay-ms", type=int, default=0)
    p_replay.add_argument("--desktop-name", type=validate_desktop_name, default=None)

    p_capture = sub.add_parser("capture", help="Capture target window screenshot")
    p_capture.add_argument("--window-title", default=None)
    p_capture.add_argument("--recording", type=Path, default=None)
    p_capture.add_argument("--exe", type=Path, default=None)
    p_capture.add_argument("--window-timeout", type=float, default=20.0)
    p_capture.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_DIR / "capture.png")
    p_capture.add_argument("--desktop-name", type=validate_desktop_name, default=None)

    p_ocr = sub.add_parser("ocr", help="OCR an image file")
    p_ocr.add_argument("image", type=Path)
    p_ocr.add_argument("--min-confidence", type=float, default=0.35)

    p_smoke = sub.add_parser("smoke", help="Launch/replay/screenshot/OCR and check expected probe text")
    p_smoke.add_argument("--recording", type=Path, default=DEFAULT_RECORDING)
    p_smoke.add_argument("--no-replay", action="store_true")
    p_smoke.add_argument("--window-title", default=None)
    p_smoke.add_argument("--expected", default=None)
    p_smoke.add_argument("--startup-delay", type=float, default=1.0)
    p_smoke.add_argument("--settle-seconds", type=float, default=1.5)
    p_smoke.add_argument("--exe", type=Path, default=None)
    p_smoke.add_argument("--window-timeout", type=float, default=20.0)
    p_smoke.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    p_smoke.add_argument("--input-mode", choices=("foreground", "postmessage"), default="foreground")
    p_smoke.add_argument("--min-confidence", type=float, default=0.35)
    p_smoke.add_argument("--click-burst", type=int, default=1)
    p_smoke.add_argument("--click-hold-ms", type=int, default=30)
    p_smoke.add_argument("--click-interval-ms", type=int, default=60)
    p_smoke.add_argument("--ready-timeout", type=float, default=0.0)
    p_smoke.add_argument("--ready-stable-seconds", type=float, default=0.0)
    p_smoke.add_argument("--min-client-width", type=int, default=320)
    p_smoke.add_argument("--min-client-height", type=int, default=240)
    p_smoke.add_argument("--min-event-delay-ms", type=int, default=0)
    p_smoke.add_argument("--min-click-delay-ms", type=int, default=0)
    p_smoke.add_argument("--desktop-name", type=validate_desktop_name, default=None)
    p_smoke.add_argument("--keep-open", action="store_true")

    p_replay.add_argument("--keep-open", action="store_true", help="Keep the process muted until it closes")
    p_capture.add_argument("--keep-open", action="store_true", help="Keep the process muted until it closes")
    import window_capture as capture
    for command in (p_capture, p_smoke):
        command.add_argument("--capture-report", type=Path, help="New per-attempt JSON report")
        command.add_argument("--capture-method", choices=capture.METHODS, help="Pin one validated backend")
        command.add_argument("--changed-from", type=Path, help="Require change from this valid client PNG")
    args = parser.parse_args(argv)
    if args.cmd == "record" and getattr(args, "desktop_name", None):
        parser.error("interactive recording requires a visible desktop")
    if getattr(args, "desktop_name", None) and args.cmd in ("smoke", "replay"):
        args.input_mode = "postmessage"
    if getattr(args, "capture_report", None) and args.capture_report.exists():
        parser.error("capture report already exists")

    # Retain caller desktop access until replay/capture/cleanup has finished.
    # Opening and closing a handle only around enumeration invalidates remote
    # HWND access after that last caller handle is released.
    with capture.route_options(args), desktop_scope(
        getattr(args, "desktop_name", None), create=getattr(args, "exe", None) is not None
    ):
        if getattr(args, "exe", None) is None:
            return run_command(args)
        from route_audio import route_scope
        with route_scope(args.exe, getattr(args, "keep_open", False)):
            return run_command(args)


def run_command(args) -> int:

    if args.cmd == "record":
        path = record_events(
            args.recording,
            args.window_title,
            args.countdown,
            args.exe,
            args.window_timeout,
            close_on_stop=args.exe is not None and not args.keep_open,
            ready_timeout=args.ready_timeout,
            ready_stable_seconds=args.ready_stable_seconds,
            min_client_width=args.min_client_width,
            min_client_height=args.min_client_height,
            desktop_name=args.desktop_name,
        )
        print(f"Saved recording: {path}")
        return 0

    if args.cmd == "init-empty-recording":
        ensure_parent(args.recording)
        payload = {"window_title": args.window_title, "window_rect": None, "stop_key": "f8", "events": []}
        args.recording.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Saved empty recording: {args.recording}")
        return 0

    if args.cmd == "replay":
        initial_info = None
        if args.exe is not None:
            initial_info = ensure_running_window(args.window_title, args.recording, args.exe, args.window_timeout, desktop_name=args.desktop_name)
        replay_events(
            args.recording,
            args.window_title,
            args.startup_delay,
            args.input_mode,
            args.click_burst,
            args.click_hold_ms,
            args.click_interval_ms,
            initial_info=initial_info,
            ready_timeout=args.ready_timeout,
            ready_stable_seconds=args.ready_stable_seconds,
            min_client_width=args.min_client_width,
            min_client_height=args.min_client_height,
            min_event_delay_ms=args.min_event_delay_ms,
            min_click_delay_ms=args.min_click_delay_ms,
            desktop_name=args.desktop_name,
        )
        print(f"Replayed recording: {args.recording}")
        return 0

    if args.cmd == "capture":
        ensure_parent(args.output)
        if args.exe is not None:
            info = ensure_running_window(args.window_title, args.recording, args.exe, args.window_timeout, desktop_name=args.desktop_name)
        else:
            desktop_handle = open_desktop(args.desktop_name) if args.desktop_name is not None else None
            try:
                info = wait_for_window(resolve_window_title(args.window_title, args.recording), args.window_timeout, desktop_handle=desktop_handle)
            finally:
                close_desktop(desktop_handle)
        capture_window_image(info).save(args.output)
        print(f"Saved screenshot: {args.output}")
        return 0

    if args.cmd == "ocr":
        payload = run_ocr(args.image, args.min_confidence)
        print(payload["text"])
        return 0

    if args.cmd == "smoke":
        recording = None if args.no_replay else args.recording
        return smoke_test(
            recording,
            args.window_title,
            args.expected,
            args.settle_seconds,
            args.startup_delay,
            args.exe,
            args.window_timeout,
            args.output_dir,
            args.input_mode,
            args.min_confidence,
            args.click_burst,
            args.click_hold_ms,
            args.click_interval_ms,
            args.ready_timeout,
            args.ready_stable_seconds,
            args.min_client_width,
            args.min_client_height,
            args.min_event_delay_ms,
            args.min_click_delay_ms,
            args.desktop_name,
            args.keep_open,
        )

    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
