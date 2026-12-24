"""Три варианта отделки и мебели. Цвета — sRGB, как в каталогах красок."""
import math, numpy as np
from ashty import *
from furniture import *

T = lambda *h: tuple(hexc(x) for x in h)
OAK = T("#A9835A", "#BF9B71", "#CDAE86"); OAK_L = T("#B99770", "#CBAE88", "#D8C09D"); WAL = T("#4B3222", "#66462F", "#7F5B3F")
SMOKE = T("#6E533B", "#86684B", "#9A7B5C"); BIRCH = T("#D2B48A", "#DDC39D", "#E6D0AE"); LARCH_IN = T("#A36F42", "#BB8655", "#CC9A69")


def mountains(seed, sky, layers):
    """Плакат: слои гор — печатается на обычной бумаге."""
    rr = np.random.default_rng(seed); H, W = 700, 500; im = np.ones((H, W, 3), np.float32) * np.array([int(sky[i:i+2], 16) / 255 for i in (1, 3, 5)]); x = np.linspace(0, 1, W); y = np.arange(H)[:, None]
    cy, cx, r = 190, int(W * rr.uniform(.3, .7)), 52; yy, xx = np.mgrid[:H, :W]; im[(yy - cy) ** 2 + (xx - cx) ** 2 < r * r] = np.array([int(layers[0][i:i+2], 16) / 255 for i in (1, 3, 5)])
    for k, c in enumerate(layers[1:]):
        b = 260 + k * 95 + sum(np.sin(x * 6.28 * f + rr.uniform(0, 6)) * 70 / f ** 1.1 for f in (1, 2, 3, 5, 9, 17)) * .8; im[y[:, 0][:, None] > b[None, :]] = np.array([int(c[i:i+2], 16) / 255 for i in (1, 3, 5)])
    return np.clip(im + rr.normal(0, .012, (H, W, 1)), 0, 1)


def kilim(kind="tabasaran", w=300, h=440, seed=3):
    """Ковёр: ступенчатые медальоны и зубчатая кайма (мотив собран по памяти, не копия образца)."""
    pal = {"tabasaran": ["#7E2420", "#1F2C44", "#D9C7A2", "#B5763A", "#56613F", "#2A1B18"], "cream": ["#DDD2BE", "#CFC1A8", "#8D7B66", "#BCA98E", "#EAE2D3", "#6E6255"], "slate": ["#77726B", "#4A4946", "#C9B48E", "#A9552F", "#8D877E", "#2D2C2A"]}[kind]
    c = [np.array([int(x[i:i+2], 16) / 255 for i in (1, 3, 5)]) for x in pal]; yy, xx = np.mgrid[:h, :w]; im = np.zeros((h, w, 3), np.float32) + c[0]; q = 5
    X, Y = (xx // q) * q, (yy // q) * q; b = np.minimum.reduce([X, Y, w - q - X, h - q - Y])
    n = 3
    for i in range(n):
        cy = h * (i + .5) / n; d = np.abs(X - w / 2) / 1.05 + np.abs(Y - cy)
        for r, k in ((82, 2), (76, 1), (58, 3), (50, 2), (42, 0), (26, 4), (18, 2), (9, 5)): im[d < r] = c[k]
        hook = (np.abs(d - 92) < 5) & ((X // 10 + Y // 10) % 2 == 0); im[hook] = c[2]
        for sx in (-1, 1):
            d2 = np.abs(X - w / 2 - sx * 88) + np.abs(Y - cy - h / n / 2)
            for r, k in ((30, 3), (23, 1), (13, 2), (6, 0)): im[d2 < r] = c[k]
    for lo, hi, k in ((0, 8, 5), (8, 38, 1), (38, 44, 2), (44, 50, 0)): im[(b >= lo) & (b < hi)] = c[k]
    s = (b >= 8) & (b < 38); t = np.where((X < 45) | (X > w - 50), Y, X); tri = np.abs((t % 40) - 20); im[s & (tri * .75 < (b - 8) * .5 + 2)] = c[3]; im[s & (tri < 7) & (np.abs(b - 23) < 8)] = c[2]
    rr = np.random.default_rng(seed); im *= (1 + rr.normal(0, .07, (h, 1, 1)) * .5 + rr.normal(0, .05, (h, w, 1))); return np.clip(np.kron(im, np.ones((3, 3, 1))), 0, 1)


def base(key):
    P = {"key": key}
    P["black"] = principled("чёрный", hexc("#17181A"), .42); P["steel"] = principled("сталь порошок", hexc("#1E1F21"), .5, .3); P["metal"] = principled("нерж", (.55, .55, .54), .28, 1.)
    P["black_glass"] = principled("чёрное стекло", (.006, .006, .007), .06); P["screen"] = principled("экран", (.004, .004, .005), .12)
    P["ceramic"] = [principled("керамика", hexc("#ECE9E2"), .16), principled("керамика2", hexc("#C9BFAE"), .4)]; P["basin_in"] = P["ceramic"][0]
    P["linen"] = fabric("лён белый", hexc("#EAE4D8"), 500, .35, .05); P["sheet"] = fabric("простыня", hexc("#E4DDCF"), 500, .25, .04)
    P["carcass"] = principled("корпус ЛДСП", hexc("#E3DED4"), .6); P["ply"] = [wood("берёзовая фанера", BIRCH, i, .5) for i in range(3)]
    P["plinth"] = P["steel"]; P["sink"] = principled("мойка", (.035, .036, .038), .5); P["sink_in"] = principled("чаша", (.02, .02, .022), .55)
    P["bulb"] = emissive("лампа 2700", 2700, 26); P["led3000"] = emissive("лента 3000", 3000, 34); P["led4000"] = emissive("лента 4000", 3900, 34); P["led_spot"] = emissive("спот", 3000, 46)
    P["ember"] = principled("угли", (.05, .02, .012), .9, 0, Emission_Color=rgba((1, .16, .02)), Emission_Strength=1.6); P["firebrick"] = principled("шамот", hexc("#5B5048"), .95)
    m, n, out = new_mat("пламя"); n.put(out.inputs[0], n("ShaderNodeAddShader", {0: n("ShaderNodeEmission", {"Color": rgba((1, .33, .05)), "Strength": 7.}), 1: n("ShaderNodeBsdfTransparent")})); P["flame"] = m
    P["stove_glass"] = glass("стекло печи", (.85, .8, .75)); P["shower_glass"] = glass("стекло душа", (.93, .97, .96)); P["stove"] = principled("печь", hexc("#1B1C1D"), .62, .3)
    P["log"] = wood("полено", T("#7A5B3E", "#93704D", "#AB8860"), 2, .9); P["soil"] = principled("земля", (.03, .02, .014), 1.); P["bark"] = principled("ветка", hexc("#5A4632"), .9); P["dry"] = principled("сухоцвет", hexc("#C2A77D"), .95)
    m, n, out = new_mat("лист"); c = n.mix(rgba(hexc("#24421F")), rgba(hexc("#4C6B35")), n.noise(n("ShaderNodeTexCoord").outputs["Object"], 14, 3)); n.put(out.inputs[0], n("ShaderNodeMixShader", {0: .18, 1: n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": .38}), 2: n("ShaderNodeBsdfTranslucent", {"Color": rgba((.12, .22, .04))})})); P["leaf"] = m
    P["books"] = [principled("кн%d" % i, hexc(c), .7) for i, c in enumerate(("#E8E0CF", "#8C4A33", "#3E4C52", "#C9A25B", "#6A7358", "#D6CBB8", "#2D2E33", "#A7785A"))]
    P["glassware"] = principled("стекло посуды", (.95, .97, .96), .02, 0, Transmission_Weight=1., IOR=1.45); P["spot_body"] = principled("спот белый", hexc("#EFECE6"), .5); P["washer"] = principled("белая техника", hexc("#EDEBE6"), .3); P["tray"] = principled("поддон", hexc("#E6E3DC"), .4)
    P["ceil"] = plaster("потолок", hexc("#F0EDE6"), .95, .05); P["trim"] = principled("дверь", hexc("#EAE6DD"), .45); P["blind_tube"] = P["black"]
    m, n, out = new_mat("рулонная ткань"); f = n.noise(n("ShaderNodeTexCoord").outputs["Object"], 300, 2); n.put(out.inputs[0], n("ShaderNodeMixShader", {0: .55, 1: n("ShaderNodeBsdfDiffuse", {"Color": rgba(hexc("#DDD5C6"))}), 2: n("ShaderNodeBsdfTranslucent", {"Color": rgba(hexc("#E8DFCE"))})})); P["blind"] = m
    P["frame"] = P["black"]; P["vase"] = plaster("ваза", hexc("#B9A68D"), .8, .3, .15, 30); P["pot"] = plaster("кашпо", hexc("#8B8378"), .8, .2, .1, 20); P["shade2"] = principled("плафон бра", hexc("#1B1C1E"), .5)
    P["bear"] = fabric("плюш", hexc("#A97F54"), 100, .8, .2, .6, coarse=True); P["cork"] = principled("пробка", hexc("#B98C5E"), .95)
    return P


def make(key):
    P = base(key); W3 = lambda n, t, r=.45, s=1.: [wood(n, t, i, r, s) for i in range(3)]
    if key == "A":
        P.update(title="Светлый дом", wall=plaster("стена", hexc("#F1ECE2"), .9, .08), floor=planks("пол дуб", OAK_L, .19, 1.38), kitchen=principled("фасад", hexc("#E6DFD2"), .45), kitchen_up=principled("фасад верх", hexc("#EDE8DE"), .45), front="flat", up="closed", open_shelf=True,
            counter=W3("столешница дуб", OAK, .4)[0:1] * 3, splash=tiles("фартук", hexc("#E9E3D7"), .1, .1, hexc("#CFC8BB"), .003, .18, .05, u=0), handle=P["black"], shelf=W3("полка дуб", OAK), tap=P["black"], fridge=principled("холодильник", hexc("#E9E5DC"), .35),
            table_top=W3("дуб", OAK), table_leg=W3("дуб", OAK), chair="wood", chair_wood=W3("стул берёза", BIRCH, .5), seat_fab=fabric("сиденье", hexc("#B9AD9A")), sofa=fabric("диван овсяный", hexc("#CDBFA8"), 260, .7, .12, .35, coarse=True), sofa_leg=P["black"], pendant="dome", shade=principled("плафон", hexc("#232527"), .45),
            cush=[fabric("под1", hexc("#5E6A5C")), fabric("под2", hexc("#C79A6B"))], throw=fabric("плед", hexc("#6E7768"), 200, .8, .15, .4, coarse=True), duvet=fabric("покрывало", hexc("#DDD3C2"), 420, .3, .05), headboard=fabric("изголовье", hexc("#B7A58D"), 260, .7, .12, .3, coarse=True), bed_wood=W3("дуб", OAK),
            wardrobe=principled("шкаф", hexc("#E8E2D7"), .45), bunk=W3("сосна белёная", OAK_L), kids=[fabric("дет1", hexc("#7C8F8A")), fabric("дет2", hexc("#D1A673"))], desk_top=W3("дуб", OAK), toy=principled("белый", hexc("#ECE7DD"), .5), bins=[fabric("ящ1", hexc("#C9BBA3")), fabric("ящ2", hexc("#7C8F8A")), fabric("ящ3", hexc("#D1A673"))],
            tile_floor=tiles("плитка пол", hexc("#B9B1A4"), .6, .6, hexc("#9A9388"), .002, .55, .04, stone=.18), wet=tiles("плитка", hexc("#E8E2D6"), .2, .1, hexc("#CFC8BB"), .003, .2, .05, .5, u=0), wet1=tiles("плитка1", hexc("#E8E2D6"), .2, .1, hexc("#CFC8BB"), .003, .2, .05, .5, u=1), accent=tiles("акцент", hexc("#66705F"), .06, .2, hexc("#8E958A"), .003, .15, .12, u=0), accent1=tiles("акцент1", hexc("#66705F"), .06, .2, hexc("#8E958A"), .003, .15, .12, u=1),
            stove_wall=tiles("печь стена", hexc("#55524D"), .6, 1.2, hexc("#3C3A37"), .002, .5, .04, u=1, stone=.25), stove_floor=principled("лист", hexc("#2A2B2C"), .5, .4), rug=image_mat("ковёр", kilim("cream"), .95, .6), rug_size=(2.3, 1.65), towels=[fabric("пол1", hexc("#E5DDCE"), 120, 1, .1, .4, coarse=True), fabric("пол2", hexc("#6F7C6D"), 120, 1, .1, .4, coarse=True)],
            pic=[image_mat("гор1", mountains(5, "#EFE7D8", ["#D79A5B", "#B9BDB0", "#8E9A8C", "#5F6E62", "#3C4A42"])), image_mat("гор2", mountains(9, "#E9E2D4", ["#C9B48E", "#C5B7A0", "#A28F75", "#6F6352", "#40403A"]))], coats=[fabric("к1", hexc("#4E5B50")), fabric("к2", hexc("#B98A55")), fabric("к3", hexc("#343A40"))])
    elif key == "B":
        ply_wall = P["ply"][2]
        P.update(title="Горная мастерская", wall=plaster("стена", hexc("#E6E2DA"), .92, .12, .03), floor=planks("пол серый дуб", T("#8E8375", "#A09586", "#B0A596"), .19, 1.38), kitchen=principled("фасад графит", hexc("#3A3D40"), .5), kitchen_up=P["ply"][2], front="flat", up="open", open_shelf=True,
            counter=[P["ply"][0]] * 3, splash=principled("фартук сталь", hexc("#7E7F7E"), .38, .9), handle=P["black"], shelf=P["ply"], tap=P["black"], fridge=principled("холодильник", hexc("#2B2C2E"), .4, .4),
            table_top=P["ply"], table_leg=P["steel"], chair="steel", chair_wood=P["ply"], seat_fab=fabric("сиденье", hexc("#4A4B4B")), sofa=fabric("диван графит", hexc("#5D5E5C"), 260, .7, .18, .3, coarse=True), sofa_leg=P["steel"], pendant="dome3", shade=P["black"],
            cush=[fabric("под1", hexc("#B4562F")), fabric("под2", hexc("#C9962F"))], throw=fabric("плед", hexc("#B4562F"), 200, .8, .15, .4, coarse=True), duvet=fabric("покрывало", hexc("#A9A49B"), 420, .3, .06), headboard=P["ply"], bed_wood=P["ply"],
            wardrobe=P["ply"][2], bunk=P["ply"], kids=[fabric("дет1", hexc("#C9962F")), fabric("дет2", hexc("#58717B"))], desk_top=P["ply"], toy=P["ply"], bins=[fabric("ящ1", hexc("#5D5E5C")), fabric("ящ2", hexc("#B4562F")), fabric("ящ3", hexc("#C9962F"))],
            tile_floor=tiles("плитка пол", hexc("#77726A"), .6, .6, hexc("#5C5851"), .002, .6, .05, stone=.2), wet=tiles("плитка", hexc("#C9C5BC"), .3, .6, hexc("#A9A59C"), .002, .45, .04, u=0, stone=.12), wet1=tiles("плитка1", hexc("#C9C5BC"), .3, .6, hexc("#A9A59C"), .002, .45, .04, u=1, stone=.12), accent=tiles("акцент", hexc("#B4562F"), .1, .1, hexc("#D0C9BD"), .003, .2, .16, u=0), accent1=tiles("акцент1", hexc("#B4562F"), .1, .1, hexc("#D0C9BD"), .003, .2, .16, u=1),
            stove_wall=principled("стена сталь", hexc("#3A332E"), .55, .7), stove_floor=principled("лист", hexc("#2A2B2C"), .5, .5), rug=image_mat("ковёр", kilim("slate"), .95, .6), rug_size=(2.3, 1.65), towels=[fabric("пол1", hexc("#C9C5BC"), 120, 1, .1, .4, coarse=True), fabric("пол2", hexc("#B4562F"), 120, 1, .1, .4, coarse=True)],
            pic=[image_mat("гор1", mountains(5, "#E6DFD0", ["#C9962F", "#C98C63", "#B4562F", "#6A4A3C", "#2B2C2E"])), image_mat("гор2", mountains(12, "#DAD5CB", ["#B4562F", "#A9A59C", "#7E7F7E", "#4E5052", "#232425"]))], coats=[fabric("к1", hexc("#B4562F")), fabric("к2", hexc("#3E4C52")), fabric("к3", hexc("#5D5E5C"))], ply_wall=ply_wall)
    else:
        P.update(title="Тёплый аул", wall=plaster("стена известь", hexc("#DDCBAE"), .93, .75, .16, 4.), floor=planks("ламинат тёмный дуб", SMOKE, .193, 1.38, rough=.48), kitchen=principled("фасад шалфей", hexc("#8C9A81"), .5), kitchen_up=principled("фасад верх", hexc("#8C9A81"), .5), front="shaker", up="closed", open_shelf=True,
            counter=W3("столешница орех", WAL, .4)[0:1] * 3, splash=tiles("фартук", hexc("#E3D5BC"), .13, .13, hexc("#C6B596"), .004, .14, .1, u=0), handle=principled("латунь", hexc("#A27B45"), .32, 1.), shelf=W3("орех", WAL), tap=principled("латунь2", hexc("#A27B45"), .3, 1.), fridge=principled("холодильник", hexc("#DCCFB8"), .35),
            table_top=W3("орех", WAL), table_leg=W3("орех", WAL), chair="vienna", chair_wood=W3("орех", WAL), seat_fab=principled("ротанг", hexc("#C49B66"), .8), sofa=fabric("диван кофе", hexc("#7A5D4A"), 260, .7, .16, .4, coarse=True), sofa_leg=W3("орех", WAL)[2], pendant="weave", shade=principled("лоза", hexc("#B58B57"), .8),
            cush=[fabric("под1", hexc("#B0573A")), fabric("под2", hexc("#E0D0B2"))], throw=fabric("плед", hexc("#8A3A2A"), 200, .8, .2, .4, coarse=True), duvet=fabric("покрывало", hexc("#E2D6C0"), 420, .3, .05), headboard=None, bed_wood=W3("орех", WAL),
            wardrobe=principled("шкаф", hexc("#D9C9AD"), .5), bunk=W3("сосна медовая", LARCH_IN), kids=[fabric("дет1", hexc("#7F8A72")), fabric("дет2", hexc("#A8492F"))], desk_top=W3("орех", WAL), toy=W3("сосна медовая", LARCH_IN), bins=[fabric("ящ1", hexc("#C9B48E")), fabric("ящ2", hexc("#7F8A72")), fabric("ящ3", hexc("#A8492F"))],
            tile_floor=tiles("терракота пол", hexc("#A9694A"), .2, .2, hexc("#C1AA8A"), .004, .55, .14, stone=.12), wet=tiles("плитка", hexc("#E3D5BC"), .13, .13, hexc("#C6B596"), .004, .14, .1, u=0), wet1=tiles("плитка1", hexc("#E3D5BC"), .13, .13, hexc("#C6B596"), .004, .14, .1, u=1), accent=tiles("акцент", hexc("#6F7B60"), .13, .13, hexc("#C6B596"), .004, .12, .18, u=0), accent1=tiles("акцент1", hexc("#6F7B60"), .13, .13, hexc("#C6B596"), .004, .12, .18, u=1),
            stove_wall=tiles("кирпич", hexc("#9A5A3E"), .25, .065, hexc("#C6B596"), .009, .85, .22, .5, 1., u=1, stone=.15), stove_floor=principled("лист", hexc("#3A2C22"), .45, .8), rug=image_mat("ковёр", kilim("tabasaran"), .95, .7), rug_size=(2.48, 1.4), towels=[fabric("пол1", hexc("#E5D7BC"), 120, 1, .1, .4, coarse=True), fabric("пол2", hexc("#9A4A33"), 120, 1, .1, .4, coarse=True)],
            pic=[image_mat("гор1", mountains(5, "#EBDDC2", ["#B5763A", "#C9A57C", "#9A5B3E", "#66715A", "#3A3B2E"])), image_mat("гор2", mountains(14, "#E6D7BA", ["#A8492F", "#BFA982", "#7F8A72", "#56613F", "#33291F"]))], coats=[fabric("к1", hexc("#66715A")), fabric("к2", hexc("#8A3A2A")), fabric("к3", hexc("#4A3B2F"))])
        P["black"] = principled("бронза тёмная", hexc("#2A211B"), .45, .5); P["ceramic"][1] = principled("глазурь", hexc("#9A4A33"), .2); P["vase"] = plaster("глина", hexc("#A8613F"), .8, .4, .2, 30); P["pot"] = plaster("кашпо глина", hexc("#A8613F"), .85, .3, .15, 20); P["frame"] = P["table_top"]; P["shade2"] = P["shade"]
    return P
