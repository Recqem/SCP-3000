"""BMW M5 Competition (F90 LCI). Габариты: 4,966 x 1,903 x 1,469 м, база 2,982 м, колея 1,625/1,594 м (данные BMW)."""
CAR = dict(
    id="m5f90", wheelbase=2.982, front=2.36, rear=-2.61, track=(1.625, 1.594), tire=(.350, .275, .354, .285),
    width=1.903, corner=(1.55, -1.75), corner_power=(2.5, 2.7),
    half_width=[(-2.6, .895), (-2.1, .925), (-1.5, .945), (-.9, .925), (0, .920), (.9, .922), (1.5, .940), (2.0, .915), (2.4, .880)],
    shoulder=[(-2.62, 1.00), (-2.2, 1.005), (-1.5, .985), (-.8, .950), (0, .925), (.9, .900), (1.5, .870), (1.9, .825), (2.36, .755)],
    sill=[(-2.62, .30), (-2.2, .24), (-1.5, .20), (-1, .175), (1, .165), (1.5, .17), (2.0, .165), (2.4, .175)],
    # доля высоты боковины -> смещение от максимальной полуширины
    side_profile=[(0, -.075), (.06, -.030), (.14, -.022), (.22, -.040), (.40, -.030), (.60, -.012), (.74, .004), (.86, -.004), (1, -.050)],
    nose=[(.15, 2.24), (.22, 2.325), (.32, 2.35), (.45, 2.345), (.58, 2.345), (.68, 2.325), (.76, 2.27), (.80, 2.22)],
    tail=[(.25, -2.42), (.33, -2.52), (.45, -2.585), (.58, -2.60), (.70, -2.565), (.82, -2.53), (.93, -2.535), (1.03, -2.56)],
    deck=[(-2.62, 1.095), (-2.45, 1.108), (-2.2, 1.09), (-1.8, 1.07), (-1, 1.0), (.5, 1.02), (.9, 1.025), (1.2, .995), (1.6, .940), (2.0, .865), (2.2, .805), (2.36, .75)],
    roof=[(-3.0, .55), (-2.4, .90), (-2.05, 1.075), (-1.8, 1.19), (-1.5, 1.312), (-1.2, 1.395), (-.8, 1.448), (-.35, 1.469), (0, 1.455), (.25, 1.405), (.5, 1.285), (.98, 1.02), (1.5, .72)],
    belt=[(-2.6, 1.02), (-1.6, 1.015), (-.9, .995), (0, .965), (.8, .935), (1.4, .91)],
    belt_inset=[(-2.6, .10), (-1.9, .08), (-1.2, .040), (0, .030), (1, .035), (1.5, .06)],
    tumble=(.20, .62), bow=(.30, .22, .055), flare=(.020, .026), rail_radius=.075, c_pillar=(-1.9, -1.25), c_pillar_blend=.10,
    creases=[
        dict(x=(-2.3, 1.2), z=[(-2.5, .86), (-1.5, .835), (0, .79), (1.2, .755)], depth=.010, above=.10, below=.028),
        dict(x=(-.95, .75), z=[(-1, .36), (1, .31)], depth=.012, above=.05, below=.05),
    ],
)


def deck_detail(x, y):
    import numpy as np
    from shell import sstep
    a = np.abs(y)
    hood = sstep(1.0, 1.25, x) * (1 - sstep(2.05, 2.3, x))
    k = .30 + (1.7 - x) * .10       # рёбра капота расходятся к лобовому стеклу
    dome = hood * (.013 * (1 - sstep(k, k + .05, a)) - .006 * np.exp(-((a - k - .10) / .06) ** 2))
    lip = .010 * sstep(-2.40, -2.50, x) * (1 - sstep(.70, .80, a))  # кромка багажника
    return dome + lip


CAR["deck_detail"] = deck_detail


def sculpt(m):
    import numpy as np
    from shell import sstep, poly
    d = np.zeros(len(m.v))
    f, z = m.x > .9, m.z
    low = z < .95
    # Нос: полка под фарами, утопленные угловые воздухозаборники, выступающая губа.
    on = f & low
    d += np.where(on, .012 * np.exp(-((z - .50) / .05) ** 2) * (1 - sstep(.9, 1.1, m.u)), 0)
    pocket = poly([(.46, .19), (.96, .19), (1.05, .30), (1.02, .43), (.80, .46), (.56, .435), (.50, .36)], .03)(m.u, z)
    d -= np.where(on, .022 * sstep(.018, -.018, pocket), 0)
    d += np.where(on, .018 * (1 - sstep(.19, .225, z)) * (1 - sstep(1.0, 1.15, m.u)), 0)
    around = poly([(-.36, .49), (.36, .49), (.37, .75), (-.37, .75)], .04)(m.u, z)
    d += np.where(on, .014 * sstep(.05, -.01, around), 0)
    # Корма: ниша крышки багажника, ступень бампера, подрез над диффузором.
    r = (m.x < -1.7) & (z < 1.06)
    d -= np.where(r, .014 * sstep(.02, -.03, poly([(-.62, .655), (.62, .655), (.70, .905), (-.70, .905)], .02)(m.ur, z)) * (1 - sstep(.40, .62, m.ur)), 0)
    d += np.where(r, .016 * np.exp(-((z - .60) / .045) ** 2) * (1 - sstep(1.05, 1.35, m.ur)), 0)
    d -= np.where(r, .012 * np.exp(-((z - .50) / .03) ** 2) * (1 - sstep(.95, 1.1, m.ur)), 0)
    return d


CAR["sculpt"] = sculpt

CAR.update(mirror=(.60, .950, 1.035), mirror_mat="Carbon", hinge_front=(.79, .90, .6), backlight_node="Body")


def exterior(B, c):
    import numpy as np
    from builder import both, minus, band, grow, any_of, side, front, rear, left, right, poly, circle, tube, bezier, Mesh, place, rot, box
    from common import arches, glazing, doors, window, exhaust, grille, lamp, projector, shut_line, zone, on_surface, badge_disc
    sh = B.shell
    # --- Передок: контуры в координатах (расстояние от оси по кузову, высота).
    kidney = front(poly([(.030, .520), (.300, .500), (.352, .560), (.345, .665), (.270, .722), (.030, .735)], .030))
    head = front(poly([(.375, .598), (.62, .592), (.90, .604), (1.06, .668), (1.17, .762), (.98, .742), (.70, .712), (.372, .700)], .012))
    low = front(poly([(-.42, .225), (.42, .225), (.355, .350), (-.355, .350)], .020))
    corner = front(poly([(.52, .235), (.93, .225), (1.00, .30), (.985, .405), (.80, .430), (.60, .405), (.66, .360), (.56, .300)], .014))
    for f in (kidney, head, low, corner):
        B.hole(f)
    frame = lambda m: np.maximum(kidney(m) - .014, -kidney(m))
    B.hole(frame)
    B.on("Body", frame, "BlackGloss", .010, -.06)
    grille(B, "Body", kidney, .018, "vertical", wall=.007, pitch=.036, back=.10)
    grille(B, "Body", low, .02, "honey", size=.030, wall=.005)
    grille(B, "Body", corner, .045, "honey", size=.030, wall=.005, back=.10)
    # Горизонтальная лопатка в угловом воздухозаборнике.
    B.on("Body", front(poly([(.60, .300), (.985, .315), (.985, .335), (.62, .322)], .004)), "BlackGloss", .0, -.05)
    lamp(B, "Body", head)
    for a, z in ((.60, .652), (.83, .664)):
        for s in (1, -1):
            p, n = on_surface(B, a, z, True, s)
            projector(B, "Body", p - n * .050, .027, np.degrees(np.arctan2(n[1], n[0])) * .5)
    # Ходовые огни: два ломаных угла.
    drl = any_of(front(poly([(.47, .618), (.70, .614), (.735, .690), (.722, .690), (.690, .626), (.47, .630)], .002)),
                 front(poly([(.75, .620), (.95, .632), (1.035, .712), (1.02, .712), (.94, .645), (.75, .632)], .002)))
    B.on("Body", drl, "DRL", -.012, -.030)
    B.on("Body", front(poly([(.39, .682), (.70, .695), (1.10, .742), (1.08, .728), (.70, .684), (.39, .672)], .002)), "LightBlue", -.014, -.026)
    B.on("Body", both(front(poly([(-1.0, .150), (.86, .150), (.80, .190), (-.8, .190)], .005)), lambda m: m.z - .195), "BlackGloss", .012, -.03)
    p, n = on_surface(B, .0, .755)
    spot = sh.v[np.argmin((sh.x - 2.205) ** 2 + sh.y ** 2 + 9 * (sh.z < .7))]
    B.node("Hood").add("Badge", place(badge_disc((0, 0, 0), 0, .040), spot + [0, 0, .003], rot("y", -62)))
    # --- Капот, крышка багажника.
    hood = lambda m: np.maximum.reduce([poly([(2.6, -.02), (2.6, .665), (2.12, .690), (1.7, .735), (1.2, .752), (.88, .742), (.80, .60), (.88, .30), (.905, -.02)], .02)(m.x, np.abs(m.y)), .757 - m.z, np.where(m.x > .4, -1, 1)])
    B.panel("Hood", hood, inner="BlackMatte")
    ws, bl = glazing(B, c, None, (.285, .965), (-1.93, -1.215))
    lamp_r = rear(poly([(.420, .800), (.62, .800), (.90, .812), (1.10, .858), (1.13, .985), (1.02, 1.012), (.86, .985), (.68, .930), (.440, .900)], .012))
    trunk = lambda m: np.maximum(np.where(m.z > 1.02, poly([(-3, -1), (-3, 1), (-3, .755), (-2.45, .745), (-1.98, .640), (-1.94, 0), (-1.98, -.640), (-2.45, -.745), (-3, -.755)], .0)(m.x, m.y), m.ur - .735 + np.clip((1.02 - m.z) * .22, 0, .1)), np.maximum(.628 - m.z, m.x + 1.5))
    lid_lamp, body_lamp = both(lamp_r, lambda m: m.ur - .690), both(lamp_r, lambda m: .696 - m.ur)
    trunk_side = lambda m: np.maximum(trunk(m), -lamp_r(m))
    B.hole(lamp_r)
    B.panel("Trunk", trunk_side, inner="BlackMatte")
    for node, f in (("Trunk", lid_lamp), ("Body", body_lamp)):
        lamp(B, node, f, "LightRed", "Dark", .045)
        B.on(node, both(f, rear(poly([(.44, .822), (.90, .838), (1.075, .880), (1.095, .955), (1.03, .960), (1.01, .895), (.88, .862), (.44, .846)], .004))), "TailLamp", -.012, -.028)
        B.on(node, both(f, rear(poly([(.45, .876), (.70, .896), (.90, .950), (1.02, .985), (1.0, .966), (.90, .930), (.70, .880), (.45, .862)], .003))), "TailLamp", -.012, -.024)
    B.on("Trunk", rear(poly([(-.42, .882), (.42, .882), (.42, .906), (-.42, .906)], .004)), "BlackGloss", .004, -.01)
    B.on("Trunk", rear(poly([(-.26, .700), (.26, .700), (.26, .812), (-.26, .812)], .008)), "Plate", .004, -.004)
    B.on("Trunk", lambda m: np.maximum.reduce([np.abs(m.x + 2.515) - .028, np.abs(m.y) - .72, 1.06 - m.z]), "Carbon", .011, -.004)
    spot, n = on_surface(B, 0, .985, False)
    B.node("Trunk").add("Badge", place(badge_disc((0, 0, 0), 0, .039), spot - [.003, 0, 0], rot("z", 180)))
    # --- Задний бампер: диффузор, отражатели, четыре трубы.
    diff = rear(poly([(-1.06, .25), (1.06, .25), (1.10, .515), (.80, .500), (.58, .420), (.42, .398), (-.42, .398), (-.58, .420), (-.80, .500), (-1.10, .515)], .02))
    pipes = [(s * y, .315, -2.485 + (.035 if y > .6 else 0)) for s in (1, -1) for y in (.555, .672)]
    cut_pipes = lambda m: np.where(m.x < -2, np.minimum(circle(.555, .315, .058)(np.abs(m.y), m.z), circle(.672, .315, .058)(np.abs(m.y), m.z)), .25)
    B.hole(any_of(diff, cut_pipes))
    B.on("Body", lambda m: np.maximum(diff(m), -cut_pipes(m)), "BlackGloss", -.004, -.03)
    fins = [both(rear(poly([(a - .006, .20), (a + .006, .20), (a + .006, .385), (a - .006, .385)])), lambda m: m.x + 1) for a in (0, .13, .27)]
    B.on("Body", any_of(*fins), "BlackGloss", .016, -.02)
    B.on("Body", rear(poly([(1.03, .300), (1.075, .300), (1.10, .490), (1.065, .490)], .006)), "Reflector", .002, -.004)
    exhaust(B, pipes, .050, "Chrome")
    # --- Борта: двери с рамкой стекла, стёкла, пороги, жабры.
    dlo = side(poly([(.735, .972), (.60, 1.082), (.40, 1.215), (.20, 1.322), (.0, 1.382), (-.25, 1.408), (-.60, 1.402), (-.90, 1.362), (-1.15, 1.290), (-1.36, 1.180), (-1.40, 1.120), (-1.34, 1.045), (-1.20, 1.026), (-.60, 1.003), (0, .985)], .012))
    door_f = side(poly([(.795, .930), (.70, 1.050), (.42, 1.248), (.20, 1.362), (.0, 1.418), (-.262, 1.445), (-.262, .262), (.775, .262)], .012))
    door_r = side(poly([(-.268, 1.445), (-.60, 1.438), (-.92, 1.396), (-1.18, 1.318), (-1.40, 1.205), (-1.465, 1.120), (-1.42, 1.0), (-1.30, .84), (-1.13, .66), (-1.045, .48), (-1.02, .262), (-.268, .262)], .012))
    q = window(-1.128, -1.60)
    glass = doors(B, c, dlo, door_f, door_r, [both(dlo, window(.90, -.235))], [both(dlo, window(-.292, -1.10)), both(dlo, q)], [(-.115, .800), (-.99, .822)])
    B.on("Body", side(poly([(.70, .688), (.80, .676), (.98, .722), (1.035, .752), (1.00, .772), (.72, .742)], .006)), "BlackGloss", .004, -.006)
    B.on("Body", side(poly([(.60, .742), (.98, .756), (1.045, .772), (1.00, .788), (.60, .768)], .005)), "Chrome", .010, -.004)
    shut_line(B, side(poly([(-1.76, .80), (-1.94, .80), (-1.955, .955), (-1.745, .950)], .025)), both(zone(x=(-2.05, -1.66), z=(.73, 1.0)), right))
    shut_line(B, lambda m: m.u - 1.13 + (m.z - .6) * .1, zone(x=(1.75, 3), z=(.55, .76)))
    shut_line(B, lambda m: m.z - .735, zone(x=(-3, -1.8), z=(.60, .80), ur=(.74, 3)))
    B.on("Body", lambda m: np.maximum.reduce([-m.e + .075, m.xp - .270, -1.200 - m.xp, 1.2 - m.z]), "Carbon", .0015, -.002)  # карбоновая крыша
    B.on("Body", side(poly([(1.09, .165), (-1.09, .172), (-1.05, .205), (1.05, .200)], .004)), "BlackGloss", .014, -.02)
    arches(B, c)
    c["glass_fields"] = [ws, bl, glass]
    c["tips"] = pipes[:2]


CAR["exterior"] = exterior


def layout(B, c, x0, z0):
    """Приборы, экран и дефлекторы M5: развёрнуты к водителю."""
    from parts import screen, vent
    from builder import box, rot
    n = B.node("Body")
    screen(B, "Body", (x0 - .018, .37, z0 + .005), .290, .110, 12, 0, "Cluster")
    screen(B, "Body", (x0 - .035, .02, z0 + .035), .290, .115, 8, 8)
    vent(B, (x0 - .058, .0, z0 - .075), "slats", .235, .042, 5)
    vent(B, (x0 + .0, .63, z0 - .070), "slats", .13, .048, -8)
    vent(B, (x0 + .0, -.63, z0 - .070), "slats", .13, .048, 8)
    n.add("BlackGloss", box((x0 - .045, 0, z0 - .150), (.012, .25, .055), .004, rot("y", 18)))
    for s in (.09, -.09):
        n.add("Screen", box((x0 - .053, s, z0 - .146), (.003, .045, .024), .001, rot("y", 18), 1))
    n.add("Ambient", box((x0 - .030, -.42, z0 - .113), (.004, .52, .004), .001, None, 1))


CAR.update(
    hinges=dict(Door_F=.80, Door_R=-.27, Hood=(.90, 0, .98), Trunk=(-1.95, 0, 1.06)),
    layout=layout, muffler=(-2.10, .50), brakes=(.395, .380), caliper="Caliper", paint=(.012, .045, .20),
    wheel=dict(rims=(.260, .260), spokes=10, twin=13, widths=[.020, .015, .017], depth=[.050, .030], inset=.045, root=.30, curve=1.0, mat="Rim", cut="RimCut"),
    cabin=dict(half_width=.735, dash=(.50, .905), wheel=(.325, .37, .815), pedals=(.72, .30), front_seat=(-.16, .455), rear_seat=(-1.02, .470),
               shelf=(-1.62, 1.00, .62), inner_mirror=(.30, 1.300), liner=(-1.95, .98), console=.60),
    engine=dict(x=1.42, top=.835, head_mat="EngineCover", pipe_mat="Dark",
                cover=dict(outline=[(-.25, -.26), (.22, -.29), (.29, -.20), (.27, 0), (.29, .20), (.22, .29), (-.25, .26), (-.29, .12), (-.29, -.12)], mat="EngineCover",
                           ribs=[-.20, -.16, .16, .20], rib_mat="Carbon", plates=[(.02, 0, .40, .20, "Carbon"), (.10, 0, .05, .16, "Badge")])),
    style=dict(cluster=0, seat="Leather", accent="LeatherAccent", quilt=9, dash_mat="Leather", trim_mat="Carbon", trim=(-.135, -.085), binnacle=.03, carbon_sill=True,
               profile=[(-.005, -.02), (.02, .015), (.10, .035), (.42, .060), (.44, -.05), (.30, -.36), (.10, -.36), (.03, -.27), (-.035, -.20), (-.035, -.14), (-.012, -.125), (-.012, -.085), (-.030, -.070)],
               layout=layout, selector="bmw", m_buttons=True, grip="Alcantara", paddle="Carbon", wheel_tilt=22, double_spoke=True),
)
