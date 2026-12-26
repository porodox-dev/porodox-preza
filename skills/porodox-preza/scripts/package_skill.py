#!/usr/bin/env python3
"""Package Porodox Preza into portable zip/tar.gz archives."""
from __future__ import annotations

import argparse
import tarfile
import zipfile
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {"__pycache__", ".git", "dist"}
EXCLUDE_FILE_SUFFIXES = {".pyc", ".pyo"}


def version() -> str:
    v = SKILL_ROOT / "VERSION"
    return v.read_text(encoding="utf-8").strip() if v.exists() else "0.0.0"


def included_files():
    for p in sorted(SKILL_ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(SKILL_ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.name == ".DS_Store" or p.suffix in EXCLUDE_FILE_SUFFIXES:
            continue
        yield p, rel


def main(argv=None):
    parser = argparse.ArgumentParser(description="Package Porodox Preza skill as portable archives")
    parser.add_argument("--out-dir", default=str(SKILL_ROOT.parent / "porodox-preza-dist"), help="Output directory (default: ../porodox-preza-dist)")
    parser.add_argument("--version", default=None, help="Override version")
    args = parser.parse_args(argv)
    ver = args.version or version()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"porodox-preza-{ver}.zip"
    tgz_path = out_dir / f"porodox-preza-{ver}.tar.gz"
    files = list(included_files())
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p, rel in files:
            zf.write(p, Path("porodox-preza") / rel)
    with tarfile.open(tgz_path, "w:gz") as tf:
        for p, rel in files:
            tf.add(p, arcname=str(Path("porodox-preza") / rel))
    print(f"Packaged {len(files)} files (v{ver}):")
    print(zip_path)
    print(tgz_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
