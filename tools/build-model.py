#!/usr/bin/env python3
"""Сборка модели: исходник model/dom-v-ashty.html + правки аудита tools/model_fixes.py
+ участок по плану v3 tools/site_v3.py и tools/site-upgrade.js
+ слой графики tools/visual-upgrade.js + интерьер и режим «Внутри» tools/interior-upgrade.js + машины tools/cars-upgrade.js (сетки tools/assets/cars.json)
+ пересмотр конструкций tools/build_v3.py + режим «Стройка» tools/stages-upgrade.js (шаги tools/assets/stages.json)
→ model/dom-v-ashty-v2.html (один файл, работает без интернета)."""
import json
import pathlib

import build_v3
import house_v3
import item_info
import model_fixes
import site_v3

root = pathlib.Path(__file__).resolve().parent.parent
read = lambda p: (root / p).read_text(encoding="utf-8")
src = read("model/dom-v-ashty.html")
model_fixes.FIXES += house_v3.FIXES_HOUSE + build_v3.FIXES_BUILD   # планировка v3; пересмотр конструкций и инженерки
src = model_fixes.apply(src)
src = site_v3.apply(src)
cars = read("tools/cars-upgrade.js").replace("__CARS_JSON__", read("tools/assets/cars.json"))
inside = read("tools/interior-upgrade.js").replace("__ITEM_INFO__", json.dumps(item_info.info(), ensure_ascii=False))
for part in ("house", "bath"):
    inside = inside.replace(f"__INTERIOR_{part.upper()}__", read(f"tools/assets/interior-{part}.json"))
stages = read("tools/stages-upgrade.js").replace("__STAGES_JSON__", json.dumps(json.loads(read("tools/assets/stages.json")), ensure_ascii=False, separators=(",", ":")))
# порядок важен: каждый слой опирается на предыдущие
layers = [read("tools/site-upgrade.js"), read("tools/visual-upgrade.js"), cars, inside, stages]
assert not any("</script" in x.lower() for x in layers)
block = "".join("\n<script>\n" + x + "</script>" for x in layers) + "\n"
i = src.lower().rfind("</script>") + len("</script>")
out = src[:i] + block + src[i:]
dst = root / "model/dom-v-ashty-v2.html"
dst.write_text(out, encoding="utf-8")
print(f"правок: {len(model_fixes.FIXES)} + участок {len(site_v3.FIXES_SITE)}")
print(dst.relative_to(root), f"{len(out.encode())/1e6:.2f} МБ")
