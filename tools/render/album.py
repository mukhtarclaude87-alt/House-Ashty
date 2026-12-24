"""Сборка альбома: python3 tools/render/album.py → interiors/index.html"""
import json, pathlib
root = pathlib.Path(__file__).resolve().parents[2]; d = root / "interiors"
(d / "genplan.svg").write_text((root / "docs/genplan.svg").read_text(encoding="utf-8").replace("Дом в Ашты — проверка генплана", "Проверка генплана"), encoding="utf-8")
order = {}; P = json.loads((d / "products.json").read_text(encoding="utf-8"))
for p in P: order.setdefault(p["room"], len(order))
P = [dict(v=p["variant"], r=p["room"], o=p["role"], n=p["name"], w=p["w"], d=p["d"], h=p["h"], c=p["price_rub"], u=p["url"]) for p in sorted(P, key=lambda p: order[p["room"]])]
have = sorted(str(f.relative_to(d)) for f in [*d.glob("renders/*.jpg"), *d.glob("plans/*.svg")])
js = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
s = (pathlib.Path(__file__).parent / "album.html").read_text(encoding="utf-8").replace("__HAVE__", js(have)).replace("__PRODUCTS__", js(P))
(d / "index.html").write_text(s, encoding="utf-8"); print("interiors/index.html", len(s) // 1024, "КБ; картинок", len(have))
