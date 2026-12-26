#!/usr/bin/env python3
"""Check the local environment for Porodox Preza (dependencies, themes, scripts)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent


def module_info(name: str):
    spec = importlib.util.find_spec(name)
    if spec is None:
        return {"ok": False, "version": None}
    version = None
    try:
        mod = __import__(name)
        version = getattr(mod, "__version__", None)
    except Exception:
        pass
    return {"ok": True, "version": version}


def main():
    themes_path = SKILL_ROOT / "themes.json"
    themes = []
    themes_ok = False
    if themes_path.exists():
        try:
            data = json.loads(themes_path.read_text(encoding="utf-8"))
            themes = [t.get("id") for t in data.get("themes", [])]
            themes_ok = len(themes) > 0
        except Exception:
            themes_ok = False
    required_files = [
        "SKILL.md", "themes.json", "requirements.txt",
        "scripts/build_pptx.py", "scripts/generate_image.py",
        "scripts/generate_slide_images.py", "scripts/validate_pptx.py",
    ]
    missing = [f for f in required_files if not (SKILL_ROOT / f).exists()]
    py_ok = sys.version_info >= (3, 10)
    pptx = module_info("pptx")
    pillow = module_info("PIL")
    report = {
        "ok": bool(py_ok and pptx["ok"] and themes_ok and not missing),
        "python": sys.version.split()[0],
        "python_ok": py_ok,
        "python_executable": sys.executable,
        "python_pptx": pptx,
        "pillow": pillow,
        "themes_ok": themes_ok,
        "themes": themes,
        "missing_files": missing,
        "skill_root": str(SKILL_ROOT),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
