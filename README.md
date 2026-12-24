# Дом в Ашты

Проект дома в горах (Ашты, Дагестан): дом, баня, тех. блок и участок.

## Состав

- **`model/dom-v-ashty-v2.html` — рабочая 3D-модель** (открыть в браузере, интернет не нужен).
  - **«Стройка»** — 22 шага: что делать, чем, как проверить, где легко ошибиться; 8 узлов крупно.
  - **«Внутри»** — прогулка по дому, террасе и бане с мебелью; клик по предмету — размер и цена.
  - Фасад, планировка, план 2D, слои, каркас, инженерка; земляные работы; солнце, тени, времена года.
- `model/dom-v-ashty.html` — исходная модель владельца, не меняем.
- `docs/audit.md` — аудит: что исправлено и что решить владельцу; отчёты ролей — `docs/audit/`.
- **`interiors/index.html` — дизайн-проект**: «Тёплый аул»: рендеры, 22 этапа стройки, зима, чертежи, список покупок.
  Для печати: `interiors/dizayn-proekt.pdf`, A4 (сборка: `NODE_PATH=$(npm root -g) node tools/render/pdf.cjs`).
  Рядом `мебель.md` (подбор с ценами), `products.json`, `plans/` (SVG), `renders/`.
- `docs/konstrukcii-v3.md` — каркас, утепление, отопление холодного дома с телефона; что подтвердить у специалистов.
- `docs/plan-v3.md` — участок и дом по плану v3: координаты, уклоны, объёмы земли.
- `docs/genplan.md` и `docs/genplan.svg` — проверка логики участка: подъезд, тропы, зоны, вода, предложения.
- `schedule/stroika-vdvoem.md` — стройка вдвоём: этапы, сроки, веса, наём.

Сборка v2: исходник + правки (`tools/model_fixes.py`, `house_v3.py`, `build_v3.py`, `site_v3.py`) + слои
(`site-upgrade.js`, `visual-upgrade.js`, `cars-upgrade.js`, `interior-upgrade.js`, `stages-upgrade.js`).
Тексты этапов — `tools/assets/stages.json`. Мебель и свет «Внутри» считает Blender: `tools/render/bake.py --part house|bath`.

```bash
python3 tools/build-model.py && python3 tools/check-clearance.py
```

Вторая команда проверяет, что трубы и кабели не попадают в сваи дома, террасы, тех. блока и лестницы к бане и не идут над резервуаром.

## Навыки

В `.claude/skills/` (подключаются сами в сессиях Claude Code этого репозитория):

| Навык | Для чего |
|---|---|
| `ashty-norms` | Нормы РФ (СП, ПУЭ), местные условия, принятые решения, правила смет |
| `interior-design-master` | Интерьеры: 3D-сцена с прогулкой, реальная мебель с размерами и ссылками |
| `kasiopa-home-plans` | 2D-планы и сети: электрика и щит, вода, канализация, полив, солнце |

Плюс пакет Architecture & Built Environment Academy (подключён в аккаунте Claude).

## Генератор картинок

1. **Кадры из модели** (без ключей и интернета):
   ```bash
   node tools/render-views.cjs --views house,road,stream,bath --seasons summer,winter --times 9:00,17:30
   ```
   Ракурсы: house, site, road, stream, bath, parking, bbq, top. Режимы `--mode`: facade, plan, layers, frame, eng.
   Готовые кадры — в `renders/`.
2. **Фотореализм без ключей** (Blender Cycles, трассировка света; геометрия дома — из модели v2):
   ```bash
   python3 -m venv /tmp/bl && /tmp/bl/bin/pip install bpy
   node tools/render/export-scene.cjs /tmp/scene
   /tmp/bl/bin/python tools/render/interior.py --exp /tmp/scene --var C --views living,kitchen --q final --out interiors/renders
   python3 tools/render/album.py
   ```
   Ещё есть `bath.py` (баня), `exterior.py` (фасад, терраса, двор, аллея), `steps.cjs` (кадры этапов из модели). Варианты отделки — `variants.py`, мебель — `furniture.py`.
   Кадр 1440×810 на 4 ядрах — несколько минут; черновик — `--q quick`.
3. **Другой путь** (Google Gemini, нужен ключ `GEMINI_API_KEY`; ещё не проверен в работе): кадр из модели перерисовывается
   в фото, геометрия сохраняется.
   ```bash
   NODE_USE_ENV_PROXY=1 node tools/photoreal.mjs renders/facade-house-summer-1130.png --variants 2
   node tools/photoreal.mjs --text "интерьер кухни-гостиной: дуб, камин, окна на реку"
   ```

## Сводка

| Здание | Размер | Полезная площадь |
|---|---|---|
| Дом, 1 этаж, потолки 2,6 м | 6 × 13,2 м | ≈ 67,8 м² |
| Баня с чаном | 6 × 4 м | ≈ 18,4 м² |
| Тех. блок у двора + дровник | 3,0 × 2,4 м | ≈ 6,2 м² |

Дом: кухня-гостиная 36,4 · тамбур 5,3 · туалет 1,8 · душевая-постирочная 2,8 ·
спальня родителей 10,8 · детская на 4 места 10,8 (м²).

Конструкция: винтовые сваи, стальной каркас с сейсмическими связями,
двускатная кровля 25° с солнечными панелями, терраса из лиственницы.

## Дальше

- [ ] Смета (все работы и материалы)
- [ ] Решения владельца из `docs/audit.md`, раздел 1
- [x] Черновой график строительства (`schedule/`)
- [x] Интерьеры: «Тёплый аул», мебель и свет в 3D-модели
- [ ] Рабочие чертежи и узлы
