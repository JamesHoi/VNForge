"""Private, project-bound translation memory, branch alignment and review queues."""
from __future__ import annotations

import argparse
import csv
import difflib
import hashlib
import json
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "galgame-text-roundtrip" / "scripts"))
import clean_stars as cs
from clean_stars import require

MEMORY = ("id", "state", "scope", "role", "speaker", "context", "route", "source", "target", "origin")
TERMS = ("source", "target", "scope", "role", "speaker", "mode", "forbidden", "note")
PROFILES = ("speaker", "name", "self", "address", "tone", "avoid", "examples")
STATES = {"source", "imported", "draft", "reviewed", "locked"}
APPROVED = {"reviewed", "locked"}


def read_table(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter="\t", strict=True)
        require(reader.fieldnames == list(fields), f"{path}: expected columns {fields}")
        data = list(reader)
    for i, item in enumerate(data, 2):
        require(None not in item and all(isinstance(v, str) and not any(c in v for c in "\r\n\0")
                                            for v in item.values()), f"{path}:{i}: invalid cells")
    return data


def write_table(path, fields, data):
    data = [{name: str(row.get(name, "")) for name in fields} for row in data]
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    require(read_table(path, fields) == data, f"{path}: readback differs")


def write_library(folder, bundle, memory, terms, profiles):
    cs.save_json(folder / "edition.json", dict(namespace=bundle["namespace"],
                                              registry=cs.fingerprint(bundle), schema=1))
    write_table(folder / "memory.tsv", MEMORY, memory)
    write_table(folder / "terms.tsv", TERMS, terms)
    write_table(folder / "characters.tsv", PROFILES, profiles)
    Library(folder, bundle)


def initialize(bundle, folder, terms=(), profiles=()):
    memory = [dict(r, target=r["seed"], state="source" if r["seed"] == r["source"] else "imported",
                   origin="snapshot") for r in cs.records(bundle)]
    with cs.new_directory(folder) as tmp:
        write_library(tmp, bundle, memory, terms, profiles)
    return dict(entries=len(memory), terms=len(terms), characters=len(profiles))


def matches_term(r, term):
    return term["source"] in r["source"] and all(
        term[k] in ("", "*", r[k]) for k in ("scope", "role", "speaker"))


class Library:
    def __init__(self, root, bundle):
        tag = cs.load_json(root / "edition.json")
        require(tag == dict(namespace=bundle["namespace"], registry=cs.fingerprint(bundle), schema=1),
                "wrong memory snapshot, migrate it first")
        self.table = cs.index(bundle)
        self.memory = {}
        self.approved = defaultdict(set)
        self.phrases = defaultdict(list)
        for m in read_table(root / "memory.tsv", MEMORY):
            k = m["id"]
            require(k not in self.memory and k in self.table, f"duplicate or unknown memory ID {k}")
            r = self.table[k]
            require(cs.identity(m) == cs.identity(r) and m["route"] == r["route"], f"{k}: memory drift")
            require(m["state"] in STATES and m["target"], f"{k}: invalid state or target")
            require(m["state"] != "source" or m["target"] == r["source"], f"{k}: source state edited")
            require(m["state"] not in APPROVED or m["origin"].strip(), f"{k}: review without provenance")
            cs.check_target(r, m["target"])
            self.memory[k] = m
            self.phrases[m["source"]].append(m)
            if m["state"] in APPROVED:
                self.approved[cs.identity(r)].add(m["target"])
        require(self.memory.keys() == self.table.keys(), "incomplete memory")
        self.terms = read_table(root / "terms.tsv", TERMS)
        seen = set()
        for t in self.terms:
            key = tuple(t[k] for k in ("source", "scope", "role", "speaker"))
            require(key not in seen and t["mode"] in {"prefer", "require", "reference"} and
                    t["source"].strip() and t["target"].strip(), f"bad or duplicate term {key}")
            seen.add(key)
        self.profiles = {}
        for p in read_table(root / "characters.tsv", PROFILES):
            k = p["speaker"]
            require(k and k not in self.profiles and p["name"], f"duplicate or invalid speaker {k}")
            self.profiles[k] = p
        self.signature = cs.digest(cs.encoded([self.memory, self.terms, self.profiles]))

    def hint(self, key):
        r = self.table[key]
        examples = self.phrases[r["source"]]
        return dict(id=key, source=r["source"], current=self.memory[key], speaker=self.profiles.get(r["speaker"]),
                    route=r["route"], voice=r["voice"], terms=[t for t in self.terms if matches_term(r, t)],
                    exact=[m for m in examples if m["id"] != key and cs.identity(m) == cs.identity(r)],
                    other_context=[m for m in examples if cs.identity(m) != cs.identity(r)])

    def issues(self, r, target):
        for t in self.terms:
            if not matches_term(r, t):
                continue
            bad = [s for s in t["forbidden"].split("|") if s and s in target]
            if bad:
                yield "forbidden", "|".join(bad)
            if t["mode"] != "reference" and not any(s in target for s in t["target"].split("|") if s):
                yield t["mode"], t["source"] + " → " + t["target"]
        profile = self.profiles.get(r["speaker"], {})
        for token in profile.get("avoid", "").split("|"):
            if token and token in target:
                yield "style", token

    def search(self, query, limit=20):
        require(query and limit > 0, "empty query or invalid limit")
        return dict(terms=[t for t in self.terms if query in t["source"] or query in t["target"]][:limit],
                    characters=[p for k, p in self.profiles.items() if query in k or query in p["name"]][:limit],
                    hits=[m for m in self.memory.values() if query in m["source"] or query in m["target"]][:limit])


def migrate(old, new, library, output):
    require(old["namespace"] == new["namespace"] and new["parent"] == cs.fingerprint(old),
            "not a direct registry successor")
    retained = []
    memory = []
    for r in cs.records(new):
        key = r["id"]
        if key in library.memory:
            m = library.memory[key]
            require(cs.identity(m) == cs.identity(r), f"{key}: changed identity")
            require(not r.get("pending") and r["seed"] in (r["source"], m["target"], library.table[key]["seed"]),
                    f"{key}: resolve the old and new translations before migration")
            if r["seed"] != library.table[key]["seed"] and m["state"] in APPROVED:
                require(m["target"] == r["seed"], f"{key}: protected translation changed")
            if m["state"] in APPROVED or m["target"] != library.table[key]["seed"]:
                memory.append(dict(m, route=r["route"]))
                retained.append(key)
                continue
        memory.append(dict(r, target=r["seed"], state="source" if r["seed"] == r["source"] else "imported",
                           origin="new snapshot"))
    with cs.new_directory(output) as tmp:
        write_library(tmp, new, memory, library.terms, library.profiles.values())
        current = set(cs.index(new))
        archived = [m for k, m in library.memory.items() if k not in current]
        write_table(tmp / "retired.tsv", MEMORY, archived)
    return dict(entries=len(memory), protected=len(retained), retired=len(archived))


def learn(bundle, lib, targets, output, state, origin, selected, pins=None):
    require(state in {"draft", "reviewed", "locked"} and origin.strip(), "invalid state or origin")
    require(selected and set(selected) <= lib.table.keys(), "empty or unknown review IDs")
    pins = {} if pins is None else pins
    require(isinstance(pins, dict) and pins.keys() <= {k for k, r in lib.table.items() if "source_parts" in r},
            "unrecognized inline anchor IDs")
    rows = []
    for k, m in lib.memory.items():
        if k in selected:
            require(m["state"] != "locked" or (targets[k] == m["target"] and state == "locked"),
                    f"{k}: would overwrite a locked entry")
            require(m["state"] not in APPROVED or state in APPROVED, f"{k}: cannot downgrade review")
            require(not lib.table[k].get("pending"), f"{k}: unresolved migration")
            cs.restore_line(lib.table[k], targets[k], pins.get(k))
            if state in APPROVED:
                require(not any(level in ("require", "forbidden") for level, _ in lib.issues(lib.table[k], targets[k])),
                        f"{k}: resolve enforced terminology before approval")
            m = dict(m, state=state, origin=origin, target=targets[k])
        rows.append(m)
    with cs.new_directory(output) as tmp:
        write_library(tmp, bundle, rows, lib.terms, lib.profiles.values())
    return dict(selected=len(selected), state=state, entries=len(rows))


def by_route(bundle):
    result = defaultdict(list)
    for r in cs.records(bundle):
        result[r["route"]].append(r)
    return result


def compare(left, right):
    """Sequence alignment keeps insert/delete offsets and one-character changes visible."""
    matcher = difflib.SequenceMatcher(None, [cs.identity(r) for r in left], [cs.identity(r) for r in right],
                                      autojunk=False)
    counts = Counter()
    details = []
    for op, i, j, k, end in matcher.get_opcodes():
        if op == "equal":
            counts["equal"] += j-i
            for x, y in zip(left[i:j], right[k:end], strict=True):
                if x["raw"] != y["raw"] or x["voice"] != y["voice"]:
                    counts["control_only"] += 1
                    details.append(("control_only", x, y))
                if x["seed"] != y["seed"]:
                    counts["target_change"] += 1
                    details.append(("target_change", x, y))
        else:
            for offset in range(max(j-i, end-k)):
                x, y = left[i+offset] if i+offset < j else {}, right[k+offset] if k+offset < end else {}
                reason = ("insert" if not x else "delete" if not y else
                          "context" if x["source"] == y["source"] else op)
                counts[reason] += 1
                details.append((reason, x, y))
    return dict(left=len(left), right=len(right), **counts), details


DIFF = ("reason", "left", "right", "left_speaker", "right_speaker", "left_source", "right_source",
        "left_target", "right_target")


def diff_rows(details):
    for reason, x, y in details:
        yield dict(reason=reason, left=x.get("id", ""), right=y.get("id", ""),
                   left_source=x.get("source", ""), right_source=y.get("source", ""),
                   left_target=x.get("seed", ""), right_target=y.get("seed", ""),
                   left_speaker=x.get("speaker", ""), right_speaker=y.get("speaker", ""))


def diff_export(bundle, a, b, output):
    routes = by_route(bundle)
    require(a != b and a in routes and b in routes, "two different, known routes required")
    counts, details = compare(routes[a], routes[b])
    work = [y for reason, x, y in details if y and reason != "control_only"]
    with cs.new_directory(output) as tmp:
        write_table(tmp / "differences.tsv", DIFF, diff_rows(details))
        cs.save_json(tmp / "summary.json", dict(counts=counts, left=a, right=b))
        if work:
            cs.write_clean(tmp / "changes", work, {r["id"]: r["seed"] for r in work})
        cs.save_json(tmp / "assignment.json", dict(registry=cs.fingerprint(bundle), ids=[r["id"] for r in work]))
    return counts


def informative(s):
    return sum(unicodedata.category(c)[0] in "LN" for c in s)


def evidence_keys(seq):
    """Index a shared passage at *every* position, including its short closing lines."""
    evidence = defaultdict(set)
    for i, r in enumerate(seq):
        if r["voice"]:
            evidence[r["id"]].add(("voice", r["voice"]))
        if r["context"]:
            evidence[r["id"]].add(("context", r["context"], r["voice"]))
        if i + 3 <= len(seq):
            window = seq[i:i+3]
            if sum(informative(s["source"]) for s in window) >= 6:
                signal = tuple((cs.identity(s), s["voice"]) for s in window)
                for offset, s in enumerate(window):
                    evidence[s["id"]].add(("passage", offset, signal))
    return evidence


def alignment(bundle, lib, branches=()):
    """Share exact contexts only. Retain every occurrence and its own control stream."""
    members = defaultdict(list)
    evidence = defaultdict(set)
    routes = by_route(bundle)
    for seq in routes.values():
        evidence.update(evidence_keys(seq))
        for r in seq:
            members[cs.identity(r)].append(r)
    # An operator can declare two routes variants of the same scene. Only
    # aligned equal spans qualify, never the intervening replacement pairs.
    for a, b in branches:
        require(a != b and a in routes and b in routes, f"invalid branch pair {a!r}/{b!r}")
        x, y = routes[a], routes[b]
        matcher = difflib.SequenceMatcher(None, list(map(cs.identity, x)), list(map(cs.identity, y)),
                                           autojunk=False)
        for i, j, size in matcher.get_matching_blocks():
            for offset in range(size):
                left, right = x[i+offset], y[j+offset]
                if left["voice"] and right["voice"] and left["voice"] != right["voice"]:
                    continue
                signal = ("branch", left["id"], right["id"])
                evidence[left["id"]].add(signal)
                evidence[right["id"]].add(signal)
    owner, frozen, reasons, conflicts = {}, {}, {}, []
    for identity, group in members.items():
        seen = {}
        variants = {lib.memory[r["id"]]["target"] for r in group if lib.memory[r["id"]]["state"] != "source"}
        approved = lib.approved[identity]
        if len(variants) > 1:
            for r in group:
                m = lib.memory[r["id"]]
                conflicts.append(dict(id=r["id"], route=r["route"], speaker=r["speaker"], source=r["source"],
                                      target=m["target"], state=m["state"]))
        for r in group:
            k = r["id"]
            m = lib.memory[k]
            require(not r.get("pending"), f"{k}: unresolved migration conflict")
            if m["state"] in APPROVED:
                frozen[k], reasons[k] = m["target"], m["state"]
                continue
            if len(approved) == 1 and len(variants) <= 1 and m["state"] == "source":
                proposal = next(iter(approved))
                approved_here = any(lib.memory[x["id"]]["state"] in APPROVED and
                                    evidence[k].intersection(evidence[x["id"]]) for x in group)
                if approved_here and not r.get("source_parts") and not list(lib.issues(r, proposal)):
                    frozen[k], reasons[k] = proposal, "approved-exact"
                    continue
            # Never drop a conflicting translation or reassign a human edit.
            # An imported identical passage can still share one editing row.
            owner[k] = k
            reasons[k] = "individual"
            if len(group) == 1 or m["state"] == "draft":
                continue
            for signal in sorted(evidence[k], key=lambda x: (x[0], str(x))):
                signature = (signal, m["target"], tuple(r["controls"][1:-1]),
                             tuple(r.get("seed_parts", [])))
                if signature in seen:
                    owner[k], reasons[k] = seen[signature], signal[0]
                    break
            if owner[k] == k:
                for signal in evidence[k]:
                    signature = (signal, m["target"], tuple(r["controls"][1:-1]),
                                 tuple(r.get("seed_parts", [])))
                    seen.setdefault(signature, k)
    return owner, frozen, reasons, conflicts


def review_issues(rows, targets, lib):
    for r in rows:
        for level, detail in lib.issues(r, targets[r["id"]]):
            yield dict(id=r["id"], level=level, detail=detail, source=r["source"], target=targets[r["id"]])


def plan(bundle, lib, output, group_size=500, branches=()):
    rows = cs.records(bundle)
    owner, frozen, reasons, conflicts = alignment(bundle, lib, branches)
    work = [r for r in rows if owner.get(r["id"]) == r["id"]]
    seed = {r["id"]: lib.memory[r["id"]]["target"] for r in work}
    values = {**frozen, **{k: seed[v] for k, v in owner.items()}}
    require(set(values) == set(lib.table), "plan has uncovered records")
    issues = list(review_issues(rows, values, lib))
    summary = dict(records=len(rows), assigned=len(work), protected=len(frozen), reused=len(owner)-len(work),
                   decisions=dict(Counter(reasons.values())), conflicts=len(conflicts), warnings=len(issues))
    with cs.new_directory(output) as tmp:
        if work:
            cs.write_clean(tmp / "work", work, seed, group_size)
        cs.save_json(tmp / "plan.json", dict(registry=cs.fingerprint(bundle), library=lib.signature,
                                           owner=owner, frozen=frozen, branches=list(branches)))
        cs.save_json(tmp / "summary.json", summary)
        write_table(tmp / "conflicts.tsv", ("id", "route", "speaker", "source", "target", "state"), conflicts)
        write_table(tmp / "warnings.tsv", ("id", "level", "detail", "source", "target"), issues)
        write_table(tmp / "occurrences.tsv", ("id", "owner", "reason", "route", "speaker", "voice",
                                              "file", "key", "source", "target"),
                    (dict(r, owner=owner.get(r["id"], ""), reason=reasons[r["id"]],
                          target=values[r["id"]]) for r in rows))
    return summary


def expand(bundle, lib, plan_path, returns, output, pins=None):
    saved = cs.load_json(plan_path)
    branches = saved.get("branches", [])
    owner, frozen, _, _ = alignment(bundle, lib, branches)
    require(saved == dict(registry=cs.fingerprint(bundle), library=lib.signature, owner=owner, frozen=frozen, branches=branches),
            "untrusted plan or stale snapshot, regenerate from the same revision")
    rows = cs.records(bundle)
    assigned = [r for r in rows if owner.get(r["id"]) == r["id"]]
    if assigned:
        data = cs.read_return(returns, assigned)
    else:
        require(not Path(returns).exists() or not any(Path(returns).iterdir()), "all records protected")
        data = {}
    targets = {**frozen, **{k: data[v] for k, v in owner.items()}}
    return verify_and_write(bundle, lib, targets, output, pins)


def verify_and_write(bundle, lib, targets, output, pins=None):
    rows = cs.records(bundle)
    for k, m in lib.memory.items():
        if m["state"] in APPROVED:
            require(targets[k] == m["target"], f"{k}: protected translation would change")
    issues = list(review_issues(rows, targets, lib))
    errors = [w["id"] for w in issues if w["level"] in ("require", "forbidden")]
    require(not errors, f"term violations: {errors[:24]}")
    with cs.new_directory(output) as tmp:
        cs.write_clean(tmp / "full", rows, targets)
        files = cs.rebuild(bundle, targets, tmp / "native", pins)
        write_table(tmp / "warnings.tsv", ("id", "level", "detail", "source", "target"), issues)
        cs.save_json(tmp / "files.json", files)
    return dict(records=len(targets), files=len(files), native_identical=sum(d["identical"] for d in files),
                warnings=len(issues))


def merge_part(bundle, lib, baseline, assignment, returns, output, pins=None):
    require(assignment["registry"] == cs.fingerprint(bundle), "wrong edition")
    ids = assignment["ids"]
    require(ids and len(set(ids)) == len(ids) and set(ids) <= lib.table.keys(), "bad assignment")
    current = cs.read_return(baseline, cs.records(bundle))
    incoming = cs.read_return(returns, [lib.table[k] for k in ids])
    for k, value in incoming.items():
        require(current[k] in (value, lib.memory[k]["target"]), f"{k}: simultaneous edit, resolve first")
    return verify_and_write(bundle, lib, {**current, **incoming}, output, pins)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mapping", type=Path)
    args = ap.add_subparsers(dest="action", required=True)
    for action in ("init", "find", "plan", "expand", "compare", "learn", "migrate", "merge", "audit"):
        cmd = args.add_parser(action)
        if action not in ("init", "compare"):
            cmd.add_argument("library", type=Path)
        if action == "find":
            cmd.add_argument("query")
            cmd.add_argument("--limit", type=int, default=20)
        if action == "expand":
            cmd.add_argument("plan", type=Path)
        if action == "plan":
            cmd.add_argument("--group-size", type=int, default=500)
            cmd.add_argument("--branches", type=Path, help="operator file of equivalent route-name pairs")
        if action == "compare":
            cmd.add_argument("left")
            cmd.add_argument("right")
        if action == "merge":
            cmd.add_argument("baseline", type=Path)
            cmd.add_argument("assignment", type=Path)
        if action in ("expand", "merge", "learn", "audit"):
            cmd.add_argument("returns", type=Path)
        if action in ("expand", "merge", "learn", "audit"):
            cmd.add_argument("--pins", type=Path)
        if action == "learn":
            cmd.add_argument("--state", required=True, choices=["draft", "reviewed", "locked"])
            cmd.add_argument("--origin", required=True)
            cmd.add_argument("--ids", type=Path, required=True, help="one explicitly reviewed ID per line")
        if action == "migrate":
            cmd.add_argument("next_mapping", type=Path)
        if action != "find":
            cmd.add_argument("output", type=Path)
    a = ap.parse_args()
    b = cs.load_bundle(a.mapping)
    if a.action == "init":
        value = initialize(b, a.output)
    elif a.action == "compare":
        value = diff_export(b, a.left, a.right, a.output)
    else:
        lib = Library(a.library, b)
        pins = cs.load_json(a.pins) if getattr(a, "pins", None) else None
        if a.action == "find":
            value = lib.hint(a.query) if a.query in lib.table else lib.search(a.query, a.limit)
        elif a.action == "plan":
            value = plan(b, lib, a.output, a.group_size, cs.load_json(a.branches) if a.branches else [])
        elif a.action == "expand":
            value = expand(b, lib, a.plan, a.returns, a.output, pins)
        elif a.action == "merge":
            value = merge_part(b, lib, a.baseline, cs.load_json(a.assignment), a.returns, a.output, pins)
        elif a.action == "migrate":
            value = migrate(b, cs.load_bundle(a.next_mapping), lib, a.output)
        elif a.action == "audit":
            value = verify_and_write(b, lib, cs.read_return(a.returns, cs.records(b)), a.output, pins)
        else:
            ids = a.ids.read_text(encoding="utf-8-sig").splitlines()
            require(len(ids) == len(set(ids)), "duplicate review IDs")
            value = learn(b, lib, cs.read_return(a.returns, cs.records(b)), a.output, a.state, a.origin, set(ids), pins)
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, csv.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(2)
