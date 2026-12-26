# Porodox Preza (DSH skill)

Локальный навык DeepSeek Harness для создания красочных редактируемых презентаций в PPTX и standalone HTML.

## Что внутри

```
porodox-preza/
├── SKILL.md                      # основной файл навыка и маршрутизация
├── themes.json                   # 10 тем: палитры, шрифты, цвета диаграмм
├── requirements.txt              # зависимости python-pptx, Pillow
├── VERSION / CHANGELOG.md        # версия и история изменений
├── install.ps1 / install.sh      # обёртки установки
├── README.md
├── assets/
│   └── template.html             # standalone HTML-колода (навигация, заметки, печать)
├── examples/
│   ├── demo-outline.json         # пример на все 14 типов слайдов
│   ├── demo.pptx                 # собранная демо-колода
│   └── assets/demo-visual.png
├── references/
│   ├── design-system.md          # цвет, типографика, сетка, визуальные приёмы
│   ├── layouts.md                # схема outline.json и 14 типов слайдов
│   ├── workflows.md              # питч, отчёт, обучение, защита, redesign, fast
│   ├── qa-checklist.md           # чек-лист качества
│   ├── html-deck.md              # разметка HTML-колоды
│   ├── image-generation.md       # Pollinations: промпты, лимиты, фолбэк
│   └── portability.md            # тиражирование, установка в другие среды
└── scripts/
    ├── build_pptx.py             # outline.json → PPTX
    ├── validate_pptx.py          # валидатор PPTX (--require-images)
    ├── generate_image.py         # генерация изображений (Pollinations + fallback)
    ├── generate_slide_images.py  # по одному изображению на каждый слайд
    ├── check_setup.py            # проверка окружения и зависимостей
    ├── install_skill.py          # установка в DSH-скиллы (без жёстких путей)
    └── package_skill.py          # сборка zip/tar.gz для раздачи
```

## Установка и тиражирование

```bash
python scripts/check_setup.py      # проверить Python 3.10+, python-pptx, Pillow, themes
python scripts/install_skill.py    # установить в ~/.dsh/skills/porodox-preza (или $DSH_HOME/skills)
python scripts/package_skill.py    # собрать zip/tar.gz для раздачи (../porodox-preza-dist/)
```

- `--target <dir>` — установить в проект (`<project>/.dsh/skills/porodox-preza`), во временный профиль или на другую машину.
- `--force` у `install_skill.py` — переустановить с очисткой каталога.
- `install.ps1` и `install.sh` — обёртки для Windows/Linux/macOS.
- Подробности о переносимости, других агентских средах и брендировании — `references/portability.md`.
- Ядро (PPTX, изображения, валидатор) не зависит от DSH; `office_render`/`office_convert` — опциональные ускорители проверки и PDF-экспорта.

Если ставите вручную — скопируйте папку целиком в `~/.dsh/skills/porodox-preza` (Windows: `%USERPROFILE%\.dsh\skills\porodox-preza`). Провайдер `dsh-skill-filesystem` подхватывает новый `SKILL.md` без перезапуска.

## Использование

```bash
# одна картинка (бесплатно, без ключа; ~1 кадр / 45 с, до 768 px, водяной знак)
python scripts/generate_image.py --prompt "abstract navy and teal technology background, soft glow, empty space on the left, no text" -o assets/generated/hero.jpg --aspect 16:9 --style abstract

# по одному изображению на каждый слайд (обновляет outline.json)
python scripts/generate_slide_images.py outline.json --wait --retries 2

python scripts/build_pptx.py outline.json -o deck.pptx --theme midnight
python scripts/validate_pptx.py deck.pptx --expect-slides 10 --require-images
```

- `--list-themes` — список тем.
- Тема: `outline.theme`, `--theme` или `outline.theme_overrides`.
- `generate_image.py`: Pollinations Free API Classic (модель `sana`, без ключа) + офлайн-фолбэк `--fallback`; опционально `POLLINATIONS_API_KEY` для `gen.pollinations.ai`. Подробности — `references/image-generation.md`.
- По умолчанию каждая страница получает сгенерированную картинку (основной визуал или фон с затемнением); валидатор `--require-images` это проверяет.
- `generate_slide_images.py`: генерирует по изображению на каждый слайд и прописывает `image` в outline; на не-`image` слайдах оно становится фоном с затемнением (`image_scrim`). Для быстрой проверки пайплайна — `--fallback` (процедурные фоны, не AI).
- Шрифт/библиотеки: `python-pptx`, `Pillow` (в DSH уже есть в bundled Python).
- Для рендера и PDF: `office_render` / `office_convert`.

## Требования

- Python 3.10+ и `python-pptx` (опционально `Pillow` для проверки изображений).
- В окружении DSH используйте Python из `load_workspace_dependencies()`.
