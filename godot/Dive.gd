extends Node3D
# «SCP-3000: Ты здесь уже был» — mission flow, bathyscaphe, cameras and story.
# Chapters: 1 Приказ (prologue) · 2 Погружение (reach the abandoned station) · 3 Первый контакт
# (find the sleeping creature by sonar) · 4 Добыча (scan, deploy the manipulator, fill three Y-909
# tanks) · 5 Правда · 6 Последний выбор (return, destroy or broadcast the truth).
# Buoys still hold records of earlier descents (sonar or four seconds of silence), and four notes
# lie in capsules: both are optional evidence for the truth ending.
const WAY = [Vector3(0,0,-8),Vector3(24,1,-34),Vector3(-16,-1,-43),Vector3(0,0,24)]
const DOCK = Vector3(0,0,24)
const STATION_OLD = Vector3(28,0,-38)
const SAMPLE_TIME = [6.0,7.0,8.0]
const OXYGEN_MAX = 360.0
const Story=preload("res://Story.gd")
var emergency=preload("res://Emergency.gd").new()
var cabin=preload("res://Cabin.gd").new()
var read_paper=false
var ocean=preload("res://Ocean.gd").new()
var beast=preload("res://Beast.gd").new()
var hud=preload("res://Panel.gd").new()
var settings=preload("res://Settings.gd").new()
var mind=preload("res://Mind.gd").new()
var sounds=preload("res://Soundscape.gd").new()
var comic=preload("res://Comic.gd").new()
var route=preload("res://Passage.gd").new()
var arm=preload("res://Arm.gd").new()
var craft=Node3D.new()
var cam=Camera3D.new()
var torch=SpotLight3D.new()
var diver=preload("res://Diver.gd").new()
var shoal=preload("res://Shoal.gd").new()
var monitor=SubViewport.new()
var monitor_cam=Camera3D.new()
var monitor_view=0          # 0 bow, 1 manipulator, 2 stern
var pod
var sound={}
var mode="intro"
var stage=0                 # buoy records heard (0..3)
var records={}              # buoy index -> true
var listening=0.
var listen_buoy=-1
var silent=false
var exposure=1
var remembered=0
var oxygen=OXYGEN_MAX
var strength=3
var yaw=0.0
var pitch=0.0
var hydro=preload("res://Current.gd").new()
var velocity=Vector3.ZERO
var lamp=true
var view=0
var elapsed=0.0
var flash=0.0
var sonar=0.0
var invulnerable=0.0
var message=""
var message_time=0.0
var end_text=""
var end_title=""
var ending=""
var mute=false
var low=false
var quality=2
var auto_helm=false
var dive_axis=0
var stick=Vector2.ZERO
var echo=Vector3.ZERO
var echo_time=0.0
var last_creak=0.0
var rng=RandomNumberGenerator.new()
# Mission state
var chapter=1
var objective="station"     # station, find, scan, extract, return
var station_found=false
var eye_seen=false
var located=false           # the creature has been found by sonar or sight
var last_fix=Vector3.ZERO   # where sonar last placed it
var scan=0.0
var scanning=false          # scan button held
var drill_held=false        # drill button held
var drill_index=-1
var fill=0.0
var samples=0
var energy=100.0
var power_out=false
var pressure=93.0
var stress=0.0
var shown={}                # story pages already shown
# Story state
var launched=false
var found={}             # note index -> true
var note_index=0
var record_index=0
var radio_queue=[]
var radio_msg=[]
var radio_time=0.0
var radio_age=0.0
var radio_calls=0
var heard={}
var thought=""
var thought_time=0.0
var comic_pages=[]
var comic_index=0
var comic_time=0.0
var comic_after=""
var back_mode="intro"
var endings_seen={}
var turn_rate=0.0
var last_yaw=0.0

func _ready():
    Soundscape_buses()
    settings.load_or_default()
    exposure=settings.exposure
    load_endings()
    add_child(shoal)
    add_child(ocean)
    ocean.build(WAY)
    add_child(cabin)
    cabin.build(ocean)
    emergency.build(cabin)
    add_child(craft)
    pod=ocean.submarine(craft)
    arm.build(ocean,craft)
    craft.add_child(cam)
    cam.current=true
    ocean.attach_water(cam)
    cam.near=0.06
    cam.far=115
    cam.fov=69
    craft.add_child(torch)
    torch.spot_angle=38
    torch.spot_range=29
    torch.shadow_bias=.035
    torch.shadow_normal_bias=.51
    torch.shadow_blur=1.4
    torch.light_energy=21
    torch.light_color=Color("defff5")
    torch.shadow_enabled=true
    torch.light_specular=0.5
    torch.spot_attenuation=1.2
    # External camera feed for the cabin monitor (rendered only while seated at the console).
    add_child(monitor)
    monitor.size=Vector2i(384,216)
    monitor.render_target_update_mode=SubViewport.UPDATE_DISABLED
    monitor.add_child(monitor_cam)
    monitor_cam.fov=72
    monitor_cam.far=90
    monitor_cam.near=.1
    cabin.attach_feed(monitor.get_texture())

    add_child(beast)
    beast.nav.build(ocean)
    route.build(ocean,1.6,2.4)
    beast.hit.connect(damage)
    beast.roar.connect(func(): play("roar"); note("АТАКА  /  Полный ход в сторону!",2.2); vibrate(120))
    beast.voice.connect(func(kind): sounds.voice(kind))
    beast.eye_open.connect(eye_opened)
    for key in ["motor","deep","ping","hull","log","crash","radio","ocean","wake"]:
        var player=AudioStreamPlayer.new()
        player.stream=load("res://sound/"+key+".wav")
        if key in ["motor","deep","ocean","wake"]:
            player.stream.loop_mode=AudioStreamWAV.LOOP_FORWARD
            player.stream.loop_end=int(player.stream.get_length()*player.stream.mix_rate)
        add_child(player)
        sound[key]=player
    add_child(sounds)
    sounds.setup(self)
    sound.radio.volume_db=-10
    sound.crash.volume_db=-10
    sound.hull.volume_db=-9
    sound.roar.volume_db=-6
    sound.ocean.volume_db=-14
    play("ocean")
    sound.abyss_call.volume_db=-2
    sound.rumble.volume_db=2
    var layer=CanvasLayer.new()
    add_child(layer)
    layer.add_child(hud)
    hud.game=self
    hud.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    add_child(diver)
    ocean.light(self,Vector3(-.6,1.8,192.7),Color("2effbd"),11,4.8)
    for x in [8.2,10.7]:
        ocean.girder(Vector3(x,-12,191),Vector3(x,14,191),.55,ocean.steel)
    ocean.girder(Vector3(6.3,7,190.8),Vector3(12,-1,190.8),.48,ocean.steel)
    craft.position=Vector3(0,0,200)
    lamp=false
    cam.fov=59
    beast.direction=Vector3.LEFT
    beast.get_child(0).scale=Vector3.ONE*26.8
    beast.get_child(0).position.x=21.44
    ocean.water_pass.set_shader_parameter("exposure_gain",[.81,1.,1.26][exposure])
    settings.apply(self)
    portrait(0.0)
    update_view()

func Soundscape_buses():
    preload("res://Soundscape.gd").ensure_buses()

func portrait(dt):
    diver.drift(elapsed)
    beast.position=Vector3(-9.6+.66*sin(elapsed*.31),-4.2+.24*sin(elapsed*.58),184+.64*sin(elapsed*.37))
    beast.animate(dt,0)
    beast.eyes(ocean.water_pass)
    ocean.update_water(torch,view,low,elapsed)

func play(key):
    if not mute and sound.has(key):
        sound[key].play()

func vibrate(ms:int):
    if settings.vibrate and OS.has_feature("mobile"):
        Input.vibrate_handheld(ms)

func music():
    for k in ["deep","motor","ocean","wake"]:
        if not sound[k].playing:
            play(k)
    sounds.start_loops()
    sound.ocean.volume_db=-10
    sound.wake.volume_db=-32
    sound.deep.volume_db=-19
    sound.motor.volume_db=-31

func note(s,t=4.0):
    message=s
    message_time=t

func think(id:String):
    if heard.has("t_"+id):return
    heard["t_"+id]=true
    thought=Story.THOUGHTS[id]
    thought_time=6.

# Queue a radio transmission once per event.
func radio(id:String):
    if heard.has(id):return
    heard[id]=true
    radio_queue.append(Story.RADIO[id])

func radio_line(line:Array):
    radio_queue.append(line)

func in_grotto()->bool:
    var p=craft.position
    return Vector2(p.x-ocean.GROTTO.x,p.z-ocean.GROTTO.z).length()<7.5

func evidence()->int:
    return (1 if station_found else 0)+found.size()+records.size()

func start():
    for player in sound.values():
        player.stream_paused=false
        player.stop()
    sounds.stop_all()
    diver.visible=false
    beast.get_child(0).scale=Vector3.ONE*8.0
    beast.get_child(0).position.x=6.4
    cam.fov=69
    stage=0
    records.clear()
    listening=0
    listen_buoy=-1
    remembered=0
    oxygen=OXYGEN_MAX
    strength=3
    craft.position=DOCK
    yaw=0
    last_yaw=0
    pitch=0
    hydro.reset()
    velocity=Vector3.ZERO
    view=0
    lamp=true
    auto_helm=false
    sonar=0
    flash=0
    elapsed=0
    last_creak=0
    invulnerable=0
    echo_time=0
    chapter=1
    objective="station"
    station_found=false
    eye_seen=false
    located=false
    last_fix=Vector3.ZERO
    scan=0
    scanning=false
    drill_held=false
    drill_index=-1
    fill=0
    samples=0
    energy=100
    power_out=false
    shown.clear()
    arm.reset()
    hud.release_all()
    beast.reset()
    beast.animate(0,0)
    beast.nav.pose(beast.get_child(0),beast.position,beast.skin)
    beast.sync_mouth()
    shoal.panic=0
    shoal.flight.fill(Vector3.ZERO)
    read_paper=false
    emergency.reset()
    cabin.reset_walk()
    mind.reset()
    launched=false
    found.clear()
    radio_queue.clear()
    radio_msg=[]
    radio_time=0
    heard.clear()
    thought_time=0
    ending=""
    for i in ocean.notes:ocean.notes[i].visible=true
    inside(true)
    music()
    update_view()
    note("Сядь за пульт или нажми «К управлению». Цель — станция «Глубина-1».",7)
    think("start")
    play_comic(Story.PROLOGUE,"cabin")

func play_comic(pages:Array,after:String):
    comic_pages=pages
    comic_index=0
    comic_time=0
    comic_after=after
    mode="comic"
    hud.release_all()
    scanning=false
    drill_held=false

# A story page shown once; the world waits while it is on screen.
func story(key:String,pages:Array):
    if shown.has(key):return
    shown[key]=true
    play_comic(pages,mode if mode in ["game","cabin","helm"] else "game")

func comic_next():
    var page=comic_pages[comic_index]
    if comic_time<comic.page_length(page)*.6:
        comic_time=comic.page_length(page)+2.
        return
    comic_index+=1
    comic_time=0
    if comic_index>=comic_pages.size():
        mode=comic_after
        set_view_mode(mode)

func update_view():
    craft.rotation.y=yaw
    pod.visible=view==2
    cam.position=Vector3(0,2.5,7.2) if view==2 else Vector3.ZERO
    cam.rotation=Vector3(-0.25 if view==2 else pitch,PI if view==1 else 0.0,0)
    if mode in ["game","helm"]:
        cam.rotation.z=hydro.roll*.62+.006*sin(elapsed*1.2)
        cam.rotation.x+=hydro.trim*.5
        pod.rotation.z=hydro.roll
        pod.rotation.x=hydro.trim
    torch.rotation.x=pitch
    torch.position.z=-2.6 if view==2 else -0.2
    torch.visible=lamp and not power_out
    ocean.update_water(torch,view,low,elapsed)
    beast.eyes(ocean.water_pass)
    mind.apply(ocean.water_pass)
    ocean.debris.position=craft.position
    ocean.plankton.position=craft.position
    ocean.bubble.position=craft.to_global(Vector3(0,-0.4,2.5))
    ocean.bubble.emitting=velocity.length()>0.4
    if mode=="helm":
        # Monitor camera: bow, manipulator close-up or stern.
        var spots=[[Vector3(0,.2,-1.2),Vector3(pitch*.6,0,0)],[Vector3(.9,-.2,-1.3),Vector3(-.42,-.25,0)],[Vector3(0,.3,2.4),Vector3(-.1,PI,0)]]
        var s=spots[monitor_view]
        monitor_cam.global_transform=craft.global_transform*Transform3D(Basis.from_euler(s[1]),s[0])

func damage():
    if invulnerable>0 or mode not in ["game","cabin","helm"]:
        return
    strength-=1
    flash=1
    invulnerable=4
    play("crash")
    vibrate(350)
    mind.clarity=maxf(0.,mind.clarity-.08)
    drill_held=false
    if strength<=0:
        finish(false,"Корпус не выдержал. Выключай свет и сбрасывай ход при сближении.")
    else:
        emergency.ignite()
        emergency.breach()
        radio("damage")
        note("ПОЖАР И ТЕЧЬ  /  Открой рубку: потуши огонь, завари пробоину.",6)

# won: reached an ending; id selects the drawn epilogue.
func finish(won,why,id=""):
    end_text=why
    end_title=""
    ending=id
    sound.motor.stop()
    sound.wake.stop()
    hud.release_all()
    scanning=false
    drill_held=false
    scan_touch=false
    drill_touch=false
    if id!="":
        end_title=Story.ENDINGS[id].title
        endings_seen[id.trim_suffix("_cut")]=true
        save_endings()
    if won:
        play("log")
    if id!="":
        play_comic(Story.ending_pages(id),"won" if won else "lost")
    else:
        mode="won" if won else "lost"

func main_endings_seen()->int:
    var n=0
    for k in Story.MAIN_ENDINGS:
        if endings_seen.has(k):n+=1
    return n

func load_endings():
    var cfg=ConfigFile.new()
    if cfg.load("user://endings.cfg")==OK:
        for k in cfg.get_section_keys("seen") if cfg.has_section("seen") else []:
            endings_seen[k]=true

func save_endings():
    var cfg=ConfigFile.new()
    for k in endings_seen:cfg.set_value("seen",k,true)
    cfg.save("user://endings.cfg")

func nearest_buoy()->int:
    var best=-1
    var reach=8.
    for i in 3:
        if records.has(i):continue
        var d=craft.position.distance_to(WAY[i])
        if d<=reach:
            reach=d
            best=i
    return best

func ping():
    if mode not in ["game","cabin","helm"] or sonar>0 or not launched:
        return
    if power_out:
        note("Сонар обесточен. Вернись к станции за зарядом.",3)
        return
    sonar=4
    energy=maxf(0.,energy-2.5)
    play("ping")
    echo=beast.position
    echo_time=5
    shoal.panic=1.6
    beast.ping(craft.position)
    var gap=beast.position.distance_to(craft.position)
    if gap<60.:
        located=true
        last_fix=beast.position
    if mind.unease()>.5 and rng.randf()<.5:
        mind.false_echo=craft.position+Vector3(rng.randf_range(-18,18),0,rng.randf_range(-18,18))
        mind.false_echo_time=5
    var b=nearest_buoy()
    if b>=0:
        collect(b,false)
    elif objective=="find":
        note("ГИДРОЛОКАТОР  /  Крупная цель в %d м, пеленг %s" % [roundi(gap),bearing_text(beast.position)] if gap<60. else "ГИДРОЛОКАТОР  /  Чисто. Ищи севернее.",4)
    else:
        note("ЭХО  /  SCP-3000 в %d м   ·   %s в %d м" % [roundi(gap),target_name(),roundi(target().distance_to(craft.position))],3)

func bearing_text(at:Vector3)->String:
    var local=craft.to_local(at)
    var a=rad_to_deg(atan2(local.x,-local.z))
    return "прямо" if absf(a)<20 else ("справа %d°"%roundi(a) if a>0 else "слева %d°"%roundi(-a))

func collect(i:int,quiet):
    silent=quiet
    records[i]=true
    record_index=records.size()-1
    stage=records.size()
    listening=0
    listen_buoy=-1
    if quiet:remembered+=1
    play("radio")
    oxygen=minf(OXYGEN_MAX,oxygen+15)
    mind.restore(.18)
    back_mode=mode if mode in ["game","cabin","helm"] else "game"
    mode="memory"
    hud.release_all()
    auto_helm=false
    sound.motor.stream_paused=true
    sound.wake.stream_paused=true
    sound.ocean.volume_db=-16
    play("log")
    radio("record")

func pick_note(i:int):
    found[i]=true
    note_index=i
    ocean.notes[i].visible=false
    mind.restore(.12)
    back_mode=mode
    mode="note"
    hud.release_all()
    auto_helm=false
    play("log")
    if i==3:radio("station_note")

# Where the current objective is, for the marker, the radar and the course assist.
func target()->Vector3:
    match objective:
        "station":return STATION_OLD
        "find":return last_fix if located else Vector3(10,0,-40)
        "scan":return beast.position
        "extract":
            var i=nearest_ore()
            return beast.ore_world(i) if i>=0 else beast.position
        _:return DOCK

func target_name()->String:
    match objective:
        "station":return "ГЛУБИНА-1"
        "find":return "КОНТАКТ" if located else "СЕКТОР ПОИСКА"
        "scan":return "SCP-3000"
        "extract":return "Y-909"
        _:return "ГЛУБИНА-2"

func nearest_ore()->int:
    var best=-1
    var reach=INF
    for i in beast.ore.size():
        if beast.ore_left(i)<.05:continue
        var d=beast.ore_world(i).distance_to(craft.position)
        if d<reach:
            reach=d
            best=i
    return best

# Inside the bathyscaphe: walking (cabin), seated at the console (helm), or the full view (game).
func set_view_mode(m:String):
    var indoors=m in ["cabin","helm"]
    cabin.visible=indoors
    cam.visible=not indoors or m=="helm"
    sounds.inside(indoors)
    if indoors:
        cabin.camera.make_current()
    else:
        cam.make_current()
    cabin.seated=m=="helm"
    monitor.render_target_update_mode=SubViewport.UPDATE_ALWAYS if m=="helm" else SubViewport.UPDATE_DISABLED
    cabin.live_feed(m=="helm")

func inside(on):
    hud.release_all()
    cabin.pace=Vector2.ZERO
    mode="cabin" if on else "game"
    if not on:
        cabin.boots.stop()
        launch()
    set_view_mode(mode)
    if on:
        if emergency.needs_tool():emergency.aim()
        cabin.stand()
        cabin.refresh(self,0)
    sound.motor.stream_paused=on or mute
    sound.ocean.volume_db=-16 if on else -10
    sound.wake.stream_paused=on or mute

func launch():
    if launched:return
    launched=true
    chapter=2
    radio("launch")
    story("descent",Story.DESCENT)

func sit():
    if not can_leave_cabin():
        note("Сначала потуши пожар и заварь шов на пульте.",3)
        return
    hud.release_all()
    cabin.boots.stop()
    mode="helm"
    cabin.sit()
    set_view_mode("helm")
    sound.motor.stream_paused=mute
    sound.wake.stream_paused=mute
    think("helm")
    launch()

func can_leave_cabin()->bool:
    return emergency.state=="ok" and not emergency.busy()

func use_device(key:String):
    play("click")
    match key:
        "lamp":toggle_lamp()
        "ping":
            if not launched:note("Сонар работает только в рейсе.",3)
            else:ping()
        "radio":
            radio_line(Story.RADIO_CALLS[radio_calls%Story.RADIO_CALLS.size()])
            radio_calls+=1
        "pump":emergency.toggle_pump(self)
        "helm":sit()
        "arm":toggle_arm()
        "hatch":
            heard.erase("t_hatch")
            think("hatch")

func toggle_lamp():
    if power_out:
        note("Прожектор обесточен.",2.5)
        return
    lamp=not lamp
    torch.visible=lamp
    note("Прожектор включён." if lamp else "Прожектор выключен. Снаружи темно.",2.5)
    if not lamp:think("lamp_off")

func toggle_arm():
    if power_out:
        note("Манипулятор обесточен.",2.5)
        return
    arm.out=not arm.out
    play("servo")
    note("Манипулятор выдвигается." if arm.out else "Манипулятор убран.",2.)

func cycle_quality():
    settings.quality=(settings.quality+1)%3
    settings.save()
    settings.apply(self)

func apply_quality(level:int):
    quality=level
    low=level==0
    torch.shadow_enabled=level>=1
    ocean.find_child("Daylight",true,false).shadow_enabled=level==2
    ocean.debris.amount=[255,450,710][level]
    ocean.bubble.amount=[22,40,64][level]
    ocean.set_detail(level)
    ocean.water_pass.set_shader_parameter("beam_steps",[3,6,9][level])
    ocean.environment.glow_enabled=level>=1
    ocean.environment.adjustment_enabled=level>=1
    shoal.quality=level
    beast.set_quality(level)
    monitor.size=[Vector2i(256,144),Vector2i(320,180),Vector2i(384,216)][level]

func action(key):
    if key=="home":
        hud.release_all()
        emergency.reset()
        for s in sound.values():s.stop()
        get_tree().change_scene_to_file("res://Dive.tscn")
        return
    if key=="exposure":
        exposure=(exposure+1)%3
        settings.exposure=exposure
        settings.save()
        ocean.water_pass.set_shader_parameter("exposure_gain",[.81,1.,1.26][exposure])
        return
    if mode=="settings":
        match key:
            "quality":cycle_quality()
            "fps":
                settings.fps=30 if settings.fps==60 else 60
            "sens_down":settings.sensitivity=maxf(.4,settings.sensitivity-.2)
            "sens_up":settings.sensitivity=minf(2.4,settings.sensitivity+.2)
            "vol_down":settings.volume=maxf(0.,settings.volume-.1)
            "vol_up":settings.volume=minf(1.,settings.volume+.1)
            "vibrate":settings.vibrate=not settings.vibrate
            "subtitles":settings.subtitles=not settings.subtitles
            "back","pause":
                mode=back_mode
        settings.save()
        settings.apply(self)
        return
    if key=="settings" and mode in ["intro","pause"]:
        back_mode=mode
        mode="settings"
        return
    if mode=="comic":
        if key in ["next","resume","pause","back"]:comic_next()
        elif key=="skip":
            comic_index=comic_pages.size()-1
            comic_time=99
            comic_next()
        return
    if mode=="memory":
        if key in ["resume","pause"]:
            mode=back_mode
            sound.motor.stream_paused=mute or mode=="cabin"
            sound.wake.stream_paused=mute or mode=="cabin"
            note("Запись %d из 3 сохранена. Цель   /   %s"%[records.size(),target_name()],4)
        return
    if mode=="note":
        if key in ["resume","pause","back"]:mode=back_mode
        return
    if mode=="paper":
        if key in ["back","pause","paper"]:mode="cabin"
        return
    if mode=="cabin":
        if key=="service":
            hud.release_all()
            if emergency.needs_tool():emergency.use_tool(self)
            elif emergency.state=="ok" and not emergency.busy() and emergency.open_leaks()==0:
                emergency.ignite(true)
                emergency.aim()
            return
        if key=="pump":
            emergency.toggle_pump(self)
            return
        if emergency.busy():return
        if key=="use" and cabin.focus!=null:
            use_device(cabin.focus[0])
            return
        if key=="torch":
            cabin.lantern.visible=not cabin.lantern.visible
        elif key=="frame":
            cabin.switch_frame(cabin.film_index+1)
        elif key=="paper":
            hud.release_all()
            cabin.pace=Vector2.ZERO
            read_paper=true
            mode="paper"
        elif key=="sit":sit()
        elif key in ["helm","cabin"] and can_leave_cabin():inside(false)
        elif key=="pause" and launched:
            back_mode="cabin"
            mode="pause"
            hud.release_all()
            for player in sound.values():player.stream_paused=true
            sounds.pause(true)
        elif key=="pause" and can_leave_cabin():inside(false)
        return
    if mode=="decision":
        match key:
            "return":finish(true,Story.ENDINGS["return"].text,"return")
            "destroy":finish(true,Story.ENDINGS.destroy.text,"destroy")
            "truth":
                var id="truth" if evidence()>=4 else "truth_cut"
                finish(true,Story.ENDINGS[id].text,id)
            "recover":
                read_paper=true
                mode="lastpaper"
        return
    if mode=="lastpaper":
        if key in ["back","pause","paper"]:mode="decision"
        return
    if key=="quality":
        cycle_quality()
        return
    if key=="viewer":
        get_tree().change_scene_to_file("res://Viewer.tscn")
        return
    if key=="sound":
        mute=not mute
        for player in sound.values():
            player.stream_paused=mute
        sounds.pause(mute)
        if not mute and mode=="intro" and not sound.ocean.playing:play("ocean")
        if mode=="pause":
            for player in sound.values():player.stream_paused=true
        return
    if key=="start":
        start()
        return
    if key=="pause" and mode=="pause":
        mode=back_mode if back_mode in ["game","cabin","helm"] else "game"
        hud.release_all()
        for player in sound.values():
            player.stream_paused=mute
        sounds.pause(mute)
        if not mute:music()
        if mode=="cabin":
            sound.motor.stream_paused=true
            sound.wake.stream_paused=true
        return
    if key=="pause" and mode in ["game","helm"]:
        back_mode=mode
        mode="pause"
        hud.release_all()
        for player in sound.values():player.stream_paused=true
        sounds.pause(true)
        return
    if mode=="helm":
        match key:
            "stand":
                mode="cabin"
                cabin.stand()
                set_view_mode("cabin")
                sound.motor.stream_paused=true
                sound.wake.stream_paused=true
                return
            "outside":
                mode="game"
                set_view_mode("game")
                return
            "monitor":
                monitor_view=(monitor_view+1)%3
                return
    if key=="cabin" and mode=="game":
        inside(true)
        return
    if mode not in ["game","helm"]:return
    match key:
        "ping": ping()
        "lamp":
            toggle_lamp()
            play("click")
        "arm":toggle_arm()
        "cam":
            view=(view+1)%3
            pitch=0
        "guide": auto_helm=not auto_helm
    update_view()

# Held buttons (scan, drill) are set by the HUD while a finger rests on them.
var scan_touch=false
var drill_touch=false
func hold(key:String,on:bool):
    if key=="scan":scan_touch=on
    elif key=="drill":drill_touch=on

func _notification(what):
    if what==NOTIFICATION_WM_CLOSE_REQUEST:
        for player in sound.values():player.stop()
    if what==NOTIFICATION_APPLICATION_PAUSED and mode=="cabin":hud.release_all()
    if what==NOTIFICATION_APPLICATION_PAUSED and mode in ["game","cabin","helm"] and launched:
        action("pause")

# Script cost per physics frame (for tests and the optional overlay).
var perf_sum=0.0
var perf_n=0
var perf_max=0.0
func _physics_process(dt):
    var t0=Time.get_ticks_usec()
    step_frame(dt)
    var ms=(Time.get_ticks_usec()-t0)/1000.
    if mode in ["game","helm"]:
        perf_sum+=ms
        perf_n+=1
        perf_max=maxf(perf_max,ms)

func step_frame(dt):
    hud.queue_redraw()
    if mode=="comic":
        comic_time+=dt
        return
    if mode=="cabin":
        if not emergency.busy():cabin.refresh(self,dt)
        emergency.update(self,dt)
        if launched:simulate(dt,true)
        return
    if mode=="helm":
        cabin.refresh(self,dt)
        emergency.update(self,dt)
        simulate(dt,false)
        return
    if mode=="intro":
        ocean.lamps[0].light_energy=3.0+2.0*sin(elapsed*3.0)
        elapsed+=dt
        portrait(dt)
        return
    if mode!="game":return
    emergency.update(self,dt)
    simulate(dt,false)

func simulate(dt:float,indoors:bool):
    elapsed+=dt
    oxygen-=dt*(1.0+0.16*(3-strength)+(1. if emergency.state=="fire" else 0.)+(.5 if emergency.water>.3 else 0.))
    if oxygen<=0:
        oxygen=0
        finish(false,"Кислород закончился. Станция «Глубина-1» и записи на буях пополняют запас.")
        return
    if emergency.water>=1.:
        finish(false,"Отсек затоплен. Заваривай течи сразу и не забывай про помпу.")
        return
    invulnerable-=dt
    message_time-=dt
    thought_time-=dt
    sonar=maxf(0,sonar-dt)
    echo_time-=dt
    flash=maxf(0,flash-dt*1.4)
    radio_tick(dt)
    if elapsed-last_creak>21:
        last_creak=elapsed
        play("hull")
    var input=Vector2.ZERO
    var depth=0
    if not indoors:
        input=stick+Vector2(float(Input.is_key_pressed(KEY_D))-float(Input.is_key_pressed(KEY_A)),float(Input.is_key_pressed(KEY_S))-float(Input.is_key_pressed(KEY_W)))
        depth=dive_axis+int(Input.is_key_pressed(KEY_E))-int(Input.is_key_pressed(KEY_Q))
        scanning=scan_touch or Input.is_key_pressed(KEY_V)
        drill_held=drill_touch or Input.is_key_pressed(KEY_X)
    if input.length()>0.1:
        auto_helm=false
    var goal:Vector3=target()
    var to:Vector3=goal-craft.position
    var up=float(depth)
    if auto_helm and not indoors:
        # Course assist follows a route around platforms, wrecks and the grotto.
        var p=Vector2(craft.position.x,craft.position.z)
        var waypoint=route.waypoint(p,Vector2(goal.x,goal.z),dt)
        var leg=Vector3(waypoint.x-p.x,0,waypoint.y-p.y)
        var bearing=atan2(-leg.x,-leg.z)
        yaw=rotate_toward(yaw,bearing,dt*1.65)
        var stop=6.5 if objective in ["scan","extract"] else 4.
        var ahead=clampf((to.length()-stop)/6.0,0,0.78)
        if waypoint.distance_to(Vector2(goal.x,goal.z))>.5:ahead=maxf(ahead,.6)
        input.y=-ahead*maxf(0,cos(bearing-yaw))
        up=clampf(to.y,-1,1)
        if to.length()<stop+1.8:
            auto_helm=false
    turn_rate=lerpf(turn_rate,angle_difference(last_yaw,yaw)/maxf(dt,.001),1-exp(-dt*4))
    last_yaw=yaw
    hydro.heading_rate=turn_rate
    craft.rotation.y=yaw
    var thrust=.4 if power_out else 1.
    var aim=(craft.basis*Vector3(input.x,0,input.y)).limit_length()*6.8*thrust
    aim.y=up*2.4*thrust
    if indoors:aim=Vector3.ZERO
    hydro.move(self,dt,aim)
    if hydro.impact>4.2 and hydro.splash>=.99 and rng.randf()<.35:
        emergency.breach()
        radio("leak")
        note("ТЕЧЬ  /  Удар повредил обшивку. Заварь пробоину в рубке.",5)
    if emergency.open_leaks()>0:radio("leak")
    if emergency.state=="fire":story("fire",Story.FIRE_PAGES)
    ocean.kelp.set_shader_parameter("clock",elapsed)
    ocean.kelp.set_shader_parameter("vessel",craft.position)
    ocean.kelp.set_shader_parameter("beast",beast.position)
    ocean.floor_mat.set_shader_parameter("clock",elapsed)
    var power=velocity.length()/7.0
    sound.motor.volume_db=-35+power*20
    sound.ocean.volume_db=(-16 if indoors else -10)+.25*craft.position.y
    sound.wake.volume_db=-35+power*23
    sound.motor.pitch_scale=0.74+power*0.61
    for i in 3:
        ocean.lamps[i].light_energy=0.35 if records.has(i) else 3+sin(elapsed*4+i)*2
    for i in ocean.notes:
        var capsule=ocean.notes[i]
        if found.has(i):continue
        capsule.get_meta("beacon").light_energy=1.6*maxf(0.,sin(elapsed*2.4+i))
        if craft.position.distance_to(capsule.position)<3.6 and not indoors:
            pick_note(i)
            return
    shoal.swim(elapsed,dt,craft.position,beast.position,low)
    var nearest=null
    var reach=19.
    for i in ocean.lamps_work.size():
        var light=ocean.lamps_work[i]
        light.visible=light.position.distance_to(craft.position)<(21 if low else 36)
        var range_to=light.position.distance_to(craft.position)
        if range_to<reach:
            nearest=light
            reach=range_to
        light.light_energy=25+2*sin(elapsed*3+i)-15*pow(maxf(0,sin(elapsed*1.72+i)),64)
    for work in ocean.lamps_work:
        work.shadow_enabled=quality==2 and work==nearest
    ocean.water_pass.set_shader_parameter("shaft",nearest!=null and not low)
    if nearest!=null:
        ocean.water_pass.set_shader_parameter("lamp_origin",nearest.global_position)
        ocean.water_pass.set_shader_parameter("lamp_axis",-nearest.global_basis.z)
    systems(dt,indoors)
    var before=beast.state
    var was=beast.tactic
    beast.momentum=velocity
    beast.beam=-torch.global_basis.z if lamp and not power_out else Vector3.ZERO
    beast.bump=hydro.splash
    beast.goal=target() if objective in ["return","station"] else Vector3.ZERO
    beast.sheltered=in_grotto()
    beast.restrain=indoors and (emergency.busy() or emergency.needs_tool())
    beast.step(dt,craft.position,0. if indoors else power*.8+(.25 if arm.drilling and arm.deployed() else 0.)+(.12 if arm.moving>.2 else 0.))
    mind.update(self,dt)
    sounds.update(dt)
    update_view()
    var gap=beast.position.distance_to(craft.position)
    if beast.awake() and gap<30:radio("contact")
    if before=="Пробуждение" and beast.state!="Пробуждение":radio("awake")
    if before!="Окружение" and beast.state=="Окружение":radio("encircle")
    if before!="Взгляд" and beast.state=="Взгляд":
        play("abyss_call")
        if gap<14:think("eyes")
    if before!="Отход" and beast.state=="Отход":play("rumble")
    if beast.tactic=="Засада" and was!="Засада" and gap<34:radio("ambush")
    if in_grotto():
        radio("grotto")
        think("grotto_mark")
    if objective=="return" and craft.position.distance_to(DOCK)<30:radio("dock")
    if flash>0:
        cam.position+=Vector3(rng.randf_range(-0.13,0.13),rng.randf_range(-0.08,0.08),0)*flash
    if mind.clarity<=0:
        finish(false,Story.ENDINGS.oblivion.text,"oblivion")
        return
    if mode not in ["game","cabin","helm"]:return
    var buoy=nearest_buoy()
    if buoy>=0 and not lamp and velocity.length()<.65 and not indoors:
        listening+=dt
        listen_buoy=buoy
        if listening>1:radio("silent")
        if listening>=4:
            collect(buoy,true)
            return
    else:
        listening=0
        listen_buoy=-1
    if indoors:return
    mission(dt)

# Energy, pressure, manipulator.
func systems(dt:float,indoors:bool):
    var power=velocity.length()/7.0
    var drain=.02+(.06 if lamp else 0.)+.12*power+(.5 if scanning and objective=="scan" else 0.)+.3*arm.moving+(.55 if arm.drilling and arm.deployed() else 0.)+(.25 if emergency.pump else 0.)
    if craft.position.distance_to(DOCK)<13.:drain-=6.
    energy=clampf(energy-drain*dt,0.,100.)
    if energy<20:radio("low_power")
    if energy<10:think("power")
    var out=energy<=0.
    if out and not power_out:
        lamp=false
        arm.out=false
        note("ОБЕСТОЧЕНО  /  Прожектор, сонар и манипулятор отключены. Ход ослаблен.",5)
    power_out=out
    var metres=924.-craft.position.y
    pressure=metres/10.06+1.
    stress=clampf(metres/924.*(.55+.15*(3-strength)+.08*emergency.open_leaks()),0.,1.)
    if not indoors and objective=="extract":
        var i=nearest_ore()
        arm.aim=beast.ore_world(i) if i>=0 and beast.ore_world(i).distance_to(craft.position)<6. else null
    else:
        arm.aim=null
    arm.update(dt)

func mission(dt:float):
    var gap=beast.position.distance_to(craft.position)
    # The abandoned station can be found at any time: supplies, its log and evidence.
    if not station_found and craft.position.distance_to(STATION_OLD)<9.:
        station_found=true
        oxygen=minf(OXYGEN_MAX,oxygen+60)
        energy=minf(100.,energy+35)
        if objective=="station":objective="find"
        radio("station")
        radio("find")
        think("station")
        note("СТАНЦИЯ «ГЛУБИНА-1»  /  +60 с кислорода, +35% заряда. Журнал прочитан.",6)
        story("station",Story.STATION_PAGES)
        return
    if beast.peeked and not eye_seen and objective in ["station","find"]:eye_opened()
    match objective:
        "find":
            # In the dark close by, the eye opens even if the sonar has not been used.
            if gap<19. and not beast.peeked and beast.sleeping():beast.peek()
            if gap<26.:
                located=true
                last_fix=beast.position
        "scan":
            var near=gap<20. or nearest_body()<18.
            if scanning and near and not power_out:
                scan=minf(1.,scan+dt/5.)
                beast.disturb(dt*.02,craft.position)
                beast.revealed=scan
                if scan>=1.:
                    objective="extract"
                    chapter=4
                    note("СКАН ЗАВЕРШЁН  /  Найдено отложений Y-909: 5. Выдвини манипулятор.",6)
        "extract":
            var i=nearest_ore()
            var close=i>=0 and beast.ore_world(i).distance_to(craft.position)<4.2
            var working=drill_held and close and arm.deployed() and not power_out
            arm.drilling=drill_held and arm.deployed()
            beast.drilling=i if working else -1
            if working:
                drill_index=i
                story("extract",Story.EXTRACT_PAGES)
                var duration=SAMPLE_TIME[mini(samples,2)]
                fill+=dt/duration
                beast.take_ore(i,dt/duration*.9)
                beast.disturb(dt*[.05,.12,.2][mini(samples,2)],craft.position)
                if fill>=1.:sample_done(i)
            elif drill_held and not close and message_time<=0:
                note("Подойди ближе к отложению: 4 м до янтарного нароста.",2)
            elif drill_held and close and not arm.deployed() and message_time<=0:
                note("Сначала выдвини манипулятор.",2)
        "return":
            if craft.position.distance_to(DOCK)<6:
                if emergency.state!="ok" or emergency.open_leaks()>0:
                    if message_time<=0:note("Шлюз заблокирован. Открой рубку и заверши ремонт.",4)
                    return
                objective="choose"
                chapter=6
                hud.release_all()
                sound.motor.stop()
                sound.wake.stop()
                story("return",Story.RETURN_PAGES)
                comic_after="decision"

func nearest_body()->float:
    var best=INF
    for p in beast.body_points():best=minf(best,p[0].distance_to(craft.position))
    return best

func sample_done(i:int):
    samples+=1
    fill=0.
    drill_index=-1
    drill_held=false
    drill_touch=false
    arm.drilling=false
    beast.drilling=-1
    var o=beast.ore[i]
    o.w=0.
    beast.ore[i]=o
    beast.finish_sample()
    play("log")
    # Each sample takes a piece of memory with it.
    mind.clarity=maxf(.05,mind.clarity-(.06+.03*samples))
    think("sample_%d"%samples)
    cabin.set_samples(samples)
    note("КОНТЕЙНЕР %d / 3 ЗАПОЛНЕН"%samples,5)
    if samples==1:
        radio("first_sample")
    elif samples==2:
        radio("second_sample")
        story("memory",Story.MEMORY_PAGES)
    else:
        objective="return"
        chapter=5
        radio("third_sample")
        radio("truth")
        story("truth",Story.TRUTH_PAGES)

func eye_opened():
    # Opened during a comic page: mission() picks it up again once play resumes.
    if eye_seen or mode not in ["game","helm","cabin"]:return
    eye_seen=true
    located=true
    last_fix=beast.position
    chapter=3
    radio("eye")
    radio("scan")
    if objective in ["station","find"]:
        objective="scan"
    story("eye",Story.EYE_PAGES)

func radio_tick(dt:float):
    if radio_time>0:
        radio_time-=dt
        radio_age+=dt
        if radio_time<=0:
            sound["static"].stop()
        return
    if radio_queue.is_empty():return
    radio_msg=radio_queue.pop_front()
    radio_age=0
    radio_time=3.5+String(radio_msg[1]).length()*.055
    if not mute:
        sound["static"].volume_db=-30 if radio_msg[2] else -22
        sound["static"].play()
        if sound.has("voice"):
            sound.voice.pitch_scale=1.12 if radio_msg[0].begins_with("ИРА") else (.84 if radio_msg[0]=="ОПЕРАТОР" else .97)
            sound.voice.play()
