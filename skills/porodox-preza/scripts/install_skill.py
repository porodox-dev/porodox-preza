#!/usr/bin/env python3
"""Install the Porodox Preza skill into a DSH skill root (portable, no hardcoded paths)."""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {"__pycache__", ".git", "dist"}
EXCLUDE_FILES = {".DS_Store"}


def default_target() -> Path:
    dsh_home = os.environ.get("DSH_HOME")
    base = Path(dsh_home).expanduser() if dsh_home else Path.home() / ".dsh"
    return base / "skills" / "porodox-preza"


def copy_skill(src: Path, dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.name in EXCLUDE_DIRS or item.name in EXCLUDE_FILES or item.name == "dist":
            continue
        target = dst / item.name
        if item.is_dir():
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(item, target, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store", "*.pyc"))
        else:
            shutil.copy2(item, target)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Install Porodox Preza skill into a DSH skills directory")
    parser.add_argument("--target", default=None, help="Destination directory (default: $DSH_HOME/skills/porodox-preza or ~/.dsh/skills/porodox-preza)")
    parser.add_argument("--force", action="store_true", help="Overwrite existing destination")
    args = parser.parse_args(argv)
    target = Path(args.target).expanduser().resolve() if args.target else default_target()
    if target.exists():
        if args.force:
            shutil.rmtree(target)
        else:
            print(f"Updating existing install: {target}")
    copy_skill(SKILL_ROOT, target)
    ok = (target / "SKILL.md").exists() and (target / "scripts" / "build_pptx.py").exists()
    print(f"Installed Porodox Preza to: {target}")
    print("OK" if ok else "WARNING: SKILL.md or scripts are missing in the target")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
