"""Колёса, тормоза, салон, мотор, днище. Всё строится по параметрам машины."""
import numpy as np
from builder import *  # noqa: F401,F403
from shell import sstep, poly, circle


def grid_plane(r0, r1, nr, na, y):
    a, r = np.linspace(0, 2 * np.pi, na, endpoint=False), np.linspace(r0, r1, nr)
    A, R = np.meshgrid(a, r)
    v = np.column_stack([(R * np.cos(A)).ravel(), np.full(A.size, y), (R * np.sin(A)).ravel()])
    i = np.arange(nr * na).reshape(nr, na)
    p, q, s, t = i[:-1].ravel(), np.roll(i, -1, 1)[:-1].ravel(), np.roll(i, -1, 1)[1:].ravel(), i[1:].ravel()
    return Mesh(v, np.tile([0, 1.0, 0], (len(v), 1)), np.concatenate([np.stack([p, q, s], 1), np.stack([p, s, t], 1)]))


# ---------- колесо: ось Y, лицо в сторону +Y ----------
def tire(radius, width, rim, lugs=60, grooves=4):
    """Шина с настоящими канавками: продольные дорожки и поперечные шашки."""
    w, side = width / 2, radius - rim
    base = [(rim + .002, -w * .78), (rim + .012, -w * .90), (rim + side * .45, -w * 1.02), (rim + side * .80, -w * .98), (radius - .010, -w * .90)]
    tread = []
    for i in range(grooves + 1):
        a, b = -w * .84 + i * w * 1.68 / (grooves + 1), -w * .84 + (i + 1) * w * 1.68 / (grooves + 1)
        g = .0045
        tread += [(a + g, 1), (b - g, 1), (b - g + .001, 0), (b + g - .001, 0)] if i < grooves else [(a + g, 1), (b - g, 1)]
    na = lugs * 4
    ang = (np.repeat(np.arange(lugs), 4) + np.tile([0, .80, .84, .96], lugs)) / lugs * 2 * np.pi
    deep = np.tile([0, 0, 1, 1], lugs)
    secs = []

    def ring(r, y, cut=0.0, shift=0.0):
        rr = r - cut * deep
        a = ang + shift
        return np.column_stack([rr * np.cos(a), np.full(na, y), rr * np.sin(a)])
    for r, y in base:
        secs.append(ring(r, y))
    for k, (y, top) in enumerate(tread):
        crown = .006 * (y / w) ** 2
        shift = abs(y) / w * .035 * (1 if y > 0 else 1)
        edge = abs(y) > w * .3
        secs.append(ring(radius - crown - (0 if top else .007), y, (.006 if edge else .002) if top else 0, shift))
    for r, y in reversed(base):
        secs.append(ring(r, -y))
    m = loft(secs, True, False, 30)
    c = np.einsum("ij,ij->i", m.n, m.v * [1, 0, 1]).sum()
    return m if c > 0 else Mesh(m.v, -m.n, m.t[:, ::-1])


def wheel(node, c, radius, width, style):
    """Диск по описанию style: spokes, twin (град), widths, depth, inset, face, mats."""
    rim, w = style["rim"], width / 2
    node.add("Rubber", tire(radius, width, rim))
    node.add(style["mat"], lathe([(rim - .006, w * .80), (rim + .012, w * .86), (rim + .012, w * .80), (rim - .012, w * .70), (rim - .030, w * .35), (rim - .034, -w * .55), (rim - .010, -w * .80), (rim + .012, -w * .86),
                                  (rim + .004, -w * .88), (rim - .018, -w * .80), (rim - .042, -w * .55), (rim - .038, w * .35), (rim - .022, w * .68)], 72, closed=True))
    hub_y, lip_y = w * .80 - style["inset"], w * .74
    hub = .078
    n, pairs = style["spokes"], style.get("twin")
    offs = [0] if not pairs else [-pairs / 2, pairs / 2]
    r = np.linspace(hub * .55, rim - .010, 14)
    for k in range(n):
        for o in offs:
            t = (r - r[0]) / (r[-1] - r[0])
            base = np.radians(90 + 360 * k / n)
            spread = np.radians(o) * (style.get("root", .55) + (1 - style.get("root", .55)) * t) + np.radians(style.get("swirl", 0)) * t ** 2
            half = np.interp(t, [0, .5, 1], style["widths"]) / 2
            y = hub_y + (lip_y - hub_y) * sstep(0, 1, t) ** style.get("curve", .9)
            th = np.interp(t, [0, 1], style["depth"])
            secs = []
            for i in range(len(r)):
                a = base + spread[i]
                e, q = np.array([np.cos(a), 0, np.sin(a)]), np.array([-np.sin(a), 0, np.cos(a)])
                f = half[i]
                ring = [(-f, -th[i]), (-f, -.006), (-f * .55, 0), (f * .55, 0), (f, -.006), (f, -th[i])]
                secs.append([e * r[i] + q * u + np.array([0, y[i] + v, 0]) for u, v in ring])
            m = loft(secs, angle=25)
            if style.get("cut"):  # алмазная проточка лицевой грани
                top = m.n[m.t].mean(1)[:, 1] > .93
                node.add(style["cut"], Mesh(m.v, m.n, m.t[top]))
                node.add(style["mat"], Mesh(m.v, m.n, m.t[~top]))
            else:
                node.add(style["mat"], m)
    node.add(style["mat"], lathe([(.0005, hub_y + .001), (hub * .55, hub_y + .001), (hub * .95, hub_y - .010), (hub, hub_y - .05), (hub * .8, hub_y - .08), (.0005, hub_y - .08)], 48))
    node.add("Badge", lathe([(.0005, hub_y + .006), (.026, hub_y + .005), (.031, hub_y + .001)], 32))
    for k in range(5):
        a = np.radians(90 + 72 * k + 36)
        node.add("Dark", place(lathe([(.0005, .010), (.007, .010), (.0095, .004), (.0095, -.004)], 6), (.054 * np.cos(a), hub_y - .002, .054 * np.sin(a))))


def brake(disc_node, cal_node, radius, thick, cal_mat, front, y=.0):
    """Вентилируемый перфорированный диск и суппорт (суппорт не вращается)."""
    r0 = radius * .56
    for s in (1, -1):
        face = grid_plane(r0, radius, 24, 240, 0)
        d = np.full(len(face.v), 1.0)
        for ring, k in ((.64, 0), (.74, .33), (.84, .66), (.93, 0)):
            n = 24
            a = np.arctan2(face.z, face.x) - 2 * np.pi * k / n
            a = a - 2 * np.pi / n * np.round(a / (2 * np.pi / n))
            rr = np.hypot(face.x, face.z)
            d = np.minimum(d, np.hypot(rr - ring * radius, a * rr) - .0042)
        solid = face.cut(-d).solid(0, -.010)
        disc_node.add("Disc", place(solid if s > 0 else Mesh(solid.v * [1, -1, 1], solid.n * [1, -1, 1], solid.t[:, ::-1]), (0, y + s * thick / 2, 0)))
    for k in range(36):
        a = 360 * k / 36
        disc_node.add("Disc", place(box((radius * .78, 0, 0), (radius * .40, thick * .7, .004), .001, k=1), (0, y, 0), rot("y", a)))
    disc_node.add("Dark", lathe([(r0 + .01, y + .012), (r0 - .01, y + .030), (.03, y + .034), (.03, y - .02), (r0 + .01, y - .012)], 48))
    span, ra = (62 if front else 44), (radius * .70, radius * 1.09)
    a = np.radians(np.linspace(-span / 2, span / 2, 18))
    secs = []
    for q in a:
        k = 1 - .35 * (abs(q) / a[-1]) ** 4
        e = np.array([-np.cos(q), 0, np.sin(q)])
        wy = (thick / 2 + .042) * k
        ring = [(ra[0], -wy), (ra[0], wy), (ra[0] + .02, wy + .006), (ra[1] - .025, wy + .004), (ra[1], wy - .02), (ra[1], -wy + .02), (ra[1] - .025, -wy)]
        secs.append([e * rr + np.array([0, y + yy, 0]) for rr, yy in ring])
    cal_node.add(cal_mat, loft(secs, angle=35))


def wheels(B, c):
    wb, st = c["wheelbase"] / 2, c["wheel"]
    rf, wf, rr, wr = c["tire"]
    for name, x, s, r, w, tr, disc in (("FL", wb, 1, rf, wf, c["track"][0], c["brakes"][0]), ("FR", wb, -1, rf, wf, c["track"][0], c["brakes"][0]),
                                       ("RL", -wb, 1, rr, wr, c["track"][1], c["brakes"][1]), ("RR", -wb, -1, rr, wr, c["track"][1], c["brakes"][1])):
        at = (x, s * tr / 2, r)
        n, k = B.node("Wheel_" + name, at), B.node("Caliper_" + name, at)
        wheel(n, c, r, w, dict(st, rim=st["rims"][0 if x > 0 else 1]))
        brake(n, k, disc / 2, .036 if x > 0 else .028, c.get("caliper", "Caliper"), x > 0, -.035)
        if x < 0:  # суппорт сзади спереди от оси, спереди — позади
            for mat, ms in k.parts.items():
                k.parts[mat] = [place(m, rot=rot("y", 180)) for m in ms]
        for q in (n, k):
            for mat, ms in q.parts.items():
                q.parts[mat] = [place(m if s > 0 else m.mirrored(), at) for m in ms]


# ---------- салон ----------
def seat(B, x, y, z, style, width=.50, back=.66, recline=20, headrest=True, node="Body", bolster=1.0):
    """Сиденье: подушка и спинка с боковой поддержкой и простёжкой."""
    mat, accent = style["seat"], style["accent"]
    n = B.node(node)

    def cushion(length, wide, thick, wing, taper):
        secs = []
        for t in np.linspace(0, 1, 26):
            w = wide * (1 - taper * t ** 2)
            end = min(1, .55 + 1.6 * min(t, 1 - t) ** .5)
            a = np.linspace(-1, 1, 41)
            edge = sstep(.56, .84, np.abs(a))
            top = thick * end * .55 + wing * edge * bolster * end * (1 - sstep(.90, 1.0, np.abs(a)) * .7)
            quilt = .006 * np.abs(np.sin(t * np.pi * style["quilt"])) * (1 - sstep(.45, .58, np.abs(a)))
            top = top + quilt - .010 * np.exp(-((np.abs(a) - .56) / .025) ** 2)
            up = np.column_stack([a * w / 2, top])
            low = np.column_stack([a[::-1][1:-1] * w / 2 * .94, np.full(39, -thick * .45 * end)])
            secs.append([(t * length, u, v) for u, v in np.vstack([up, low])])
        return secs
    base, bk = cushion(.52, width, .15, .055, .04), cushion(back, width * 1.02, .12, .075, .20)
    R = rot("y", -6)
    B_ = rot("y", -(90 - recline) - 180 + 180)
    for secs, R_, at in ((base, R, (x - .06, y, z)), (bk, None, None)):
        s = np.array(secs, float)
        if at is not None:
            v = s @ R_.T + np.array(at)
        else:
            q = np.radians(recline)
            up, fwd = np.array([-np.sin(q), 0, np.cos(q)]), np.array([np.cos(q), 0, np.sin(q)])
            v = np.array([x - .09, y, z + .03]) + s[..., :1] * up + s[..., 1:2] * np.array([0, 1, 0]) + s[..., 2:] * fwd
        m = loft(v, angle=45)
        edge = np.abs(m.y - y) - width * .27
        n.add(accent, m.cut(edge))
        n.add(mat, m.cut(-edge))
    if headrest:
        q = np.radians(recline)
        top = np.array([x - .09, y, z + .03]) + (back + .10) * np.array([-np.sin(q), 0, np.cos(q)]) + np.array([.035, 0, 0])
        n.add(mat, box(top, (.10, .25, .17), .045, rot("y", -recline * .5), 5))
        for s in (.05, -.05):
            n.add("Chrome", tube([top + [-.01, s, -.06], top + [.02, s, -.17]], .006, 10))


def dashboard(B, c, style):
    """Торпедо: сечение тянется поперёк салона; форма задаётся стилем."""
    n = B.node("Body")
    w = c["cabin"]["half_width"]
    x0, z0 = c["cabin"]["dash"]         # задняя верхняя кромка
    prof = np.array(style["profile"])   # (назад-вперёд, вверх) от x0, z0
    ys = np.linspace(-w, w, 61)
    secs = []
    for y in ys:
        hood = style.get("binnacle", .02) * np.exp(-((y - .37) / .20) ** 4)
        curve_ = .05 * (y / w) ** 2
        p = prof.copy()
        p[:, 1] += hood * (p[:, 1] > -.12)
        secs.append(np.column_stack([x0 + p[:, 0] + curve_, np.full(len(p), y), z0 + p[:, 1]]))
    m = loft(secs, angle=35)
    if c["engine"].get("fit"):    # панель не выше кузова у основания стоек
        from scipy.spatial import cKDTree
        dx, dz = c["cabin"].get("shift", (0, 0))
        s = B.shell
        up = s.n[:, 2] > .1
        _, i = cKDTree(s.v[up][:, :2]).query(m.v[:, :2] + [dx, 0])
        m.v[:, 2] = np.minimum(m.v[:, 2], s.z[up][i] - dz - .030)
    zc = m.z - z0
    trim = np.maximum.reduce([zc - style["trim"][1], style["trim"][0] - zc, m.x - x0 - .06 - .05])
    n.add(style["trim_mat"], m.cut(trim))
    n.add(style["dash_mat"], m.cut(-trim))


def quad(center, w, h, tilt=0, yaw=0, name_uv=True):
    """Плоский экран лицом назад (к водителю)."""
    p = np.array([[0, w / 2, -h / 2], [0, -w / 2, -h / 2], [0, -w / 2, h / 2], [0, w / 2, h / 2]])
    m = Mesh(p, np.tile([-1.0, 0, 0], (4, 1)), np.array([[0, 2, 1], [0, 3, 2]]))
    return place(m, center, rot("z", yaw) @ rot("y", tilt))


def screen(B, node, center, w, h, tilt=0, yaw=0, mat="Screen", bezel=.012, frame="BlackGloss"):
    R = rot("z", yaw) @ rot("y", tilt)
    B.node(node).add(frame, box(np.array(center) + R @ [.009, 0, 0], (.016, w + bezel * 2, h + bezel * 2), .006, R))
    B.node(node).add(mat, quad(np.array(center) - R @ [.0005, 0, 0], w, h, tilt, yaw))


def vent(B, at, kind, w=.15, h=.055, yaw=0):
    n = B.node("Body")
    if kind == "turbine":
        R = rot("z", yaw)
        ring = lathe([(w / 2 - .008, 0), (w / 2, -.004), (w / 2 + .006, .002), (w / 2, .03), (w / 2 - .008, .03)], 40, "x", True)
        n.add("Chrome", place(ring, at, R))
        n.add("Dark", place(lathe([(.0005, .022), (w / 2 - .004, .022)], 40, "x"), at, R))
        for k in range(9):
            n.add("BlackGloss", place(place(box((0, 0, w * .23), (.012, .004, w * .40), .001, k=1), rot=rot("x", 40 * k)), at, R))
        n.add("Chrome", place(lathe([(.0005, -.006), (.012, -.004), (.014, .012)], 24, "x"), at, R))
    else:
        R = rot("z", yaw)
        n.add("Dark", box(np.array(at) + [.02, 0, 0], (.03, w, h), .004, R, 1))
        for z in np.linspace(-h / 2 + .008, h / 2 - .008, 5):
            n.add("BlackGloss", box(np.array(at) + [.004, 0, z], (.016, w - .006, .0025), .001, R, 1))
        n.add("Chrome", box(np.array(at) + [.003, 0, h / 2 + .002], (.012, w + .006, .003), .0012, R, 1), box(np.array(at) + [.003, 0, -h / 2 - .002], (.012, w + .006, .003), .0012, R, 1))


def steering(B, c, style):
    """Руль отдельным узлом: ось вращения наклонена, код крутит узел вокруг неё."""
    at, tilt = np.array(c["cabin"]["wheel"]), style.get("wheel_tilt", 24)
    n = B.node("SteeringWheel", at)
    R0 = .183
    a = np.linspace(0, 2 * np.pi, 97)[:-1]
    flat = style.get("flat", 0)
    secs = []
    for q in a:
        r = R0 if not flat else min(R0, (R0 - flat) / max(1e-6, -np.sin(q)) if np.sin(q) < -.5 else R0)
        c0, e = np.array([0, r * np.cos(q), r * np.sin(q)]), np.array([0, np.cos(q), np.sin(q)])
        g = .0165 + .003 * np.exp(-((np.abs(np.cos(q)) - .92) / .12) ** 2)
        secs.append([c0 + e * g * np.cos(p) + np.array([1, 0, 0]) * g * 1.12 * np.sin(p) for p in np.linspace(0, 2 * np.pi, 18, endpoint=False)])
    secs.append(secs[0])
    rim = loft(secs, caps=False, angle=60)
    if np.einsum("ij,ij->i", rim.v[rim.t[:, 0]], np.cross(rim.v[rim.t[:, 1]], rim.v[rim.t[:, 2]])).sum() < 0:
        rim = Mesh(rim.v, -rim.n, rim.t[:, ::-1])
    parts = [("Leather", rim.cut(np.abs(rim.y) - .125)), (style.get("grip", "Alcantara"), rim.cut(.125 - np.abs(rim.y)))]
    parts.append(("Leather", box((-.012, 0, -.004), (.060, .150, .115), .028, k=5)))
    for s in (1, -1):
        parts.append((style.get("spoke_mat", "BlackGloss"), box((.004, s * .115, .005), (.022, .11, .040), .009)))
        parts.append(("Dark", box((-.008, s * .105, .007), (.006, .062, .030), .003)))
        parts.append((style.get("paddle", "Carbon"), box((.040, s * .115, .035), (.005, .055, .10), .002)))
        for k in range(3):
            parts.append(("Metal", box((-.0115, s * (.085 + .02 * k), .007), (.003, .012, .012), .001, k=1)))
    for s in ((1, -1) if style.get("double_spoke") else (0,)):
        parts.append((style.get("spoke_mat", "BlackGloss"), box((.004, s * .035, -.105), (.018, .026, .12), .006, rot("x", s * 14))))
    parts.append(("Badge", place(lathe([(.0005, -.006), (.017, -.005), (.021, 0)], 32, "x"), (-.040, 0, 0))))
    if style.get("m_buttons"):
        for s in (1, -1):
            parts.append(("EngineRed", box((-.012, s * .072, .040), (.010, .026, .012), .003, k=1)))
    if style.get("rotary"):
        for s in (1, -1):
            parts.append(("Chrome", place(lathe([(.0005, -.014), (.015, -.012), (.017, .006)], 28, "x"), (-.006, s * .088, -.055))))
    n.axis = None
    for mat, m in parts:
        n.add(mat, place(m, at, rot("y", tilt)))
    col = [at + rot("y", tilt) @ np.array([d, 0, 0]) for d in (.03, .34)]
    B.node("Body").add("Dark", tube(col, [.045, .055], 20))
    for s in (1, -1):
        B.node("Body").add("Plastic", tube([at + rot("y", tilt) @ np.array([.062, 0, .02]), at + rot("y", tilt) @ np.array([.058, s * .17, .035])], [.011, .008], 10))


def pedals(B, c, y=.37):
    x, z = c["cabin"]["pedals"]
    for name, dy, w, h in (("Pedal_Brake", .02, .085, .060), ("Pedal_Throttle", -.11, .050, .150)):
        pivot = (x + .05, y + dy, z + .22)
        n = B.node(name, pivot)
        n.add("Metal", box((x, y + dy, z + .06), (.010, w, h), .004, rot("y", 28)))
        for k in np.linspace(-.35, .35, 4):
            n.add("Rubber", box(np.array([x, y + dy, z + .06]) + rot("y", 28) @ [-.006, 0, k * h], (.004, w * .8, .007), .0015, rot("y", 28), 1))
        n.add("Dark", tube([(x + .008, y + dy, z + .08), (x + .06, y + dy, z + .15), pivot], .008, 10))
    B.node("Body").add("Metal", box((x + .02, y + .19, z + .07), (.010, .075, .24), .004, rot("y", 35)))


def shifted(B, fn, by):
    """Собрать детали в обычных координатах и сдвинуть всё новое (вместе с осями узлов) на вектор."""
    old = {n: {m: len(q) for m, q in node.parts.items()} for n, node in B.nodes.items()}
    fn()
    for name, node in B.nodes.items():
        if name not in old:
            node.pivot = node.pivot + np.array(by, float)
        for mat, q in node.parts.items():
            k = old.get(name, {}).get(mat, 0)
            q[k:] = [place(m, by) for m in q[k:]]


def interior(B, c):
    dx, dz = c["cabin"].get("shift", (0, 0))
    shifted(B, lambda: cabin(B, c), (dx, 0, dz))


def cabin(B, c):
    k, st = c["cabin"], c["style"]
    n, w, wb = B.node("Body"), k["half_width"], c["wheelbase"] / 2
    x0, z0 = k["dash"]
    floor, x_rear = k.get("floor", .235), k["rear_seat"][0]
    # Пол, моторный щит, тоннель, пороги.
    n.add("Carpet", box(((x0 + .32 + x_rear - .15) / 2, 0, floor - .02), (x0 + .32 - x_rear + .15, w * 2, .04), .01))
    n.add("Carpet", box((x0 + .40, 0, (floor + .77) / 2), (.04, w * 2, .81 - floor), .01, rot("y", 14)))
    n.add("Carpet", box((-.25, 0, floor + .08), (1.75, .28, .20), .05))
    for s in (1, -1):
        n.add("Plastic", box((-.12, s * (w - .01), floor + .05), (1.80, .10, .16), .03))
        n.add("Carbon" if st.get("carbon_sill") else "Metal", box((.28, s * (w + .012), floor + .133), (.75, .045, .004), .001, k=1))
        xp = k.get("post", -.262)
        n.add("Plastic", box((xp, s * (w - .035), .66), (.13, .045, .74), .02, rot("x", s * 3)))    # средняя стойка
        n.add("Belt", tube([(xp, s * (w - .062), 1.16), (xp + .007, s * (w - .058), .40)], .0025, 8), box((xp, s * (w - .066), .78), (.048, .002, .74), .0008, k=1))
    # Консоль.
    top = k.get("console", .60)
    prof = [(-.62, top - .02), (-.60, top + .035), (-.22, top + .035), (-.18, top - .035), (.20, top - .015), (x0 - .02, top + .10), (x0 + .12, top + .10), (x0 + .12, floor), (-.62, floor)]
    n.add(st["dash_mat"], extrude(prof, -.105, .105, .012))
    n.add(st["trim_mat"], box((.01, 0, top - .020), (.36, .165, .006), .003, rot("y", -3)))
    n.add("Leather", box((-.41, 0, top + .045), (.37, .20, .035), .015))
    for y in (.040, -.040):
        n.add("Dark", place(lathe([(.034, .004), (.036, 0), (.034, -.05), (.0005, -.05)], 28, "z"), (.13, y, top - .008)))
    selector(B, st, (-.01, 0, top - .016))
    dashboard(B, c, st)
    st["layout"](B, c, x0, z0)
    steering(B, c, st)
    pedals(B, c)
    fs, rs = k["front_seat"], k["rear_seat"]
    for y in (.37, -.37):
        seat(B, fs[0], y, fs[1], st, .53, .66, 21, True)
        n.add("Dark", box((fs[0] + .16, y, max(fs[1] - .11, floor + .03)), (.44, .40, .08), .02))
        if not k.get("two_seat"):
            seat(B, rs[0], y, rs[1], st, .56, k.get("rear_back", .60), 26, k.get("rear_heads", True), bolster=.45)
    if not k.get("two_seat"):
        seat(B, rs[0], 0, rs[1] + .015, st, .24, k.get("rear_back", .60) - .04, 26, False, bolster=.1)
    # Обивка дверей, не ниже кромки двери.
    lo = max(.30, c.get("door_z", .0) + .06 - k.get("shift", (0, 0))[1])
    for tag, s in (("L", 1), ("R", -1)):
        for name, (xa, xb) in k.get("cards", dict(Door_F=(-.235, .70), Door_R=(-.98, -.30))).items():
            if name + tag not in B.nodes:
                continue
            card = lambda y0, z1, z2, dx=.0: loft([[(xa + dx, s * yy, z) for yy, z in q] for q in [[(y0, z1), (y0 - .02, (z1 + z2) / 2), (y0 - .008, z2), (y0 + .03, z2), (y0 + .03, z1)]]] + [[(xb - dx, s * yy, z) for yy, z in [(y0, z1), (y0 - .02, (z1 + z2) / 2), (y0 - .008, z2), (y0 + .03, z2), (y0 + .03, z1)]]], angle=30)
            d = B.node(name + tag)
            yd = w + .008
            d.add("Leather", card(yd, .62, .945))
            d.add(st["accent"], card(yd + .004, max(.42, lo + .03), .66))
            d.add("Plastic", card(yd + .008, lo, max(.44, lo + .05)))
            d.add(st["trim_mat"], box(((xa + xb) / 2, s * (yd - .022), .800), ((xb - xa) * .82, .008, .030), .003))
            d.add("Ambient", box(((xa + xb) / 2, s * (yd - .021), .782), ((xb - xa) * .82, .004, .004), .001, k=1))
            d.add("Leather", box(((xa + xb) / 2 - .02, s * (yd - .045), .660), ((xb - xa) * .60, .065, .045), .020))
            d.add("Chrome", box((xb - .20, s * (yd - .030), .835), (.11, .012, .022), .005))
            d.add("Dark", place(lathe([(.0005, .002), (.075, 0), (.080, -.006)], 36), (xb - .13, s * (yd - .010), max(.46, lo + .11)), None if s < 0 else rot("z", 180)))
            for q in range(2 if name == "Door_R" else 4):
                d.add("Metal", box((xb - .30 - .035 * q, s * (yd - .058), .688), (.022, .014, .008), .002, k=1))
    # Полка, козырьки, зеркало заднего вида, плафон.
    if k.get("shelf"):
        n.add("Fabric", box((k["shelf"][0], 0, k["shelf"][1]), (k["shelf"][2], w * 1.75, .02), .006))
    n.add("Fabric", box((x_rear - .24, 0, .60), (.03, w * 1.9, .66), .01, rot("y", 24 - 48)))
    mx, mz = k["inner_mirror"]
    n.add("BlackGloss", box((mx, 0, mz), (.026, .245, .066), .012, rot("z", 0)), tube([(mx + .01, 0, mz + .01), (mx + .07, 0, mz + .055)], .010, 10))
    n.add("Mirror", quad((mx - .0135, 0, mz), .228, .052))
    for y in (.37, -.37):
        n.add("Fabric", box((mx - .16, y, mz + .075), (.15, .33, .014), .006, rot("y", 16)))
    n.add("Plastic", box((mx - .14, 0, mz + .085), (.16, .12, .022), .008, rot("y", 12)))


def selector(B, st, at):
    n, kind, a = B.node("Body"), st.get("selector", "bmw"), np.array(at)
    if kind == "bmw":
        n.add("Leather", loft([[(a[0] + dx + .024 * np.cos(q) * r, a[1] + .020 * np.sin(q) * r, a[2] + z) for q in np.linspace(0, 2 * np.pi, 20, endpoint=False)] for z, r, dx in ((0, .55, 0), (.03, .6, -.002), (.055, .95, -.010), (.085, 1.15, -.022), (.105, .9, -.030), (.112, .4, -.032))]))
        n.add("Chrome", place(lathe([(.034, 0), (.036, .004), (.034, .006), (.030, .004)], 32, "z", True), a))
        n.add("Dark", place(lathe([(.0005, .012), (.026, .012), (.029, .008), (.029, 0)], 36, "z"), a + [-.12, -.035, 0]))
    elif kind == "audi":
        n.add("Leather", box(a + [0, .0, .035], (.10, .062, .034), .014, rot("y", -6)))
        n.add("Metal", box(a + [-.01, 0, .014], (.055, .04, .03), .006))
    else:
        n.add("Dark", box(a + [-.02, 0, .012], (.12, .075, .018), .008))      # тачпад AMG
        n.add("Chrome", box(a + [-.02, 0, .0225], (.105, .06, .002), .001, k=1))
        for q in range(4):
            n.add("Metal", box(a + [.06, -.045 + .03 * q, .004], (.018, .022, .008), .002, k=1))


def liner(B, c, hole):
    """Обивка крыши и стоек: та же поверхность кузова, сдвинутая внутрь."""
    xa, xb = c["cabin"]["liner"]
    m = B.shell.cut(np.maximum.reduce([c["cabin"].get("liner_z", .99) - B.shell.z, xa - B.shell.x, B.shell.x - xb, .03 - B.shell.hd]))
    for f in hole:
        m = m.cut(-(f(m) + .006))
    B.node("Body").add("Fabric", Mesh(m.v - m.n * .028, -m.n, m.t[:, ::-1]))


# ---------- мотор и подкапотное пространство ----------
BLOCKS = dict(v6=(2, 3), v8=(2, 4), v10=(2, 5), i4=(1, 4), i5=(1, 5), i6=(1, 6))


def engine_bay(B, c):
    e = c["engine"]
    if e.get("mid"):
        return mid_bay(B, c)
    lift = e.get("lift", 0)
    if e.get("fit"):        # проверить на пустой сборке, не упирается ли мотор в капот, и опустить
        lift -= max(0, .022 + over_shell(B, lambda T: front_bay(T, c)) + lift)
    shifted(B, lambda: front_bay(B, c), (0, 0, lift))


def over_shell(B, fn):
    """На сколько детали выше поверхности кузова над ними."""
    from scipy.spatial import cKDTree
    s = B.shell
    up = s.n[:, 2] > .2
    T = Builder(s)
    fn(T)
    v = np.vstack([m.v for node in T.nodes.values() for q in node.parts.values() for m in q])
    v = v[v[:, 2] > .55]
    _, i = cKDTree(s.v[up][:, :2]).query(v[:, :2])
    return float((v[:, 2] - s.z[up][i]).max())


def tub(B, x, z, size, mat="Carpet"):
    """Открытый сверху короб: передний багажник."""
    n, (l, w, h) = B.node("Body"), size
    n.add(mat, box((x, 0, z), (l, w, .02), .006))
    for s in (1, -1):
        n.add(mat, box((x, s * w / 2, z + h / 2), (l, .02, h), .006), box((x + s * l / 2, 0, z + h / 2), (.02, w, h), .006))


def mid_bay(B, c):
    """Мотор за сиденьями: перегородка, ванна отсека, блок, рама; спереди багажник."""
    e, n = c["engine"], B.node("Body")
    x, zt = e["x"], e["top"]
    n.add("Dark", box((x, 0, .30), (1.00, 1.10, .03), .01), box((x + .46, 0, .56), (.03, 1.20, .50), .01))
    for s in (1, -1):
        n.add("Dark", box((x, s * .60, .50), (1.10, .03, .40), .01))
        n.add("Metal", tube([(x + .45, s * .50, zt + .02), (x - .05, s * .42, zt - .02), (x - .55, s * .20, zt - .04)], .018, 14))
        n.add("Plastic", box((x + .10, s * .45, zt - .10), (.40, .18, .14), .04))
    shifted(B, lambda: block(B, e, n, 0, .84), (x, 0, zt - .84))
    front = c["wheelbase"] / 2
    tub(B, front + .02, .38, (.62, .86, c.get("frunk", .28)))
    for s in (1, -1):
        n.add("Dark", box((front + .02, s * .56, .56), (.80, .06, .16), .02))


def front_bay(B, c):
    e, n = c["engine"], B.node("Body")
    x, w = e["x"], .60
    zt = e["top"]
    n.add("Dark", box((x, 0, .40), (.95, 1.10, .03), .01), box((x - .52, 0, .62), (.03, 1.25, .46), .01))
    for s in (1, -1):
        n.add("Dark", box((x, s * .60, .52), (1.0, .03, .30), .01), box((x + .12, s * .57, .70), (1.10, .09, .07), .02))
        n.add("Engine", place(lathe([(.0005, .05), (.045, .05), (.075, .03), (.085, 0), (.085, -.12)], 32, "z"), (c["wheelbase"] / 2 - .04, s * .56, zt - .02)))
        for q in range(3):
            a = 2 * np.pi * q / 3
            n.add("Metal", place(lathe([(.0005, .012), (.008, .012), (.008, 0)], 6, "z"), (c["wheelbase"] / 2 - .04 + .06 * np.cos(a), s * .56 + .06 * np.sin(a), zt - .002)))
    # Радиатор с вентиляторами.
    xr = x + .60
    n.add("Metal", box((xr, 0, .50), (.05, 1.05, .40), .01))
    for y in (.26, -.26):
        n.add("Plastic", place(lathe([(.17, .02), (.19, .02), (.19, -.02), (.17, -.02)], 40, "x", True), (xr - .05, y, .50)))
        for q in range(7):
            n.add("Plastic", place(place(box((0, 0, .095), (.006, .045, .15), .002, rot("z", 28), 1), rot=rot("x", 360 * q / 7)), (xr - .05, y, .50)))
    block(B, e, n, x, zt, xr)
    if e.get("layout") == "ev":
        return
    # Навесное: аккумулятор, бачки, ремень, щит.
    n.add("Dark", box((x - .40, -.42, .72), (.20, .26, .17), .015), box((x - .41, .42, .74), (.17, .20, .12), .03))
    n.add("Orange", place(lathe([(.0005, .02), (.024, .018), (.026, 0)], 24, "z"), (x - .36, -.36, .815)))
    n.add("Metal", place(lathe([(.0005, .015), (.030, .013), (.032, 0)], 24, "z"), (x + .22, -.20, .73)))


def cover(n, cov, x, zt, R=None):
    """Крышка мотора: форма и цвет свои у каждой машины."""
    put = lambda m: place(m, (x, 0, 0), R)
    n.add(cov["mat"], put(place(extrude(np.array(cov["outline"]), 0, .035, .012, "xy"), (0, 0, zt - .035))))
    for y in cov.get("ribs", []):
        n.add(cov.get("rib_mat", cov["mat"]), put(box((0, y, zt + .002), (cov.get("rib_len", .42), .018, .012), .005)))
    for (px, py, sx, sy, mat) in cov.get("plates", []):
        n.add(mat, put(box((px, py, zt + .003), (sx, sy, .010), .004)))


def inline(B, e, n, x, zt, xr, count):
    """Рядный мотор: блок, головка, катушки, коллектор с турбиной и ресивер; across — стоит поперёк."""
    R = rot("z", 90) if e.get("across") else None
    put = lambda m: place(m, (x, 0, 0), R)
    pitch, L = .100, .100 * count + .10
    n.add("Engine", put(box((0, 0, .48), (L, .22, .34), .03)))
    n.add(e["head_mat"], put(box((0, 0, .70), (L, .25, .13), .03)))
    for q in range(count):
        xx = (q - (count - 1) / 2) * pitch
        n.add("Dark", put(place(lathe([(.0005, .03), (.018, .028), (.020, 0)], 16, "z"), (xx, .03, .770))))
        n.add("Metal", put(tube(bezier([(xx, -.12, .68), (xx * .8, -.21, .66), (xx * .55, -.25, .56)], 10), .019, 12)))
        n.add(e["pipe_mat"], put(tube(bezier([(xx, .12, .70), (xx, .19, .73), (xx, .25, .69)], 10), .022, 12)))
    n.add(e["pipe_mat"], put(box((0, .30, .68), (L * .92, .12, .13), .05)))
    if e.get("turbo"):
        for dx in (.13, -.13) if count == 6 else (0,):
            n.add("Metal", put(place(lathe([(.03, -.05), (.075, -.045), (.085, -.01), (.075, .03), (.04, .045), (.03, .05)], 32, "x"), (dx, -.28, .55))))
        n.add(e["pipe_mat"], tube(bezier([(xr - .10, -.40, .55), (x + .20, -.42, .66), (x, -.40, .60)], 18), .036, 18))
    n.add("Plastic", box((xr - .16, .40, zt - .06), (.24, .30, .14), .04))
    n.add(e["pipe_mat"], tube(bezier([(xr - .16, .36, zt - .05), (x + .10, .34, zt - .06), (x + .02, .30, .72)], 18), .038, 18))
    cover(n, e["cover"], x, zt, R)


def block(B, e, n, x, zt, xr=None):
    """Мотор по раскладке: V6, V8, V10, рядный или электрический."""
    kind = e.get("layout", "v8")
    xr = x + .60 if xr is None else xr
    if kind == "ev":
        n.add("Metal", box((x, 0, .50), (.42, .62, .28), .04), box((x - .28, .22, .66), (.20, .34, .14), .02))
        for s in (1, -1):
            n.add("Orange", tube(bezier([(x + .10, s * .16, .64), (x - .10, s * .30, .72), (x - .36, s * .26, .70)], 20), .012, 12))
        return cover(n, e["cover"], x, zt)
    banks, count = BLOCKS[kind]
    if banks == 1:
        return inline(B, e, n, x, zt, xr, count)
    # Блок, головки, турбины в развале, впуск и выпуск.
    L = .54 + (count - 4) * .12
    n.add("Engine", box((x, 0, .47), (L + .02, .34, .24), .03))
    for s in (1, -1):
        R = rot("x", s * -45)
        n.add("Engine", box((x, s * .17, .58), (L, .19, .20), .02, R))
        n.add(e["head_mat"], box((x, s * .235, .655), (L + .01, .17, .06), .022, R))
        for q in range(count):
            xx = x + (q - (count - 1) / 2) * .133
            n.add("Dark", place(place(lathe([(.0005, .03), (.020, .028), (.022, 0)], 16, "z"), rot=R), (xx, s * .265, .690)))
            n.add("Metal", tube(bezier([(xx, s * .28, .56), (xx + .01, s * .37, .53), (xx - .03, s * .39, .45)], 10), .020, 12))
        if e.get("turbo", True):
            n.add("Metal", place(lathe([(.03, -.05), (.075, -.045), (.085, -.01), (.075, .03), (.04, .045), (.03, .05)], 32, "x"), (x - .06 + .2 * (s > 0), s * .06, .72)))
        n.add(e["pipe_mat"], tube(bezier([(xr - .12, s * .47, .66), (xr - .26, s * .44, zt - .02), (x + .20, s * .33, zt - .01), (x + .05, s * .15, zt - .04)], 24), .036, 18))
        n.add("Plastic", box((xr - .16, s * .42, zt - .04), (.24, .24, .13), .035))
        n.add("Belt", tube(bezier([(xr - .02, s * .30, .74), (x + .3, s * .26, .72), (x + .24, s * .18, .62)], 16), .018, 12))
    cover(n, e["cover"], x, zt)
    for y, z, r in ((0, .44, .075), (.13, .54, .045), (-.13, .54, .05), (0, .62, .06)):
        n.add("Metal", place(lathe([(.0005, .012), (r * .3, .012), (r, .008), (r, -.012), (.0005, -.012)], 32, "x"), (x + .30, y, z)))
    n.add("Belt", tube([(x + .30, .08, .44), (x + .30, .175, .54), (x + .30, .06, .67), (x + .30, -.06, .67), (x + .30, -.18, .54), (x + .30, -.08, .44), (x + .30, .08, .44)], .009, 8))


# ---------- днище ----------
def underbody(B, c):
    shifted(B, lambda: floor_pan(B, c), (0, 0, c.get("raise", 0)))
    suspension(B, c)


def floor_pan(B, c):
    n, wb, z = B.node("Body"), c["wheelbase"] / 2, .165
    e = c["engine"]
    lift = c.get("raise", 0)
    tail = min(.62, -c["rear"] - wb - .21 - c.get("pan_gap", 0) * 1.1)
    nose = c["front"] - wb - .11 - c.get("pan_gap", .139)
    sill = c["width"] / 2 - c.get("pan_side", .13)
    for s in (1, -1):
        n.add("Plastic", box((0, s * (sill / 2 + .10), z), (2 * wb - .86, sill - .20, .012), .005))
        for q in np.linspace(-.8, .8, 9):  # рёбра жёсткости панелей
            n.add("Plastic", box((q, s * (sill / 2 + .10), z - .007), (.018, sill - .26, .008), .003, k=1))
        n.add("Dark", box((0, s * (sill + .015), z + .012), (2 * wb - .86, .06, .05), .015))
    n.add("Plastic", box((wb + .11 + nose / 2, 0, z + .01), (nose, 1.05, .012), .005), box((wb - .22, 0, z + .005), (.55, .95, .012), .005))
    for q in range(5):
        n.add("Dark", box((wb + .28, -.30 + .15 * q, z + .002), (.10, .10, .006), .002, k=1))
    xb = -wb
    pipe = "Metal"
    if e.get("layout") == "ev":      # батарея вместо выхлопа
        n.add("Metal", box((0, 0, z + .03), (2 * wb - .95, c["width"] - .52, .05), .012))
        return
    for s in (1, -1):
        if e.get("mid"):
            n.add(pipe, tube(bezier([(e["x"], s * .25, .32), (xb - .05, s * .30, .30), (c["muffler"][0] + .1, s * .30, .32)], 24), .034, 18))
        else:
            n.add(pipe, tube(bezier([(wb - .30, s * .16, .30), (wb - .55, s * .11, .235), (.3, s * .075, .222), (-.7, s * .075, .222), (-1.05, s * .11, .225), (xb + .10, s * .20, .245), (xb - .32, s * .36, .30)], 48), .034, 18))
        for x, l, r in () if e.get("mid") else ((.62, .34, .058), (-.35, .46, .062)):
            n.add(pipe, place(lathe([(.034, -l / 2), (r, -l / 2 + .05), (r, l / 2 - .05), (.034, l / 2)], 28, "x"), (x, s * .085, .228)))
        n.add(pipe, box((c["muffler"][0], s * c["muffler"][1], .335), (.30, .50, .17), .07, k=6))
        for tip in c["tips"]:
            n.add(pipe, tube([(c["muffler"][0] - .12, s * abs(tip[0]), .325), (tip[2] + .10, s * abs(tip[0]), tip[1] - lift)], .036, 16))
    if not e.get("mid"):
        n.add("Dark", tube([(wb - .75, 0, .285), (xb + .16, 0, .29)], .032, 18))
        n.add("Engine", place(lathe([(.03, -.14), (.09, -.10), (.13, -.02), (.12, .06), (.05, .14)], 28, "x"), (xb, 0, .30)), box((wb - .52, 0, .30), (.50, .26, .20), .05))
    n.add("Plastic", box((xb + .42, 0, .27), (.34, .95, .11), .04), box((xb - .21 - tail / 2, 0, z + .09), (tail, .95, .015), .005))


def suspension(B, c):
    n, wb = B.node("Body"), c["wheelbase"] / 2
    xb = -wb
    for s in (1, -1):
        # Рычаги, пружины, амортизаторы.
        for x, tr, r in ((wb, c["track"][0], c["tire"][0]), (xb, c["track"][1], c["tire"][2])):
            hub = np.array([x, s * (tr / 2 - .13), r])
            for dx in (.20, -.20):
                n.add("Metal", tube([(x + dx, s * .32, r - .10), hub + [0, 0, -.11]], [.020, .024], 12))
                n.add("Metal", tube([(x + dx * .7, s * .42, r + .14), hub + [0, 0, .12]], .015, 12))
            n.add("Engine", box(hub, (.12, .07, .26), .025))
            n.add("Dark", tube([(x, s * .12, r - .02), hub], .017, 14))
            t = np.linspace(0, 1, 90)
            coil = np.column_stack([x + .052 * np.cos(t * 7 * 2 * np.pi), np.full(90, s * .50) + .052 * np.sin(t * 7 * 2 * np.pi), r - .06 + .30 * t])
            n.add("Orange" if c.get("coil") else "Metal", tube(coil, .0065, 8))
            n.add("Dark", tube([(x, s * .50, r - .10), (x, s * .50, r + .28)], .024, 14))
    for x in (wb, xb):
        n.add("Dark", box((x + .20, 0, .235), (.08, .74, .05), .015), box((x - .20, 0, .235), (.08, .74, .05), .015))
