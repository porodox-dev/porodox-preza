# Генерация изображений (Porodox Preza)

## Бесплатный генератор по умолчанию: Pollinations Free API Classic

Проверено в этом окружении 2026-12-26: сервис отвечает и отдаёт JPEG без ключа.

| Параметр | Значение |
|---|---|
| Endpoint | `GET https://image.pollinations.ai/prompt/<prompt>?width=…&height=…&seed=…&model=sana` |
| Ключ/аккаунт | **не нужны** |
| Модель | `sana` (единственная в keyless-списке) |
| Предел размера | 768 px по длинной стороне |
| Лимит | ~1 новый кадр за 45 с с IP; повторные/закешированные URL отдают кадр сразу |
| Водяной знак | небольшой `pollinations.ai` в углу (бесплатный классический API убирать не даёт; параметр `nologo` игнорируется) |
| Платёж/токен | не требуется |
| Официальные доки | [gen.pollinations.dev/docs](https://gen.pollinations.dev/docs/tag/quick-start) (новый `gen.pollinations.ai` требует API-ключ) |

Документация и сторонние проверки подтверждают: классический хост `image.pollinations.ai` славно работает без ключа в бесплатном режиме, а новый `gen.pollinations.ai` без ключа отдаёт только закешированные изображения. Скрипт поддерживает оба: если задать `POLLINATIONS_API_KEY`, он пойдёт на `gen.pollinations.ai`; без ключа — на классический бесплатный.

## Команды

```bash
# Сгенерировать иллюстрацию 16:9 (по умолчанию модель sana, стиль abstract)
python scripts/generate_image.py \
  --prompt "abstract geometric composition of a modern data platform, deep navy and teal, soft glow, no text" \
  -o assets/generated/hero.jpg --aspect 16:9 --style abstract --seed 42

# Список моделей бесплатного API
python scripts/generate_image.py --list-models

# Офлайн-фолбэк: процедурный абстрактный фон (без сети)
python scripts/generate_image.py \
  --prompt "navy teal glow" -o assets/generated/fallback.png --aspect 16:9 --fallback

# Если сеть недоступна/лимит — сгенерировать фолбэк автоматически
python scripts/generate_image.py --prompt "..." -o img.jpg --fallback-on-error

# Посмотреть URL без скачивания
python scripts/generate_image.py --prompt "..." -o img.jpg --dry-run
```

Флаги: `--aspect 16:9|4:3|3:2|1:1|3:4|2:3|9:16|21:9`, `--width/--height` (приводятся к 768 по длинной стороне), `--seed` (для воспроизводимости), `--style photo|illustration|3d|editorial|abstract|none`, `--model`, `--force`, `--wait` (ждать `Retry-After` на 402/429), `--retries N`.

Скрипт пишет JSON-результат в stdout и метаданные рядом: `<image>.json` (провайдер, модель, промпт, seed, размеры, водяной знак, примечание).

## Как встроить изображение в колоду

1. Сгенерируй файл в `assets/generated/<name>.jpg` рядом с `outline.json`.
2. Добавь слайд `image` (см. `layouts.md`):
   ```json
   {
     "type": "image",
     "kicker": "Визуал",
     "title": "Заголовок-вывод",
     "image": "assets/generated/hero.jpg",
     "layout": "background",
     "subtitle": "Подзаголовок",
     "caption": "Иллюстрация сгенерирована Pollinations (Sana)",
     "notes": "…"
   }
   ```
   Либо `layout: "right"|"left"|"full"` с `bullets` — см. `layouts.md`.
3. Прогони `build_pptx.py` и проверь рендером `office_render`: картинка не должна перекрывать текст; для `background` сборщик сам добавляет затемнение под текст.
4. В подписи укажи, что это сгенерированное изображение (и провайдера/модель), если не сказано иное.

## По одному изображению на каждый слайд

В Porodox Preza по умолчанию **каждая страница должна иметь сгенерированную картинку**: для `type: image` это основной визуал, для остальных типов — фоновое изображение с затемнением.

```bash
# Сгенерировать картинку для каждого слайда и прописать image в outline.json
python scripts/generate_slide_images.py outline.json --wait --retries 2

# Быстрая офлайн-проверка пайплайна (процедурные фоны, не AI)
python scripts/generate_slide_images.py outline.json --fallback

# Перегенерировать всё заново
python scripts/generate_slide_images.py outline.json --force --wait
```

Как это работает:

- Скрипт проходит по слайдам, строит промпт из `visual_prompt` (если задан) или из `kicker`/`title`/`subtitle`/типа слайда, вызывает `generate_image.py`, сохраняет файл `assets/generated/slide-XX.jpg` и прописывает `image` в слайд.
- Если у слайда уже есть существующий локальный `image` и не задан `--force`, он пропускается (можно использовать свои картинки).
- Для фона на не-`image` слайдах сборщик добавляет затемнение темы: `image_scrim` (0–100). По умолчанию 62 для тёмных тем и 78 для светлых — при необходимости текста поверх фона увеличьте значение или выберите более спокойный `visual_prompt` с `low contrast` / `empty center`.
- Ограничение бесплатного API: ~1 новый кадр / 45 с на IP. Для 10–15 слайдов это 7–12 минут: запускайте скрипт в фоне или с `--wait`, не параллельте. Кешированные запросы с тем же промптом/seed могут вернуться сразу.
- После генерации проверьте рендер и прогоните `validate_pptx.py ... --require-images` — валидатор ошибётся, если на каком-то слайде нет изображения.
- Не отправляйте в промпты конфиденциальные данные; подписывайте AI-изображения в `caption`/заметках.

## Промпты: формула и стили

Формула: **сюжет + контекст + композиция + свет/палитра + стиль + ограничения**.

Примеры:

- Фон для титула: `"abstract premium technology background, deep navy #0B1020 and teal accents, soft glowing rings, generous empty space on the left, no text, no logos, minimal, 16:9"`, стиль `abstract`.
- Иллюстрация процесса: `"isometric illustration of a clean modern workflow: research, outline, build, review, four connected stages, flat vector style, consistent palette, no text"`, стиль `illustration`.
- Редакционное фото: `"editorial photo of a bright minimalist office desk with laptop and notebook, soft morning light, muted warm palette, shallow depth of field, no people, no text"`, стиль `photo`.

Правила:

- Пиши **по-английски** — модель лучше понимает англоязычные промпты; в колоде подписи остаются на языке запроса.
- Явно указывай `no text, no letters, no logos, no watermark` — хотя бесплатный Pollinations всё равно добавит свой маленький знак в углу.
- Не проси реальных людей, бренды, логотипы, знаменитостей или копии чужих работ.
- Для `background` оставляй в композиции место под заголовок (например `generous empty space on the left/top`).
- У бесплатного Pollinations водяной знак стоит в правом нижнем углу. Учитывай это: на `background`-слайде он может наложиться на номер страницы/футер. Не размещай там важный текст/подписи (или выбери `layout: right/full` и добавь подпись «Иллюстрация сгенерирована Pollinations (Sana)»). Не пытайся удалять/замазывать водяной знак.
- Не полагайся на изображение для фактических данных/чисел/таблиц/графиков — их делай нативными элементами PPTX.
- Проверяй результат глазами (`read_image` или рендер слайда) и перегенерируй при артефактах.

## Лимиты и стратегия

- Бесплатный классический API: примерно **1 новый кадр в 45 секунд на IP**. Планируй 2–4 изображения на колоду; повторный запуск с тем же промптом/seed может попасть в кеш.
- При 402/429 скрипт вернёт JSON с `retry_after_seconds`; можно повторить позже или запустить с `--wait`.
- Бесплатный лимит общий на IP — не запускай параллельные генерации.
- Для серии фонов можно использовать `--fallback` (процедурные градиенты Pillow) — они офлайн, без водяного знака и лимитов, но это не AI-иллюстрации; подписывай как абстрактный фон.

## Приватность и права

- Промпты уходят на внешний сервис. **Не отправляй** в них конфиденциальные данные, персональную информацию, внутренние документы, ключи/токены.
- Условия использования сервиса могут меняться — проверяй актуальные на [pollinations.ai](https://pollinations.ai) перед коммерческим использованием.
- Указывай в подписи/заметках, что изображение сгенерировано ИИ и каким сервисом.
- Для строгих брендовых/юридических требований используй собственные изображения пользователя или локальный генератор (при наличии).

## Альтернативы

- **Локальный Stable Diffusion / ComfyUI / Flux** (подходит без сети и без водяных знаков, если есть GPU и модель).
- **gen.pollinations.ai** с бесплатным API-ключом — больше моделей, лимиты выше (script: `POLLINATIONS_API_KEY=pk_…`).
- **Пользовательские изображения** — всегда приоритетны, если это реальные фото/продукты/скриншоты.
