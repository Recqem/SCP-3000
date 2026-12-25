"""Готовые стили: салоны по поколениям, моторы и рисунки дисков. Машина берёт стиль по имени и меняет отдельные поля."""
import numpy as np
from builder import box, lathe, place, rot
from cars import e63s, m5f90, rs6c8
from parts import screen, vent


def knobs(n, x, z, ys, r=.018, tilt=0, mat="Metal"):
    for y in ys:
        n.add(mat, place(lathe([(.0005, -.014), (r * .85, -.013), (r, -.008), (r, .004)], 28, "x"), (x, y, z), rot("y", tilt)))


def buttons(n, x, z, y0, y1, count, h=.016, mat="BlackGloss"):
    w = abs(y1 - y0) / count
    for i in range(count):
        n.add(mat, box((x, min(y0, y1) + w * (i + .5), z), (.012, w * .86, h), .003, None, 1))


def dials(B, x0, z0, r=.052, small=.034):
    """Стрелочные приборы: два больших циферблата в кольцах, между ними поле приборной графики."""
    n = B.node("Body")
    screen(B, "Body", (x0 - .010, .37, z0 + .002), .285, .108, 12, 0, "Cluster", .010, "Dark")
    for y in (.37 + .078, .37 - .078):
        n.add("Chrome", place(lathe([(r - .003, 0), (r, -.005), (r + .003, 0), (r, .006)], 48, "x", True), (x0 - .016, y, z0 + .003), rot("y", 12)))


def bmw_classic(B, c, x0, z0):
    n = B.node("Body")
    dials(B, x0, z0)
    screen(B, "Body", (x0 - .022, .0, z0 - .010), .165, .092, 10, 8)
    vent(B, (x0 - .040, .0, z0 - .088), "slats", .21, .040, 6)
    for s in (1, -1):
        vent(B, (x0, s * .64, z0 - .070), "slats", .12, .050, -8 * s)
    n.add("Dark", box((x0 - .050, 0, z0 - .185), (.014, .21, .105), .005, rot("y", 14)))
    buttons(n, x0 - .058, z0 - .152, -.09, .09, 6)
    knobs(n, x0 - .064, z0 - .200, (.070, -.070), .021, 14, "BlackGloss")
    buttons(n, x0 - .066, z0 - .205, -.042, .042, 3, .020)


def bmw_idrive(B, c, x0, z0):
    """E60 и E92: второй козырёк по центру с экраном iDrive."""
    n = B.node("Body")
    dials(B, x0, z0)
    n.add("Leather", box((x0 + .045, .01, z0 + .055), (.16, .30, .030), .014, rot("y", 5)))
    screen(B, "Body", (x0 - .008, .01, z0 + .002), .205, .085, 10, 4)
    for y in (.062, -.045):
        vent(B, (x0 - .040, y, z0 - .085), "slats", .100, .042, 3)
    for s in (1, -1):
        vent(B, (x0, s * .64, z0 - .070), "slats", .12, .050, -8 * s)
    n.add("BlackGloss", box((x0 - .050, 0, z0 - .175), (.014, .20, .080), .005, rot("y", 14)))
    knobs(n, x0 - .062, z0 - .165, (.066, -.066), .021, 14)
    buttons(n, x0 - .062, z0 - .200, -.085, .085, 6)


def bmw_curved(B, c, x0, z0):
    """Поколение G: единый изогнутый экран от приборов до центра."""
    n = B.node("Body")
    screen(B, "Body", (x0 - .030, .365, z0 + .030), .290, .112, 8, 3, "Cluster", .006)
    screen(B, "Body", (x0 - .036, .035, z0 + .030), .345, .125, 8, 12, "Screen", .006)
    n.add("BlackGloss", box((x0 - .020, .205, z0 + .030), (.014, .08, .125), .004, rot("z", 7) @ rot("y", 8)))
    vent(B, (x0 - .050, .0, z0 - .078), "slats", .27, .026, 4)
    for s in (1, -1):
        vent(B, (x0, s * .64, z0 - .074), "slats", .14, .030, -8 * s)
    n.add("Ambient", box((x0 - .030, -.42, z0 - .098), (.004, .52, .005), .001, None, 1))
    n.add("BlackGloss", box((x0 - .050, 0, z0 - .150), (.012, .24, .030), .004, rot("y", 18)))
    buttons(n, x0 - .058, z0 - .150, -.10, .10, 6, .016, "Metal")


def audi_virtual(B, c, x0, z0):
    """RS 3 / RS 4 / RS 5 / e-tron GT: цифровые приборы, экран над консолью, полоса дефлекторов."""
    n = B.node("Body")
    screen(B, "Body", (x0 - .012, .37, z0 - .002), .285, .108, 12, 0, "Cluster")
    screen(B, "Body", (x0 - .035, .0, z0 + .030), .245, .110, 9, 5)
    for y, w in ((.640, .12), (-.42, .48), (.030, .24)):
        vent(B, (x0 - .006, y, z0 - .068), "slats", w, .034)
    n.add("Metal", box((x0 - .036, -.42, z0 - .100), (.006, .56, .008), .002, None, 1))
    n.add("BlackGloss", box((x0 - .055, 0, z0 - .170), (.014, .23, .052), .005, rot("y", 16)))
    knobs(n, x0 - .066, z0 - .172, (.085, -.085), .019, 16)
    buttons(n, x0 - .064, z0 - .172, -.055, .055, 5, .018, "Metal")


def audi_monoposto(B, c, x0, z0):
    """R8 и TT: всё в приборном щитке водителя, по центру круглые дефлекторы с регуляторами."""
    n = B.node("Body")
    screen(B, "Body", (x0 - .014, .37, z0 + .004), .295, .115, 12, 0, "Cluster")
    ring = lambda y, r: vent(B, (x0 - .030, y, z0 - .060), "turbine", r)
    for y in (.085, 0, -.085):
        ring(y, .072)
    vent(B, (x0 - .006, .650, z0 - .060), "turbine", .088, -8)
    vent(B, (x0 - .006, -.650, z0 - .060), "turbine", .088, 8)
    n.add("BlackGloss", box((x0 - .050, 0, z0 - .150), (.012, .24, .035), .005, rot("y", 18)))
    buttons(n, x0 - .058, z0 - .150, -.10, .10, 7, .016, "Metal")
    knobs(n, x0 - .062, z0 - .200, (.062, 0, -.062), .022, 18)


def audi_r8_first(B, c, x0, z0):
    """R8 первого поколения: стрелки и дуга «монопосто», небольшой экран по центру."""
    n = B.node("Body")
    dials(B, x0, z0, .055)
    screen(B, "Body", (x0 - .038, .0, z0 - .080), .150, .085, 14, 8)
    for y in (.085, -.085):
        vent(B, (x0 - .024, y, z0 - .014), "slats", .12, .034, 5 if y > 0 else -5)
    for s in (1, -1):
        vent(B, (x0, s * .64, z0 - .060), "slats", .12, .045, -8 * s)
    knobs(n, x0 - .068, z0 - .190, (.066, 0, -.066), .024, 16)
    buttons(n, x0 - .060, z0 - .145, -.09, .09, 6)


def amg_turbines(B, c, x0, z0):
    """C 63 и AMG GT: приборы под козырьком, отдельный экран, по центру ряд турбин."""
    n = B.node("Body")
    screen(B, "Body", (x0 - .012, .37, z0 + .002), .285, .108, 10, 0, "Cluster")
    screen(B, "Body", (x0 - .030, .0, z0 + .040), .225, .115, 6, 3)
    for y in np.linspace(-.13, .13, c["style"].get("vents", 3)):
        vent(B, (x0 - .040, y, z0 - .085), "turbine", .078 if c["style"].get("vents", 3) < 4 else .068)
    for s in (1, -1):
        vent(B, (x0 - .008, s * .650, z0 - .075), "turbine", .090, -6 * s)
    n.add("Metal", box((x0 - .055, 0, z0 - .180), (.010, .27, .045), .004, rot("y", 16)))
    buttons(n, x0 - .064, z0 - .172, -.12, .12, 8, .015, "Chrome")
    buttons(n, x0 - .067, z0 - .195, -.12, .12, 8, .015)


def amg_portrait(B, c, x0, z0):
    """S-Class и SL: приборы отдельным экраном, по центру вертикальный дисплей 12,8 дюйма."""
    n = B.node("Body")
    screen(B, "Body", (x0 - .025, .37, z0 + .020), .285, .112, 10, 0, "Cluster", .006)
    screen(B, "Body", (x0 - .085, .0, z0 - .115), .205, .270, 26, 4, "Screen", .006)
    for y in (.105, .035, -.035, -.105) if c["style"].get("vents", 4) == 4 else (.09, -.09):
        vent(B, (x0 - .020, y, z0 + .034), "slats", .060, .026)
    for s in (1, -1):
        vent(B, (x0, s * .64, z0 - .040), "slats", .10, .055, -8 * s)
    n.add("Ambient", box((x0 - .034, -.42, z0 - .070), (.004, .48, .006), .001, None, 1))


def amg_classic(B, c, x0, z0):
    """CLS, SLS: стрелочные приборы, экран в панели, круглые дефлекторы или часы."""
    n = B.node("Body")
    dials(B, x0, z0, .054)
    if c["style"].get("aviation"):      # SLS: четыре «сопла» и экран посередине
        screen(B, "Body", (x0 - .034, .0, z0 - .030), .160, .090, 8, 0)
        for y in (.150, -.150):
            vent(B, (x0 - .030, y, z0 - .035), "turbine", .092)
        for s in (1, -1):
            vent(B, (x0 - .008, s * .650, z0 - .050), "turbine", .092, -6 * s)
    else:
        screen(B, "Body", (x0 - .020, .0, z0 + .012), .180, .085, 8, 0)
        for y in (.120, -.120):
            vent(B, (x0 - .036, y, z0 - .085), "slats", .115, .044)
        n.add("Chrome", place(lathe([(.020, 0), (.024, -.004), (.027, .002), (.022, .006)], 36, "x", True), (x0 - .046, 0, z0 - .085)))
        n.add("Gauge", place(lathe([(.0005, 0), (.021, 0)], 36, "x"), (x0 - .045, 0, z0 - .085)))
        for s in (1, -1):
            vent(B, (x0, s * .64, z0 - .070), "slats", .12, .050, -8 * s)
    n.add("Metal", box((x0 - .055, 0, z0 - .175), (.010, .26, .060), .004, rot("y", 16)))
    buttons(n, x0 - .064, z0 - .165, -.12, .12, 9, .016)
    buttons(n, x0 - .067, z0 - .192, -.12, .12, 9, .016)


def amg_one(B, c, x0, z0):
    """AMG ONE: два отдельных экрана на голой панели, как в болиде."""
    n = B.node("Body")
    screen(B, "Body", (x0 - .060, .37, z0 + .030), .240, .092, 12, 0, "Cluster", .005)
    screen(B, "Body", (x0 - .060, .02, z0 - .030), .240, .092, 14, 10, "Screen", .005)
    vent(B, (x0 - .010, .640, z0 - .050), "slats", .09, .030)
    vent(B, (x0 - .010, -.40, z0 - .050), "slats", .40, .018)


B_, A_, E_ = (dict(m.CAR["style"]) for m in (m5f90, rs6c8, e63s))
OLD = dict(accent="Leather", quilt=6, carbon_sill=False, double_spoke=False, trim_mat="Metal", grip="Leather", spoke_mat="Dark", paddle="Metal")
STYLES = dict(
    bmw_e46=dict(B_, **OLD, layout=bmw_classic, binnacle=.045),
    bmw_e60=dict(B_, **OLD, layout=bmw_idrive, binnacle=.035),
    bmw_f=B_,
    bmw_g=dict(B_, layout=bmw_curved, binnacle=.0, quilt=11, flat=.012),
    audi_b=dict(A_, layout=audi_virtual, binnacle=.030),
    audi_c=A_,
    audi_r8=dict(A_, layout=audi_monoposto, binnacle=.055, flat=.035, trim_mat="Carbon", quilt=9),
    audi_r8_first=dict(A_, layout=audi_r8_first, binnacle=.050, flat=.035, trim_mat="Carbon", quilt=5),
    amg_c=dict(E_, layout=amg_turbines, binnacle=.035, vents=3, accent="Leather"),
    amg_gt=dict(E_, layout=amg_turbines, binnacle=.030, vents=4, accent="Alcantara"),
    amg_e=E_,
    amg_s=dict(E_, layout=amg_portrait, binnacle=.0, trim_mat="BlackGloss"),
    amg_old=dict(E_, **dict(OLD, accent="Leather", quilt=10, double_spoke=False), layout=amg_classic, binnacle=.040, rotary=False),
    amg_one=dict(E_, layout=amg_one, binnacle=.0, trim_mat="Carbon", dash_mat="Alcantara", accent="Alcantara", flat=.05))

RECT = lambda a, b: [(-a, -b), (a, -b), (a, b), (-a, b)]
M_COVER = dict(outline=[(-.34, -.15), (.30, -.18), (.36, -.10), (.36, .10), (.30, .18), (-.34, .15)], mat="EngineCover", ribs=[-.09, -.05, .05, .09], rib_mat="Carbon", plates=[(.16, 0, .05, .14, "Badge")])
ENGINES = dict(
    bmw_v8t=dict(m5f90.CAR["engine"], layout="v8"),
    bmw_i6=dict(layout="i6", turbo=False, head_mat="EngineCover", pipe_mat="Dark", cover=dict(M_COVER, plates=[(.0, 0, .46, .05, "Metal")])),
    bmw_i6t=dict(layout="i6", turbo=True, head_mat="EngineCover", pipe_mat="Dark", cover=M_COVER),
    bmw_v8=dict(layout="v8", head_mat="EngineCover", pipe_mat="Carbon", turbo=False, cover=dict(outline=[(-.26, -.20), (.24, -.22), (.27, 0), (.24, .22), (-.26, .20)], mat="EngineCover", ribs=[-.15, -.11, -.07, -.03, .03, .07, .11, .15], plates=[(.22, 0, .05, .14, "Badge")])),
    bmw_v10=dict(layout="v10", head_mat="EngineCover", pipe_mat="Dark", turbo=False, cover=dict(outline=[(-.34, -.22), (.32, -.24), (.35, 0), (.32, .24), (-.34, .22)], mat="EngineCover", ribs=[-.17, -.13, -.09, .09, .13, .17], rib_len=.56, plates=[(.0, 0, .40, .07, "Metal"), (.28, 0, .05, .14, "Badge")])),
    audi_v8t=dict(rs6c8.CAR["engine"], layout="v8"),
    audi_i5t=dict(layout="i5", across=True, turbo=True, head_mat="EngineRed", pipe_mat="Plastic", cover=dict(outline=RECT(.17, .30), mat="EngineCover", ribs=[-.20, -.10, .10, .20], rib_len=.24, plates=[(0, 0, .22, .10, "Metal"), (.12, 0, .04, .10, "EngineRed")])),
    audi_v6t=dict(layout="v6", head_mat="EngineRed", pipe_mat="Plastic", cover=dict(outline=RECT(.25, .23), mat="EngineCover", ribs=[-.18, -.14, .14, .18], plates=[(0, 0, .28, .14, "Metal"), (.19, 0, .05, .12, "EngineRed")])),
    audi_v10=dict(layout="v10", mid=True, turbo=False, head_mat="EngineRed", pipe_mat="Carbon", cover=dict(outline=RECT(.31, .15), mat="Carbon", ribs=[-.11, -.07, .07, .11], rib_len=.52, rib_mat="Metal", plates=[(0, 0, .40, .07, "Metal")])),
    amg_v8t=dict(e63s.CAR["engine"], layout="v8"),
    amg_v8=dict(layout="v8", turbo=False, head_mat="EngineCover", pipe_mat="Metal", cover=dict(outline=[(-.28, -.22), (.24, -.24), (.29, -.12), (.29, .12), (.24, .24), (-.28, .22)], mat="EngineCover", ribs=[-.18, -.14, -.10, .10, .14, .18], rib_mat="Metal", plates=[(0, 0, .42, .08, "Carbon"), (.24, 0, .05, .12, "Badge")])),
    amg_v6t=dict(layout="v6", mid=True, turbo=True, head_mat="EngineCover", pipe_mat="Carbon", cover=dict(outline=RECT(.24, .20), mat="Carbon", ribs=[-.12, .12], plates=[(0, 0, .30, .10, "Metal")])),
    ev=dict(layout="ev", head_mat="Metal", pipe_mat="Dark", cover=dict(outline=RECT(.24, .40), mat="Plastic", ribs=[-.30, -.10, .10, .30], plates=[(0, 0, .10, .22, "Metal")])))

w = lambda spokes, twin, widths, depth, inset, root, curve, **k: dict(dict(spokes=spokes, twin=twin, widths=widths, depth=depth, inset=inset, root=root, curve=curve, mat="Rim", cut="RimCut"), **k)
WHEELS = dict(
    double10=w(10, 13, [.020, .015, .017], [.050, .030], .045, .30, 1.0),
    double5=w(5, 24, [.034, .026, .036], [.050, .030], .045, .45, 1.0),
    y5=w(5, 30, [.026, .021, .030], [.050, .030], .040, .62, .8),
    y7=w(7, 20, [.022, .017, .024], [.048, .028], .045, .30, 1.0),
    vane5=w(5, 25, [.040, .030, .050], [.050, .028], .050, .42, 1.0, swirl=5),
    blade5=w(5, 0, [.085, .060, .110], [.050, .028], .045, .5, 1.0, swirl=8),
    multi10=w(10, 0, [.036, .024, .034], [.050, .030], .045, .5, 1.0),
    multi20=w(10, 18, [.014, .011, .013], [.045, .026], .042, .80, 1.0),
    split7=w(7, 0, [.060, .034, .052], [.050, .030], .050, .5, 1.1),
    aero5=w(5, 34, [.070, .056, .080], [.040, .024], .030, .60, .8))
