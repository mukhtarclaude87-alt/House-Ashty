#!/usr/bin/env python3
"""Сборка модели: исходник model/dom-v-ashty.html + правки аудита tools/model_fixes.py
+ слой графики tools/visual-upgrade.js + машины tools/cars-upgrade.js (сетки tools/assets/cars.json)
→ model/dom-v-ashty-v2.html (один файл, работает без интернета)."""
import pathlib

import model_fixes

root = pathlib.Path(__file__).resolve().parent.parent
src = (root / "model/dom-v-ashty.html").read_text(encoding="utf-8")
src = model_fixes.apply(src)
layer = (root / "tools/visual-upgrade.js").read_text(encoding="utf-8")
cars = (root / "tools/cars-upgrade.js").read_text(encoding="utf-8")
cars = cars.replace("__CARS_JSON__", (root / "tools/assets/cars.json").read_text(encoding="utf-8"))
assert "</script" not in (layer + cars).lower()
block = "\n<script>\n" + layer + "</script>\n<script>\n" + cars + "</script>\n"
i = src.lower().rfind("</script>") + len("</script>")
out = src[:i] + block + src[i:]
dst = root / "model/dom-v-ashty-v2.html"
dst.write_text(out, encoding="utf-8")
print(f"правок: {len(model_fixes.FIXES)}")
print(dst.relative_to(root), f"{len(out.encode())/1e6:.2f} МБ")
