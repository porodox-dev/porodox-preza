# Porodox Preza

A DeepSeek Harness (DSH) skill bundle for creating visually strong, natively editable presentations (`.pptx`) and standalone HTML decks from a brief or source documents.

## Features

- 14 slide types and 10 curated themes.
- Native editable PPTX with text, tables, charts, speaker notes and 16:9 / 4:3 canvases.
- Standalone HTML deck template with keyboard/click navigation, speaker notes and print-to-PDF.
- Per-slide image generation via Pollinations Free API Classic (no key required; model `sana`, up to 768 px, about one new image per 45 s per IP, small provider watermark) with an offline procedural fallback.
- Validator (`--require-images` verifies every slide has an image) and PPTX render/QA workflow.
- Portable Python core: `build_pptx.py`, `generate_image.py`, `generate_slide_images.py`, `validate_pptx.py`, `install_skill.py`, `package_skill.py`, `check_setup.py`.

## Install in DSH

```sh
dsh plugin --profile web add github:porodox-dev/porodox-preza
```

Alternatively use the HTTPS URL:

```sh
dsh plugin --profile web add https://github.com/porodox-dev/porodox-preza
```

Or add the local directory / repository in DSH **Plugins** (`Add plugin`). After installation the skill appears in the skill catalog as `porodox-preza`.

The bundle registers a filesystem skill provider that points at `skills/porodox-preza`; it does not replace default skill roots.

## Requirements

The skill scripts require Python 3.10+ with `python-pptx` and `Pillow`:

```bash
python -m pip install -r skills/porodox-preza/requirements.txt
```

In DSH the bundled Python runtime already includes these packages.

## Usage

After the skill is loaded, ask the agent for a presentation, or use the skill instructions directly:

```bash
python skills/porodox-preza/scripts/generate_slide_images.py outline.json --wait --retries 2
python skills/porodox-preza/scripts/build_pptx.py outline.json -o deck.pptx --theme midnight
python skills/porodox-preza/scripts/validate_pptx.py deck.pptx --expect-slides 15 --require-images
```

See `skills/porodox-preza/SKILL.md`, `references/`, and `examples/`.

## Privacy and limitations

- Image prompts are sent to the external Pollinations service; do not send confidential data. Use `--fallback` or your own local images for closed environments.
- The free API adds a small `pollinations.ai` watermark in the bottom-right corner. The PPTX builder keeps this area clear of page numbers on image backgrounds.
- `office_render` / `office_convert` are optional DSH tools; in other environments use PowerPoint or LibreOffice for visual checks and PDF export.

## License

MIT
