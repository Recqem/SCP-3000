extends RefCounted
# Player settings stored in user://settings.cfg.
const PATH="user://settings.cfg"
var quality=2           # 0 low, 1 medium, 2 high
var fps=60
var sensitivity=1.0
var volume=1.0
var vibrate=true
var exposure=1
var subtitles=true
const QUALITY_NAMES=["Низкое","Среднее","Высокое"]

func load_or_default():
    var cfg=ConfigFile.new()
    if cfg.load(PATH)!=OK:
        # First run on a phone: start conservative (OPPO A38 class hardware).
        quality=0 if OS.has_feature("mobile") else 2
        return
    quality=int(cfg.get_value("video","quality",quality))
    fps=int(cfg.get_value("video","fps",fps))
    exposure=int(cfg.get_value("video","exposure",exposure))
    sensitivity=float(cfg.get_value("controls","sensitivity",sensitivity))
    vibrate=bool(cfg.get_value("controls","vibrate",vibrate))
    volume=float(cfg.get_value("audio","volume",volume))
    subtitles=bool(cfg.get_value("audio","subtitles",subtitles))

func save():
    var cfg=ConfigFile.new()
    cfg.set_value("video","quality",quality)
    cfg.set_value("video","fps",fps)
    cfg.set_value("video","exposure",exposure)
    cfg.set_value("controls","sensitivity",sensitivity)
    cfg.set_value("controls","vibrate",vibrate)
    cfg.set_value("audio","volume",volume)
    cfg.set_value("audio","subtitles",subtitles)
    cfg.save(PATH)

func apply(g):
    Engine.max_fps=fps
    var vp=g.get_viewport()
    vp.scaling_3d_scale=[.62,.8,1.][quality]
    vp.mesh_lod_threshold=[4.,2.,1.][quality]
    vp.positional_shadow_atlas_size=[1024,2048,4096][quality]
    RenderingServer.directional_shadow_atlas_set_size([1024,2048,4096][quality],true)
    AudioServer.set_bus_volume_db(0,linear_to_db(maxf(.001,volume)))
    g.apply_quality(quality)
