"""Silent, hidden-desktop compatibility check on an existing disposable build.

Never sends input or switches desktop. Every sample reacquires the owned PID.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import uuid

from owned_game import owned_pids
from route_audio import route_scope
from windows_desktop_process import desktop_scope
import window_capture as wc
import windows_route_smoke as ws


def hash_exe(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def wait_owned(process, handle, timeout, report):
    from windows_desktop_process import enum_windows_for_desktop
    deadline = time.monotonic()+timeout
    while time.monotonic() < deadline:
        code = process.poll()
        if code is not None:
            report["exit_code"] = code
            raise RuntimeError(f"game exited before its window, code {code}")
        live = owned_pids(process)
        if not live:
            time.sleep(.10)
            continue
        for pid in reversed(live):
            try:
                info = ws.find_window_for_pid(pid, None, .45, desktop_handle=handle)
                if info.process_id not in owned_pids(process):
                    continue
                report.pop("last_windows", None)
                report["window_pid"] = info.process_id
                return info
            except SystemExit:
                continue
        report["last_windows"] = []
        for hwnd in enum_windows_for_desktop(handle):
            try:
                if ws.get_process_id(hwnd) in live:
                    report["last_windows"].append(dict(hwnd=hwnd, visible=ws.is_window_visible(hwnd),
                        size=list(ws.get_client_size(hwnd)), window_class=ws.get_class_name(hwnd)))
            except OSError:
                continue
    raise RuntimeError("no visible client for owned PID before deadline")


def dialog_labels(hwnd, pid):
    """Read only visible static labels on this owned dialog. Never read edit fields."""
    import ctypes as c
    from ctypes import wintypes as w
    u = c.WinDLL("user32", use_last_error=True)
    labels = []
    send = u.SendMessageTimeoutW
    send.argtypes = [w.HWND, w.UINT, w.WPARAM, c.c_void_p, w.UINT, w.UINT, c.c_void_p]
    send.restype = c.c_ssize_t
    @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def visit(child, lparam):
        if (len(labels) < 24 and ws.get_process_id(child) == pid and ws.is_window_visible(child) and
                ws.get_class_name(child).casefold() == "static"):
            result = c.c_size_t()
            buf = c.create_unicode_buffer(512)
            if send(child, 13, len(buf), buf, 0x22, 150, c.byref(result)) and buf.value:
                labels.append(buf.value)
        return True
    u.EnumChildWindows(w.HWND(hwnd), visit, 0)
    return labels


def observe_dialogs(info, desktop, handle, output, index):
    from windows_desktop_process import enum_windows_for_desktop
    diagnostics = []
    for hwnd in enum_windows_for_desktop(handle):
        if hwnd == info.hwnd or ws.get_process_id(hwnd) != info.process_id or not ws.is_window_visible(hwnd):
            continue
        detail = dict(hwnd=hwnd, window_class=ws.get_class_name(hwnd), size=list(ws.get_client_size(hwnd)))
        diagnostics.append(detail)
        if detail["window_class"] != "#32770":
            continue
        try:
            detail["static_labels"] = dialog_labels(hwnd, info.process_id)
            modal = ws.WindowInfo(hwnd, ws.get_window_text(hwnd), *ws.get_window_rect(hwnd), process_id=info.process_id)
            image, status = wc.capture(modal, desktop, methods=("print-client","print-basic"), tries=1,
                                       minimum=(48, 26))
            path = output / f"dialog-{index:02d}-{len(diagnostics)}.png"
            image.save(path)
            detail.update(file=path.name, sha256=hash_exe(path), title=modal.title, check=status)
        except (OSError, wc.Unavailable) as exc:
            detail.update(error=str(exc))
    return diagnostics


def collect_previews(folder, output):
    """Read only the six expected, newly written diagnostic files of a private run."""
    from PIL import Image
    previews = dict(method="KAG.fore.base", presentation_proven=False, frames=[])
    previous = None
    for i in range(1, 7):
        path = folder / f"vnf-preview-{i}.bmp"
        if not path.is_file():
            continue
        frame = dict(name=path.name)
        previews["frames"].append(frame)
        try:
            if path.resolve().parent != folder.resolve() or path.is_symlink() or path.stat().st_size > 128 << 20:
                raise ValueError("unexpected snapshot path or size")
            with Image.open(path, formats=["BMP"]) as image:
                if image.width * image.height > 32000000:
                    raise ValueError("invalid preview dimensions")
                frame.update(sha256=hash_exe(path), **wc.evaluate(image))
                if frame["valid"]:
                    dest = output / (path.stem + ".png")
                    with dest.open("xb") as f:
                        image.save(f, format="PNG")
                    frame.update(file=dest.name, png_sha256=hash_exe(dest),
                                 changed=None if previous is None else wc.evaluate(
                                     image, previous=previous, expect_change=True)["valid"])
                    previous = image.copy()
        except (OSError, ValueError) as exc:
            frame.update(valid=False, reason=str(exc))
    return previews


def assess_samples(data, requested):
    """Judge the presented frames independently of internal previews or launcher audio."""
    audio = data.get("audio", {})
    sessions = audio.get("sessions", [])
    identified = set(audio.get("owned_pids", [data.get("pid")]))
    data["verified_mute"] = bool(
        audio.get("status") == "verified" and audio.get("registered") and
        audio.get("armed_before_launch") and not audio.get("remaining_pids") and
        not audio.get("errors") and sessions and all(
            t.get("pid") and t["pid"] in identified and t.get("checks", 0) >= 2 and
            t.get("muted") and t.get("restored_after_process_exit") for t in sessions
        )
    )
    frames = [s for s in data["samples"] if s.get("status") == "usable"
              and s.get("window_class") != "#32770"]
    data["usable"] = len(frames)
    window_pids = {s.get("pid") for s in frames}
    audio_pids = {t.get("pid") for t in sessions}
    data["window_audio_verified"] = bool(
        data["verified_mute"] and window_pids and window_pids <= audio_pids
    )
    reasons = []
    if data.get("error"):
        reasons.append("probe_error")
    if not frames or len(frames) != requested or len(data["samples"]) != requested:
        reasons.append("incomplete_client_frames")
    if not data["verified_mute"]:
        reasons.append("unverified_mute")
    elif frames and not data["window_audio_verified"]:
        reasons.append("window_audio_pid_mismatch")
    if data.get("require_change") and (len(frames) < 2 or not all(s.get("changed") for s in frames[1:])):
        reasons.append("expected_change_missing")
    data["blocking_reasons"] = reasons
    data["status"] = "blocked" if reasons else "sampled"


def probe(exe, output, offsets=(2., 5.), *, all_methods=False, require_change=False, prepare=None,
          startup_timeout=25, read_kag_previews=False):
    exe = exe.resolve(strict=True)
    if not offsets or not 0 <= offsets[0] <= offsets[-1] <= 180 or list(offsets) != sorted(offsets):
        raise ValueError("provide ascending sample offsets in seconds, within 0..180")
    if require_change and len(offsets) < 2:
        raise ValueError("change detection requires at least two samples")
    if read_kag_previews and any(exe.parent.glob("vnf-preview-*.bmp")):
        raise ValueError("use a fresh test copy without stale previews")
    output.mkdir(parents=True, exist_ok=False)
    name = "Capture_" + uuid.uuid4().hex
    data = dict(exe=exe.name, sha256=hash_exe(exe), desktop=name, samples=[], input="none",
                visual_review="required", status="blocked", require_change=require_change)
    guard = None
    previous = None
    start = time.monotonic()
    try:
        with desktop_scope(name, create=True) as handle, route_scope(exe) as guard:
            process = ws.launch_game(exe, desktop_name=name)
            data["pid"] = process.pid
            initial = wait_owned(process, handle, startup_timeout, data)
            if prepare is not None:
                prepare(initial, process, guard, handle, name, data)
            ready = time.monotonic()
            for i, offset in enumerate(offsets, 1):
                time.sleep(max(0, ready + offset - time.monotonic()))
                if process.poll() is not None:
                    raise RuntimeError("test process exited")
                info = wait_owned(process, handle, 3, data)
                sample = dict(index=i, seconds=round(time.monotonic()-start, 2), hwnd=info.hwnd,
                              title=info.title, pid=info.process_id, window_class=info.class_name,
                              session_muted=guard.check() and any(
                                  t["pid"] == info.process_id for t in guard.record["sessions"]))
                data["samples"].append(sample)
                try:
                    image, check = wc.capture(info, name, previous=previous,
                                              expect_change=require_change and previous is not None,
                                              inspect_all=all_methods, tries=1 if all_methods else 2)
                    sample.update(check)
                    path = output / f"client-{i:02d}.png"
                    image.save(path)
                    sample.update(file=path.name, sha256=hash_exe(path))
                    sample["changed"] = None if previous is None else wc.evaluate(
                        image, previous=previous, expect_change=True)["valid"]
                    if info.class_name == "#32770":
                        sample.update(status="dialog", static_labels=dialog_labels(info.hwnd, info.process_id))
                    else:
                        previous = image
                except wc.Unavailable as exc:
                    sample.update(exc.report)
                    sample["other_windows"] = observe_dialogs(info, name, handle, output, i)
                except OSError as exc:
                    sample.update(status="unverified", detail=str(exc))
                print("sample", i, sample.get("status"), sample.get("method"),
                      sample.get("session_muted"), flush=True)
    except BaseException as exc:
        data["error"] = repr(exc)
        raise
    finally:
        if guard:
            data["audio"] = guard.record
        assess_samples(data, len(offsets))
        if read_kag_previews:
            data["diagnostics"] = collect_previews(exe.parent, output)
        report = output / "capture.json"
        report.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        if json.loads(report.read_text(encoding="utf-8")) != data:
            raise RuntimeError("report readback failed")
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--at", type=float, nargs="+", default=[2., 5.])
    ap.add_argument("--startup-timeout", type=int, choices=range(1, 121), default=25, metavar="1..120")
    ap.add_argument("--all-methods", action="store_true")
    ap.add_argument("--require-change", action="store_true")
    ap.add_argument("--read-kag-previews", action="store_true",
                    help="collect auxiliary KAG layer BMPs from a prepared temporary test copy")
    args = ap.parse_args()
    report = probe(args.exe, args.output, args.at, all_methods=args.all_methods, require_change=args.require_change,
                   startup_timeout=args.startup_timeout, read_kag_previews=args.read_kag_previews)
    print(json.dumps({k: report[k] for k in ("status", "usable", "verified_mute", "blocking_reasons")}))
    return 0 if report["status"] == "sampled" else 2


if __name__ == "__main__":
    sys.exit(main())
