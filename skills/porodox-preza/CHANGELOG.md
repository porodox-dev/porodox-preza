# Changelog — Porodox Preza

## 1.1.0

- Навык переименован в `porodox-preza` (папка, `name` в `SKILL.md`, пути установки, архивы). Имя в DSH допускает только kebab-case: `^[a-z0-9]+(?:-[a-z0-9]+)*$`, точка недопустима.
- Обновлены все внутренние ссылки, шаблоны, примеры и CLI-сообщения.

## 1.0.0

- Генератор PPTX из `outline.json` (`scripts/build_pptx.py`): 14 типов слайдов, 10 тем, нативные таблицы/диаграммы, заметки докладчика, 16:9 и 4:3.
- Генерация изображений (`scripts/generate_image.py`): бесплатный Pollinations Free API Classic (модель `sana`, без ключа) + офлайн-фолбэк на Pillow.
- По одному изображению на каждый слайд (`scripts/generate_slide_images.py`): фоны с затемнением (`image_scrim`) для всех типов слайдов или основной визуал для `type: "image"`.
- Валидатор (`scripts/validate_pptx.py`) с `--require-images`.
- Инструменты тиражирования: `install_skill.py`, `package_skill.py`, `check_setup.py`, `requirements.txt`.
