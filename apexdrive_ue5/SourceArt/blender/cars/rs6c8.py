"""Audi RS 6 Avant (C8). Габариты: 4,995 x 1,951 x 1,460 м, база 2,929 м, колея 1,668/1,650 м (данные Audi)."""
import numpy as np

CAR = dict(
    id="rs6c8", wheelbase=2.929, front=2.41, rear=-2.58, width=1.951, track=(1.668, 1.650), tire=(.365, .285, .365, .285),
    corner=(1.62, -1.85), corner_power=(2.7, 3.0),
    half_width=[(-2.6, .895), (-2.1, .930), (-1.5, .955), (-.9, .915), (0, .905), (.9, .912), (1.46, .952), (2.0, .925), (2.45, .890)],
    shoulder=[(-2.62, .985), (-2.2, 1.000), (-1.5, .985), (-.8, .955), (0, .935), (.9, .915), (1.46, .885), (1.9, .840), (2.41, .765)],
    sill=[(-2.62, .30), (-2.2, .23), (-1.5, .20), (-1, .175), (1, .165), (1.5, .17), (2.0, .160), (2.45, .165)],
    side_profile=[(0, -.060), (.07, -.018), (.15, -.012), (.24, -.040), (.42, -.034), (.60, -.018), (.76, .002), (.87, -.004), (1, -.048)],
    nose=[(.14, 2.33), (.22, 2.395), (.32, 2.41), (.45, 2.405), (.58, 2.395), (.68, 2.365), (.76, 2.31), (.80, 2.27)],
    tail=[(.23, -2.44), (.33, -2.53), (.45, -2.565), (.56, -2.575), (.68, -2.545), (.80, -2.525), (.92, -2.515), (1.03, -2.48)],
    deck=[(-2.62, .98), (-2.4, 1.02), (-2.0, 1.02), (-1, 1.0), (.5, 1.02), (.95, 1.030), (1.2, 1.000), (1.6, .950), (2.0, .880), (2.25, .815), (2.41, .76)],
    roof=[(-3.0, .35), (-2.62, .84), (-2.46, 1.035), (-2.30, 1.215), (-2.20, 1.305), (-2.10, 1.345), (-1.7, 1.392), (-1.2, 1.430), (-.7, 1.452), (-.3, 1.460), (.05, 1.446), (.32, 1.390), (.60, 1.250), (1.05, 1.03), (1.6, .74)],
    roof_soft=.045,
    belt=[(-2.6, 1.035), (-1.6, 1.030), (-.9, 1.005), (0, .975), (.8, .945), (1.4, .92)],
    belt_inset=[(-2.6, .075), (-1.9, .062), (-1.2, .045), (0, .030), (1, .035), (1.5, .06)],
    tumble=(.20, .58), bow=(.30, .10, .050), flare=(.022, .030), rail_radius=.065, c_pillar=(-2.5, -2.2), c_pillar_blend=.03,
    creases=[dict(x=(-2.35, 1.3), z=[(-2.5, .885), (-1.5, .870), (0, .835), (1.3, .800)], depth=.010, above=.09, below=.022),
             dict(x=(-.95, .75), z=[(-1, .385), (1, .345)], depth=.014, above=.06, below=.05)],
)


def deck_detail(x, y):
    from shell import sstep
    a = np.abs(y)
    hood = sstep(1.05, 1.3, x) * (1 - sstep(2.1, 2.35, x))
    d = 0
    for k0, amp in ((.33, .008), (.60, .010)):   # четыре ребра капота
        k = k0 + (1.7 - x) * .06
        d = d + hood * amp * np.exp(-np.where(a > k, (a - k) / .022, (a - k) / .11) ** 2)
    return d


def sculpt(m):
    from shell import sstep, poly
    d, z = np.zeros(len(m.v)), m.z
    on = (m.x > .9) & (z < .97)
    edge = poly([(-.47, .30), (.47, .30), (.64, .60), (.62, .735), (-.62, .735), (-.64, .60)], .02)(m.u, z)
    d += np.where(on, .024 * sstep(.075, .0, edge), 0)
    pocket = poly([(.70, .20), (1.10, .20), (1.10, .53), (.92, .53)], .03)(m.u, z)
    d -= np.where(on, .024 * sstep(.02, -.03, pocket), 0)
    d += np.where(on, .012 * np.exp(-((z - .575) / .035) ** 2) * sstep(.62, .72, m.u) * (1 - sstep(1.10, 1.25, m.u)), 0)
    d += np.where(on, .022 * (1 - sstep(.18, .215, z)) * (1 - sstep(1.05, 1.2, m.u)), 0)
    # Раздутые арки: чёткая полка над колёсами.
    wb = CAR["wheelbase"] / 2
    for ax, w in ((wb, .52), (-wb, .60)):
        side_ = (np.abs(m.y) > .7) & (z < .97)
        flank = sstep(.80, .87, np.abs(m.y))  # на капот полка не заходит
        r = np.hypot(m.x - ax, z - .365)
        d += np.where(side_, .012 * sstep(.52, .47, r) * sstep(.16, .25, z), 0)
        d += np.where(side_, .010 * flank * np.exp(-((z - .895) / .022) ** 2) * sstep(w, w * .5, np.abs(m.x - ax)), 0)
    r = (m.x < -1.7) & (z < 1.02)
    d -= np.where(r, .014 * sstep(.02, -.03, poly([(-.55, .60), (.55, .60), (.62, .83), (-.62, .83)], .02)(m.ur, z)), 0)
    d += np.where(r, .022 * np.exp(-((z - .545) / .04) ** 2) * (1 - sstep(1.1, 1.4, m.ur)), 0)
    pod = poly([(.95, .28), (1.16, .28), (1.20, .50), (1.02, .50)], .02)(m.ur, z)
    d -= np.where(r, .020 * sstep(.015, -.02, pod), 0)
    return d


def exterior(B, c):
    from builder import both, minus, band, any_of, side, front, rear, poly, circle, tube, bezier, Mesh, place, rot, lathe
    from common import arches, glazing, doors, window, exhaust, grille, lamp, projector, shut_line, zone, on_surface
    sh = B.shell
    single = front(poly([(-.425, .315), (.425, .315), (.595, .600), (.580, .712), (-.580, .712), (-.595, .600)], .014))
    head = front(poly([(.690, .640), (.98, .628), (1.115, .655), (1.255, .765), (1.10, .772), (.90, .752), (.735, .700)], .010))
    tri = front(poly([(.775, .235), (1.065, .250), (1.075, .475), (.965, .500)], .012))
    slot = front(poly([(-.50, .228), (.50, .228), (.46, .262), (-.46, .262)], .006))
    under_hood = front(poly([(-.60, .728), (.60, .728), (.60, .744), (-.60, .744)], .003))
    for f in (single, head, tri, slot, under_hood):
        B.hole(f)
    grille(B, "Body", single, .016, "honey", size=.040, wall=.0065, back=.10)
    B.on("Body", band(single, .014), "BlackGloss", .002, -.03)
    grille(B, "Body", tri, .040, "honey", size=.034, wall=.006, back=.10)
    grille(B, "Body", slot, .012, "honey", size=.030, wall=.005, back=.07)
    B.on("Body", under_hood, "BlackMatte", -.02, -.03)
    B.on("Body", both(tri, front(poly([(1.00, .20), (1.10, .20), (1.10, .55), (.985, .55)]))), "BlackGloss", -.003, -.05)
    # Кольца на решётке, датчик, табличка RS.
    for i in range(4):
        y = (i - 1.5) * .062
        p, n = on_surface(B, abs(y), .655, True, 1 if y >= 0 else -1)
        a = np.linspace(0, 2 * np.pi, 33)
        B.node("Body").add("BlackGloss", tube(np.column_stack([np.full(33, p[0] + .012), y + .039 * np.cos(a), p[2] + .039 * np.sin(a)]), .0052, 10, False))
    B.on("Body", front(poly([(.47, .652), (.515, .652), (.515, .670), (.47, .670)], .003)), "EngineRed", .001, -.012)
    lamp(B, "Body", head)
    for a, z in ((.86, .690), (1.00, .700)):
        for s in (1, -1):
            p, n = on_surface(B, a, z, True, s)
            projector(B, "Body", p - n * .050, .022, np.degrees(np.arctan2(n[1], n[0])) * .5)
    # Матричный свет: ряд отдельных ламелей и линия снизу.
    bars = [front(poly([(q, .655 + (q - .78) * .10), (q + .014, .655 + (q - .78) * .10), (q + .040, .725 + (q - .78) * .10), (q + .026, .725 + (q - .78) * .10)])) for q in np.arange(.765, 1.10, .034)]
    B.on("Body", any_of(*bars), "DRL", -.012, -.022)
    B.on("Body", front(poly([(.72, .648), (.98, .638), (1.10, .664), (1.225, .752), (1.20, .752), (1.09, .676), (.98, .649), (.73, .660)], .001)), "DRL", -.010, -.026)
    B.on("Body", both(front(poly([(-1.1, .150), (1.05, .150), (1.0, .192), (-1.0, .192)], .004)), lambda m: m.z - .196), "BlackGloss", .016, -.03)
    hood = lambda m: np.maximum.reduce([poly([(2.6, -.02), (2.6, .70), (2.15, .735), (1.7, .775), (1.2, .782), (.92, .765), (.86, .62), (.94, .30), (.965, -.02)], .02)(m.x, np.abs(m.y)), .756 - m.z, np.where(m.x > .4, -1, 1)])
    B.panel("Hood", hood, inner="BlackMatte")
    # Дверь багажника с задним стеклом.
    lamp_r = rear(poly([(.400, .845), (.75, .842), (1.02, .850), (1.26, .905), (1.24, .975), (1.02, .968), (.78, .950), (.420, .915)], .010))
    gate = lambda m: np.maximum.reduce([m.x + 1.6, .585 - m.z, np.where(m.z > 1.0, np.where(m.hd > .02, m.xp + 2.13, m.x + 2.2), -1), np.where(m.z > 1.0, .035 - m.e, m.ur - .800)])
    c["backlight_node"] = "Trunk"
    ws, bl = glazing(B, c, None, (.345, 1.02), (-2.46, -2.21))
    B.hole(lamp_r)
    B.panel("Trunk", minus(gate, lamp_r), inner="BlackMatte")
    for node, f in (("Trunk", both(lamp_r, lambda m: m.ur - .780)), ("Body", both(lamp_r, lambda m: .786 - m.ur))):
        lamp(B, node, f, "LightRed", "Dark", .045)
        bars = [rear(poly([(q, .860), (q + .012, .860), (q + .020, .935), (q + .008, .935)])) for q in np.arange(.46, 1.20, .036)]
        B.on(node, both(f, any_of(*bars)), "TailLamp", -.012, -.024)
        B.on(node, both(f, rear(poly([(.42, .938), (.80, .938), (1.02, .952), (1.23, .960), (1.23, .948), (1.02, .938), (.80, .926), (.42, .924)], .001))), "TailLamp", -.011, -.026)
    B.on("Trunk", rear(poly([(-.392, .872), (.392, .872), (.392, .892), (-.392, .892)], .002)), "BlackGloss", .004, -.01)
    B.on("Trunk", rear(poly([(-.26, .660), (.26, .660), (.26, .772), (-.26, .772)], .008)), "Plate", .004, -.004)
    p, n = on_surface(B, 0, .935, False)
    for i in range(4):
        a = np.linspace(0, 2 * np.pi, 33)
        B.node("Trunk").add("BlackGloss", tube(np.column_stack([np.full(33, p[0] - .003), (i - 1.5) * .056 + .035 * np.cos(a), p[2] + .035 * np.sin(a)]), .0045, 10, False))
    B.on("Trunk", lambda m: np.maximum.reduce([m.xp + 2.135, -2.215 - m.xp, .10 - m.e]), "Paint", .020, -.006)  # спойлер
    # Бампер: диффузор, большие овальные трубы.
    diff = rear(poly([(-.98, .24), (.98, .24), (.94, .395), (.56, .430), (-.56, .430), (-.94, .395)], .02))
    pipe = lambda m: np.where(m.x < -2, circle(0, 0, .083)((np.abs(m.y) - .665) * .80, m.z - .315), .25)
    B.hole(any_of(diff, pipe))
    B.on("Body", lambda m: np.maximum(diff(m), -pipe(m)), "BlackGloss", -.004, -.03)
    B.on("Body", any_of(*[rear(poly([(a - .006, .20), (a + .006, .20), (a + .006, .41), (a - .006, .41)])) for a in (.10, .24, .38)]), "BlackGloss", .016, -.02)
    B.on("Body", rear(poly([(1.02, .345), (1.15, .345), (1.17, .368), (1.03, .368)], .004)), "Reflector", .002, -.004)
    pipes = [(s * .665, .315, -2.475) for s in (1, -1)]
    exhaust(B, pipes, .078, "Dark", .18, 1.25)
    # Борта: шесть окон, рейлинги, чёрная крыша.
    dlo = side(poly([(.790, .982), (.64, 1.092), (.44, 1.222), (.24, 1.322), (.04, 1.380), (-.25, 1.402), (-.70, 1.398), (-1.20, 1.376), (-1.70, 1.336), (-1.96, 1.292), (-2.10, 1.215), (-2.17, 1.120), (-2.10, 1.062), (-1.60, 1.052), (-.80, 1.024), (0, .998)], .012))
    door_f = side(poly([(.815, .930), (.74, 1.055), (.46, 1.252), (.24, 1.362), (.04, 1.414), (-.232, 1.440), (-.232, .262), (.790, .262)], .012))
    door_r = side(poly([(-.238, 1.440), (-1.02, 1.428), (-1.085, 1.27), (-1.225, 1.03), (-1.215, .90), (-1.13, .70), (-1.055, .50), (-1.03, .262), (-.238, .262)], .012))
    c["fixed_panes"] = [both(dlo, side(poly([(-1.285, 1.0), (-2.5, 1.0), (-2.5, 1.7), (-.985, 1.7)])))]
    glass = doors(B, c, dlo, door_f, door_r, [both(dlo, window(.95, -.205))], [both(dlo, side(poly([(-.265, .9), (-1.262, .9), (-.95, 1.60), (-.265, 1.60)])))], [(-.095, .835), (-1.005, .858)])
    for s in (1, -1):
        pts = []
        for x in np.linspace(.02, -2.02, 25):
            ok = np.where((np.abs(sh.x - x) < .02) & (sh.y * s > 0) & (np.abs(sh.e - .075) < .03))[0]
            q = sh.v[ok[np.argmin(np.abs(sh.e[ok] - .075))]]
            t = min(1, 1.2 * min(x + 2.02, .02 - x) / .12)
            pts.append(q + [0, 0, .004 + .030 * t])
        pts = np.array(pts)
        pts[1:-1] = (pts[:-2] + 2 * pts[1:-1] + pts[2:]) / 4
        B.node("Body").add("BlackGloss", tube(pts, .0135, 12))
    shut_line(B, side(poly([(-1.70, .80), (-1.90, .80), (-1.90, .960), (-1.70, .955)], .025)), both(zone(x=(-2.0, -1.6), z=(.73, 1.0)), lambda m: m.y))
    shut_line(B, lambda m: m.z - .565 - (m.u - 1.05) * .05, zone(x=(1.75, 3), z=(.45, .70), u=(1.12, 3)))
    shut_line(B, lambda m: m.z - .640, zone(x=(-3, -1.7), z=(.55, .80), ur=(.82, 3)))
    B.on("Body", lambda m: np.maximum.reduce([.10 - m.e, m.xp - .330, -2.125 - m.xp, 1.2 - m.z]), "BlackGloss", .0015, -.002)
    B.on("Body", side(poly([(1.05, .165), (-1.05, .172), (-1.0, .215), (1.0, .210)], .004)), "BlackGloss", .020, -.02)
    arches(B, c, (.405, .408))
    c["glass_fields"], c["tips"] = [ws, bl, glass], pipes[:1]


def layout(B, c, x0, z0):
    """Два сенсорных экрана друг под другом, глянцевая панель во всю ширину."""
    from parts import screen, vent
    from builder import box, rot
    n = B.node("Body")
    screen(B, "Body", (x0 - .015, .37, z0 - .002), .292, .110, 12, 0, "Cluster")
    screen(B, "Body", (x0 - .040, .0, z0 - .045), .245, .120, 14, 4)
    screen(B, "Body", (x0 - .085, .0, z0 - .200), .215, .105, 38, 4)
    for y, w in ((.655, .10), (-.42, .50), (.155, .05)):
        vent(B, (x0 + .0, y, z0 - .055), "slats", w, .030)
    n.add("Metal", box((x0 - .040, -.42, z0 - .100), (.006, .56, .008), .002, None, 1))
    n.add("Ambient", box((x0 - .038, -.42, z0 - .112), (.004, .56, .004), .001, None, 1))


CAR.update(
    deck_detail=deck_detail, sculpt=sculpt, exterior=exterior, mirror=(.66, .968, 1.060), mirror_mat="BlackGloss", mirror_size=(.12, .225, .145),
    hinges=dict(Door_F=.815, Door_R=-.24, Hood=(.95, 0, .99), Trunk=(-2.10, 0, 1.33), trunk_angle=78),
    muffler=(-2.05, .52), brakes=(.420, .370), caliper="EngineRed", paint=(.20, .215, .225),
    wheel=dict(rims=(.285, .285), spokes=5, twin=25, widths=[.040, .030, .050], depth=[.050, .028], inset=.050, root=.42, swirl=5, curve=1.0, mat="Rim", cut="RimCut"),
    cabin=dict(half_width=.735, dash=(.55, .915), wheel=(.365, .37, .820), pedals=(.76, .30), front_seat=(-.13, .460), rear_seat=(-1.00, .475),
               shelf=(-1.70, .99, .75), inner_mirror=(.35, 1.310), liner=(-2.2, 1.03), console=.605),
    engine=dict(x=1.44, top=.845, head_mat="EngineRed", pipe_mat="Plastic",
                cover=dict(outline=[(-.27, -.24), (.24, -.24), (.27, -.10), (.23, 0), (.27, .10), (.24, .24), (-.27, .24), (-.24, .10), (-.24, -.10)], mat="EngineCover",
                           ribs=[-.21, -.17, -.13, .13, .17, .21], rib_mat="EngineCover", plates=[(0, 0, .30, .14, "Metal"), (.20, 0, .05, .12, "EngineRed")])),
    style=dict(cluster=1, seat="Leather", accent="Alcantara", quilt=7, dash_mat="Leather", trim_mat="BlackGloss", trim=(-.165, -.075), binnacle=.012, carbon_sill=False,
               profile=[(-.010, -.02), (.01, .012), (.08, .030), (.42, .050), (.44, -.05), (.30, -.36), (.10, -.36), (-.03, -.28), (-.060, -.21), (-.045, -.165), (-.028, -.150), (-.028, -.085), (-.034, -.070)],
               layout=layout, selector="audi", flat=.030, grip="Leather", paddle="Metal", spoke_mat="Metal", wheel_tilt=22, double_spoke=True),
)
