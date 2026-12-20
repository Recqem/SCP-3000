extends Node3D
const WAY = [Vector3(0,0,-8),Vector3(24,1,-34),Vector3(-16,-1,-43),Vector3(0,0,24)]
const CALLS = ["БУЙ 01","БУЙ 02","БУЙ 03","ПРИЧАЛ"]
const LOGS = [
    "01  /  Ира: «D-714, это твой седьмой спуск. Ты просил меня считать».",
    "02  /  Ира: «После каждого рейса Фонд стирает тебе память. Проверь почерк».",
    "03  /  Твой голос: «Ира, я вспомнил. Пусть весь причал услышит эти записи»."]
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
var craft=Node3D.new()
var cam=Camera3D.new()
var torch=SpotLight3D.new()
var diver=preload("res://Diver.gd").new()
var shoal=preload("res://Shoal.gd").new()
var pod
var sound={}
var mode="intro"
var stage=0
var listening=0.
var silent=false
var exposure=1
var remembered=0
var oxygen=240.0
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
# Story state
var launched=false
var found={}             # note index -> true
var note_index=0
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

    add_child(beast)
    beast.nav.build(ocean)
    route.build(ocean,1.6,2.4)
    beast.hit.connect(damage)
    beast.roar.connect(func(): play("roar"); note("АТАКА  /  Полный ход в сторону!",2.2); vibrate(120))
    beast.voice.connect(func(kind): sounds.voice(kind))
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
    listening=0
    remembered=0
    oxygen=240.0
    strength=3
    craft.position=WAY[3]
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
    hud.release_all()
    beast.reset()
    beast.animate(0,0)
    beast.nav.pose(beast.get_child(0),beast.position,beast.skin)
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
    note("У буя нажми «Сонар» или выключи свет и замри на 4 секунды.",7)
    think("start")
    play_comic(Story.PROLOGUE,"cabin")

func play_comic(pages:Array,after:String):
    comic_pages=pages
    comic_index=0
    comic_time=0
    comic_after=after
    mode="comic"
    hud.release_all()

func comic_next():
    var page=comic_pages[comic_index]
    if comic_time<comic.page_length(page)*.6:
        comic_time=comic.page_length(page)+2.
        return
    comic_index+=1
    comic_time=0
    if comic_index>=comic_pages.size():
        mode=comic_after

func update_view():
    craft.rotation.y=yaw
    pod.visible=view==2
    cam.position=Vector3(0,2.5,7.2) if view==2 else Vector3.ZERO
    cam.rotation=Vector3(-0.25 if view==2 else pitch,PI if view==1 else 0.0,0)
    if mode=="game":
        cam.rotation.z=hydro.roll*.62+.006*sin(elapsed*1.2)
        cam.rotation.x+=hydro.trim*.5
        pod.rotation.z=hydro.roll
        pod.rotation.x=hydro.trim
    torch.rotation.x=pitch
    torch.position.z=-2.6 if view==2 else -0.2
    torch.visible=lamp
    ocean.update_water(torch,view,low,elapsed)
    beast.eyes(ocean.water_pass)
    mind.apply(ocean.water_pass)
    ocean.debris.position=craft.position
    ocean.plankton.position=craft.position
    ocean.bubble.position=craft.to_global(Vector3(0,-0.4,2.5))
    ocean.bubble.emitting=velocity.length()>0.4

func damage():
    if invulnerable>0 or mode not in ["game","cabin"]:
        return
    strength-=1
    flash=1
    invulnerable=4
    play("crash")
    vibrate(350)
    mind.clarity=maxf(0.,mind.clarity-.08)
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
    if id!="":
        end_title=Story.ENDINGS[id].title
        endings_seen[id]=true
        save_endings()
    if won:
        play("log")
    if id!="":
        play_comic(Story.ending_pages(id),"won" if won else "lost")
    else:
        mode="won" if won else "lost"

func load_endings():
    var cfg=ConfigFile.new()
    if cfg.load("user://endings.cfg")==OK:
        for k in cfg.get_section_keys("seen") if cfg.has_section("seen") else []:
            endings_seen[k]=true

func save_endings():
    var cfg=ConfigFile.new()
    for k in endings_seen:cfg.set_value("seen",k,true)
    cfg.save("user://endings.cfg")

func ping():
    if mode not in ["game","cabin"] or sonar>0 or not launched:
        return
    sonar=4
    play("ping")
    echo=beast.position
    echo_time=5
    shoal.panic=1.6
    beast.ping(craft.position)
    if mind.unease()>.5 and rng.randf()<.5:
        mind.false_echo=craft.position+Vector3(rng.randf_range(-18,18),0,rng.randf_range(-18,18))
        mind.false_echo_time=5
    if stage<3 and craft.position.distance_to(WAY[stage])<=8:
        collect(false)
    else:
        note("ЭХО  /  Левиафан в %d м   ·   %s в %d м" % [roundi(echo.distance_to(craft.position)),CALLS[stage],roundi(WAY[stage].distance_to(craft.position))],3)

func collect(quiet):
    silent=quiet
    stage+=1
    listening=0
    if quiet:remembered+=1
    if stage==1:play("radio")
    oxygen=minf(240,oxygen+15)
    mind.restore(.22)
    back_mode=mode if mode in ["game","cabin"] else "game"
    mode="memory"
    hud.release_all()
    auto_helm=false
    sound.motor.stream_paused=true
    sound.wake.stream_paused=true
    sound.ocean.volume_db=-16
    play("log")
    radio(["first_buoy","second_buoy","third_buoy"][stage-1])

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

func inside(on):
    hud.release_all()
    cabin.pace=Vector2.ZERO
    mode="cabin" if on else "game"
    cabin.visible=on
    if not on:
        cabin.boots.stop()
        if not launched:
            launched=true
            radio("launch")
    cam.visible=not on
    sounds.inside(on)
    if on:
        if emergency.needs_tool():emergency.aim()
        cabin.camera.make_current()
        cabin.refresh(self,0)
    else:
        cam.make_current()
    sound.motor.stream_paused=on or mute
    sound.ocean.volume_db=-16 if on else -10
    sound.wake.stream_paused=on or mute

func can_leave_cabin()->bool:
    return emergency.state=="ok" and not emergency.busy()

func use_device(key:String):
    play("click")
    match key:
        "lamp":
            lamp=not lamp
            torch.visible=lamp
            note("Прожектор включён." if lamp else "Прожектор выключен. Снаружи темно.",2.5)
            if not lamp:think("lamp_off")
        "ping":
            if not launched:note("Сонар работает только в рейсе.",3)
            else:ping()
        "radio":
            radio_line(Story.RADIO_CALLS[radio_calls%Story.RADIO_CALLS.size()])
            radio_calls+=1
        "pump":emergency.toggle_pump(self)
        "helm":
            if can_leave_cabin():inside(false)
            else:note("Сначала потуши пожар и заварь шов на пульте.",3)
        "hatch":
            heard.erase("t_hatch")
            think("hatch")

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
            note("Возвращайся к причалу. Выбери канал передачи." if stage==3 else "Следующая цель   /   "+CALLS[stage],4)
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
        if key=="send" and read_paper:
            finish(true,Story.ENDINGS.send.text,"send")
        elif key=="erase":
            finish(true,Story.ENDINGS.erase.text,"erase")
        elif key=="truth" and found.size()==4:
            finish(true,Story.ENDINGS.truth.text,"truth")
        elif key=="recover":
            read_paper=true
            mode="lastpaper"
        return
    if mode=="lastpaper":
        if key in ["back","pause","paper"]:mode="decision"
        return
    if key=="cabin" and mode=="game":
        inside(true)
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
        mode=back_mode if back_mode in ["game","cabin"] else "game"
        hud.release_all()
        for player in sound.values():
            player.stream_paused=mute
        sounds.pause(mute)
        if not mute:music()
        if mode=="cabin":
            sound.motor.stream_paused=true
            sound.wake.stream_paused=true
        return
    if key=="pause" and mode=="game":
        back_mode="game"
        mode="pause"
        hud.release_all()
        for player in sound.values():player.stream_paused=true
        sounds.pause(true)
        return
    if mode!="game":return
    match key:
        "ping": ping()
        "lamp":
            lamp=not lamp
            play("click")
        "cam":
            view=(view+1)%3
            pitch=0
        "guide": auto_helm=not auto_helm
    update_view()

func _notification(what):
    if what==NOTIFICATION_WM_CLOSE_REQUEST:
        for player in sound.values():player.stop()
    if what==NOTIFICATION_APPLICATION_PAUSED and mode=="cabin":hud.release_all()
    if what==NOTIFICATION_APPLICATION_PAUSED and mode in ["game","cabin"] and launched:
        action("pause")

# Script cost per physics frame (for tests and the optional overlay).
var perf_sum=0.0
var perf_n=0
var perf_max=0.0
func _physics_process(dt):
    var t0=Time.get_ticks_usec()
    step_frame(dt)
    var ms=(Time.get_ticks_usec()-t0)/1000.
    if mode=="game":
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
        finish(false,"Кислород закончился. За каждую запись даётся ещё 15 секунд.")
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
    if input.length()>0.1:
        auto_helm=false
    var to:Vector3=WAY[stage]-craft.position
    var up=float(depth)
    if auto_helm and not indoors:
        # Course assist follows a route around platforms, wrecks and the grotto.
        var p=Vector2(craft.position.x,craft.position.z)
        var waypoint=route.waypoint(p,Vector2(WAY[stage].x,WAY[stage].z),dt)
        var leg=Vector3(waypoint.x-p.x,0,waypoint.y-p.y)
        var bearing=atan2(-leg.x,-leg.z)
        yaw=rotate_toward(yaw,bearing,dt*1.65)
        var ahead=clampf((to.length()-4.0)/6.0,0,0.78)
        if waypoint.distance_to(Vector2(WAY[stage].x,WAY[stage].z))>.5:ahead=maxf(ahead,.6)
        input.y=-ahead*maxf(0,cos(bearing-yaw))
        up=clampf(to.y,-1,1)
        if to.length()<5.8:
            auto_helm=false
    turn_rate=lerpf(turn_rate,angle_difference(last_yaw,yaw)/maxf(dt,.001),1-exp(-dt*4))
    last_yaw=yaw
    hydro.heading_rate=turn_rate
    craft.rotation.y=yaw
    var aim=(craft.basis*Vector3(input.x,0,input.y)).limit_length()*6.8
    aim.y=up*2.4
    if indoors:aim=Vector3.ZERO
    hydro.move(self,dt,aim)
    if hydro.impact>4.2 and hydro.splash>=.99 and rng.randf()<.35:
        emergency.breach()
        radio("leak")
        note("ТЕЧЬ  /  Удар повредил обшивку. Заварь пробоину в рубке.",5)
    if emergency.open_leaks()>0:radio("leak")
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
        ocean.lamps[i].light_energy=0.35 if i<stage else 3+sin(elapsed*4+i)*2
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
    var before=beast.state
    var was=beast.tactic
    beast.momentum=velocity
    beast.beam=-torch.global_basis.z if lamp else Vector3.ZERO
    beast.bump=hydro.splash
    beast.goal=WAY[stage] if stage<3 else Vector3.ZERO
    beast.sheltered=in_grotto()
    beast.restrain=indoors and (emergency.busy() or emergency.needs_tool())
    beast.step(dt,craft.position,0. if indoors else power*.8)
    mind.update(self,dt)
    sounds.update(dt)
    update_view()
    var gap=beast.position.distance_to(craft.position)
    if gap<25:radio("contact")
    if before!="Взгляд" and beast.state=="Взгляд":
        play("abyss_call")
        if gap<14:think("eyes")
    if before!="Отход" and beast.state=="Отход":play("rumble")
    if beast.tactic=="Засада" and was!="Засада" and gap<34:radio("ambush")
    if in_grotto():
        radio("grotto")
        think("grotto_mark")
    if stage==3 and craft.position.distance_to(WAY[3])<30:radio("dock")
    if flash>0:
        cam.position+=Vector3(rng.randf_range(-0.13,0.13),rng.randf_range(-0.08,0.08),0)*flash
    if mind.clarity<=0:
        finish(false,Story.ENDINGS.oblivion.text,"oblivion")
        return
    if mode not in ["game","cabin"]:return
    if stage<3 and craft.position.distance_to(WAY[stage])<=8 and not lamp and velocity.length()<.65:
        listening+=dt
        if listening>1:radio("silent")
        if listening>=4:
            collect(true)
            return
    else:listening=0
    if indoors:return
    if stage==3 and mode=="game" and craft.position.distance_to(WAY[3])<6:
        if emergency.state!="ok" or emergency.open_leaks()>0:
            if message_time<=0:note("Шлюз заблокирован. Открой рубку и заверши ремонт.",4)
            return
        mode="decision"
        hud.release_all()
        sound.motor.stop()
        sound.wake.stop()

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
