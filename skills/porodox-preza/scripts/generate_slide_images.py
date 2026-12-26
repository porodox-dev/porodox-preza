#!/usr/bin/env python3
"""Generate one image for every slide and write the paths into outline.json.

For each slide without an existing local image (or all slides with --force), the
script builds a prompt from the slide content (or uses slide["visual_prompt"]),
runs generate_image.py, saves the file under assets/generated/slide-XX.jpg and
stores the relative path in slide["image"].

Non-image slide types use slide["image"] as a readable background (with a
theme scrim; tune with slide["image_scrim"]). Image slides use it as the main
visual. This is how every page gets a generated picture.

Note: the free Pollinations API allows roughly one new image per 45 s per IP.
Use --wait (and --retries) for a multi-slide deck; --fallback is an offline
procedural background (fast, not AI).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ASPECTS = {"16:9": "16:9", "4:3": "4:3", "square": "1:1"}


def slide_prompt(slide: dict, outline: dict, index: int) -> str:
    if slide.get("visual_prompt"):
        return str(slide["visual_prompt"]).strip()
    stype = str(slide.get("type", "bullets")).lower()
    kicker = str(slide.get("kicker", "") or "").strip()
    title = str(slide.get("title", "") or outline.get("title", "")).strip()
    subtitle = str(slide.get("subtitle", "") or slide.get("lead", "") or "").strip()
    theme = outline.get("theme", "midnight")
    common = "presentation slide visual, clean modern style, no text, no letters, no logos, no people"
    if stype == "image":
        base = f"hero illustration for a presentation slide titled '{title}'"
    elif stype in ("table", "chart", "cards", "metrics", "process", "bullets", "agenda", "two-column", "compare"):
        base = (f"subtle abstract background illustration for a business presentation slide "
                f"about '{title}', low contrast, soft gradients and geometric shapes, "
                f"empty center for foreground content, generous negative space")
    elif stype in ("section", "closing", "thanks"):
        base = f"premium abstract background for a presentation slide titled '{title}', minimal geometric depth"
    elif stype == "title":
        base = f"premium abstract cover background for a presentation titled '{title}'"
    else:
        base = f"abstract presentation illustration for slide '{title}'"
    if kicker:
        base += f", theme: {kicker}"
    if subtitle and stype == "image":
        base += f", context: {subtitle}"
    return f"{base}, palette matching the '{theme}' theme, {common}"


def resolve(outline_path: Path, value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (outline_path.parent / p).resolve()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate one image per slide in outline.json")
    parser.add_argument("outline", help="Path to outline.json (modified in place unless --no-save)")
    parser.add_argument("--out-dir", default="assets/generated", help="Output directory relative to outline.json")
    parser.add_argument("--style", default="abstract", choices=["abstract", "illustration", "photo", "3d", "editorial", "none"])
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--wait", action="store_true", help="Wait and retry on rate limits (402/429/503)")
    parser.add_argument("--retries", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--fallback", action="store_true", help="Use offline procedural backgrounds for every slide (fast, not AI)")
    parser.add_argument("--fallback-on-error", action="store_true", help="Use offline background if generation fails")
    parser.add_argument("--force", action="store_true", help="Regenerate even if slide already has an existing local image")
    parser.add_argument("--no-save", action="store_true", help="Do not write updated outline.json")
    parser.add_argument("--dry-run", action="store_true", help="Print the planned actions without generating")
    args = parser.parse_args(argv)

    outline_path = Path(args.outline).resolve()
    outline = json.loads(outline_path.read_text(encoding="utf-8"))
    slides = outline.get("slides", [])
    if not slides:
        print(json.dumps({"ok": False, "error": "outline has no slides"}, ensure_ascii=False))
        return 2
    script_dir = Path(__file__).resolve().parent
    gen_script = script_dir / "generate_image.py"
    out_dir = (outline_path.parent / args.out_dir).resolve()
    aspect = ASPECTS.get(outline.get("canvas", "16:9"), "16:9")
    results = []
    changed = False

    for idx, slide in enumerate(slides, start=1):
        existing = slide.get("image")
        if existing and not args.force:
            path = resolve(outline_path, existing)
            if path.exists():
                results.append({"slide": idx, "action": "skipped_existing", "image": existing})
                continue
        out_path = out_dir / f"slide-{idx:02d}.jpg"
        rel = str(out_path.relative_to(outline_path.parent)).replace("\\", "/")
        prompt = slide_prompt(slide, outline, idx)
        if args.dry_run:
            results.append({"slide": idx, "action": "would_generate", "image": rel, "prompt": prompt})
            continue
        cmd = [
            sys.executable, str(gen_script),
            "--prompt", prompt,
            "--out", str(out_path),
            "--aspect", aspect,
            "--style", args.style,
            "--seed", str(args.seed + idx),
            "--timeout", str(args.timeout),
            "--retries", str(args.retries),
            "--force",
        ]
        if args.wait:
            cmd.append("--wait")
        if args.fallback:
            cmd.append("--fallback")
        if args.fallback_on_error:
            cmd.append("--fallback-on-error")
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        ok = False
        detail = {}
        try:
            # generate_image.py prints a single JSON object; be tolerant of preceding text.
            start = proc.stdout.find("{")
            detail = json.loads(proc.stdout[start:]) if start >= 0 else {}
            ok = bool(detail.get("ok")) and proc.returncode == 0
        except Exception as exc:
            detail = {"parse_error": str(exc), "stdout": proc.stdout[-500:], "stderr": proc.stderr[-500:]}
        if ok:
            slide["image"] = rel
            slide["image_generated"] = True
            changed = True
            results.append({"slide": idx, "action": "generated", "image": rel,
                            "provider": detail.get("provider"), "model": detail.get("model"),
                            "seed": detail.get("seed"), "watermark": detail.get("watermark")})
        else:
            results.append({"slide": idx, "action": "failed", "image": rel, "error": detail})

    if changed and not args.no_save and not args.dry_run:
        outline_path.write_text(json.dumps(outline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    failed = [r for r in results if r["action"] == "failed"]
    summary = {
        "ok": not failed,
        "outline": str(outline_path),
        "slides": len(slides),
        "generated": sum(1 for r in results if r["action"] == "generated"),
        "skipped_existing": sum(1 for r in results if r["action"] == "skipped_existing"),
        "failed": len(failed),
        "results": results,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
