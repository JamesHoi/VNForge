"""Pure paired stars over an immutable, operator-held native star snapshot.

The engine adapter decides what is visible. The optional KAG line profile is for
already extracted messages, never arbitrary code or complete .ks scripts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory

from star_txt import STAR_RE, StarRecord, StarTxtError, validate_path, write_star_file


class Error(StarTxtError):
    pass


def require(ok, message):
    if not ok:
        raise Error(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def no_duplicates(items):
    result = {}
    for key, value in items:
        require(key not in result, f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=no_duplicates)


def save_json(path, obj):
    data = encoded(obj) + b"\n"
    if len(data) > 4096:
        data = (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as f:
        f.write(data)
    require(path.read_bytes() == data, f"{path}: readback mismatch")


def safe_name(name):
    parts = name.split("/")
    require(name and "\\" not in name and ":" not in name and all(
        p and p not in (".", "..") and p == p.rstrip(". ") and not PureWindowsPath(p).is_reserved()
        for p in parts), f"unsafe relative name {name!r}")
    return name


@contextmanager
def new_directory(out):
    """Publish all files together. Never merge a second run over a working tree."""
    out = Path(out).absolute()
    require(not out.exists() and not out.is_symlink(), f"output already exists: {out}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix=".handoff-") as scratch:
        tmp = Path(scratch) / "result"
        tmp.mkdir()
        yield tmp
        require(not out.exists(), f"output appeared during export: {out}")
        tmp.rename(out)


def pairs(raw, name, *, pure=False):
    """Preserve whitespace including ideographic indentation and trailing spaces."""
    text = raw.decode("utf-8-sig" if pure else "utf-8")
    waiting = None
    seen = set()
    for line_no, line in enumerate(text.splitlines(), 1):
        where = f"{name}:{line_no}"
        if not line or (not pure and line.startswith("#")):
            require(not pure or not waiting, f"{where}: split pair")
            continue
        m = STAR_RE.fullmatch(line)
        require(m, f"{where}: invalid row")
        mark, key, value = m.groups()
        if pure:
            require(re.fullmatch(r"[0-9]{7}", key), f"{where}: invalid ID {key}")
        require("\x00" not in value, f"{where}: NUL")
        if mark == "★★":
            require(not waiting and key not in seen, f"{where}: out of order or duplicate {key}")
            waiting = (key, value)
        else:
            require(waiting and waiting[0] == key, f"{where}: orphan or mismatched {key}")
            seen.add(key)
            yield key, waiting[1], value, line_no - 1
            waiting = None
    require(not waiting and seen, f"{name}: empty file or missing target {waiting and waiting[0]}")


def txt_files(path):
    root = Path(path)
    require(root.exists(), f"{root}: missing")
    files = [root] if root.is_file() else sorted(
        (p for p in root.rglob("*") if p.is_file() and p.suffix.lower() == ".txt"),
        key=lambda p: p.relative_to(root).as_posix().casefold())
    require(files, f"{root}: no TXT files")
    for p in files:
        require(not p.is_symlink() and p.resolve().is_relative_to(root.resolve()), f"outside return tree: {p}")
    return files


def read_return(directory, records):
    """Only the registry and paired IDs are authoritative. File names and order are immaterial."""
    expected = {r["id"]: r for r in records}
    result, locations = {}, {}
    for f in txt_files(directory):
        for key, src, dst, index in pairs(f.read_bytes(), f, pure=True):
            where = f"{f}:{index + 1} ID {key}"
            require(key in expected, f"{where}: unassigned ID or wrong batch")
            require(key not in result, f"{where}: duplicate, first at {locations.get(key)}")
            r = expected[key]
            require(src == r["source"], f"{where}: source drift")
            check_target(r, dst)
            result[key], locations[key] = dst, where
    missing = expected.keys() - result.keys()
    require(not missing, f"{len(missing)} missing IDs, first {sorted(missing)[:12]}")
    return result


def split_kag(line):
    """Tokenize commands with quoted brackets, literal [[, and a trailing page escape."""
    chunks, controls = [], [""]
    i = 0
    while i < len(line):
        if line[i] == "\\":
            require(i == len(line) - 1, "unrecognized inline escape: supply an engine adapter")
            controls[-1] += line[i]
            i += 1
        elif line[i] == "[" and not line.startswith("[[", i):
            j, quote = i + 1, None
            while j < len(line):
                c = line[j]
                if quote:
                    if c == quote:
                        quote = None
                elif c in ('"', "'"):
                    quote = c
                elif c == "]":
                    break
                elif c == "[":
                    raise Error("nested tag needs an adapter")
                j += 1
            tag = line[i:j+1]
            require(j < len(line) and re.match(r"\[[\w-]+(?:\s|\])", tag), "malformed KAG tag")
            controls[-1] += tag
            i = j + 1
        else:
            part = []
            while i < len(line):
                if line.startswith("[[", i):
                    part.append("[")
                    i += 2
                elif line[i] in "[\\":
                    break
                else:
                    part.append(line[i])
                    i += 1
            chunks.append("".join(part))
            controls.append("")
    return chunks, controls


def tokenize(line, profile):
    if profile == "kag":
        return split_kag(line)
    require(profile == "plain", f"unknown profile {profile}")
    return [line], ["", ""]


def check_target(r, dst):
    if dst == r["source"]:
        return
    key = r["id"]
    require(dst.strip() and not re.search(r"[\x00-\x1f\x7f\ufffd\u2028\u2029]", dst),
            f"{key}: empty target or invalid control")
    if r["profile"] == "kag":
        require("\\" not in dst and not dst.lstrip().startswith((";", "@", "*"))
                and not re.search(r"\[[A-Za-z_][\w-]*(?:\s|\])", dst),
                f"{key}: engine syntax in target")


def restore_line(r, target, pins=None, *, original=False):
    check_target(r, target)
    before, localized, end = r.get("affix", ["", "", ""])
    if target == r["source"]:
        if original or localized == before:
            return r["raw"]
        return localized + r["raw"][len(before):]
    controls = r["controls"]
    if len(controls) == 2:
        parts = [target]
    else:
        parts = pins or r.get("seed_parts")
        require(isinstance(parts, list) and len(parts) == len(controls)-1 and
                all(isinstance(p, str) and p for p in parts) and "".join(parts) == target,
                f"{r['id']}: inline anchors need reviewed segments in --pins")
    def escape(s):
        return s.replace("[", "[[") if r["profile"] == "kag" else s
    rebuilt = controls[0] + "".join(escape(p) + code for p, code in zip(parts, controls[1:], strict=True))
    require(tokenize(rebuilt, r["profile"]) == (parts, controls), f"{r['id']}: control drift")
    return localized + rebuilt + end


def document(path, name, profile="plain", *, route=None, role="scenario", scope="default",
             baseline=None, annotate=None):
    """Adapt an existing keyed star file. Optional trusted baseline must be source-initialized."""
    raw = Path(path).read_bytes()
    rows = list(pairs(raw, path))
    locked = None
    if baseline:
        source_bytes = Path(baseline).read_bytes()
        locked = {k: (s, t) for k, s, t, _ in pairs(source_bytes, baseline)}
        require(set(locked) == {r[0] for r in rows}, f"{name}: baseline key drift")
    doc = dict(name=safe_name(name), sha256=digest(raw), template=raw.decode("utf-8"),
               profile=profile, route=route or name, role=role, scope=scope, records=[])
    if baseline:
        doc["original_sha256"] = digest(source_bytes)
    for key, src, dst, line in rows:
        if locked is not None:
            require(locked[key] == (src, src), f"{name} {key}: source drift")
        meta = dict(annotate(key, src) if annotate else {})
        if meta.pop("literal", False):
            require(src == dst, f"{key}: non-text command edited")
            continue
        prefix, local, end = meta.pop("affix", ["", "", ""])
        def body(text, head):
            require(text.startswith(head) and text.endswith(end), f"{key}: invalid adapter affix")
            return text[len(head):len(text)-len(end)]
        pieces, codes = tokenize(body(src, prefix), profile)
        target, target_codes = tokenize(body(dst, local), profile)
        require(codes == target_codes and len(pieces) == len(target), f"{key}: legacy control drift")
        if not pieces:
            require(src == dst, f"{key}: changed command")
            continue
        who = re.search(r"\btarget=\*name_([\w-]+)", src) if profile == "kag" else None
        audio = re.search(r'\[playsev\b[^]]*\bstorage="([^"]+)"', src) if profile == "kag" else None
        r = dict(key=key, file=name, line=line, profile=profile, raw=src, source="".join(pieces),
                 seed="".join(target), controls=codes, route=doc["route"], scope=scope, role=role,
                 speaker=who[1] if who else "", voice=audio[1] if audio else "", context="", anchor="")
        require(set(meta) <= {"anchor", "speaker", "voice", "context", "role", "route", "scope"},
                f"{key}: unknown metadata fields")
        r.update(meta)
        if prefix or end or local:
            r["affix"] = [prefix, local, end]
        if len(pieces) > 1:
            r.update(source_parts=pieces, seed_parts=target)
        doc["records"].append(r)
    return doc


def records(bundle):
    return [r for d in bundle["documents"] for r in d["records"]]


def index(bundle):
    rows = records(bundle)
    table = {r["id"]: r for r in rows}
    require(len(table) == len(rows) and rows, "empty or duplicate IDs")
    return table


def identity(r):
    return r["scope"], r["speaker"], r["role"], r["context"], r["source"]


def reconcile(docs, namespace, previous=None, previous_targets=None, links=()):
    """Persist a monotone counter. No matching by row position or nearest string."""
    require(namespace and namespace.strip(), "missing project/edition namespace")
    require(len(set(d["name"].casefold() for d in docs)) == len(docs), "duplicate native file")
    current = [r for d in docs for r in d["records"]]
    require(current, "no messages")
    old, high = {}, 0
    if previous:
        require(previous["namespace"] == namespace, "wrong previous namespace")
        old, high = index(previous), previous["high"]
        require(high >= max(map(int, old)), "invalid high water mark")
    if previous_targets is not None:
        require(set(previous_targets) == set(old), "wrong previous working set")
    used, assigned = set(), set()
    report = dict(retained=[], added=[], retired=[], review=[], conflicts=[])
    def retain(r, before, how):
        key = before["id"]
        require(identity(r) == identity(before), f"{key}: source, speaker or context changed")
        require(key not in used and id(r) not in assigned, f"{key}: non-unique migration")
        used.add(key)
        assigned.add(id(r))
        r["id"] = key
        prior = previous_targets[key] if previous_targets is not None else before["seed"]
        base = before["seed"]
        if r["seed"] not in (r["source"], base, prior) and prior != before["source"]:
            report["conflicts"].append(dict(id=key, previous=prior, incoming=r["seed"]))
            r["pending"] = "conflicting translations"
        elif prior != before["source"] or previous_targets is not None and prior != base:
            r["seed"] = prior
        if before["controls"][1:-1] != r["controls"][1:-1]:
            report["review"].append(dict(id=key, reason="inline controls changed"))
        elif r.get("seed_parts") and "".join(before.get("seed_parts", [])) == r["seed"]:
            r["seed_parts"] = before["seed_parts"]
        report["retained"].append(dict(id=key, how=how, file=r["file"], key=r["key"]))

    locators = {(r["file"], r["key"]): r for r in current}
    require(len(locators) == len(current), "duplicate native locator")
    for link in links:
        retain(locators[link["file"], link["key"]], old[link["from"]], "reviewed")
    if previous:
        def match_unique(how, fn):
            x, y = defaultdict(list), defaultdict(list)
            for r in old.values():
                k = fn(r)
                if k is not None:
                    x[k].append(r)
            for r in current:
                k = fn(r)
                if k is not None:
                    y[k].append(r)
            for k, group in y.items():
                if len(group) != 1 or len(x[k]) != 1:
                    continue
                a, b = x[k][0], group[0]
                if a["id"] not in used and id(b) not in assigned and identity(a) == identity(b):
                    if a["anchor"] and b["anchor"] and a["anchor"] != b["anchor"]:
                        continue
                    if a["voice"] and b["voice"] and a["voice"] != b["voice"]:
                        continue
                    retain(b, a, how)

        match_unique("anchor", lambda r: (r["scope"], r["anchor"]) if r["anchor"] else None)
        def signatures(documents):
            return {d["name"]: digest(encoded([(r["key"], r["raw"], identity(r), r["voice"],
                                                r["anchor"]) for r in d["records"]])) for d in documents}
        old_signature, new_signature = signatures(previous["documents"]), signatures(docs)
        stable = {f for f in new_signature if new_signature[f] == old_signature.get(f)}
        match_unique("unchanged-file", lambda r: (r["file"], r["key"]) if r["file"] in stable else None)
        match_unique("voice", lambda r: (identity(r), r["voice"]) if r["voice"] else None)
        match_unique("unique-native", lambda r: (identity(r), r["file"], r["raw"]))
        near = {}
        for documents in (previous["documents"], docs):
            for d in documents:
                seq = d["records"]
                for i, r in enumerate(seq):
                    # Both neighbours, including their roles, must agree in a changed sequence.
                    if 0 < i < len(seq)-1:
                        near[id(r)] = (r["file"], identity(seq[i-1]), identity(r), identity(seq[i+1]))
        match_unique("context", lambda r: near.get(id(r)))
        match_unique("unique-visible", lambda r: (r["file"], identity(r)))

    candidates = defaultdict(list)
    for k, r in old.items():
        if k not in used:
            candidates[identity(r)].append(k)
            report["retired"].append(dict(id=k, file=r["file"], key=r["key"], source=r["source"],
                                          target=previous_targets[k] if previous_targets is not None else r["seed"]))
    for r in current:
        if id(r) in assigned:
            continue
        high += 1
        require(high <= 9999999, "seven-digit ID namespace exhausted")
        r["id"] = f"{high:07d}"
        report["added"].append(r["id"])
        possible = candidates.get(identity(r))
        if possible:
            report["review"].append(dict(id=r["id"], file=r["file"], key=r["key"],
                                         reason="ambiguous or moved", candidates=possible))
    bundle = dict(schema="clean-stars/1", namespace=namespace, high=high,
                  parent=digest(encoded(previous)) if previous else None, documents=docs)
    index(bundle)
    return bundle, report


def fingerprint(bundle):
    return digest(encoded(bundle))


def save_bundle(directory, bundle, report):
    save_json(directory / "registry.json", bundle)
    save_json(directory / "mapping.json", {"schema": bundle["schema"], "namespace": bundle["namespace"],
                                         "registry_sha256": digest((directory / "registry.json").read_bytes()),
                                         "fingerprint": fingerprint(bundle), "records": len(records(bundle))})
    save_json(directory / "migration.json", report)


def load_bundle(path):
    root = Path(path)
    tag = load_json(root / "mapping.json")
    f = root / "registry.json"
    require(digest(f.read_bytes()) == tag["registry_sha256"], "registry changed")
    bundle = load_json(f)
    require(bundle["schema"] == "clean-stars/1" and bundle["namespace"] == tag["namespace"]
            and fingerprint(bundle) == tag["fingerprint"] and len(index(bundle)) == tag["records"],
            "wrong or damaged mapping")
    for d in bundle["documents"]:
        require(digest(d["template"].encode()) == d["sha256"], f"{d['name']}: native template drift")
        safe_name(d["name"])
    return bundle


def write_clean(folder, rows, targets=None, group_size=500):
    rows = list(rows)
    require(group_size > 0 and rows, "invalid chunk size or empty return set")
    ids = {r["id"] for r in rows}
    require(len(ids) == len(rows), "duplicate export IDs")
    if targets is not None:
        require(ids == set(targets), "target list differs from assignment")
    for start in range(0, len(rows), group_size):
        part = rows[start:start+group_size]
        name = f"{part[0]['id']}-{part[-1]['id']}.txt"
        write_star_file((StarRecord(r["id"], r["source"], targets[r["id"]] if targets else None)
                         for r in part), folder / name)
    validate_path(folder, require_initialized=targets is None)
    check = read_return(folder, rows)
    expected = targets if targets is not None else {r["id"]: r["source"] for r in rows}
    require(check == expected, "clean export readback mismatch")


def anchors(bundle, targets):
    return [dict(id=r["id"], source_parts=r["source_parts"], target=targets[r["id"]],
                 segments=r.get("seed_parts"), controls=r["controls"][1:-1])
            for r in records(bundle) if "source_parts" in r]


def rebuild(bundle, targets, folder, pins=None, *, original=False):
    """Restore only native target rows. Preserve every other byte and native newline."""
    pins = pins or {}
    require(set(index(bundle)) == set(targets), "incomplete return")
    require(isinstance(pins, dict) and pins.keys() <= {r["id"] for r in records(bundle) if "source_parts" in r},
            "unrecognized inline anchor IDs")
    result, errors, data = [], [], {}
    for d in bundle["documents"]:
        lines = d["template"].splitlines(keepends=True)
        for r in d["records"]:
            key = r["id"]
            i = r["line"]
            old = lines[i]
            try:
                require(not r.get("pending"), f"{key}: resolve migration conflict first")
                value = restore_line(r, targets[key], pins.get(key), original=original)
                head = f"☆☆{r['key']}☆☆ "
                require(old.startswith(head), f"{key}: native key mismatch")
                lines[i] = head + value + old[len(old.rstrip("\r\n")):]
            except Error as e:
                errors.append(str(e))
        content = "".join(lines).encode("utf-8")
        data[safe_name(d["name"])] = content
        result.append(dict(name=d["name"], sha256=digest(content), original=d["sha256"],
                           bytes=len(content), identical=digest(content) == d["sha256"]))
    require(not errors, "\n".join(errors))
    with new_directory(folder) as tmp:
        for name, content in data.items():
            path = tmp / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(content)
            require(path.read_bytes() == content, f"{name}: native readback failed")
            list(pairs(content, name))
    return result


def export(docs, namespace, output, previous=None, previous_targets=None, links=(), group_size=500):
    bundle, report = reconcile(docs, namespace, previous, previous_targets, links)
    rows = records(bundle)
    seed = {r["id"]: r["seed"] for r in rows}
    with new_directory(output) as tmp:
        save_bundle(tmp, bundle, report)
        save_json(tmp / "anchors.json", anchors(bundle, seed))
        write_clean(tmp / "source", rows, group_size=group_size)
        write_clean(tmp / "working", rows, seed, group_size)
        require(load_bundle(tmp) == bundle, "mapping readback failed")
    return {**{k: len(v) for k, v in report.items()}, "records": len(rows), "namespace": namespace,
            "fingerprint": fingerprint(bundle), "anchors": len(anchors(bundle, seed))}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="mode", required=True)
    exp = sub.add_parser("export", help="bridge one explicit edition of native star pairs")
    exp.add_argument("root", type=Path)
    exp.add_argument("output", type=Path)
    exp.add_argument("--namespace", required=True)
    exp.add_argument("--profile", required=True, choices=["kag", "plain"])
    exp.add_argument("--baseline", type=Path)
    exp.add_argument("--previous", type=Path)
    exp.add_argument("--returns", type=Path, help="previous full set of edited clean TXT")
    exp.add_argument("--links", type=Path, help="reviewed old ID to native key links")
    exp.add_argument("--group-size", type=int, default=500)
    for mode in ("check", "restore"):
        op = sub.add_parser(mode)
        op.add_argument("mapping", type=Path)
        op.add_argument("returns", type=Path)
        op.add_argument("--pins", type=Path)
        if mode == "restore":
            op.add_argument("output", type=Path)
    a = ap.parse_args()
    if a.mode == "export":
        require(a.previous or not (a.returns or a.links), "--returns and --links need --previous")
        history = load_bundle(a.previous) if a.previous else None
        old = read_return(a.returns, records(history)) if a.returns else None
        docs = []
        if a.baseline and a.root.is_dir():
            expected = {p.relative_to(a.baseline) for p in txt_files(a.baseline)}
            actual = {p.relative_to(a.root) for p in txt_files(a.root)}
            require(actual == expected, "native file set differs from the source baseline")
        for f in txt_files(a.root):
            name = f.relative_to(a.root).as_posix() if a.root.is_dir() else f.name
            baseline = a.baseline / name if a.baseline and a.baseline.is_dir() else a.baseline
            docs.append(document(f, name, a.profile, baseline=baseline))
        info = export(docs, a.namespace, a.output, history, old,
                      load_json(a.links) if a.links else (), a.group_size)
    else:
        b = load_bundle(a.mapping)
        data = read_return(a.returns, records(b))
        pins = load_json(a.pins) if a.pins else None
        if a.mode == "restore":
            output = rebuild(b, data, a.output, pins)
        else:
            with TemporaryDirectory() as tmp:
                output = rebuild(b, data, Path(tmp) / "dry", pins)
        info = dict(records=len(data), files=len(output), identical=sum(x["identical"] for x in output),
                    fingerprint=fingerprint(b))
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
