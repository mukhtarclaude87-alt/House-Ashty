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

# Один файл для отправки: те же страницы, картинки вшиты внутрь (в git не хранится)
import base64
uri = lambda f: f"data:image/{'svg+xml' if f.endswith('.svg') else 'jpeg'};base64," + base64.b64encode((d / f).read_bytes()).decode()
one = s.replace('src="${s}"', 'src="${IMG[s]}"').replace("<script>{", "<script>const IMG=" + js({f: uri(f) for f in have}) + "</script>\n<script>{", 1)
for f in ("renders/A-out-evening.jpg", "genplan.svg"): one = one.replace(f'src="{f}"', f'src="{uri(f)}"')
assert one.count("IMG") >= 2 and 'src="renders' not in one
(d / "dizayn-proekt.html").write_text(one, encoding="utf-8"); print("interiors/dizayn-proekt.html", len(one) >> 20, "МБ")
