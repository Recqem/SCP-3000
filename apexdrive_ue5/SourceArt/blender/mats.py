"""Описание слотов. Общий источник для Blender (materials.py) и Unreal (Content/Python/create_materials.py), поэтому без зависимостей."""
#        цвет                     металл шерох. прочее
MATS = {
    "Paint": ((.03, .10, .30), .35, .42, dict(coat=1)), "Carbon": ((.012, .012, .013), .0, .35, dict(coat=1)),
    "BlackGloss": ((.008, .008, .009), 0, .12, {}), "BlackMatte": ((.012, .012, .012), 0, .7, {}), "Dark": ((.02, .02, .022), 0, .4, {}),
    "Plastic": ((.02, .02, .02), 0, .75, {}), "Chrome": ((.75, .76, .78), 1, .12, {}), "Metal": ((.45, .46, .48), 1, .35, {}),
    "Glass": ((.02, .03, .03), 0, .0, dict(alpha=.18)), "GlassDark": ((.01, .012, .012), 0, .0, dict(alpha=.72)),
    "LightGlass": ((.6, .62, .65), 0, .0, dict(alpha=.10)), "LightRed": ((.22, .003, .003), 0, .03, dict(alpha=.62)),
    "HeadLamp": ((1, 1, 1), 0, .3, dict(emit=1.5)), "DRL": ((1, 1, 1), 0, .3, dict(emit=6)), "LightBlue": ((.05, .2, .8), 0, .2, dict(emit=.5)),
    "TailLamp": ((1, .02, .01), 0, .3, dict(emit=3)), "Reflector": ((.5, .01, .01), 0, .15, {}), "Badge": ((.6, .62, .66), 1, .2, {}), "Plate": ((.8, .8, .8), 0, .5, {}),
    "Mirror": ((.9, .9, .9), 1, .02, {}), "Rubber": ((.018, .018, .018), 0, .85, {}), "Rim": ((.10, .10, .11), 1, .3, {}), "RimCut": ((.72, .73, .75), 1, .2, {}),
    "Disc": ((.42, .42, .43), 1, .38, {}), "Caliper": ((.02, .10, .55), .2, .3, dict(coat=.6)), "CaliperGold": ((.45, .30, .08), .3, .3, dict(coat=.6)), "LeatherSand": ((.42, .36, .28), 0, .5, {}), "Leather": ((.025, .024, .024), 0, .55, {}),
    "LeatherAccent": ((.22, .04, .03), 0, .5, {}), "Alcantara": ((.02, .02, .022), 0, .95, {}), "Fabric": ((.03, .03, .033), 0, .95, {}), "Carpet": ((.015, .015, .016), 0, 1, {}),
    "Screen": ((.02, .05, .09), 0, .1, dict(emit=1.2)), "Cluster": ((.02, .03, .05), 0, .1, dict(emit=1.0)), "Gauge": ((.01, .01, .012), 0, .3, {}), "Ambient": ((.1, .5, 1), 0, .3, dict(emit=3)), "Engine": ((.12, .12, .125), .8, .45, {}),
    "EngineCover": ((.02, .02, .022), 0, .4, {}), "EngineRed": ((.35, .015, .01), 0, .4, {}), "Belt": ((.02, .02, .02), 0, .9, {}), "Orange": ((.8, .2, .02), 0, .5, {}),
}


# слот: текстура, метров на плитку, сила нормали
TILES = {"Leather": ("Leather", .5, .8), "LeatherAccent": ("Leather", .5, .8), "LeatherSand": ("Leather", .5, .8), "Carbon": ("Carbon", .16, .3), "Alcantara": ("Suede", .3, .8),
         "Fabric": ("Suede", .3, .8), "Carpet": ("Suede", .12, 1), "Metal": ("Brushed", .4, .5), "Plastic": ("Grain", .3, .7), "Rubber": ("Grain", .25, .5), "BlackMatte": ("Grain", .3, .4), "Dark": ("Grain", .3, .3)}

# прозрачные слоты: в Unreal это отдельные сетки без Nanite
CLEAR = ("Glass", "GlassDark", "LightGlass", "LightRed")
# слоты с развёрткой 0..1 по каждой пластине
FACE = ("Mirror", "Cluster", "Screen")
