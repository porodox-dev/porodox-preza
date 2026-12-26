#!/usr/bin/env python3
"""Quality gate for Porodox Preza PPTX files."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from pptx import Presentation
from pptx.util import Emu


def emu_to_in(value):
    return value / 914400.0 if value is not None else 0.0


def estimate_lines(text, width_pt, size_pt, weight=0.58):
    if not text:
        return 0
    if size_pt <= 0:
        size_pt = 18.0
    cpl = max(4, int(width_pt / (size_pt * weight)))
    total = 0
    for para in text.split("\n"):
        total += max(1, math.ceil(len(para) / cpl))
    return total


def validate(path: Path, expect_slides=None, strict=False, require_images=False):
    prs = Presentation(str(path))
    sw, sh = emu_to_in(prs.slide_width), emu_to_in(prs.slide_height)
    errors, warnings = [], []
    slides_info = []
    if expect_slides is not None and len(prs.slides) != expect_slides:
        errors.append(f"Slide count {len(prs.slides)} != expected {expect_slides}")

    for idx, slide in enumerate(prs.slides, start=1):
        info = {"slide": idx, "shapes": len(slide.shapes), "text_shapes": 0, "charts": 0, "tables": 0, "pictures": 0, "notes": False}
        all_text = []
        for shape in slide.shapes:
            if shape.has_chart:
                info["charts"] += 1
            if shape.has_table:
                info["tables"] += 1
            if shape.shape_type == 13:  # PICTURE
                info["pictures"] += 1
            if not shape.has_text_frame:
                continue
            text = shape.text_frame.text.strip()
            if not text:
                continue
            info["text_shapes"] += 1
            all_text.append(text)
            # out-of-bounds check for text frames
            try:
                left, top = emu_to_in(shape.left), emu_to_in(shape.top)
                right = left + emu_to_in(shape.width)
                bottom = top + emu_to_in(shape.height)
            except Exception:
                continue
            if left < -0.05 or top < -0.05 or right > sw + 0.05 or bottom > sh + 0.05:
                warnings.append(f"slide {idx}: text box outside slide (left={left:.2f}, top={top:.2f}, right={right:.2f}, bottom={bottom:.2f})")
            # font sizes and heuristic overflow
            sizes = []
            for p in shape.text_frame.paragraphs:
                for r in p.runs:
                    if r.font.size is not None:
                        sizes.append(r.font.size.pt)
            if sizes and min(sizes) < 8:
                warnings.append(f"slide {idx}: very small font ({min(sizes):.1f}pt): {text[:40]!r}")
            # heuristic overflow: compare estimated required height with box height
            try:
                wpt = emu_to_in(shape.width) * 72
                hpt = emu_to_in(shape.height) * 72
                if wpt > 20 and hpt > 10 and sizes:
                    est = estimate_lines(text, wpt, max(sizes)) * max(sizes) * 1.18
                    if est > hpt * 1.35 and est > hpt + 12:
                        warnings.append(f"slide {idx}: possible text overflow (est {est:.0f}pt > box {hpt:.0f}pt): {text[:40]!r}")
            except Exception:
                pass
        info["notes"] = bool(slide.has_notes_slide and slide.notes_slide.notes_text_frame.text.strip())
        if not all_text and info["charts"] == 0 and info["tables"] == 0 and info["pictures"] == 0:
            errors.append(f"slide {idx}: empty slide")
        if not all_text:
            warnings.append(f"slide {idx}: no text")
        if not info["notes"]:
            warnings.append(f"slide {idx}: no speaker notes")
        if require_images and info["pictures"] == 0:
            errors.append(f"slide {idx}: no image (porodox-preza requires a generated picture on every slide)")
        slides_info.append(info)

    report = {
        "file": str(path),
        "slides": len(prs.slides),
        "canvas_in": [round(sw, 3), round(sh, 3)],
        "ok": not errors,
        "errors": errors,
        "warnings": warnings,
        "details": slides_info,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not errors and (not strict or not warnings) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="Validate a Porodox Preza PPTX")
    parser.add_argument("pptx", help="Path to .pptx")
    parser.add_argument("--expect-slides", type=int, default=None)
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    parser.add_argument("--require-images", action="store_true", help="Fail if any slide has no picture")
    args = parser.parse_args(argv)
    path = Path(args.pptx)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        return 2
    return validate(path, args.expect_slides, args.strict, args.require_images)


if __name__ == "__main__":
    raise SystemExit(main())
