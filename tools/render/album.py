"""Сборка альбома: python3 tools/render/album.py → interiors/index.html"""
import base64, json, pathlib
root = pathlib.Path(__file__).resolve().parents[2]; d = root / "interiors"
for f in ("plan-uchastka.svg", "plan-doma.svg"): (d / f).write_text((root / "docs" / f).read_text(encoding="utf-8"), encoding="utf-8")
P = [p for p in json.loads((d / "products.json").read_text(encoding="utf-8")) if "C" in p["variant"]]; order = {}
for p in P: order.setdefault(p["room"], len(order))
P = [dict(r=p["room"], o=p["role"], n=p["name"], w=p["w"], d=p["d"], h=p["h"], c=p["price_rub"], u=p["url"]) for p in sorted(P, key=lambda p: order[p["room"]])]
S = json.loads((root / "tools/assets/stages.json").read_text(encoding="utf-8"))   # те же этапы, что в режиме «Стройка» 3D-модели
S = dict(etapy=[{k: v for k, v in e.items() if k not in ("kam", "grafik", "vid")} for e in S["etapy"]], uzly={k: dict(imya=u["imya"], podpisi=[x[0] for x in u["podpisi"]]) for k, u in S["uzly"].items()})
have = sorted(str(f.relative_to(d)) for f in [*d.glob("renders/*.jpg"), *d.glob("renders/steps/*.jpg"), *d.glob("plans/*.svg"), *d.glob("plan-*.svg")])
js = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
s = (pathlib.Path(__file__).parent / "album.html").read_text(encoding="utf-8").replace("__HAVE__", js(have)).replace("__PRODUCTS__", js(P)).replace("__STAGES__", js(S)).replace("__DIY__", js(json.loads((root / "tools/assets/svoimi.json").read_text(encoding="utf-8"))))
(d / "index.html").write_text(s, encoding="utf-8"); print("interiors/index.html", len(s) // 1024, "КБ; картинок", len(have))

# Один файл для отправки: та же страница, картинки вшиты внутрь (в git не хранится)
uri = lambda f: f"data:image/{'svg+xml' if f.endswith('.svg') else 'jpeg'};base64," + base64.b64encode((d / f).read_bytes()).decode()
one = s.replace('src="${s}"', 'src="${IMG[s]}"').replace("<script>{", "<script>const IMG=" + js({f: uri(f) for f in have}) + "</script>\n<script>{", 1)
f = "renders/C-out-evening.jpg"
if (d / f).exists(): one = one.replace(f'src="{f}"', f'src="{uri(f)}"')
assert one.count("IMG") >= 2
(d / "dizayn-proekt.html").write_text(one, encoding="utf-8"); print("interiors/dizayn-proekt.html", len(one) >> 20, "МБ")
