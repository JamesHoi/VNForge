"""Window-only capture. No monitor, desktop bitmap, focus change or simulated input."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import ctypes as C
from ctypes import wintypes as wt
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import time

from PIL import Image, ImageChops, ImageStat

METHODS = ("print-client", "print-full", "print-basic", "wm-client", "child", "wgc", "window-dc")
MAX_PIXELS = 24_000_000


class Unavailable(RuntimeError):
    def __init__(self, report):
        self.report = report
        super().__init__("No usable game frame: " + json.dumps(report, ensure_ascii=True))


def evaluate(image, *, previous=None, expect_change=False, minimum=(96, 64)):
    """Measure RGB inside the client. A static screen alone is not evidence of a frozen game."""
    if image is None:
        return {"valid": False, "reason": "no-bitmap"}
    rgb = image.convert("RGB")
    stats = {"valid": False, "size": list(rgb.size), "sha256_rgb": hashlib.sha256(rgb.tobytes()).hexdigest()}
    if any(a < b for a, b in zip(rgb.size, minimum)):
        return dict(stats, reason="too-small")
    if "A" in image.getbands() and not image.getchannel("A").getbbox():
        return dict(stats, reason="transparent")
    # An unpainted bottom-and-right corner often means a DPI-virtualized
    # window was copied at its physical size. Do not approve or stretch it.
    bounds = rgb.getbbox()
    if bounds and bounds[0] <= 2 and bounds[1] <= 2 and (
            .4 < bounds[2] / rgb.width < .94 and .4 < bounds[3] / rgb.height < .94 and
            abs(bounds[2] / rgb.width - bounds[3] / rgb.height) < .04):
        return dict(stats, reason="partial-client", ink=list(bounds))
    sample = rgb.resize((160, 100), Image.Resampling.BOX)
    # Ignore the few outer pixels sometimes painted by a custom non-client frame.
    sample = sample.crop((3, 2, 157, 98))
    stat = ImageStat.Stat(sample)
    mean = stat.mean
    spread = max(stat.stddev)
    levels = Image.merge("RGB", tuple(c.point([i & 248 for i in range(256)]) for c in sample.split()))
    colors = levels.getcolors(16000)
    dominant = max(n for n, _ in colors) / (sample.width * sample.height)
    stats.update(mean=[round(c, 2) for c in mean], spread=round(spread, 3),
                 dominant=round(dominant, 5), colors=len(colors))
    if spread < 2.0 or dominant >= .998 or (dominant > .97 and len(colors) <= 8 and spread < 12):
        return dict(stats, reason="black" if max(mean) < 10 else "white" if min(mean) > 245 else "flat")
    if expect_change and previous is None:
        return dict(stats, reason="missing-reference")
    if previous is not None:
        if previous.size != rgb.size:
            if expect_change:
                return dict(stats, reason="reference-size-mismatch")
        else:
            before = previous.convert("RGB").resize((160, 100), Image.Resampling.BOX)
            after = rgb.resize((160, 100), Image.Resampling.BOX)
            delta = ImageChops.difference(after, before)
            channels = delta.split()
            peak = ImageChops.lighter(channels[0], ImageChops.lighter(*channels[1:]))
            changed = sum(peak.histogram()[12:]) / (160 * 100)
            stats["change_fraction"] = round(changed, 6)
            if expect_change and changed < .004:
                return dict(stats, reason="no-confirmed-change")
    return dict(stats, valid=True, reason="usable")


def process_identity(hwnd):
    pid = wt.DWORD()
    u = C.WinDLL("user32", use_last_error=True)
    if not hwnd or not u.GetWindowThreadProcessId(wt.HWND(hwnd), C.byref(pid)):
        raise OSError("missing target HWND")
    return pid.value


def require_owner(hwnd, pid):
    u = C.WinDLL("user32", use_last_error=True)
    if not pid or process_identity(hwnd) != pid:
        raise OSError("window changed process")
    if not u.IsWindowVisible(wt.HWND(hwnd)) or u.IsIconic(wt.HWND(hwnd)):
        raise OSError("invisible or minimized window")


@contextmanager
def target_dpi(hwnd):
    """Pair virtualized geometry with the game's own painting coordinates."""
    u = C.WinDLL("user32", use_last_error=True)
    get = getattr(u, "GetWindowDpiAwarenessContext", None)
    set_context = getattr(u, "SetThreadDpiAwarenessContext", None)
    if not get or not set_context:
        yield
        return
    get.restype = set_context.restype = wt.HANDLE
    get.argtypes = [wt.HWND]
    set_context.argtypes = [wt.HANDLE]
    current = get(hwnd)
    if not current:
        raise OSError("unknown window DPI context")
    previous = set_context(current)
    if not previous:
        raise OSError("cannot adopt game DPI")
    try:
        yield
    finally:
        if not set_context(previous):
            raise OSError("cannot restore calling thread DPI")


def rectangle(hwnd, client):
    u = C.WinDLL("user32", use_last_error=True)
    handle = wt.HWND(hwnd)
    rc = wt.RECT()
    if client:
        origin = wt.POINT()
        if not u.GetClientRect(handle, C.byref(rc)) or not u.ClientToScreen(handle, C.byref(origin)):
            raise OSError("unknown client bounds")
        return origin.x, origin.y, rc.right, rc.bottom
    if not u.GetWindowRect(handle, C.byref(rc)):
        raise OSError("unknown window bounds")
    return rc.left, rc.top, rc.right-rc.left, rc.bottom-rc.top


def exact_child(parent, pid):
    """Only accept a visible same-PID child that exactly covers this client rectangle."""
    u = C.WinDLL("user32", use_last_error=True)
    target = rectangle(parent, True)
    matches = []
    @C.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def check(hwnd, unused):
        try:
            require_owner(hwnd, pid)
            if rectangle(hwnd, True) == target:
                matches.append(hwnd)
        except OSError:
            pass
        return True
    u.EnumChildWindows(wt.HWND(parent), check, 0)
    if len(matches) != 1:
        raise OSError(f"expected one full-size render child, found {len(matches)}")
    return matches[0]


def gdi(hwnd, pid, method, *, whole=False):
    """One GDI operation. For bounded waits use capture(), which isolates synchronous PrintWindow."""
    require_owner(hwnd, pid)
    if method == "child":
        hwnd = exact_child(hwnd, pid)
        method = "print-client"
    client = method not in ("print-full", "print-basic")
    x, y, width, height = rectangle(hwnd, client)
    cx, cy, cw, ch = rectangle(hwnd, True)
    if width <= 0 or height <= 0 or width*height > MAX_PIXELS or cw <= 0 or ch <= 0:
        raise OSError("invalid window dimensions")
    u = C.WinDLL("user32", use_last_error=True)
    g = C.WinDLL("gdi32", use_last_error=True)
    # Explicit pointer-sized handles are required for 64-bit Python.
    def fn(dll, name, ret, *args):
        api = getattr(dll, name)
        api.argtypes, api.restype = args, ret
        return api
    H, I, U, P = wt.HANDLE, C.c_int, wt.UINT, C.c_void_p
    make = fn(g, "CreateCompatibleDC", H, H)
    dib = fn(g, "CreateDIBSection", H, H, P, U, P, H, wt.DWORD)
    select = fn(g, "SelectObject", H, H, H)
    dc = fn(u, "GetDC" if client else "GetWindowDC", H, H)(hwnd)
    if not dc:
        raise OSError("missing game DC")
    mem = bitmap = original = None
    try:
        mem = make(dc)
        data = P()
        header = C.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0,
                                                    width*height*4, 0, 0, 0, 0))
        bitmap = dib(dc, header, 0, C.byref(data), None, 0)
        if not mem or not bitmap or not data.value:
            raise OSError("DIB allocation failed")
        original = select(mem, bitmap)
        if not original or original == C.c_void_p(-1).value:
            raise OSError("cannot select bitmap")
        C.memset(data, 0, width*height*4)
        if method.startswith("print-"):
            flags = {"print-full": 2, "print-client": 3, "print-basic": 0}[method]
            ok = fn(u, "PrintWindow", I, H, H, U)(hwnd, mem, flags)
        elif method == "wm-client":
            status = C.c_size_t()
            send = fn(u, "SendMessageTimeoutW", C.c_ssize_t, H, U, H, wt.LPARAM, U, U, P)
            ok = send(hwnd, 0x318, mem, 0x04 | 0x08 | 0x10, 0x22, 450, C.byref(status))
        elif method == "window-dc":
            # Allowed by the isolated worker only after checking desktop/window ownership.
            blit = fn(g, "BitBlt", I, H, I, I, I, I, H, I, I, wt.DWORD)
            ok = blit(mem, 0, 0, width, height, dc, 0, 0, 0x00CC0020)
        else:
            raise ValueError(method)
        if not ok:
            raise OSError(f"{method} failed")
        g.GdiFlush()
        # BI_RGB's fourth byte is unused. Treating it as alpha makes real frames invisible.
        image = Image.frombytes("RGB", (width, height), C.string_at(data, width*height*4), "raw", "BGRX")
    finally:
        if original and original != C.c_void_p(-1).value:
            select(mem, original)
        if bitmap:
            fn(g, "DeleteObject", I, H)(bitmap)
        if mem:
            fn(g, "DeleteDC", I, H)(mem)
        fn(u, "ReleaseDC", I, H, H)(hwnd, dc)
    require_owner(hwnd, pid)
    if rectangle(hwnd, True) != (cx, cy, cw, ch):
        raise OSError("window moved or resized")
    if whole:
        return image
    if not (0 <= cx-x <= width-cw and 0 <= cy-y <= height-ch):
        raise OSError("client outside capture")
    return image.crop((cx-x, cy-y, cx-x+cw, cy-y+ch))


def worker(hwnd, pid, desktop, method):
    """On a named desktop only the worker thread joins it. No SwitchDesktop, never Default fallback."""
    from windows_desktop_process import enum_windows_for_desktop, open_desktop
    u = C.WinDLL("user32", use_last_error=True)
    u.SetProcessDpiAwarenessContext(C.c_void_p(-4))
    desk = None
    if desktop:
        desk = open_desktop(desktop)
        if not u.SetThreadDesktop(wt.HANDLE(desk)):
            raise OSError("worker cannot access requested desktop")
    # The OS closes the worker desktop handle on process exit.
    windows = enum_windows_for_desktop(desk)
    if hwnd not in windows:
        raise OSError("HWND not on selected desktop")
    require_owner(hwnd, pid)
    if method == "window-dc":
        # An occluded DC can be undefined. Never copy the desktop or an overlapping window.
        if not desk or desktop.casefold() in ("default", "winlogon", "disconnect"):
            raise OSError("window DC requires a private desktop")
        u.OpenInputDesktop.restype = wt.HANDLE
        active = u.OpenInputDesktop(0, False, 1)
        if not active:
            raise OSError("cannot exclude active desktop")
        try:
            name = C.create_unicode_buffer(512)
            if not u.GetUserObjectInformationW(wt.HANDLE(active), 2, name, C.sizeof(name), None):
                raise OSError("unknown input desktop")
            if name.value.casefold() == desktop.casefold():
                raise OSError("refusing active desktop DC")
        finally:
            u.CloseDesktop(wt.HANDLE(active))
        for other in windows:
            if other == hwnd:
                break
            if not u.IsWindowVisible(wt.HWND(other)):
                continue
            x, y, w, h = rectangle(other, False)
            a, b, c, d = rectangle(hwnd, True)
            if x < a+c and x+w > a and y < b+d and y+h > b:
                raise OSError("another window occludes the requested client")
    with target_dpi(hwnd):
        image = gdi(hwnd, pid, method)
    sys.stdout.buffer.write(struct.pack("<II", *image.size) + image.tobytes("raw", "BGRX"))


def request(info, desktop, method, timeout):
    if method not in METHODS:
        raise ValueError(method)
    args = [str(info.hwnd), str(info.process_id), desktop or ""]
    if method == "wgc":
        helper = Path(__file__).resolve().parent / "Release" / "capture_hwnd.exe"
        if not helper.is_file():
            raise OSError("optional WGC helper not built")
        cmd = [str(helper), *args]
    else:
        cmd = [sys.executable, "-B", str(Path(__file__).resolve()), *args, method]
    result = subprocess.run(cmd, capture_output=True, timeout=timeout,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise OSError(result.stderr.decode("utf-8", "replace")[-320:] or f"worker exit {result.returncode}")
    buf = result.stdout
    if len(buf) < 8:
        raise OSError("missing response")
    width, height = struct.unpack_from("<II", buf)
    if not width or not height or width*height > MAX_PIXELS or len(buf) != 8+width*height*4:
        raise OSError("partial or invalid client pixels")
    return Image.frombytes("RGB", (width, height), buf[8:], "raw", "BGRX")


def choose(fetch, *, methods=METHODS, previous=None, expect_change=False, tries=2, interval=.25,
           deadline=9., minimum=(96, 64), inspect_all=False):
    if not 1 <= tries <= 8 or not 0 < deadline <= 60 or interval < 0 or not methods:
        raise ValueError("invalid capture budget")
    if expect_change and previous is None:
        raise ValueError("supply a valid previous client frame")
    if previous is not None and not evaluate(previous, minimum=minimum)["valid"]:
        raise ValueError("reference frame is unusable")
    attempts = []
    until = time.monotonic() + deadline
    report = {"attempts": attempts, "expect_change": expect_change, "status": "unverified"}
    winner = None
    for n in range(tries):
        if n:
            time.sleep(min(interval, max(0, until-time.monotonic())))
        for method in methods:
            remaining = until - time.monotonic()
            if remaining <= 0:
                break
            start = time.monotonic()
            try:
                image = fetch(method, min(2.5, remaining))
                result = evaluate(image, previous=previous, expect_change=expect_change, minimum=minimum)
            except subprocess.TimeoutExpired:
                result = {"valid": False, "reason": "timeout"}
            except (ValueError, OSError, RuntimeError) as exc:
                result = {"valid": False, "reason": "unavailable", "detail": str(exc)}
            attempts.append(dict(method=method, sample=n+1, seconds=round(time.monotonic()-start, 3), **result))
            if result["valid"] and winner is None:
                winner = image
                report.update(status="usable", method=method, size=list(image.size))
                if not inspect_all:
                    return winner, report
        if winner is not None or time.monotonic() >= until:
            break
    if winner is None:
        raise Unavailable(report)
    return winner, report


def capture(info, desktop=None, *, methods=METHODS, **options):
    require_owner(info.hwnd, info.process_id)
    if not desktop:
        methods = tuple(m for m in methods if m != "window-dc")
    def fetch(method, timeout):
        require_owner(info.hwnd, info.process_id)
        im = request(info, desktop, method, timeout)
        require_owner(info.hwnd, info.process_id)
        with target_dpi(info.hwnd):
            native = rectangle(info.hwnd, True)[2:]
        expected = rectangle(info.hwnd, True)[2:] if method == "wgc" else native
        if im.size != expected:
            raise OSError("client size changed while capturing")
        return im
    try:
        im, report = choose(fetch, methods=methods, **options)
    except Unavailable as exc:
        exc.report.update(hwnd=info.hwnd, pid=info.process_id, desktop=desktop)
        raise
    report.update(hwnd=info.hwnd, pid=info.process_id, desktop=desktop)
    return im, report


_options = ContextVar("capture_options", default=None)


@contextmanager
def route_options(args):
    token = _options.set(args)
    try:
        yield
    finally:
        _options.reset(token)


def route_image(info, desktop_name=None):
    opts = _options.get()
    desktop = desktop_name if desktop_name is not None else getattr(opts, "desktop_name", None)
    changed_from = getattr(opts, "changed_from", None)
    selected = getattr(opts, "capture_method", None)
    destination = getattr(opts, "capture_report", None)
    reference = None
    if changed_from:
        with Image.open(changed_from) as src:
            reference = src.copy()
    def report(data):
        print("test_capture " + json.dumps(data, ensure_ascii=True), flush=True)
        if destination:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("x", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.write("\n")
    try:
        image, data = capture(info, desktop, methods=[selected] if selected else METHODS,
                              previous=reference, expect_change=bool(changed_from))
    except Unavailable as exc:
        report(exc.report)
        raise
    report(data)
    image.info["route_capture"] = data
    return image


if __name__ == "__main__":
    try:
        _, h, p, d, m = sys.argv
        worker(int(h), int(p), d, m)
    except (OSError, ValueError, RuntimeError) as err:
        print(str(err), file=sys.stderr)
        raise SystemExit(2)
