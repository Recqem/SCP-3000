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
    for v in vent_voice+buoy_voice+[ship_voice,whisper_voice,infra]:v.stop()

func inside(on:bool):
    if on:listener.make_current()
    else:listener.clear_current()

func pause(paused:bool):
    for v in vent_voice+buoy_voice+[ship_voice]:v.stream_paused=paused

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
    creak_clock-=dt*(1.+.6*(3-g.strength)+g.emergency.water)
    if creak_clock<=0:
        creak_clock=randf_range(11,22)
        g.sound.creak.pitch_scale=randf_range(.8,1.15)
        g.play("creak")
    # The next buoy chirps every few seconds: a sound to steer by.
    buoy_clock-=dt
    if buoy_clock<=0 and g.stage<3 and g.mode=="game":
        buoy_clock=6.5
        buoy_voice[g.stage].play()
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
