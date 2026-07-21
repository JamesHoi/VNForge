#!/usr/bin/env python3
"""Compatibility entry point; the maintained generator lives in PatchTemplate."""

from __future__ import annotations

import runpy
from pathlib import Path


TARGET = Path(__file__).resolve().parents[2] / "PatchTemplate" / "scripts" / "new_patch_project.py"


if __name__ == "__main__":
    runpy.run_path(str(TARGET), run_name="__main__")
