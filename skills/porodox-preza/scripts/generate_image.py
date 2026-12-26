#!/usr/bin/env python3
"""Generate an image for a Porodox Preza slide.

Primary provider: Pollinations Free API Classic (no key, no signup):
  https://image.pollinations.ai/prompt/<prompt>?width=&height=&seed=&model=sana
Limits: ~1 new image / 45 s / IP, 768x768 cap, model "sana", watermark "pollinations.ai".
Offline fallback: deterministic procedural abstract background built with Pillow.

The script prints a JSON result and writes a sidecar <out>.json with provenance.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MAX_SIDE = 768
ASPECTS = {
    "16:9": (768, 432),
    "4:3": (768, 576),
    "3:2": (768, 512),
    "1:1": (768, 768),
    "3:4": (576, 768),
    "2:3": (512, 768),
    "9:16": (432, 768),
    "21:9": (768, 329),
}
STYLE_SUFFIX = {
    "photo": "photorealistic, natural lighting, high detail, 35mm lens",
    "illustration": "clean vector illustration, modern editorial style, flat colors, crisp shapes",
    "3d": "3D render, soft studio lighting, subtle depth of field, polished materials",
    "editorial": "editorial photography, muted palette, minimalist composition, generous negative space",
    "abstract": "abstract geometric composition, soft gradients, premium minimal design, no text",
    "none": "",
}
LEGACY_MODELS_URL = "https://image.pollinations.ai/models"
LEGACY_PROMPT_URL = "https://image.pollinations.ai/prompt/"
GEN_URL = "https://gen.pollinations.ai/image/"


def fit_size(width: int, height: int) -> tuple[int, int]:
    scale = min(MAX_SIDE / max(1, width), MAX_SIDE / max(1, height), 1.0)
    return max(1, int(round(width * scale))), max(1, int(round(height * scale)))


def dimensions(args):
    if args.width and args.height:
        return fit_size(args.width, args.height)
    if args.aspect not in ASPECTS:
        raise SystemExit(f"Unknown aspect '{args.aspect}'. Use one of: {', '.join(ASPECTS)}")
    w, h = ASPECTS[args.aspect]
    if args.width or args.height:
        # keep aspect, adjust the given side and fit
        if args.width:
            h = int(round(args.width * h / w))
            w = args.width
        else:
            w = int(round(args.height * w / h))
            h = args.height
        return fit_size(w, h)
    return w, h


def build_prompt(prompt: str, style: str) -> str:
    suffix = STYLE_SUFFIX.get(style, "")
    if suffix:
        return f"{prompt.strip()}, {suffix}, no text, no letters"
    return prompt.strip()


def build_request(args, prompt: str, width: int, height: int, seed: int):
    api_key = args.api_key or os.environ.get("POLLINATIONS_API_KEY")
    encoded = urllib.parse.quote(prompt, safe="")
    if api_key:
        model = args.model or "flux"
        params = urllib.parse.urlencode({"model": model, "width": width, "height": height, "seed": seed})
        url = f"{GEN_URL}{encoded}?{params}"
        headers = {"User-Agent": "PorodoxPreza/1.0", "Authorization": f"Bearer {api_key}"}
        return url, headers, model, "pollinations-gen"
    model = args.model or "sana"
    params = urllib.parse.urlencode({"width": width, "height": height, "seed": seed, "model": model, "nologo": "true"})
    url = f"{LEGACY_PROMPT_URL}{encoded}?{params}"
    headers = {"User-Agent": "PorodoxPreza/1.0"}
    return url, headers, model, "pollinations-free-classic"


def detect_image_format(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "gif"
    text = data[:200].lstrip()
    if text.startswith(b"<svg") or text.startswith(b"<?xml"):
        return "svg"
    return None


def retry_after_seconds(headers, default=45) -> int:
    raw = headers.get("Retry-After") if headers else None
    try:
        return max(1, min(120, int(float(raw))))
    except Exception:
        return default


def download(url: str, headers: dict, timeout: int, retries: int, wait: bool):
    last = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                ctype = resp.headers.get("content-type", "")
                fmt = detect_image_format(data)
                if not fmt:
                    snippet = data[:400].decode("utf-8", "replace")
                    raise RuntimeError(f"Response is not an image (content-type={ctype}): {snippet}")
                return data, fmt, ctype
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read()[:400].decode("utf-8", "replace")
            except Exception:
                pass
            last = f"HTTP {exc.code}: {body}"
            if exc.code in (402, 429, 503):
                wait_s = retry_after_seconds(exc.headers, 45)
                if wait and attempt < retries:
                    time.sleep(wait_s)
                    continue
                raise RuntimeError(json.dumps({
                    "ok": False,
                    "error": "rate_limited",
                    "status": exc.code,
                    "retry_after_seconds": wait_s,
                    "message": last,
                }, ensure_ascii=False))
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise RuntimeError(last)
        except Exception as exc:
            last = str(exc)
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
                continue
            raise RuntimeError(last)
    raise RuntimeError(last or "unknown error")


def save_image(data: bytes, fmt: str, out: Path):
    out.parent.mkdir(parents=True, exist_ok=True)
    suffix = out.suffix.lower()
    if suffix in (".png", ".jpg", ".jpeg", ".webp") and fmt in ("jpeg", "png", "webp"):
        if (suffix == ".png" and fmt == "png") or (suffix in (".jpg", ".jpeg") and fmt == "jpeg") or (suffix == ".webp" and fmt == "webp"):
            out.write_bytes(data)
            return
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(data))
            if suffix == ".png":
                img.save(out, format="PNG")
            elif suffix == ".webp":
                img.save(out, format="WEBP")
            else:
                img.convert("RGB").save(out, format="JPEG", quality=92)
            return
        except Exception:
            pass
    out.write_bytes(data)


def procedural_fallback(prompt: str, out: Path, width: int, height: int, seed: int):
    """Deterministic abstract background for offline use (not an AI image)."""
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except Exception as exc:
        raise SystemExit(f"Pillow is required for procedural fallback: {exc}")
    rng = random.Random(f"{prompt}|{seed}")
    h = hashlib.sha256(f"{prompt}|{seed}".encode("utf-8")).hexdigest()
    base = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    # darken base for depth
    bg = tuple(max(8, int(c * 0.35)) for c in base)
    img = Image.new("RGB", (width, height), bg)
    d = ImageDraw.Draw(img, "RGBA")
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(bg[0] + (min(255, bg[0] + 60) - bg[0]) * t)
        g = int(bg[1] + (min(255, bg[1] + 60) - bg[1]) * t)
        b = int(bg[2] + (min(255, bg[2] + 70) - bg[2]) * t)
        d.line([(0, y), (width, y)], fill=(r, g, b, 255))
    # soft blobs
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    palette = [base, (min(255, base[0] + 80), base[1], base[2]), (base[0], min(255, base[1] + 90), min(255, base[2] + 80))]
    for i in range(4):
        c = palette[i % len(palette)]
        rr = rng.randint(int(min(width, height) * 0.25), int(min(width, height) * 0.7))
        cx = rng.randint(-rr // 2, width + rr // 2)
        cy = rng.randint(-rr // 2, height + rr // 2)
        gd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(*c, rng.randint(60, 120)))
    glow = glow.filter(ImageFilter.GaussianBlur(max(8, min(width, height) // 14)))
    img = Image.alpha_composite(img.convert("RGBA"), glow)
    d = ImageDraw.Draw(img, "RGBA")
    # thin geometric accents
    for i in range(5):
        c = (*palette[i % len(palette)], rng.randint(40, 90))
        x0 = rng.randint(0, width)
        y0 = rng.randint(0, height)
        x1 = x0 + rng.randint(width // 5, width)
        y1 = y0 + rng.randint(-height // 4, height // 4)
        d.line([(x0, y0), (x1, y1)], fill=c, width=rng.choice([1, 1, 2]))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(out, format="PNG" if out.suffix.lower() == ".png" else "JPEG", quality=92)


def list_models(timeout: int):
    req = urllib.request.Request(LEGACY_MODELS_URL, headers={"User-Agent": "PorodoxPreza/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        print(json.dumps({"models": json.loads(r.read().decode("utf-8")), "url": LEGACY_MODELS_URL}, ensure_ascii=False, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Generate a Porodox Preza slide image (Pollinations free API + offline fallback)")
    parser.add_argument("--prompt", help="Text prompt describing the image")
    parser.add_argument("-o", "--out", help="Output image path (default: assets/generated/image.png)")
    parser.add_argument("--aspect", default="16:9", choices=sorted(ASPECTS))
    parser.add_argument("--width", type=int, default=None)
    parser.add_argument("--height", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None, help="Seed for reproducibility (default random)")
    parser.add_argument("--model", default=None, help="Model: sana for keyless free API, or a gen.pollinations.ai model with a key")
    parser.add_argument("--style", default="abstract", choices=sorted(STYLE_SUFFIX))
    parser.add_argument("--api-key", default=None, help="Optional Pollinations API key (or env POLLINATIONS_API_KEY)")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--wait", action="store_true", help="Wait and retry when rate-limited (402/429)")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing output file")
    parser.add_argument("--fallback", action="store_true", help="Use offline procedural abstract background instead of the network")
    parser.add_argument("--fallback-on-error", action="store_true", help="If network generation fails, draw a procedural background")
    parser.add_argument("--list-models", action="store_true", help="Print keyless free API models and exit")
    parser.add_argument("--dry-run", action="store_true", help="Print the request URL without downloading")
    args = parser.parse_args(argv)

    if args.list_models:
        list_models(args.timeout)
        return 0
    if not args.prompt and not args.fallback:
        parser.error("--prompt is required (or use --fallback / --list-models)")

    out = Path(args.out or "assets/generated/image.png").resolve()
    seed = args.seed if args.seed is not None else random.randint(1, 2**31 - 1)
    width, height = dimensions(args)
    prompt = build_prompt(args.prompt or "abstract geometric background", args.style)

    if out.exists() and not args.force:
        print(json.dumps({"ok": True, "cached": True, "output": str(out), "message": "File exists; use --force to regenerate"}, ensure_ascii=False, indent=2))
        return 0

    def do_fallback(reason: str | None = None):
        procedural_fallback(prompt, out, width, height, seed)
        meta = {
            "ok": True,
            "output": str(out),
            "provider": "procedural-fallback",
            "model": "procedural",
            "prompt": prompt,
            "seed": seed,
            "width": width,
            "height": height,
            "watermark": False,
            "note": "Offline abstract background; not an AI-generated image",
            "fallback_reason": reason,
        }
        Path(str(out) + ".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(meta, ensure_ascii=False, indent=2))
        return 0

    if args.fallback:
        return do_fallback("requested")

    url, headers, model, provider = build_request(args, prompt, width, height, seed)
    if args.dry_run:
        print(json.dumps({"url": url, "provider": provider, "model": model, "width": width, "height": height, "seed": seed,
                          "prompt": prompt, "headers": {k: ("Bearer ***" if k == "Authorization" else v) for k, v in headers.items()}},
                         ensure_ascii=False, indent=2))
        return 0
    try:
        data, fmt, ctype = download(url, headers, args.timeout, args.retries, args.wait)
        save_image(data, fmt, out)
    except Exception as exc:
        if args.fallback_on_error:
            return do_fallback(str(exc))
        print(json.dumps({"ok": False, "output": None, "provider": provider, "model": model, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 3

    meta = {
        "ok": True,
        "output": str(out),
        "provider": provider,
        "model": model,
        "prompt": prompt,
        "seed": seed,
        "requested_width": width,
        "requested_height": height,
        "format": fmt,
        "content_type": ctype,
        "bytes": len(data),
        "watermark": provider == "pollinations-free-classic",
        "note": "Free Pollinations Classic adds a small 'pollinations.ai' wordmark and limits to ~1 new image / 45 s / IP, 768 px max side."
                if provider == "pollinations-free-classic" else "",
    }
    try:
        from PIL import Image
        with Image.open(out) as im:
            meta["actual_width"], meta["actual_height"] = im.size
    except Exception:
        pass
    Path(str(out) + ".json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
