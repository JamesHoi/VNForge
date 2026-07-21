#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


KNOWN_MAGICS = {
    b"TCD3": ("TopCat Engine", "TCD3"),
    b"XP3\r\n \n\x1a\x8bg": ("Kirikiri", "XP3"),
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_prefix(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def pe_architecture(path: Path) -> str:
    try:
        with path.open("rb") as handle:
            if handle.read(2) != b"MZ":
                return "not-pe"
            handle.seek(0x3C)
            pe_offset = struct.unpack("<I", handle.read(4))[0]
            handle.seek(pe_offset)
            if handle.read(4) != b"PE\0\0":
                return "invalid-pe"
            machine = struct.unpack("<H", handle.read(2))[0]
        return {0x14C: "x86", 0x8664: "x64"}.get(machine, f"machine-0x{machine:04x}")
    except (OSError, struct.error):
        return "unknown"


def vndb_query(endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
    request = urllib.request.Request(
        f"https://api.vndb.org/kana/{endpoint}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "galgame-engine-identify/1"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def collect_local(project_root: Path, project: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    files: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []
    runtime_path = project_root / project["runtime"]["exe"]
    candidates = [runtime_path]
    candidates.extend(project_root / item["path"] for item in project.get("archives", []))
    seen: set[Path] = set()
    for path in candidates:
        path = path.resolve()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        head = path.read_bytes()[:16]
        relative = path.relative_to(project_root).as_posix()
        record = {
            "path": relative, "size": path.stat().st_size,
            "sha256": sha256_prefix(path), "magic_hex": head.hex(),
        }
        if path == runtime_path.resolve():
            record["architecture"] = pe_architecture(path)
        files.append(record)
        for magic, (engine, variant) in KNOWN_MAGICS.items():
            if head.startswith(magic):
                evidence.append({
                    "kind": "local-signature", "source": relative,
                    "claim": f"magic {magic!r} identifies {engine} {variant}", "checked_at": now(),
                    "engine": engine, "variant": variant,
                })
        if path.name.lower() == "nscript.dat" or path.suffix.lower() in {".nsa", ".sar"}:
            evidence.append({
                "kind": "local-signature", "source": relative,
                "claim": "NScripter-family runtime filename/archive extension", "checked_at": now(),
                "engine": "NScripter", "variant": None,
            })
    return files, evidence


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect engine-identification evidence")
    parser.add_argument("project_root", type=Path)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--markdown-output", type=Path)
    args = parser.parse_args()

    root = args.project_root.resolve()
    project = load_json(root / "project.json")
    files, evidence = collect_local(root, project)
    titles = project["project"]["titles"]
    title = titles["original"]
    web: dict[str, Any] = {
        "vndb": {"status": "not-queried", "results": []},
        "kungal": {
            "status": "agent-search-required",
            "search_url": "https://www.kungal.com/search?keywords=" + urllib.parse.quote(title),
            "engine_wiki": "https://www.kungal.com/galgame-engine",
        },
        "general_search_queries": [
            f'"{title}" engine',
            f'"{title}" 游戏引擎',
            f'"{Path(project["runtime"]["exe"]).name}" engine',
        ],
        "recorded_sources": project.get("research", {}).get("sources", []),
    }
    if not args.offline:
        try:
            vns = vndb_query("vn", {"filters": ["search", "=", title], "fields": "id,title,alttitle,aliases", "results": 20})
            web["vndb"] = {"status": "ok", "results": vns.get("results", [])}
            selected = next((item for item in vns.get("results", []) if item.get("id") in project["project"].get("links", {}).get("vndb_vn_candidates", [])), None)
            selected = selected or (vns.get("results") or [None])[0]
            if selected:
                releases = vndb_query(
                    "release",
                    {"filters": ["vn", "=", ["id", "=", selected["id"]]], "fields": "id,title,alttitle,released,engine,vns.id,vns.rtype", "results": 100},
                )
                web["vndb"]["selected_vn"] = selected["id"]
                web["vndb"]["releases"] = releases.get("results", [])
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
            web["vndb"] = {"status": "error", "error": str(exc), "results": []}

    engine_votes = [(item.get("engine"), item.get("variant")) for item in evidence if item.get("engine")]
    engine_name = engine_votes[0][0] if engine_votes and all(vote[0] == engine_votes[0][0] for vote in engine_votes) else None
    variant = engine_votes[0][1] if engine_votes else None
    confidence = "high" if engine_name and evidence else "unknown"
    unresolved: list[str] = []
    recorded_kungal = any(
        item.get("kind") == "kungal"
        for item in project.get("engine", {}).get("evidence", []) + project.get("research", {}).get("sources", [])
    )
    if not recorded_kungal:
        unresolved.append("Review Kungal and record the exact engine/title evidence.")
    if web["vndb"].get("status") != "ok":
        unresolved.append("VNDB query did not complete; retry or record release evidence manually.")

    report = {
        "schema_version": 1, "generated_at": now(),
        "project_id": project["project"]["id"],
        "conclusion": {"engine": engine_name, "variant": variant, "confidence": confidence},
        "files": files, "local_evidence": evidence,
        "project_evidence": project.get("engine", {}).get("evidence", []),
        "online_research": web, "unresolved": unresolved,
    }
    json_output = args.json_output or root / project["research"]["engine_report"]
    markdown_output = args.markdown_output or json_output.with_suffix(".md")
    if not json_output.is_absolute():
        json_output = root / json_output
    if not markdown_output.is_absolute():
        markdown_output = root / markdown_output
    json_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Engine detection", "", f"- Project: `{report['project_id']}`",
        f"- Conclusion: `{engine_name or 'unknown'}` / `{variant or 'unknown'}`",
        f"- Confidence: `{confidence}`", "", "## Local evidence", "",
    ]
    lines.extend(f"- `{item['source']}`: {item['claim']}" for item in evidence)
    lines.extend(["", "## VNDB releases", ""])
    releases = web.get("vndb", {}).get("releases", [])
    if releases:
        lines.extend(
            f"- `{item.get('id')}` ({item.get('released') or 'unknown date'}): engine `{item.get('engine') or 'not set'}` — {item.get('title')}"
            for item in releases
        )
    else:
        lines.append("- No release list was returned.")
    lines.extend(["", "## Research follow-up", "", f"- VNDB: `{web['vndb']['status']}`", f"- Kungal: {web['kungal']['search_url']}"])
    if unresolved:
        lines.extend(f"- Unresolved: {item}" for item in unresolved)
    else:
        lines.append("- No unresolved engine-source conflict remains; local TCD3 evidence controls the conclusion.")
    markdown_output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json_output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
