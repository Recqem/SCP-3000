"""Детали, одинаковые по устройству у всех машин; форма приходит из описания машины."""
import numpy as np
from builder import *  # noqa: F401,F403
from builder import both, minus, band, grow, any_of
from shell import sstep, poly, circle, curve


def arches(B, c, r=(.385, .390)):
    """Колёсные ниши: вырез, отбортовка и подкрылок."""
    wb = c["wheelbase"] / 2
    for x, rad, tr in ((wb, r[0], c["track"][0]), (-wb, r[1], c["track"][1])):
        z = c["tire"][0 if x > 0 else 2]
        B.hole(lambda m: np.where((np.abs(m.y) > .45), circle(x, z, rad)(m.x, m.z), .25))
        for s in (1, -1):
            a = np.linspace(np.radians(-14), np.radians(194), 40)
            inner, R = .50, rad + .012
            px, pz = x + R * np.cos(a), z + R * np.sin(a)
            sh = B.shell   # край подкрылка следует за бортом: на бампере кузов уходит внутрь
            near = [(np.abs(sh.x - q) < .05) & (np.abs(sh.z - h) < .05) & (sh.y > .45) for q, h in zip(px, pz)]
            outer = np.array([sh.y[k].min() - .035 if k.any() else c["width"] / 2 - .12 for k in near])
            secs = [np.column_stack([px, s * np.broadcast_to(y, 40), pz]) for y in (outer, inner)]
            wall = np.column_stack([np.full(40, x), np.full(40, s * inner), np.full(40, z)])
            m = loft(secs + [wall], closed=False, caps=False)
            back = Mesh(m.v.copy(), -m.n, m.t[:, ::-1])
            B.node("Body").add("Plastic", m, back)


def glazing(B, c, dlo, windshield, backlight):
    """Стёкла: лобовое и заднее по дуге кузова, боковые в чёрной рамке."""
    ws = lambda m: np.maximum.reduce([windshield[0] - m.xp, m.xp - windshield[1], (.045 - m.e) * .5, (.012 - m.hd) * .8])
    bl = lambda m: np.maximum.reduce([backlight[0] - m.xp, m.xp - backlight[1], (.055 - m.e) * .5, (.02 - m.hd) * .8])
    if callable(backlight):      # окно задней двери задано контуром
        bl = backlight
    for name, f in (("Windshield", ws), ("Backlight", bl)):
        node = c.get("backlight_node", "Body") if name == "Backlight" else "Body"
        B.hole(f)
        B.on(node, f, "Glass", -.004, -.008)
        B.on(node, band(f, .035), "BlackGloss", -.0085, -.011)
    return ws, bl


def handle(B, node, x, z, y_sign, y, chrome=False, kind="arc"):
    """Ручка двери: дуга или утопленная заподлицо пластина."""
    s = y_sign
    if kind == "flush":
        B.node(node).add("Chrome" if chrome else "Paint", box((x, s * (y + .003), z), (.21, .012, .026), .005))
        return
    p = bezier([(x + .105, s * (y - .004), z), (x + .06, s * (y + .026), z + .002), (x - .06, s * (y + .026), z + .002), (x - .105, s * (y - .004), z)], 16)
    B.node(node).add("Chrome" if chrome else "Paint", tube(p, [.010] + [.0125] * (len(p) - 2) + [.010], 12))


def mirror(B, node, c, s):
    """Наружное зеркало: корпус, стекло, ножка, повторитель."""
    x, y, z = c["mirror"]
    w = c.get("mirror_size", (.115, .235, .150))
    secs = []
    for t in np.linspace(0, 1, 9):          # от стекла вперёд
        k = np.sqrt(max(0.0, 1 - (t * .97) ** 2.4))
        pr = rounded_rect(w[1] * (.35 + .65 * k), w[2] * (.35 + .65 * k), .055 * k + .008, 6)
        slope = pr[:, 0] / w[1]
        secs.append(np.column_stack([np.full(len(pr), x - .02 + t * w[0]) - .03 * slope * (1 - t), s * (y + pr[:, 0] + .02 * t), z + pr[:, 1] * (1 - .10 * slope)]))
    shell = loft(secs, caps=True)
    B.node(node).add(c.get("mirror_mat", "Paint"), shell)
    pr = rounded_rect(w[1] * .90, w[2] * .84, .045, 6)
    slope = pr[:, 0] / w[1]
    face = [np.column_stack([np.full(len(pr), x - .0225 - d) - .03 * slope, s * (y + pr[:, 0]), z + pr[:, 1] * (1 - .10 * slope)]) for d in (0, .003)]
    B.node(node).add("Mirror", loft(face))
    B.node(node).add("BlackGloss", loft([np.column_stack([x + .035 + .03 * np.cos(q), np.full(16, yy), z - .055 + dz + .012 * np.sin(q)])
                                        for q in [np.linspace(0, 2 * np.pi, 16, endpoint=False)] for yy, dz in ((s * (y - .17), -.045), (s * (y - .04), .006))]))


def exhaust(B, tips, r=.05, mat="Chrome", length=.16, squash=1.0, x=None):
    for y, z, xt in tips:
        prof = [(r - .004, -.0), (r, .004), (r, length), (r - .010, length), (r - .010, .012), (r - .006, .002)]
        m = lathe(prof, 40, "x")
        m = Mesh(m.v * [1, squash, 1], m.n, m.t)
        B.node("Body").add(mat, place(m, (xt, y, z)))
        B.node("Body").add("Dark", place(lathe([(.0005, length - .03), (r - .011, length - .03)], 40, "x"), (xt, y, z)))


def badge_disc(at, normal_deg, r, axis="x"):
    m = lathe([(.0004, .004), (r * .8, .0035), (r, .002), (r, -.003), (.0004, -.003)], 40, "x")
    return place(place(m, rot=rot("z", 180)), at, rot("y", normal_deg)) if axis == "x" else m


def honeycomb(u, z, size=.024, wall=.004):
    """Поле сотовой решётки: минус на перемычках."""
    q, a = 1e9, []
    for ang in (0, 60, 120):
        c, s = np.cos(np.radians(ang)), np.sin(np.radians(ang))
        a.append((c, s))
    # Ближайший центр шестиугольной решётки.
    sx, sz = size, size * np.sqrt(3)
    best = np.full(np.shape(u), -1e9)
    for ox, oz in ((0, 0), (sx / 2, sz / 2)):
        du = u - ox - sx * np.round((u - ox) / sx)
        dz = z - oz - sz * np.round((z - oz) / sz)
        d = np.maximum.reduce([np.abs(du * c + dz * s) for c, s in a])
        best = np.maximum(best, size / 2 - d)
    return wall / 2 - best if q else best


def fine(mesh, level=1):
    """Разбить треугольники вчетверо: нужно для мелких узоров решёток."""
    for _ in range(level):
        v, t = mesh.v, mesh.t
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        lo = np.sort(e, 1)
        uq, inv = np.unique(lo, axis=0, return_inverse=True)
        inv = inv.reshape(-1) + len(v)
        k = len(t)
        ab, bc, ca = inv[:k], inv[k:2 * k], inv[2 * k:]
        mid = lambda a: (a[uq[:, 0]] + a[uq[:, 1]]) / 2
        t2 = np.concatenate([np.stack([t[:, 0], ab, ca], 1), np.stack([ab, t[:, 1], bc], 1), np.stack([ca, bc, t[:, 2]], 1), np.stack([ab, bc, ca], 1)])
        mesh = Mesh(np.vstack([v, mid(v)]), np.vstack([mesh.n, mid(mesh.n)]), t2, np.vstack([mesh.a, mid(mesh.a)]))
    return mesh


def grille(B, node, field, depth=.035, pattern="honey", size=.026, wall=.0045, mat="BlackGloss", back=.09, pitch=.03, tilt=0):
    """Проём с решёткой: вырез, стенки, узор и тёмная глубина."""
    piece = B.shell.cut(field(B.shell))
    if not len(piece.t):
        return
    B.node(node).add("BlackMatte", Mesh(piece.v - piece.n * back, piece.n, piece.t))      # радиатор в глубине
    rim = piece.solid(0, -back, back=False)
    wallm = Mesh(rim.v[len(piece.v):], -rim.n[len(piece.v):], (rim.t[len(piece.t):] - len(piece.v))[:, ::-1])
    B.node(node).add("BlackMatte", wallm)
    f = fine(piece, 2)
    if pattern == "honey":
        d = honeycomb(np.sign(f.y) * f.u if f.x.mean() > 0 else np.sign(f.y) * f.ur, f.z, size, wall)
    elif pattern == "vertical":
        d = np.abs((f.y - f.z * tilt) - pitch * np.round((f.y - f.z * tilt) / pitch)) - wall / 2
    else:
        d = np.abs(f.z - pitch * np.round(f.z / pitch)) - wall / 2
    B.node(node).add(mat, f.cut(d).solid(-depth + .006, -depth - .012))


def lamp(B, node, field, lens="LightGlass", housing="Dark", depth=.07):
    """Фара: проём, корпус внутри и прозрачное стекло заподлицо."""
    piece = B.shell.cut(field(B.shell))
    B.node(node).add(housing, Mesh(piece.v - piece.n * depth, piece.n, piece.t))
    rim = piece.solid(0, -depth, back=False)
    k = len(piece.v)
    B.node(node).add(housing, Mesh(rim.v[k:], -rim.n[k:], (rim.t[len(piece.t):] - k)[:, ::-1]))
    B.node(node).add(lens, piece.solid(-.001, -.004))


def projector(B, node, at, r=.032, yaw=0, glow="DRL"):
    """Линза фары в хромированном кольце."""
    lens = [(.0004, .018), (r * .5, .014), (r * .85, .004), (r, -.004)]
    ring = [(r, -.004), (r * 1.12, .006), (r * 1.25, -.002), (r * 1.25, -.05)]
    q = rot("z", 180 + yaw)
    B.node(node).add("Glass", place(lathe([(a, -b) for a, b in lens], 32, "x"), at, rot("z", yaw)))
    B.node(node).add("Chrome", place(lathe([(a, -b) for a, b in ring], 32, "x"), at, rot("z", yaw)))
    B.node(node).add("HeadLamp", place(lathe([(.0004, .02), (r * .95, .02)], 32, "x"), at, rot("z", yaw)))


def shut_line(B, field, region, w=.0035):
    """Шов без открывания (лючок, стык бамперов): линия field = 0 внутри области region < 0.

    Шов уже шага сетки, поэтому режется с двух сторон отдельно, а не по модулю поля.
    """
    m = B.body
    inside = m.cut(region(m))
    parts = [m.cut(-region(m)), inside.cut(field(inside) + w / 2), inside.cut(w / 2 - field(inside))]
    B.body = join([q for q in parts if len(q.t)])


def zone(x=None, z=None, u=None, ur=None):
    """Область шва: пары (от, до), None — без ограничения."""
    def f(m):
        d = np.full(len(m.v), -1.0)
        for v, lim in ((m.x, x), (m.z, z), (m.u, u), (m.ur, ur)):
            if lim:
                d = np.maximum(d, np.maximum(lim[0] - v, v - lim[1]))
        return d
    return f


def on_surface(B, u, z, front_side=True, y_sign=1):
    s = B.shell
    a = s.u if front_side else s.ur
    ok = (s.x > .5) if front_side else (s.x < -.9)
    d = np.abs(a - u) + np.abs(s.z - z) + 9 * ~ok + 9 * (s.y * y_sign < -1e-6)
    i = np.argmin(d)
    return s.v[i], s.n[i]


def side_y(B, x, z):
    s = B.shell
    i = np.argmin(np.abs(s.x - x) + np.abs(s.z - z) + 9 * (s.y < .4))
    return s.y[i]


def doors(B, c, dlo, door_f, door_r, panes_f, panes_r, handles, split=-.265, chrome=None, handle_chrome=False, handle_kind="arc"):
    """Две или четыре двери (door_r = None у купе): панель, стёкла, чёрные стойки, окантовка, ручка, зеркало."""
    from builder import side, left, right
    glass = any_of(*panes_f, *panes_r)
    pillar = both(dlo, lambda m: -glass(m))
    B.hole(both(dlo, lambda m: m.e - .03))
    for half, tag, s in ((left, "L", 1), (right, "R", -1)):
        for door, name, panes, (hx, hz) in ((door_f, "Door_F", panes_f, handles[0]), (door_r, "Door_R", panes_r, handles[1])):
            if door is None:
                continue
            node = name + tag
            B.panel(node, both(door, half))
            # Накладки внутри своей двери; всё, что за её краем, остаётся на кузове.
            own = both(half, door)
            for pane in panes:
                B.on(node, both(pane, own), "GlassDark", -.006, -.010)
            B.on(node, both(pillar, own), "BlackGloss", -.003, -.014)
            B.on(node, both(band(dlo, .012), own), chrome or "BlackGloss", .002, -.012)
            handle(B, node, hx, hz, s, side_y(B, hx, hz), handle_chrome, handle_kind)
        rest = both(half, lambda m: -np.minimum(door_f(m), door_r(m)) if door_r else -door_f(m))
        for pane in c.get("fixed_panes", []):
            B.on("Body", both(pane, rest), "GlassDark", -.006, -.010)
        inside = c.get("fixed_panes", [])
        B.on("Body", both(pillar, rest, *[(lambda m, p=p: -p(m)) for p in inside]), "BlackGloss", -.003, -.014)
        B.on("Body", both(band(dlo, .012), rest), chrome or "BlackGloss", .002, -.012)
        mirror(B, "Door_F" + tag, c, s)
    return both(dlo, lambda m: m.e - .03)


def hinges(B, c):
    """Узлы с осями открывания до вырезания панелей."""
    h = c["hinges"]
    for tag, s in (("L", 1), ("R", -1)):
        for name in c.get("names", ("Door_F", "Door_R")):
            if c.get("door_kind") == "gull":      # «крыло чайки»: петли у оси крыши
                B.node(name + tag, h["gull"][:1] + (s * h["gull"][1], h["gull"][2]), "x", 72 * s)
            elif c.get("door_kind") == "butterfly":
                B.node(name + tag, (h[name], s * (c["width"] / 2 - .10), .60), (-.6, 0, .8), -70 * s)
            else:
                B.node(name + tag, (h[name], s * (c["width"] / 2 - .06), .60), "z", -62 * s)
    B.node("Hood", h["Hood"], "y", -52)
    B.node("Trunk", h["Trunk"], "y", h.get("trunk_angle", 70))


def window(xa, xb):
    from builder import side
    return side(poly([(xa, .8), (xb, .8), (xb, 1.6), (xa, 1.6)]))
