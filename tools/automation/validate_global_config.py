#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from tool_resolver import find_repo_root, load_json, validate_global_config


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate the portable global tool registry")
    parser.add_argument("config", nargs="?", type=Path)
    args = parser.parse_args()

    repo_root = find_repo_root((args.config or Path.cwd()).resolve())
    config_path = args.config.resolve() if args.config and args.config.is_file() else repo_root / "global_config.json"
    config = load_json(config_path)
    errors = validate_global_config(config)

    schema_path = repo_root / "schemas" / "global_config.schema.json"
    try:
        import jsonschema  # type: ignore
    except ImportError:
        pass
    else:
        validator = jsonschema.Draft202012Validator(load_json(schema_path))
        for issue in sorted(validator.iter_errors(config), key=lambda item: list(item.path)):
            location = ".".join(str(part) for part in issue.path) or "<root>"
            message = f"schema {location}: {issue.message}"
            if message not in errors:
                errors.append(message)

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 2
    print(f"OK: {config_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
