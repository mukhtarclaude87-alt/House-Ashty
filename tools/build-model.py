#!/usr/bin/env python3
"""Сборка модели: исходник model/dom-v-ashty.html + правки аудита tools/model_fixes.py
+ слой графики tools/visual-upgrade.js + машины tools/cars-upgrade.js (сетки tools/assets/cars.json)
+ пересмотр конструкций tools/build_v3.py + режим «Стройка» tools/stages-upgrade.js (шаги tools/assets/stages.json)
→ model/dom-v-ashty-v2.html (один файл, работает без интернета)."""
import json
import pathlib

import build_v3
import model_fixes

root = pathlib.Path(__file__).resolve().parent.parent
src = (root / "model/dom-v-ashty.html").read_text(encoding="utf-8")
model_fixes.FIXES += build_v3.FIXES_BUILD  # пересмотр конструкций и инженерки
src = model_fixes.apply(src)
layer = (root / "tools/visual-upgrade.js").read_text(encoding="utf-8")
cars = (root / "tools/cars-upgrade.js").read_text(encoding="utf-8")
cars = cars.replace("__CARS_JSON__", (root / "tools/assets/cars.json").read_text(encoding="utf-8"))
assert "</script" not in (layer + cars).lower()
stages = (root / "tools/stages-upgrade.js").read_text(encoding="utf-8")  # режим «Стройка»
stages = stages.replace("__STAGES_JSON__", json.dumps(json.loads((root / "tools/assets/stages.json").read_text(encoding="utf-8")), ensure_ascii=False, separators=(",", ":")))
assert "</script" not in stages.lower()
block = "\n<script>\n" + layer + "</script>\n<script>\n" + cars + "</script>\n"
i = src.lower().rfind("</script>") + len("</script>")
out = src[:i] + block + "\n<script>\n" + stages + "</script>\n" + src[i:]
dst = root / "model/dom-v-ashty-v2.html"
dst.write_text(out, encoding="utf-8")
print(f"правок: {len(model_fixes.FIXES)}")
print(dst.relative_to(root), f"{len(out.encode())/1e6:.2f} МБ")
