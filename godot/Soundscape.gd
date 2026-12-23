extends Node
# Audio buses, positional sources and the living ambience around BT-07.
var g
var listener=AudioListener3D.new()
var buoy_voice=[]
var vent_voice=[]
var ship_voice
var whisper_voice
var infra
var buoy_clock=2.0
var ship_clock=9.0
var creak_clock=14.0
var hydro_level=0.0
var drill_voice
var suction_voice
var knock_voice
var gill_voice
var illusion_clock=40.0
var beat_level=0.0

static func ensure_buses():
    if AudioServer.get_bus_index("World")>=0:return
    var specs={
        "World":[["lowpass",2600.],["reverb",.72,.16]],
        "Cabin":[["reverb",.2,.13]],
        "Radio":[["highpass",450.],["lowpass",3200.],["distortion",.25]]}
    for name in specs:
        AudioServer.add_bus()
        var idx=AudioServer.bus_count-1
        AudioServer.set_bus_name(idx,name)
        AudioServer.set_bus_send(idx,"Master")
        for fx in specs[name]:
            var e
            match fx[0]:
                "lowpass":
                    e=AudioEffectLowPassFilter.new()
                    e.cutoff_hz=fx[1]
                "highpass":
                    e=AudioEffectHighPassFilter.new()
                    e.cutoff_hz=fx[1]
                "reverb":
                    e=AudioEffectReverb.new()
                    e.room_size=fx[1]
                    e.wet=fx[2]
                    e.dry=.92
                    e.damping=.55
                "distortion":
                    e=AudioEffectDistortion.new()
                    e.mode=AudioEffectDistortion.MODE_LOFI
                    e.drive=fx[1]
            AudioServer.add_bus_effect(idx,e)

func stream(key:String,looped:bool)->AudioStream:
    var s=load("res://sound/"+key+".wav")
    if looped:
        s=s.duplicate()
        s.loop_mode=AudioStreamWAV.LOOP_FORWARD
        s.loop_end=int(s.get_length()*s.mix_rate)
    return s

func flat(key:String,bus:String,db:float,looped=false)->AudioStreamPlayer:
    var p=AudioStreamPlayer.new()
    p.stream=stream(key,looped)
    p.bus=bus
    p.volume_db=db
    add_child(p)
    g.sound[key]=p
    return p

func spatial(key:String,parent:Node3D,at:Vector3,db:float,reach:float,looped=false)->AudioStreamPlayer3D:
    var p=AudioStreamPlayer3D.new()
    p.stream=stream(key,looped)
    p.bus="World"
    p.volume_db=db
    p.unit_size=reach*.18
    p.max_distance=reach
    p.attenuation_filter_cutoff_hz=2200
    p.attenuation_filter_db=-20
    p.panning_strength=1.2
    parent.add_child(p)
    p.position=at
    return p

func setup(game):
    g=game
    ensure_buses()
    g.craft.add_child(listener)
    # The creature's voices are positional: low calls arrive from where it is.
    for key in ["roar","abyss_call","rumble"]:
        var p=spatial(key,g.beast,Vector3.ZERO,0.,140.)
        g.sound[key]=p
    infra=spatial("infra",g.beast,Vector3.ZERO,2.,160.)
    infra.attenuation_filter_cutoff_hz=900
    g.sound["infra"]=infra
    for key in ["motor","deep","ocean","wake","ping"]:
        if g.sound.has(key):g.sound[key].bus="World"
    for key in ["hull","crash"]:g.sound[key].bus="Cabin"
    g.sound.radio.bus="Radio"
    flat("breath","Cabin",-80,true)
    flat("pressure","World",-24,true)
    flat("hydrophone","Radio",-80,true)
    flat("static","Radio",-80,true)
    flat("creak","Cabin",-16)
    flat("click","Master",-12)
    flat("bubbles","World",-80,true)
    # Y-909 mission: manipulator, radio voices, the body's own alarms.
    flat("servo","Cabin",-14)
    flat("voice","Radio",-10)
    flat("heartbeat","Cabin",-80,true)
    drill_voice=spatial("drill",g.craft,Vector3(.6,-.8,-2.4),-80.,30.,true)
    suction_voice=spatial("suction",g.craft,Vector3(.6,-.8,-2.),-80.,24.,true)
    knock_voice=spatial("knock",g.craft,Vector3(0,0,2),-18.,14.)
    g.sound["knock"]=knock_voice
    var gulp=spatial("gulp",g.beast,Vector3(-2,0,0),4.,120.)
    gulp.attenuation_filter_cutoff_hz=700
    g.sound["gulp"]=gulp
    gill_voice=spatial("gill",g.beast,Vector3(4,0,0),-4.,40.)
    whisper_voice=spatial("whisper",g.craft,Vector3(3,0,0),-26.,12.)
    g.sound["whisper"]=whisper_voice
    for i in 3:
        var b=spatial("ping",g.ocean,g.WAY[i]+Vector3(0,1.6,0),-14.,70.)
        b.pitch_scale=1.35+.1*i
        buoy_voice.append(b)
    for at in g.ocean.seeps:
        var v=spatial("bubbles",g.ocean,at,-6.,26.,true)
        vent_voice.append(v)
    ship_voice=spatial("creak",g.ocean,Vector3(26,-1,12),2.,60.)

func start_loops():
    for v in vent_voice:
        if not v.playing:v.play()
    for key in ["pressure","breath"]:
        if not g.sound[key].playing:g.play(key)

func stop_all():
    for v in vent_voice+buoy_voice+[ship_voice,whisper_voice,infra,drill_voice,suction_voice,knock_voice,gill_voice]:v.stop()
    g.sound.heartbeat.stop()
    beat_level=0.

func inside(on:bool):
    if on:listener.make_current()
    else:listener.clear_current()

func pause(paused:bool):
    for v in vent_voice+buoy_voice+[ship_voice,drill_voice,suction_voice]:v.stream_paused=paused

func voice(kind:String):
    if g.mute or g.mode=="intro":return
    match kind:
        "call":
            infra.pitch_scale=randf_range(.88,1.04)
            infra.volume_db=0.
            infra.play()
        "wake":
            infra.pitch_scale=.8
            infra.volume_db=-4.
            infra.play()
        "recoil":
            g.play("rumble")
        "gulp":
            g.sound.gulp.pitch_scale=randf_range(.85,1.)
            g.sound.gulp.play()

func whisper(game,u:float):
    if g.mute:return
    var side=1. if randf()<.5 else -1.
    whisper_voice.position=Vector3(3.*side,.5,randf_range(-2,2))
    whisper_voice.volume_db=-30+9*u
    whisper_voice.pitch_scale=randf_range(.85,1.)
    whisper_voice.play()

func update(dt:float):
    if g.mute:return
    var fear=clampf(g.mind.unease()*.8+(1.-smoothstep(8.,24.,g.beast.position.distance_to(g.craft.position)))*.6,0.,1.)
    var breath=g.sound.breath
    breath.volume_db=lerpf(breath.volume_db,-26+14*fear+(4. if g.mode=="cabin" else 0.),1-exp(-dt*1.5))
    breath.pitch_scale=lerpf(breath.pitch_scale,.92+.42*fear,1-exp(-dt))
    # Hull load grows with depth and damage.
    g.sound.pressure.volume_db=-24+3*(3-g.strength)
    creak_clock-=dt*(1.+.6*(3-g.strength)+g.emergency.water+2.5*g.stress)
    if creak_clock<=0:
        creak_clock=randf_range(11,22)
        # Deeper and more strained hull: lower, longer groans.
        g.sound.creak.pitch_scale=randf_range(.8,1.15)-.25*g.stress
        g.sound.creak.volume_db=-16+8*g.stress
        g.play("creak")
    # The next buoy chirps every few seconds: a sound to steer by.
    buoy_clock-=dt
    if buoy_clock<=0 and g.mode=="game":
        buoy_clock=6.5
        var best=-1
        var reach=1e9
        for i in 3:
            if g.records.has(i):continue
            var d=g.craft.position.distance_to(g.WAY[i])
            if d<reach:
                reach=d
                best=i
        if best>=0:buoy_voice[best].play()
    # Manipulator: the drill grinds, the hose slurps the ore.
    var drilling=g.arm.drilling and g.arm.deployed()
    loop_level(drill_voice,drilling,-6.,dt)
    loop_level(suction_voice,g.arm.flow>.05,-10.,dt)
    # The creature breathes through its gills: bursts of bubbles while it rests or watches.
    if g.beast.visible and not gill_voice.playing and randf()<dt*(.12 if g.beast.sleeping() else .05):
        gill_voice.pitch_scale=randf_range(.7,1.)
        gill_voice.play()
    # Psychological illusions: one's own heartbeat, a knock on the hull from outside. Never loud.
    var hb=g.sound.heartbeat
    beat_level=move_toward(beat_level,clampf(fear*1.2-.35,0.,1.),dt*.25)
    if beat_level>.03 and g.mode in ["game","cabin","helm"]:
        hb.volume_db=-34+18*beat_level
        hb.pitch_scale=.9+.35*beat_level
        if not hb.playing:hb.play()
    elif hb.playing:hb.stop()
    illusion_clock-=dt*(.3+g.mind.unease())
    if illusion_clock<=0 and g.mode in ["game","cabin","helm"]:
        illusion_clock=randf_range(45,90)
        if g.mind.unease()>.35:
            knock_voice.position=Vector3(randf_range(-1.5,1.5),randf_range(-.5,.6),randf_range(-2,3))
            knock_voice.pitch_scale=randf_range(.8,1.)
            knock_voice.play()
    ship_clock-=dt
    if ship_clock<=0:
        ship_clock=randf_range(10,20)
        ship_voice.pitch_scale=randf_range(.6,.85)
        ship_voice.play()
    # Hydrophone hiss rises while the boat listens in the dark next to a buoy.
    var want=1. if g.listening>0 else (.5 if g.echo_time>0 else 0.)
    hydro_level=move_toward(hydro_level,want,dt*.8)
    var h=g.sound.hydrophone
    if hydro_level>.02:
        h.volume_db=-34+22*hydro_level
        if not h.playing:h.play()
    elif h.playing:h.stop()

func loop_level(p:AudioStreamPlayer3D,on:bool,db:float,dt:float):
    if on:
        if not p.playing:
            p.volume_db=-30.
            p.play()
        p.volume_db=move_toward(p.volume_db,db,dt*40.)
    elif p.playing:
        p.volume_db=move_toward(p.volume_db,-40.,dt*40.)
        if p.volume_db<=-39.:p.stop()
