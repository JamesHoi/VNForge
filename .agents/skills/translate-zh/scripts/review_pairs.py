"""Read-only linguistic triage for UTF-8 star-pair drafts. JSON output, stable locations."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re
import sys

PAIR = re.compile(r'^(★★|☆☆)(.+?)\1 (.*)$')
KAG = re.compile(r"""\[(?:[^"'\]\r\n]|"[^"\r\n]*"|'[^'\r\n]*')*\]|\\(?:[nrt\\]|$)""")
PLACE = re.compile(r'\$\{[^{}\n]+\}|\{\{[^{}\n]+\}\}|\{[\w.]+(?::[^{}]+)?\}|%%|%(?:\d+\$)?[-+ #0]*\d*(?:\.\d+)?[diusxfc]|\\[nrt]')
KANA = re.compile(r'[ぁ-ゖァ-ヺｦ-ﾝ]')
WORD = re.compile(r'[\wぁ-ゖァ-ヺ一-鿿]')

def pairs(path):
    pending = None
    seen = set()
    for n, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        m = PAIR.fullmatch(line)
        if not m:
            raise ValueError(f'{path}:{n} malformed line')
        mark, key, text = m.groups()
        if '★★' in key or '☆☆' in key:
            raise ValueError(f'{path}:{n} malformed key')
        if mark == '★★':
            if pending or key in seen:
                raise ValueError(f'{path}:{n} duplicate key or missing target')
            pending = (key, text)
            seen.add(key)
        else:
            if not pending or key != pending[0]:
                raise ValueError(f'{path}:{n} target out of order')
            yield key, pending[1], text, n
            pending = None
    if pending or not seen:
        raise ValueError(f'{path} empty input or missing target')

def documents(root):
    if root.is_file():
        return [root]
    return sorted(p for p in root.rglob('*') if p.is_file() and p.suffix.lower() == '.txt')


def check(draft, reference=None, kag=False, global_ids=False):
    files = documents(draft)
    source_index, seen = {}, set()
    if global_ids:
        if not reference or kag:
            raise ValueError('--global-ids needs a clean --source reference without --kag')
        for f in documents(reference):
            for k, s, *_ in pairs(f):
                if not re.fullmatch(r'[0-9]{7}', k) or k in source_index:
                    raise ValueError(f'{f}: duplicate or invalid reference ID {k}')
                source_index[k] = s
        if not source_index:
            raise ValueError('empty reference')
    if not files or (not global_ids and reference and reference.is_dir() != draft.is_dir()):
        raise ValueError('Provide a file pair or two matching directory roots.')
    warnings = []
    variants = defaultdict(lambda: defaultdict(list))
    total = 0
    for p in files:
        data = list(pairs(p))
        rel = p.relative_to(draft) if draft.is_dir() else Path(p.name)
        if reference and not global_ids:
            orig = reference / rel if draft.is_dir() else reference
            keys = [(k, s) for k, s, *_ in pairs(orig)]
            if keys != [(k, s) for k, s, *_ in data]:
                raise ValueError(f'{rel}: source, key or order differs')
        for key, src, dst, line in data:
            if global_ids:
                if key in seen or source_index.get(key) != src:
                    raise ValueError(f'{rel}:{line} duplicate, unexpected ID or changed source {key}')
                seen.add(key)
            total += 1
            where = dict(file=rel.as_posix(), line=line, key=key)
            if kag:
                if KAG.findall(src) != KAG.findall(dst):
                    raise ValueError(f'{rel}:{line} KAG controls differ')
                src, dst = KAG.sub('', src), KAG.sub('', dst)
            if Counter(PLACE.findall(src)) != Counter(PLACE.findall(dst)):
                raise ValueError(f'{rel}:{line} placeholders differ')
            s, t = src.strip(), dst.strip()
            if WORD.search(s) and not t:
                warnings.append(dict(**where, reason='blank'))
            if KANA.search(t):
                warnings.append(dict(**where, reason='kana'))
            if s == t and WORD.search(s):
                warnings.append(dict(**where, reason='same'))
            if len(s) >= 5 and WORD.search(s) and t:
                variants[s][t].append(where)
    if global_ids and seen != source_index.keys():
        missing = sorted(source_index.keys() - seen)
        raise ValueError(f'{len(missing)} missing IDs, first {missing[:10]}')
    groups = [list(g.values()) for g in variants.values() if len(g)>1]
    return dict(files=len(files), pairs=total, source_checked=reference is not None,
                problems_to_review=dict(Counter(w['reason'] for w in warnings)),
                repeated_source_different_targets=len(groups), warnings=warnings, variants=groups)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('draft', type=Path)
    ap.add_argument('--source', type=Path)
    ap.add_argument('--kag', action='store_true')
    ap.add_argument('--global-ids', action='store_true', help='match a complete clean edition by seven-digit ID')
    args = ap.parse_args()
    try:
        print(json.dumps(check(args.draft, args.source, args.kag, args.global_ids),ensure_ascii=False,indent=2))
    except (OSError, ValueError) as err:
        print(str(err),file=sys.stderr)
        return 2
    return 0

if __name__ == '__main__':
    sys.exit(main())
