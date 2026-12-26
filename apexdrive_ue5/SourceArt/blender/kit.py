"""Конструктор машин по описанию: линии кузова и список деталей в cars/<id>.py, здесь — как из них собрать модель.

Контуры задаются точками: F — нос (длина по кузову от оси, высота), R — корма, S — борт (x, z), T — вид сверху (x, |y|).
Поля описания перечислены в car(); у каждого есть разумное значение по размерам машины.
"""
import numpy as np
import styles
from builder import (Mesh, any_of, band, bezier, both, box, extrude, front, lathe, left, loft, minus, place, rear, rot, rounded_rect, side, tube)
from common import (arches, badge_disc, doors, exhaust, glazing, grille, lamp, on_surface, projector, shut_line, zone)
from shell import curve, poly, soft, sstep

SIDE = dict(
    sedan=[(0, -.075), (.06, -.030), (.14, -.022), (.22, -.040), (.40, -.030), (.60, -.012), (.74, .004), (.86, -.004), (1, -.050)],
    round=[(0, -.090), (.08, -.040), (.18, -.022), (.36, -.012), (.56, -.002), (.72, .000), (.86, -.014), (1, -.070)],
    box=[(0, -.030), (.05, -.012), (.12, -.006), (.5, -.002), (.9, 0), (.96, -.006), (1, -.022)])


def top(shape, z=0):
    return lambda m: np.maximum(np.where(np.abs(m.n[:, 2]) > .15, shape(m.x, np.abs(m.y)), .25), z - m.z)


REGION = dict(F=front, R=rear, S=side, T=top)


def field(item):
    """(область, точки[, скругление]) -> поле."""
    return REGION[item[0]](poly(item[1], item[2] if len(item) > 2 else .006))


def mirrored(pts):
    """Половина контура справа от оси -> полный контур."""
    return list(pts) + [(-u, z) for u, z in reversed(pts)]


def car(id, size, wheelbase, overhang, track, tire, roof, deck, shoulder, belt, nose, tail, **k):
    """size = (длина, ширина, высота); overhang — передний свес; nose и tail — (высота, отступ внутрь от крайней точки)."""
    L, W, H = size
    wb, F = wheelbase / 2, wheelbase / 2 + overhang
    Rr, w = F - L, W / 2
    st = styles.STYLES[k.pop("cabin_style")]
    d = lambda name, value: k.pop(name, value)
    pinch = d("pinch", (.055, .012, .030, .020, .012, .060))   # сужение: корма, задняя арка, пояс сзади, пояс спереди, передняя арка, нос
    c = dict(
        id=id, wheelbase=wheelbase, front=F, rear=Rr, width=W, track=track, tire=tire, corner=d("corner", (wb + .06, -wb - .26)), corner_power=d("corner_power", (2.5, 2.7)),
        half_width=[(Rr, w - pinch[0]), (-wb - .55, w - (pinch[0] + pinch[1]) / 2), (-wb, w - pinch[1]), (-.6 * wb, w - pinch[2]), (0, w - (pinch[2] + pinch[3]) / 2), (.6 * wb, w - pinch[3]), (wb, w - pinch[4]), (wb + .5, w - (pinch[4] + pinch[5]) / 2), (F, w - pinch[5])],
        shoulder=shoulder, belt=belt, roof=roof, deck=deck, side_profile=SIDE[d("flank", "sedan")],
        sill=d("sill", [(Rr, .30), (-wb - .7, .24), (-wb, .20), (-wb + .5, .175), (wb - .5, .165), (wb, .17), (wb + .5, .165), (F, .175)]),
        nose=[(z, F - q) for z, q in nose], tail=[(z, Rr + q) for z, q in tail],
        belt_inset=d("belt_inset", [(Rr, .10), (-wb - .4, .08), (-wb + .3, .040), (0, .030), (1, .035), (1.5, .06)]),
        tumble=d("tumble", (.20, .62)), bow=d("bow", (.30, .22, .055)), flare=d("flare", (.020, .026)), rail_radius=d("rail_radius", .075),
        c_pillar=d("c_pillar", (-wb - .4, -wb + .24)), c_pillar_blend=d("c_pillar_blend", .10), flare_z=tire[0],
        creases=[dict(x=x, z=z, depth=q, above=a, below=b) for x, z, q, a, b in d("creases", [])])
    for name in ("roof_soft", "deck_power"):
        if name in k:
            c[name] = k.pop(name)
    xd, zb = d("door", .80), float(curve(belt)(.8))
    c["raise"] = d("raise_", 0)       # подъём днища у внедорожников
    c.update(k)
    c.setdefault("two_door", False)
    split = c.setdefault("split", -.55 if c["two_door"] else -.265)
    c.update(xd=xd, zb=zb, names=("Door_F",) if c["two_door"] else ("Door_F", "Door_R"))
    c.setdefault("mirror", (xd - .19, w, zb + .105))
    c.setdefault("lid", {})
    c.setdefault("tips", [])
    c.setdefault("pan_gap", .24)
    hood_x = c["glass"][0][1] + .03
    lid = c["lid"]
    hinge_z = float(curve(deck)(hood_x))
    trunk_x = lid.get("hinge", c["glass"][1][0] - .03 if c["glass"][1] else -wb + .3)
    c.setdefault("hinges", {})
    c["hinges"] = dict(dict(Door_F=xd, Door_R=split - .005, Hood=(hood_x, 0, hinge_z - .03), Trunk=(trunk_x, 0, float(max(curve(deck)(trunk_x), curve(roof)(trunk_x))) - .03), trunk_angle=lid.get("angle", 70)), **c["hinges"])
    c.setdefault("muffler", (-wb - .60, .50))
    c.setdefault("caliper", "Caliper")
    kb = c.pop("cabin", {})
    cab = dict(half_width=w - .215, dash=(.50, .905), wheel=(.325, .37, .815), pedals=(.72, .30), front_seat=(-.16, .455), rear_seat=(-1.02, .470), console=.60, shift=(0, 0), post=split + .003, liner=(Rr, .98))
    cab.update(kb)
    dx, dz = cab["shift"]
    mx = c["glass"][0][0] + .015
    cab.setdefault("inner_mirror", (mx - dx, float(curve(roof)(mx - .16)) - .160 - dz))   # козырьки и зеркало под своей крышей
    cab.setdefault("floor", max(.235, .215 - dz))
    cab["post"] -= dx
    cab.setdefault("cards", dict(Door_F=(max(split + .03, xd - 1.35) - dx, xd - .10 - dx), Door_R=(-wb + .50 - dx, split - .035 - dx)))
    c["cabin"] = cab
    c["style"] = dict(st, **c.pop("style_over", {}))
    e = dict(styles.ENGINES[c["engine"][0]], x=wb - .08, top=.835, lift=0, fit=True)
    e.update(c["engine"][1])
    c["engine"] = e
    c["wheel"] = dict(styles.WHEELS[c["wheel"][0]], **c["wheel"][1])
    c.update(deck_detail=lambda x, y: relief(c, x, y), sculpt=lambda m: carve(c, m), exterior=exterior)
    return c


def relief(c, x, y):
    """Рёбра капота и кромка крышки багажника."""
    a, x0 = np.abs(y), c["glass"][0][1]
    hood = sstep(x0 + .05, x0 + .30, x) * (1 - sstep(c["front"] - .32, c["front"] - .06, x))
    d = 0
    for at, slope, amp, inner, outer in c.get("ribs", []):    # положение при x = 1,7; уход к стеклу; высота; ширина внутрь и наружу
        q = at + (1.7 - x) * slope
        d = d + hood * amp * np.exp(-np.where(a > q, (a - q) / outer, (a - q) / inner) ** 2)
    if "lip" in c:
        xa, amp, w = c["lip"]
        d = d + amp * sstep(xa + .05, xa - .05, x) * (1 - sstep(w - .08, w + .04, a))
    return d


def carve(c, m):
    """Рельеф: ("F"|"R"|"S", точки, высота, мягкость) и полки ("F"|"R", высота z, ширина, выступ, до какой длины)."""
    d, z, wb = np.zeros(len(m.v)), m.z, c["wheelbase"] / 2
    for r, pts, amp, k in c.get("carve", []):
        if r == "T":
            on, q = m.n[:, 2] > .3, poly(pts, .02)(m.x, np.abs(m.y))
        else:
            on = m.x > .9 if r == "F" else m.x < -1.2 if r == "R" else np.abs(m.y) > .3
            q = poly(pts, .02)(m.u if r == "F" else m.ur if r == "R" else m.x, z)
        d += np.where(on, amp * sstep(k, -k, q), 0)
    for r, at, w, amp, end in c.get("shelf", []):
        on, u = (m.x > .9, m.u) if r == "F" else (m.x < -1.2, m.ur)
        d += np.where(on & (z < 1.3), amp * np.exp(-((z - at) / w) ** 2) * (1 - sstep(end - .15, end + .12, u)), 0)
    lift = c.get("lip_z", .185)
    d += np.where((m.x > .9) & (z < .95), .016 * (1 - sstep(lift, lift + .035, z)) * (1 - sstep(1.0, 1.15, m.u)), 0)
    for ax, amp in ((wb, c.get("blister", (0, 0))[0]), (-wb, c.get("blister", (0, 0))[1])):
        if amp:    # полка над арками
            zr = c["tire"][0]
            on = (np.abs(m.y) > .7) & (z < c["zb"] + .02)
            r = np.hypot(m.x - ax, z - zr)
            d += np.where(on, amp * sstep(.54, .47, r) * sstep(.16, .25, z), 0)
    return d


# ---------- эмблемы ----------
def star(B, node, at, r, depth, tilt):
    q = rot("y", tilt)
    B.node(node).add("Chrome", place(lathe([(r * .88, -depth), (r, -depth), (r, depth), (r * .88, depth)], 48, "x", True), at, q))
    pts = []
    for k in range(3):
        a = np.radians(90 + 120 * k)
        pts += [(r * .92 * np.cos(a), r * .92 * np.sin(a)), (r * .13 * np.cos(a + np.pi / 3), r * .13 * np.sin(a + np.pi / 3))]
    B.node(node).add("Chrome", place(extrude(pts, -depth, depth, plane="yz"), at, q))


def emblem(B, node, kind, z, r, ahead, x=None):
    """Эмблема на оси: по высоте z на носу или корме, либо по x на капоте."""
    s = B.shell
    if x is not None:
        i = np.argmin((s.x - x) ** 2 + s.y ** 2 + 9 * (s.z < .5))
        p, n = s.v[i], s.n[i]
    else:
        p, n = on_surface(B, 0, z, ahead)
    tilt = -np.degrees(np.arctan2(n[2], abs(n[0]))) * (1 if n[0] >= 0 else -1)
    if kind == "rings":
        for i in range(4):
            y = (i - 1.5) * r * 1.6
            q, nn = on_surface(B, abs(y), p[2], ahead, 1 if y >= 0 else -1)
            a = np.linspace(0, 2 * np.pi, 33)
            ring = np.column_stack([np.zeros(33), r * np.cos(a), r * np.sin(a)]) @ rot("y", tilt).T
            B.node(node).add("Chrome", tube(ring + [q[0], y, p[2]] + nn * .008, r * .13, 10, False))
    elif kind == "star":
        star(B, node, p + n * .008, r, r * .08, tilt)
    else:
        disc = badge_disc((0, 0, 0), 0, r)
        B.node(node).add("Badge", place(disc if n[0] >= 0 else place(disc, rot=rot("z", 180)), p + n * .003, rot("y", tilt)))


def wing(B, x, z, span, chord, posts, mat="Carbon", node="Trunk", thick=.022, bend=.0, post_x=0.0, foot=None, tip=.11):
    """Антикрыло: профиль поперёк машины, стойки и концевые шайбы."""
    t = np.linspace(0, 1, 14)
    up = thick * (2.9 * np.sqrt(t) - 1.3 * t - 3.5 * t ** 2 + 2.8 * t ** 3 - .9 * t ** 4)
    camb = .10 * chord * np.sin(np.pi * t)
    prof = np.vstack([np.column_stack([chord * (.5 - t), up / 2 - camb]), np.column_stack([chord * (.5 - t), -up / 2 - camb])[::-1][1:-1]])
    q = np.radians(-9)
    prof = prof @ np.array([[np.cos(q), -np.sin(q)], [np.sin(q), np.cos(q)]]).T
    secs = [np.column_stack([x + prof[:, 0], np.full(len(prof), y), z + prof[:, 1] - bend * (y / span * 2) ** 4]) for y in np.linspace(-span / 2, span / 2, 21)]
    n = B.node(node)
    n.add(mat, loft(secs, angle=50))
    for s in (1, -1):
        n.add(mat, box((x, s * span / 2, z - bend - .02), (chord * 1.05, .008, tip), .003))
        if posts:
            zd = foot if foot is not None else B.shell.z[np.argmin((B.shell.x - x - post_x) ** 2 + (B.shell.y - s * posts) ** 2 + 9 * (B.shell.z < .6))] - .02
            n.add("BlackGloss", loft([[(x + post_x * (1 - k) + dx, s * posts + dy, zd + (z - zd) * k) for dx, dy in ((.05, -.007), (.05, .007), (-.05, .007), (-.05, -.007))] for k in (0, 1)]))


# ---------- кузов ----------
def rail(B):
    """Линия крыши на виде сбоку: там, где боковина переходит в крышу."""
    s = B.shell
    ok = (np.abs(s.e) < .02) & (s.hd > .015) & (s.y > .25)
    x, z = s.x[ok], s.z[ok]
    bins = np.arange(x.min(), x.max() + .02, .02)
    i = np.digitize(x, bins)
    pts = [(x[i == k].mean(), z[i == k].mean()) for k in np.unique(i)]
    return soft(curve(pts), .05), x.min(), x.max()


def nose_parts(B, c):
    holes = []
    for g in c.get("grilles", []):
        f = field(g[:3])
        holes.append(f)
        B.hole(f)
        o = dict(g[3])
        rim, wide, bar = o.pop("rim", None), o.pop("rim_w", .010), o.pop("bars", [])
        if rim:
            frame = lambda m, f=f: np.maximum(f(m) - wide, -f(m))
            if o.pop("proud", 0):
                B.hole(frame)
                holes.append(frame)
                B.on("Body", frame, rim, .010, -g[3].get("back", .07))    # до задней стенки: в щели не видно кузов
            else:
                B.on("Body", band(f, wide), rim, .004, -.03)
        grille(B, "Body", f, **dict(dict(depth=.02, pattern="honey", size=.030, wall=.005), **o))
        for mat, pts in bar:
            B.on("Body", both(f, field((g[0], pts, .003))), mat, .002, -.035)
    for h in c.get("heads", []):
        f = field(("F", h["at"], h.get("r", .012)))
        holes.append(f)
        B.hole(f)
        lamp(B, "Body", f, depth=h.get("depth", .07), housing=h.get("housing", "Dark"))
        for a, z in h.get("eyes", []):
            for s in (1, -1):
                p, n = on_surface(B, a, z, True, s)
                projector(B, "Body", p - n * .050, h.get("eye_r", .027), np.degrees(np.arctan2(n[1], n[0])) * .5)
        for a, z, r in h.get("rings", []):    # световые кольца вокруг линз
            for s in (1, -1):
                p, n = on_surface(B, a, z, True, s)
                yaw = np.arctan2(n[1], n[0]) * .5
                q = np.linspace(0, 2 * np.pi, 41)
                ring = np.column_stack([np.zeros(41), r * np.cos(q), r * np.sin(q)]) @ rot("z", np.degrees(yaw)).T
                B.node("Body").add("DRL", tube(ring + p - n * .040, .0035, 8, False))
        for pts in h.get("drl", []):
            B.on("Body", both(f, field(("F", pts, .0015))), "DRL", -.012, -.028)
        for mat, pts in h.get("trim", []):
            B.on("Body", both(f, field(("F", pts, .002))), mat, -.016, -.032)
    return holes


def patches(B, items):
    for r, pts, mat, outer, inner, *rest in items:
        B.on(rest[0] if rest else "Body", field((r, pts, rest[1] if len(rest) > 1 else .004)), mat, outer, inner)


def exterior(B, c):
    sh, wb, xd, zb, split = B.shell, c["wheelbase"] / 2, c["xd"], c["zb"], c["split"]
    holes = nose_parts(B, c)
    lip = c.get("lip_z", .185)
    if c.get("lip_mat", "BlackGloss"):
        B.on("Body", both(front(poly([(-1.0, lip - .035), (.92, lip - .035), (.86, lip + .008), (-.86, lip + .008)], .005)), lambda m: m.z - lip - .012), c.get("lip_mat", "BlackGloss"), .014, -.03)
    # Капот: задний край вдоль стекла, бока по кривой, передний край по высоте.
    h = c["hood"]
    edge, x0 = curve(h["side"]), c["glass"][0][1] + .03
    hood = lambda m: np.maximum.reduce([x0 - m.xp, np.abs(m.y) - edge(m.x), h["z"] - m.z, np.where(m.x > .3, -1, 1)])
    B.panel("Hood", minus(hood, any_of(*holes)) if holes else hood, inner="BlackMatte")
    # Стёкла и крышка багажника.
    lid, tails = c["lid"], c.get("tails", [])
    lamps = [field(("R", t["at"], t.get("r", .012))) for t in tails]
    gate = lid.get("kind", "lid") != "lid"
    bl = c["glass"][1]
    if gate:
        c["backlight_node"] = "Trunk"
    fields = list(glazing(B, c, None, c["glass"][0], field(c["backlight"]) if "backlight" in c else bl or (9, -9)))
    for f in lamps:
        B.hole(f)
    zt, lw = lid["z"], lid["w"]
    le = curve(lid["side"]) if "side" in lid else (lambda x: np.full(np.shape(x), lw))
    xh = lid.get("hinge", bl[0] - .03 if bl else -wb)
    upper = lambda m: m.z > lid["top"]
    if gate:
        over = lambda m: np.where(m.hd > .012, np.maximum(m.xp - xh, .032 - m.e), np.maximum(m.x - lid.get("deck_x", xh), np.abs(m.y) - le(m.x)))
    else:
        over = lambda m: np.maximum(m.x - xh, np.abs(m.y) - le(m.x))
    under = lambda m: np.maximum(m.ur - lw + np.clip((lid["top"] - m.z) * lid.get("slant", .22), 0, .12), m.x + 1.2)
    trunk = lambda m: np.maximum(np.where(upper(m), over(m), under(m)), zt - m.z)
    B.panel("Trunk", minus(trunk, any_of(*lamps)) if lamps else trunk, inner="BlackMatte")
    for t, f in zip(tails, lamps):
        cut = t.get("split", 9)    # 9 — фонарь целиком на кузове, 0 — целиком на крышке
        halves = [("Body", f)] if cut == 9 else [("Trunk", f)] if cut == 0 else [("Trunk", both(f, lambda m: m.ur - cut + .003)), ("Body", both(f, lambda m: cut + .003 - m.ur))]
        for node, g in halves:
            lamp(B, node, g, t.get("lens", "LightRed"), "Dark", t.get("depth", .045))
            for pts in t.get("glow", []):
                B.on(node, both(g, field(("R", pts, .0015))), "TailLamp", -.011, -.027)
            for a, b in t.get("rims", []):    # светящийся контур внутри фонаря
                B.on(node, both(g, lambda m: np.maximum(f(m) + a, -(f(m) + b))), "TailLamp", -.011, -.026)
            for mat, pts in t.get("trim", []):
                B.on(node, both(g, field(("R", pts, .002))), mat, -.014, -.030)
            for x, z, r in t.get("round", []):
                for s in (1, -1):
                    p, n = on_surface(B, x, z, False, s)
                    if (x < cut) == (node == "Trunk"):
                        q = np.linspace(0, 2 * np.pi, 41)
                        B.node(node).add("TailLamp", tube(np.column_stack([np.zeros(41), r * np.cos(q), r * np.sin(q)]) + p - n * .02, .006, 8, False))
    pz, pn = c.get("plate", (.75, "Trunk"))
    B.on(pn, rear(poly([(-.26, pz - .056), (.26, pz - .056), (.26, pz + .056), (-.26, pz + .056)], .008)), "Plate", .004, -.004)
    # Диффузор, трубы.
    pipes = []      # срез трубы ставится по бамперу: y, z, радиус, растяжение, форма, вынос наружу
    for y, z, r, sq, kind, *out in c.get("pipes", []):
        i = np.argmin(np.abs(sh.y - y) + np.abs(sh.z - z - r) + 9 * (sh.x > -wb))
        pipes.append((y, z, sh.x[i] + .030 - (out[0] if out else 0), r, sq, kind))
    shapes = []
    for y, z, x, r, sq, kind in pipes:
        if kind == "round":
            shapes.append(lambda m, y=y, z=z, r=r, sq=sq: np.hypot((np.abs(m.y) - y) / sq, m.z - z) - r - .007)
        else:
            shapes.append(lambda m, y=y, z=z, q=poly(rounded_rect(r * 2 * sq + .014, r * 2 + .014, r * .55)): q(np.abs(m.y) - y, m.z - z))
    cut = (lambda m: np.where(m.x < -1.6, np.minimum.reduce([f(m) for f in shapes]), .25)) if shapes else (lambda m: np.full(len(m.v), .25))
    if "diffuser" in c:
        d = c["diffuser"]
        f = field(("R", mirrored(d["at"]), .015))
        B.hole(any_of(f, cut))
        B.on("Body", minus(f, cut), d.get("mat", "BlackGloss"), -.004, -.03)
        lo, hi = d.get("fin_z", (.18, .38))
        if d.get("fins"):
            B.on("Body", any_of(*[rear(poly([(a - .006, lo), (a + .006, lo), (a + .006, hi), (a - .006, hi)])) for a in d["fins"]]), "BlackGloss", .018, -.02)
    elif shapes:
        B.hole(cut)
    c["tips"] = []
    for y, z, x, r, sq, kind in pipes:
        for s in (1, -1) if y > .02 else (1,):
            if kind == "round":
                exhaust(B, [(s * y, z, x)], r, c.get("pipe_mat", "Chrome"), .16, sq)
            else:
                secs = [np.column_stack([np.full(len(q), x + dx), s * y + q[:, 0], z + q[:, 1]]) for dx, g in ((0, -.004), (0, 0), (.16, 0)) for q in [rounded_rect((r + g) * 2 * sq, (r + g) * 2, r * .55, 6)]]
                B.node("Body").add(c.get("pipe_mat", "Chrome"), loft(secs, caps=False), loft([secs[0], secs[0] + [.10, 0, 0]], caps=False))
                q = secs[0] + [.05, 0, 0]
                B.node("Body").add("Dark", loft([q, q + [.004, 0, 0]]))
        c["tips"].append((y, z, x))
    c["tips"] = c["tips"][:2]
    # Борта: линия крыши берётся с кузова, нижняя кромка окон из описания.
    line, xa, xb = rail(B)
    under_rail = lambda gap: side(lambda x, z: np.where((x > xa) & (x < xb), (z - line(np.clip(x, xa, xb)) + gap) * .8, .1))
    low, drop = c["dlo"], c.get("frame", .036)      # точки нижней кромки окон от зеркала назад, последняя — верх у стойки
    x1, z1 = low[0]
    glass_poly = side(poly([(x1, z1)] + list(low[1:]) + [(low[-1][0] + c.get("kink", .10), 2.2), (x1 - (2.2 - z1) / c.get("a_slope", .84), 2.2)], .012))
    dlo = both(glass_poly, under_rail(drop))
    ajar = c.get("door_gap", 0)
    door_f = both(side(poly([(xd, zb - .005), (xd - (2.2 - zb) / c.get("door_lean", 1.22), 2.2), (split + .003 + c.get("split_lean", 0), 2.2), (split + .003, zb), (split + .003, c.get("door_z", .262)), (xd - .02, c.get("door_z", .262))], .012)), under_rail(ajar))
    q = window_x
    if c["two_door"]:
        door_r, panes_r, fixed = None, [], [both(dlo, q(split - .024, -4))] if c.get("quarter", True) else []
    else:
        rd = c.get("rear_door", [(-wb + .026, zb + .155), (-wb + .07, zb + .04), (-wb + .19, .84), (-wb + .36, .66), (-wb + .446, .48), (-wb + .47, c.get("door_z", .262))])
        door_r = both(side(poly([(split - .003, 2.2), (rd[0][0] + c.get("kink", .10) + c.get("rear_lean", .14), 2.2)] + list(rd) + [(split - .003, c.get("door_z", .262))], .012)), under_rail(ajar))
        xq = c.get("vent_x")       # форточка задней двери или кузова
        fixed = []
        if xq is None:
            panes_r = [both(dlo, q(split - .027, -4))]
        elif c.get("vent_on_body"):
            panes_r, fixed = [both(dlo, q(split - .027, xq + .014))], [both(dlo, q(xq - .014, -4))]
        else:
            panes_r = [both(dlo, q(split - .027, xq + .014)), both(dlo, q(xq - .014, -4))]
    c["fixed_panes"] = fixed
    zh = c.get("handle_z", (zb - .135, zb - .115))
    trim = c.get("window_trim")
    fields.append(doors(B, c, dlo, door_f, door_r, [both(dlo, q(3, split + .030))], panes_r, [(split + .155, zh[0]), (-wb + .50, zh[1])], chrome=trim, handle_chrome=c.get("handle_chrome", False), handle_kind=c.get("handle_kind", "arc")))
    fx, fz = c.get("fuel", (-wb - .36, zb - .06))
    if fx:
        shut_line(B, side(poly([(fx + .09, fz - .08), (fx - .09, fz - .08), (fx - .10, fz + .07), (fx + .10, fz + .07)], .025)), both(zone(x=(fx - .2, fx + .2), z=(fz - .15, fz + .11)), lambda m: m.y))
    if c.get("bumper_f"):
        u, slope, za, zz = c["bumper_f"]
        shut_line(B, lambda m: m.u - u + (m.z - .6) * slope, zone(x=(wb + .25, 4), z=(za, zz)))
    if c.get("bumper_r"):
        z, ur = c["bumper_r"]
        shut_line(B, lambda m: m.z - z, zone(x=(-4, -wb - .33), z=(z - .08, z + .08), ur=(ur, 4)))
    if c.get("roof_panel"):
        mat, xa_, xb_, *e = c["roof_panel"]
        B.on("Body", lambda m: np.maximum.reduce([(e[0] if e else .075) - m.e, m.xp - xa_, xb_ - m.xp, .02 - m.hd]), mat, .0015, -.002)
    if c.get("skirt", True):
        B.on("Body", side(poly([(wb - .40, .165 + c.get("raise", 0)), (-wb + .40, .172 + c.get("raise", 0)), (-wb + .44, .208 + c.get("raise", 0)), (wb - .44, .203 + c.get("raise", 0))], .004)), c.get("skirt_mat", "BlackGloss"), .014, -.02)
    patches(B, c.get("patches", []))
    for node, kind, z, r, ahead, *x in c.get("emblems", []):
        emblem(B, node, kind, z, r, ahead, *x)
    if "extra" in c:
        c["extra"](B, c)
    arches(B, c, c.get("arch", (c["tire"][0] + .036, c["tire"][2] + .037)))
    c["glass_fields"] = fields


def window_x(xa, xb):
    """Столбец между двумя x по всей высоте окна."""
    return lambda m: np.maximum(m.x - xa, xb - m.x)


def roof_rails(B, xa, xb, height=.030, mat="BlackGloss"):
    """Рейлинги вдоль крыши."""
    sh = B.shell
    for s in (1, -1):
        pts = []
        for x in np.linspace(xa, xb, 25):
            ok = np.where((np.abs(sh.x - x) < .02) & (sh.y * s > 0) & (np.abs(sh.e - .075) < .03))[0]
            q = sh.v[ok[np.argmin(np.abs(sh.e[ok] - .075))]]
            pts.append(q + [0, 0, .004 + height * min(1, 1.2 * min(x - xb, xa - x) / .12)])
        pts = np.array(pts)
        pts[1:-1] = (pts[:-2] + 2 * pts[1:-1] + pts[2:]) / 4
        B.node("Body").add(mat, tube(pts, .0135, 12))


def roofline(ws, header, peak, rear_edge, bl, drop=.62, bulge=.018):
    """Осевая линия крыши: низ лобового, его верх, макушка, верх и низ заднего стекла (x, z)."""
    q = lambda a, b, t, up: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + up)
    s = (rear_edge[1] - bl[1]) / max(.05, rear_edge[0] - bl[0])
    return [(bl[0] - .55, bl[1] - .55 * max(s, .2)), bl, q(bl, rear_edge, .5, bulge * .8), rear_edge, q(rear_edge, peak, .5, bulge * .7), peak, header, q(ws, header, .5, bulge), ws, (ws[0] + .55, ws[1] - .55 * drop)]
