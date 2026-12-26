# Тиражирование и переносимость Porodox Preza

## Принципы

- **Без жёстких путей.** Скрипты находят свои ресурсы через `Path(__file__).resolve().parent`, а темы — рядом с `scripts/`; входные картинки — относительно `outline.json`.
- **Без DSH-зависимостей в ядре.** Генератор PPTX, генератор изображений, валидатор и инсталлятор используют только Python 3.10+ и пакеты `python-pptx`, `Pillow`.
- **Опциональные возможности DSH.** `office_render` / `office_convert` / `load_workspace_dependencies` улучшают проверку и PDF-экспорт, но не требуются для сборки `.pptx`. Если их нет — используйте PowerPoint/LibreOffice для открытия/рендера или пропустите визуальный рендер и честно укажите это в ответе.
- **Кроссплатформенность.** Скрипты на Windows и Linux/macOS.

## Установка в DSH

```bash
# из распакованного архива / папки навыка
python scripts/install_skill.py
# или
./install.sh            # Linux/macOS
.\install.ps1           # Windows PowerShell
```

По умолчанию навык копируется в `$DSH_HOME/skills/porodox-preza` или `~/.dsh/skills/porodox-preza`. Указать другое место:

```bash
python scripts/install_skill.py --target "D:/my-project/.dsh/skills/porodox-preza"
```

DSH-провайдер `dsh-skill-filesystem` сканирует `~/.dsh/skills`, `<project>/.dsh/skills`, `<project>/.agents/skills` и подхватывает новый `SKILL.md` без перезапуска.

## Упаковка для раздачи

```bash
python scripts/package_skill.py
```

Создаёт `../porodox-preza-dist/porodox-preza-<version>.zip` и `.tar.gz`. Внутри — папка `porodox-preza/` со всем содержимым (без `__pycache__`, `.git`, `dist`). Версия берётся из `VERSION`.

## Использование в других агентских средах

Skill — это папка с `SKILL.md` и `references/`. Его можно положить в каталог навыков любого агента (Claude Code, Codex, OpenCode, Cursor и т.п.) или подключить к любому LLM-агенту, который умеет вызывать shell и читать файлы. Инструкции в `SKILL.md` описывают процесс; скрипты — детерминированную механику. Там, где нет инструментов DSH (`skill`, `office_render`), агент может запускать `python scripts/...` через свой shell и загружать `SKILL.md` как обычный файл.

## Зависимости и проверка

```bash
python -m pip install -r requirements.txt
python scripts/check_setup.py
```

`check_setup.py` вернёт JSON: версию Python, наличие `python-pptx`/`Pillow`, валидность `themes.json` и состав файлов.

## Подготовка к тиражу под компанию

1. **Бренд**: добавьте тему в `themes.json` или передавайте бренд-цвета через `outline.theme_overrides` (`bg`, `card`, `text`, `accent`, `accent2`, `accent3`, `line`). Шрифты — в `heading_font`/`body_font`.
2. **Сценарии**: свои каркасы и правила положите в `references/workflows.md`; общие правила — в `SKILL.md`.
3. **Визуальный стиль**: поменяйте `visual_prompt` в `outline.json` (английский промпт для картинок) и `image_scrim` (0–100, затемнение фона; по умолчанию 62 для тёмных тем и 78 для светлых).
4. **Изображения**: по умолчанию Pollinations Free API Classic (без ключа, лимит ~1 кадр / 45 с на IP, водяной знак). Если есть `POLLINATIONS_API_KEY`, скрипт уходит на `gen.pollinations.ai` с большим выбором моделей; ключ держите в переменной окружения, не в файлах навыка.
5. **Конфиденциальность**: промпты изображений уходят на внешний сервис — не отправляйте в них персональные данные, исходники и ключи. Для закрытого контура используйте `--fallback` (офлайн-процедурные фоны) или собственные изображения (`image` в слайде) / локальный генератор.
6. **Язык**: `SKILL.md` написан по-русски; `description` в frontmatter двуязычный, поэтому навык находится и англоязычными запросами. Для других языков переведите `SKILL.md` и описания в `references/`.

## Обновление версии

1. Измените файлы навыка.
2. Обновите `VERSION` и `CHANGELOG.md`.
3. Соберите архив: `python scripts/package_skill.py`.
4. Установите на нужные машины: `python scripts/install_skill.py` (или скопируйте папку `porodox-preza` в `~/.dsh/skills/`).
