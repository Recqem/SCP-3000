"""Mercedes-AMG E 63 S 4MATIC+ (W213). Габариты: 4,988 x 1,907 x 1,460 м, база 2,939 м (данные Mercedes-AMG)."""
import numpy as np

CAR = dict(
    id="e63s", wheelbase=2.939, front=2.34, rear=-2.65, width=1.907, track=(1.649, 1.595), tire=(.347, .265, .343, .295),
    corner=(1.52, -1.72), corner_power=(2.35, 2.45),
    half_width=[(-2.65, .885), (-2.1, .925), (-1.5, .945), (-.9, .918), (0, .915), (.9, .920), (1.47, .942), (2.0, .915), (2.4, .880)],
    shoulder=[(-2.66, .940), (-2.2, .965), (-1.5, .965), (-.8, .950), (0, .935), (.9, .915), (1.47, .885), (1.9, .835), (2.34, .760)],
    sill=[(-2.65, .30), (-2.2, .24), (-1.5, .20), (-1, .175), (1, .165), (1.5, .17), (2.0, .165), (2.4, .175)],
    side_profile=[(0, -.070), (.06, -.026), (.14, -.018), (.24, -.040), (.42, -.032), (.60, -.012), (.74, .002), (.86, -.006), (1, -.055)],
    nose=[(.15, 2.25), (.22, 2.315), (.32, 2.338), (.45, 2.330), (.58, 2.315), (.68, 2.285), (.76, 2.235), (.82, 2.17)],
    tail=[(.25, -2.47), (.33, -2.56), (.45, -2.625), (.56, -2.640), (.68, -2.610), (.80, -2.590), (.90, -2.575), (1.00, -2.55)],
    deck=[(-2.65, 1.035), (-2.5, 1.058), (-2.2, 1.068), (-1.8, 1.075), (-1, 1.0), (.5, 1.02), (.88, 1.035), (1.2, 1.005), (1.6, .950), (2.0, .870), (2.2, .810), (2.34, .755)],
    roof=[(-3.0, .52), (-2.4, .895), (-2.10, 1.045), (-1.85, 1.160), (-1.55, 1.285), (-1.2, 1.380), (-.8, 1.438), (-.3, 1.460), (0, 1.447), (.25, 1.400), (.5, 1.285), (.98, 1.035), (1.5, .74)],
    belt=[(-2.6, 1.000), (-1.6, 1.012), (-.9, 1.002), (0, .975), (.8, .945), (1.4, .92)],
    belt_inset=[(-2.6, .16), (-1.9, .11), (-1.2, .045), (0, .030), (1, .035), (1.5, .06)],
    tumble=(.20, .64), bow=(.32, .24, .058), flare=(.018, .022), rail_radius=.085, c_pillar=(-2.0, -1.2), c_pillar_blend=.14,
    creases=[dict(x=(-1.7, 1.25), z=[(-2, .835), (-1.2, .855), (0, .842), (1.25, .812)], depth=.011, above=.12, below=.022),
             dict(x=(-.95, .8), z=[(-1, .46), (1, .335)], depth=.013, above=.05, below=.06)],
)


def deck_detail(x, y):
    from shell import sstep
    a = np.abs(y)
    hood = sstep(1.0, 1.25, x) * (1 - sstep(1.95, 2.25, x))
    k = .20 + (1.7 - x) * .13      # два «пауэрдома»
    d = hood * .011 * np.exp(-np.where(a > k, (a - k) / .10, (a - k) / .025) ** 2)
    k2 = .52 + (1.7 - x) * .06
    d = d + hood * .007 * np.exp(-np.where(a > k2, (a - k2) / .025, (a - k2) / .10) ** 2)
    return d + .007 * sstep(-2.46, -2.54, x) * (1 - sstep(.66, .78, a))


def sculpt(m):
    from shell import sstep, poly
    d, z = np.zeros(len(m.v)), m.z
    on = (m.x > .9) & (z < .95)
    around = poly([(-.38, .455), (.38, .455), (.475, .60), (.40, .735), (-.40, .735), (-.475, .60)], .04)(m.u, z)
    d += np.where(on, .014 * sstep(.06, -.005, around), 0)
    pocket = poly([(.52, .20), (1.00, .20), (1.06, .33), (1.02, .47), (.66, .43)], .04)(m.u, z)
    d -= np.where(on, .020 * sstep(.02, -.025, pocket), 0)
    d += np.where(on, .012 * np.exp(-((z - .515) / .045) ** 2) * sstep(.40, .55, m.u) * (1 - sstep(1.0, 1.2, m.u)), 0)
    d += np.where(on, .018 * (1 - sstep(.185, .22, z)) * (1 - sstep(1.0, 1.15, m.u)), 0)
    r = (m.x < -1.7) & (z < 1.0)
    d -= np.where(r, .012 * sstep(.02, -.03, poly([(-.36, .62), (.36, .62), (.40, .80), (-.40, .80)], .03)(m.ur, z)), 0)
    d += np.where(r, .014 * np.exp(-((z - .585) / .05) ** 2) * (1 - sstep(1.05, 1.35, m.ur)), 0)
    d -= np.where(r, .010 * np.exp(-((z - .475) / .03) ** 2) * (1 - sstep(.95, 1.1, m.ur)), 0)
    return d


def star(B, node, at, r, depth=.006, tilt=0):
    """Трёхлучевая звезда в кольце, плоскость YZ."""
    from builder import lathe, place, extrude, rot
    q = rot("y", tilt)
    B.node(node).add("Chrome", place(lathe([(r * .88, -depth), (r, -depth), (r, depth), (r * .88, depth)], 48, "x", True), at, q))
    pts = []
    for k in range(3):
        a = np.radians(90 + 120 * k)
        pts += [(r * .92 * np.cos(a), r * .92 * np.sin(a)), (r * .13 * np.cos(a + np.pi / 3), r * .13 * np.sin(a + np.pi / 3))]
    B.node(node).add("Chrome", place(extrude(pts, -depth, depth, plane="yz"), at, q))


def exterior(B, c):
    from builder import both, minus, band, any_of, side, front, rear, poly, circle, Mesh, rounded_rect, loft
    from common import arches, glazing, doors, window, exhaust, grille, lamp, projector, shut_line, zone, on_surface
    sh = B.shell
    main = front(poly([(-.34, .462), (.34, .462), (.425, .545), (.432, .620), (.365, .718), (-.365, .718), (-.432, .620), (-.425, .545)], .035))
    head = front(poly([(.485, .640), (.56, .600), (.74, .592), (.92, .618), (1.07, .690), (1.150, .782), (1.02, .772), (.82, .750), (.62, .738), (.51, .705)], .020))
    low = front(poly([(-.44, .225), (.44, .225), (.40, .372), (-.40, .372)], .020))
    corner = front(poly([(.56, .225), (.97, .235), (1.02, .33), (.99, .425), (.70, .392), (.61, .350)], .018))
    for f in (main, head, low, corner):
        B.hole(f)
    grille(B, "Body", main, .028, "honey", size=.022, wall=.004, back=.09)
    B.on("Body", band(main, .010), "Chrome", .006, -.03)
    # Двойная ламель AMG с большой звездой.
    for za, zb in ((.612, .626), (.578, .592)):
        B.on("Body", both(main, front(poly([(.105, za), (.44, za), (.44, zb), (.105, zb)], .003))), "Chrome", .004, -.016)
    p, n = on_surface(B, 0, .602)
    star(B, "Body", p + [.006, 0, 0], .096, .007, -6)
    grille(B, "Body", low, .02, "honey", size=.026, wall=.0045)
    grille(B, "Body", corner, .04, "honey", size=.026, wall=.0045, back=.10)
    for za in (.285, .345):
        B.on("Body", both(corner, front(poly([(.50, za), (1.05, za + .02), (1.05, za + .034), (.50, za + .012)]))), "BlackGloss", -.004, -.045)
    # Хромированное «крыло» над нижним проёмом.
    B.on("Body", front(poly([(-.44, .388), (.44, .388), (.60, .425), (.985, .470), (.98, .455), (.61, .405), (.45, .372), (-.45, .372)], .003)), "Chrome", .008, -.01)
    lamp(B, "Body", head)
    for a, z in ((.665, .662), (.845, .682)):
        for s in (1, -1):
            p, n = on_surface(B, a, z, True, s)
            projector(B, "Body", p - n * .052, .032, np.degrees(np.arctan2(n[1], n[0])) * .5)
    brow = front(poly([(.515, .690), (.62, .722), (.82, .735), (1.02, .757), (1.12, .772), (1.09, .757), (1.01, .741), (.82, .719), (.63, .706), (.53, .678)], .001))
    brow2 = front(poly([(.76, .690), (.82, .705), (1.0, .727), (1.06, .737), (1.03, .722), (.97, .711), (.83, .690), (.775, .678)], .001))
    B.on("Body", any_of(brow, brow2), "DRL", -.011, -.028)
    B.on("Body", both(front(poly([(-1.0, .150), (.95, .150), (.88, .196), (-.88, .196)], .005)), lambda m: m.z - .200), "BlackGloss", .014, -.03)
    hood = lambda m: np.maximum.reduce([poly([(2.6, -.02), (2.6, .60), (2.15, .665), (1.7, .738), (1.2, .765), (.89, .752), (.81, .60), (.89, .30), (.915, -.02)], .02)(m.x, np.abs(m.y)), .762 - m.z, np.where(m.x > .4, -1, 1)])
    B.panel("Hood", hood, inner="BlackMatte")
    p = sh.v[np.argmin((sh.x - 2.20) ** 2 + sh.y ** 2 + 9 * (sh.z < .7))]
    from builder import place, rot
    from common import badge_disc
    B.node("Hood").add("Badge", place(badge_disc((0, 0, 0), 0, .024), p + [0, 0, .002], rot("y", -66)))
    ws, bl = glazing(B, c, None, (.285, .960), (-2.02, -1.235))
    # Фонари: скруглённые, со звёздной «россыпью» рядов.
    lamp_r = rear(poly([(.430, .800), (.52, .775), (.80, .772), (1.02, .800), (1.14, .862), (1.12, .925), (.98, .945), (.74, .935), (.52, .912), (.440, .865)], .025))
    trunk = lambda m: np.maximum(np.where(m.z > .975, poly([(-3, -1), (-3, .740), (-2.45, .725), (-2.05, .635), (-2.02, 0), (-2.05, -.635), (-2.45, -.725), (-3, -.740)], .0)(m.x, m.y), m.ur - .745 + np.clip((.975 - m.z) * .25, 0, .1)), np.maximum(.600 - m.z, m.x + 1.5))
    B.hole(lamp_r)
    B.panel("Trunk", minus(trunk, lamp_r), inner="BlackMatte")
    for node, f in (("Trunk", both(lamp_r, lambda m: m.ur - .692)), ("Body", both(lamp_r, lambda m: .698 - m.ur))):
        lamp(B, node, f, "LightRed", "Dark", .045)
        ring = lambda m, a, b: np.maximum(lamp_r(m) + a, -(lamp_r(m) + b))
        B.on(node, both(f, lambda m: ring(m, .014, .026)), "TailLamp", -.011, -.026)
        B.on(node, both(f, lambda m: lamp_r(m) + .050, lambda m: np.abs(((m.ur * 40) % 1) - .5) / 40 - .005), "TailLamp", -.014, -.024)
    B.on("Trunk", rear(poly([(-.42, .822), (.42, .822), (.42, .846), (-.42, .846)], .006)), "Chrome", .006, -.01)
    B.on("Trunk", rear(poly([(-.26, .648), (.26, .648), (.26, .760), (-.26, .760)], .008)), "Plate", .004, -.004)
    B.on("Trunk", lambda m: np.maximum.reduce([np.abs(m.x + 2.545) - .024, np.abs(m.y) - .70, 1.0 - m.z]), "Carbon", .012, -.004)
    p, n = on_surface(B, 0, .925, False)
    star(B, "Trunk", p - [.003, 0, 0], .042, .004)
    diff = rear(poly([(-1.00, .25), (1.00, .25), (.96, .400), (.44, .440), (-.44, .440), (-.96, .400)], .02))
    pipe = lambda m: np.where(m.x < -2, np.minimum(*[poly(np.array(rounded_rect(.118, .092, .03)) + [y, .320], .0)(np.abs(m.y), m.z) for y in (.545, .672)]), .25)
    B.hole(any_of(diff, pipe))
    B.on("Body", lambda m: np.maximum(diff(m), -pipe(m)), "BlackGloss", -.004, -.03)
    B.on("Body", any_of(*[rear(poly([(a - .006, .20), (a + .006, .20), (a + .006, .42), (a - .006, .42)])) for a in (.06, .19, .32)]), "BlackGloss", .016, -.02)
    B.on("Body", rear(poly([(1.02, .420), (1.16, .432), (1.18, .456), (1.02, .444)], .004)), "Reflector", .002, -.004)
    pipes = []
    for s in (1, -1):   # четыре трапециевидных насадки
        for y, x in ((.545, -2.500), (.672, -2.460)):
            pipes.append((s * y, .320, x))
            secs = []
            for dx, w, h in ((0, .098, .070), (.0, .106, .078), (.16, .106, .078)):
                q = rounded_rect(w, h, .026, 6)
                secs.append(np.column_stack([np.full(len(q), x + dx), s * y + q[:, 0] * (1 + .12 * q[:, 1] / .04), .320 + q[:, 1]]))
            B.node("Body").add("Chrome", loft(secs, caps=False), loft([p_ * 1 for p_ in secs[:1]] + [secs[0] + [.10, 0, 0]], caps=False))
            q = secs[0] + [.05, 0, 0]
            B.node("Body").add("Dark", loft([q, q + [.004, 0, 0]]))
    dlo = side(poly([(.760, .982), (.62, 1.092), (.42, 1.222), (.22, 1.318), (.02, 1.372), (-.25, 1.395), (-.60, 1.386), (-.92, 1.344), (-1.20, 1.262), (-1.42, 1.150), (-1.50, 1.075), (-1.43, 1.040), (-1.20, 1.034), (-.60, 1.014), (0, .996)], .014))
    door_f = side(poly([(.800, .930), (.72, 1.055), (.44, 1.250), (.22, 1.356), (.02, 1.408), (-.252, 1.432), (-.252, .262), (.780, .262)], .012))
    door_r = side(poly([(-.258, 1.432), (-.60, 1.422), (-.94, 1.378), (-1.23, 1.290), (-1.46, 1.170), (-1.555, 1.075), (-1.48, .985), (-1.31, .84), (-1.14, .66), (-1.045, .48), (-1.02, .262), (-.258, .262)], .012))
    glass = doors(B, c, dlo, door_f, door_r, [both(dlo, window(.92, -.225))], [both(dlo, window(-.282, -1.13)), both(dlo, window(-1.158, -1.70))], [(-.105, .842), (-.99, .858)], chrome="Chrome", handle_chrome=True)
    # «Жабра» AMG на крыле.
    B.on("Body", side(poly([(.86, .690), (.98, .672), (1.055, .735), (.90, .748)], .008)), "BlackGloss", .003, -.008)
    B.on("Body", side(poly([(.66, .752), (.90, .752), (1.060, .742), (1.050, .764), (.66, .770)], .003)), "Chrome", .007, -.004)
    shut_line(B, side(poly([(-1.76, .77), (-1.94, .77), (-1.95, .925), (-1.75, .920)], .025)), both(zone(x=(-2.05, -1.66), z=(.70, .99)), lambda m: m.y))
    shut_line(B, lambda m: m.u - 1.12 + (m.z - .6) * .1, zone(x=(1.75, 3), z=(.50, .74)))
    shut_line(B, lambda m: m.z - .690, zone(x=(-3, -1.8), z=(.60, .77), ur=(.74, 3)))
    B.on("Body", side(poly([(1.06, .165), (-1.06, .172), (-1.02, .205), (1.02, .200)], .004)), "BlackGloss", .014, -.02)
    arches(B, c, (.383, .383))
    c["glass_fields"], c["tips"] = [ws, bl, glass], pipes[:2]


def layout(B, c, x0, z0):
    """Единая панель из двух 12,3-дюймовых экранов и четыре круглых дефлектора-турбины."""
    from parts import screen, vent
    from builder import box
    n = B.node("Body")
    n.add("BlackGloss", box((x0 + .002, .185, z0 + .022), (.022, .700, .150), .012))
    screen(B, "Body", (x0 - .0105, .37, z0 + .022), .292, .110, 0, 0, "Cluster", .004)
    screen(B, "Body", (x0 - .0105, .015, z0 + .022), .292, .110, 0, 0, bezel=.004)
    for y in (.150, .050, -.050, -.150):
        vent(B, (x0 - .040, y - .0, z0 - .115), "turbine", .078)
    vent(B, (x0 - .010, .655, z0 - .085), "turbine", .092, yaw=-6)
    vent(B, (x0 - .010, -.655, z0 - .085), "turbine", .092, yaw=6)
    n.add("Chrome", box((x0 - .050, 0, z0 - .185), (.010, .34, .012), .003, None, 1))
    for q in range(8):
        n.add("Metal", box((x0 - .050, -.14 + .04 * q, z0 - .205), (.010, .032, .016), .003, None, 1))
    n.add("Ambient", box((x0 - .034, -.42, z0 - .052), (.004, .46, .004), .001, None, 1))


CAR.update(
    deck_detail=deck_detail, sculpt=sculpt, exterior=exterior, mirror=(.61, .952, 1.045), mirror_size=(.12, .230, .145),
    hinges=dict(Door_F=.80, Door_R=-.26, Hood=(.90, 0, .99), Trunk=(-2.03, 0, 1.04)),
    muffler=(-2.12, .50), brakes=(.390, .360), caliper="CaliperGold", paint=(.36, .37, .38),
    wheel=dict(rims=(.260, .260), spokes=5, twin=30, widths=[.026, .021, .030], depth=[.050, .030], inset=.040, root=.62, curve=.8, mat="Rim", cut="RimCut"),
    cabin=dict(half_width=.735, dash=(.50, .905), wheel=(.325, .37, .815), pedals=(.72, .30), front_seat=(-.16, .455), rear_seat=(-1.02, .470),
               shelf=(-1.66, 1.01, .60), inner_mirror=(.30, 1.295), liner=(-2.0, .98), console=.605),
    engine=dict(x=1.40, top=.842, head_mat="EngineCover", pipe_mat="Metal",
                cover=dict(outline=[(-.28, -.18), (-.10, -.27), (.22, -.25), (.28, -.12), (.28, .12), (.22, .25), (-.10, .27), (-.28, .18)], mat="EngineCover",
                           ribs=[-.10, -.05, .05, .10], rib_mat="Metal", plates=[(.02, .18, .34, .07, "Carbon"), (.02, -.18, .34, .07, "Carbon"), (.23, 0, .05, .13, "Badge")])),
    style=dict(cluster=2, seat="Leather", accent="LeatherSand", quilt=11, dash_mat="Leather", trim_mat="Carbon", trim=(-.175, -.060), binnacle=0.0, carbon_sill=False,
               profile=[(-.002, -.04), (.02, -.005), (.10, .012), (.42, .040), (.44, -.05), (.30, -.36), (.10, -.36), (.0, -.28), (-.045, -.215), (-.040, -.175), (-.030, -.150), (-.012, -.075), (-.018, -.055)],
               layout=layout, selector="amg", flat=.030, grip="Alcantara", paddle="Metal", spoke_mat="Metal", wheel_tilt=22, double_spoke=True, rotary=True),
)
