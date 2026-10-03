#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

import frida  # type: ignore


def enrich_decodings(message: dict) -> dict:
    payload = message.get("payload")
    if not isinstance(payload, dict):
        return message
    for key, value in list(payload.items()):
        if not key.endswith("_raw_hex") or not isinstance(value, str):
            continue
        try:
            raw = bytes.fromhex(value)
        except ValueError:
            continue
        decoded = {}
        encodings = ("utf-16le",) if str(payload.get("api", "")).endswith("W") else ("cp932", "cp936", "utf-8")
        for encoding in encodings:
            try:
                decoded[encoding] = raw.decode(encoding)
            except UnicodeDecodeError:
                decoded[encoding] = raw.decode(encoding, errors="replace")
        payload[key.removesuffix("_raw_hex") + "_decoded"] = decoded
    return message


def main() -> int:
    parser = argparse.ArgumentParser(description="Trace Win32 UI APIs with Frida")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--exe", type=Path)
    group.add_argument("--pid", type=int)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--script", type=Path, default=Path(__file__).with_name("windows_ui_trace.js"))
    parser.add_argument("--duration", type=float, default=0.0, help="seconds; zero waits until detach/Ctrl+C")
    parser.add_argument("--keep-open", action="store_true", help="do not stop a process spawned by this command")
    args = parser.parse_args()

    # Resolve all local inputs before creating a suspended child process.
    script_source = args.script.read_text(encoding="utf-8")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    device = frida.get_local_device()
    spawned = False
    resumed = False
    session = None
    pid = args.pid
    finished = threading.Event()
    with args.output.open("a", encoding="utf-8") as output:
        def on_message(message: dict, data: bytes | None) -> None:
            message = enrich_decodings(message)
            record = {
                "captured_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                "message": message,
            }
            if data:
                record["data_hex"] = data.hex()
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            output.flush()

        def on_detached(*_args) -> None:
            finished.set()

        try:
            if args.exe:
                exe = args.exe.resolve()
                pid = device.spawn([str(exe)], cwd=str(exe.parent))
                spawned = True
            session = device.attach(pid)
            session.on("detached", on_detached)
            script = session.create_script(script_source)
            script.on("message", on_message)
            script.load()
            if spawned:
                device.resume(pid)
                resumed = True
            print(f"Tracing pid {pid}; output={args.output}")
            finished.wait(args.duration if args.duration > 0 else None)
        except KeyboardInterrupt:
            pass
        finally:
            try:
                if session is not None:
                    try:
                        session.detach()
                    except (frida.InvalidOperationError, frida.ProcessNotFoundError):
                        pass
            finally:
                # --keep-open applies only to a successfully resumed process.
                if spawned and (not args.keep_open or not resumed):
                    try:
                        device.kill(pid)
                    except frida.ProcessNotFoundError:
                        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
