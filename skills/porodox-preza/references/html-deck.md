# HTML-колода

Шаблон: `assets/template.html`. Скопируй его в рабочую папку как `deck.html`.

## Структура

```html
<body data-theme="midnight">
  <div class="progress"><div class="progress-bar"></div></div>
  <main class="viewport">
    <div class="stage" id="stage">
      <section class="slide active" data-layout="title">
        <header class="slide-head">
          <div class="kicker">Презентация</div>
          <h1 class="slide-title">Заголовок-вывод</h1>
        </header>
        <div class="slide-body"> … </div>
        <footer class="slide-foot"><span class="deck-name">Название</span><span class="page"></span></footer>
        <aside class="notes">Заметки докладчика</aside>
      </section>
      …
    </div>
  </main>
  <button class="nav-btn prev" aria-label="Назад">‹</button>
  <button class="nav-btn next" aria-label="Вперёд">›</button>
  <div class="notes-drawer" id="notesDrawer"></div>
</body>
```

- Базовый холст `1280 × 720`, масштабируется под окно (JS).
- Номер страницы подставляет JS в элемент `.page` по порядку слайдов.
- `data-theme` меняет CSS-переменные: `midnight`, `ivory`, `ocean`, `forest`, `sunset`, `editorial`, `berry`, `slate`, `sand`, `mono`.

## Типовые слайды

### Титул
```html
<section class="slide active layout-title">
  <div class="hero-glow"></div>
  <div class="hero-block">
    <div class="kicker">Презентация</div>
    <h1 class="hero-title">Главный тезис</h1>
    <p class="hero-sub">Пояснение одной строкой</p>
    <div class="hero-meta">И. Иванов · 2026</div>
  </div>
  <aside class="notes">…</aside>
</section>
```

### Тезисы
```html
<section class="slide layout-bullets">
  <header class="slide-head">
    <div class="kicker">Контекст</div>
    <h2 class="slide-title">Заголовок-вывод</h2>
  </header>
  <div class="slide-body">
    <p class="lead">Одна строка-лид</p>
    <ul class="bullets">
      <li>Пункт 1</li>
      <li>Пункт 2</li>
    </ul>
  </div>
  <footer class="slide-foot"><span class="deck-name">…</span><span class="page"></span></footer>
</section>
```

### Карточки
```html
<div class="cards cols-3">
  <article class="card"><div class="badge">01</div><h3>Причина</h3><p>Пояснение</p></article>
  <article class="card"><div class="badge">02</div><h3>Причина</h3><p>Пояснение</p></article>
  <article class="card"><div class="badge">03</div><h3>Причина</h3><p>Пояснение</p></article>
</div>
```

### Метрики
```html
<div class="metrics cols-3">
  <div class="metric"><div class="value">+24%</div><div class="label">Выручка</div><div class="note">год к году</div></div>
  …
</div>
```

### Две колонки / сравнение
```html
<div class="split-2">
  <article class="panel"><h3>Было</h3><ul class="bullets"><li>…</li></ul></article>
  <article class="panel accent"><h3>Стало</h3><ul class="bullets"><li>…</li></ul></article>
</div>
```

### Процесс
```html
<ol class="steps">
  <li><div class="step-num">01</div><h3>Шаг</h3><p>Описание</p></li>
  …
</ol>
```

### Цитата
```html
<div class="quote-wrap">
  <div class="quote-mark">“</div>
  <blockquote>Цитата</blockquote>
  <div class="quote-author">Автор · Должность</div>
</div>
```

### Изображение + текст
```html
<div class="media-split">
  <div class="media-copy"><h3>Подзаголовок</h3><ul class="bullets"><li>…</li></ul></div>
  <figure class="media-frame"><img src="assets/photo.jpg" alt=""><figcaption>Подпись</figcaption></figure>
</div>
```

### Таблица
```html
<table class="data-table">
  <thead><tr><th>Критерий</th><th>A</th></tr></thead>
  <tbody><tr><td>Скорость</td><td>Высокая</td></tr></tbody>
</table>
```

### Диаграмма
Без внешних библиотек: используй нативный `<svg>` (столбцы, линия, донут) или CSS-бары. Подпиши оси, единицы и источник; цвета — из CSS-переменных темы (`var(--accent)`, `var(--accent2)`…).

## Управление и печать

- `←`/`→`/`Space` — навигация; клик по левой/правой половине экрана — назад/вперёд.
- `F` — полный экран, `N` — панель заметок, `P` — печать/PDF.
- Печать: каждый `.slide` выводится на отдельной странице 1280×720 (landscape), цвета сохраняются (`print-color-adjust: exact`).
- Для просмотра в DSH можно открыть файл в браузере; для PDF — печать через `Ctrl+P` → «Сохранить как PDF».

## Свойства качества

- Никаких внешних шрифтов и CDN — только системные шрифты.
- Текст не выходит за пределы слайда: соблюдай лимиты из `design-system.md`.
- Один `.slide.active` на слайд; остальные скрыты.
- `alt` у изображений; `aria-label` у кнопок навигации.
