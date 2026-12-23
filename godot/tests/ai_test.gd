extends SceneTree
# Scenario tests for SCP-3000: the nine behaviour states, reactions to light, engine, sonar and
# Y-909 drilling, memory of the last contact, escalation, animation smoothness and collisions.
# godot --headless --fixed-fps 60 --script res://tests/ai_test.gd
var g
var b
var t=0.0
var phase=0
var clock=0.0
var seen={}
var hits=0
var results=[]
var max_overlap=0.0
var sub_inside=0.0
var max_turn=0.0
var max_look=0.0
var last_dir=Vector3.ZERO
var last_look=Vector2.ZERO
var memo={}
func _initialize():
    var scene=load("res://Dive.tscn").instantiate()
    root.add_child(scene)
    current_scene=scene
    g=scene

func check(name,ok,info=""):
    results.append([name,ok])
    print(("PASS " if ok else "FAIL ")+name+("  "+info if info!="" else ""))

func next():
    phase+=1
    clock=0
    seen.clear()
    memo.clear()

func world_overlap():
    # Deepest intrusion of the creature's body into solid scenery (metres).
    var worst=0.
    for seg in b.body_points():
        var c:Vector3=seg[0]
        for s in g.ocean.spheres:
            var o=s[1]+seg[1]*.5-c.distance_to(s[0])
            if o>.35 and not memo.has("sph"):
                memo["sph"]=true
                print("  body in rock at %s (rock %s r=%.1f) state=%s"%[c,s[0],s[1],b.state])
            worst=maxf(worst,o)
        for box in g.ocean.boxes:
            var local=box[0].affine_inverse()*c
            if local.clamp(-box[1],box[1])==local:
                worst=maxf(worst,1.)
                if not memo.has("box"):
                    memo["box"]=true
                    print("  body inside box at %s (box %s) state=%s"%[c,box[0].origin,b.state])
        var floor_y=g.ocean.floor_height(c.x,c.z)
        if c.y-seg[1]*.6<floor_y:worst=maxf(worst,floor_y-(c.y-seg[1]*.6))
    return worst

# Put the bathyscaphe somewhere and keep it there, quiet or loud.
func hold(at:Vector3,lamp:bool,noise_stick=0.):
    g.craft.position=at
    g.velocity=Vector3.ZERO
    g.lamp=lamp
    g.stick=Vector2(noise_stick*sign(sin(clock*.7)),0)
    if noise_stick==0.:g.stick=Vector2.ZERO

func face(at:Vector3):
    g.yaw=atan2(-(at.x-g.craft.position.x),-(at.z-g.craft.position.z))
    g.pitch=0

# Move the creature: head at pos facing toward look_at, the body laid out straight behind it.
func place(pos:Vector3,look_at:Vector3):
    var d=look_at-pos
    d.y=0
    b.position=pos
    b.direction=d.normalized()
    b.nav.seed_path(pos,b.direction)
    b.target=look_at
    last_dir=Vector3.ZERO

func fresh(rage:int):
    b.reset()
    b.rage=rage
    hits=0
    last_dir=Vector3.ZERO

func _process(dt):
    t+=dt
    clock+=dt
    if g.mode=="intro":
        g.action("start")
        return false
    if b!=null and phase>0:
        seen[b.state]=true
        seen[b.tactic]=true
        if memo.has("jaw"):
            memo.jaw=maxf(memo.jaw,b.jaw)
            memo.swallow=maxf(memo.swallow,b.motion.value("swallow"))
    if g.mode=="comic":
        g.comic_time=99
        g.action("next")
        return false
    if g.mode in ["memory","note"]:
        g.action("resume")
        return false
    if g.mode!="game":last_dir=Vector3.ZERO
    if g.mode=="cabin":
        if g.emergency.needs_tool() and not g.emergency.busy():g.action("service")
        elif g.can_leave_cabin():g.action("helm")
        return false
    if g.mode=="decision":
        g.mode="game"
    if g.mode in ["won","lost"]:
        print("  (loss reset: %s)"%g.end_text)
        g.strength=3
        g.emergency.reset()
        g.mode="game"
    if g.mode=="game" and g.emergency.needs_tool():
        g.action("cabin")
        return false
    if phase==0:
        b=g.beast
        b.hit.connect(func(): hits+=1)
        g.objective="extract"
        g.station_found=true
        g.eye_seen=true
        next()
        return false
    g.objective="extract"
    g.oxygen=300
    g.energy=100
    g.mind.clarity=1.
    seen[b.state]=true
    seen[b.tactic]=true
    if g.mode=="game":
        max_overlap=maxf(max_overlap,world_overlap())
        for seg in b.body_points():
            if g.craft.position.distance_to(seg[0])<seg[1]+.2:sub_inside+=dt
        # Smoothness: body heading and head turn are rate limited (no snapping).
        if last_dir!=Vector3.ZERO and clock>.1:
            var rate=last_dir.angle_to(b.direction)/dt
            if rate>2.3 and not memo.has("spike"):
                memo["spike"]=true
                print("  turn spike %.1f rad/s phase=%d state=%s/%s"%[rate,phase,b.state,b.tactic])
            max_turn=maxf(max_turn,rate)
            max_look=maxf(max_look,(b.look-last_look).length()/dt)
        last_dir=b.direction
        last_look=b.look
    match phase:
        1:
            # Сон: a dark, still bathyscaphe 20 m from the head does not wake it.
            if clock<.05:fresh(0)
            hold(b.LAIR+Vector3(10,6,16),false)
            if clock>30:
                check("Сон: quiet and dark at 20 m, it keeps sleeping",b.state=="Сон","state=%s stir=%.2f"%[b.state,b.stir])
                next()
        2:
            # Light in its face wakes it: Пробуждение.
            if clock<.05:fresh(0)
            hold(b.position+Vector3(9,2,3),true)
            face(b.position)
            if b.state=="Пробуждение" or clock>40:
                check("searchlight in the eye wakes it (Пробуждение)",b.state=="Пробуждение","t=%.1f state=%s stir=%.2f"%[clock,b.state,b.stir])
                next()
        3:
            # Sonar ping close by: stirs it and opens the eye (chapter 3) without a full wake-up.
            if clock<.05:
                fresh(0)
                hold(b.position+Vector3(10,3,10),false)
                g.sonar=0
                g.ping()
                memo["stir"]=b.stir
            hold(b.position+Vector3(10,3,10),false)
            if clock>2:
                check("sonar ping stirs a sleeping creature and opens its eye",memo.stir>.2 and b.peeked and b.peek_time>0,"stir=%.2f peeked=%s"%[memo.stir,b.peeked])
                next()
        4:
            # Escalation: the same drilling wakes it faster after each sample.
            if clock<.05:
                memo["wake"]=[]
                fresh(0)
            var r=memo.wake.size()
            if r<3:
                if b.state=="Сон":
                    hold(b.position+Vector3(0,5,6),false)
                    b.disturb(dt*.08,g.craft.position)
                else:
                    memo.wake.append(clock)
                    fresh(r+1)
                    clock=0.06
            else:
                check("escalation: drilling wakes it sooner each sample","%s"%str(memo.wake)!="" and memo.wake[0]>memo.wake[1] and memo.wake[1]>memo.wake[2],"wake times rage0..2 = %s s"%str(memo.wake))
                next()
        5:
            # Подозрение -> Исследование источника шума: woken by engine noise, it goes to where it heard it.
            if clock<.05:
                fresh(0)
                b.wake_up()
                b.last_contact=b.position+Vector3(-14,2,12)
                memo["d0"]=b.position.distance_to(b.last_contact)
                memo["src"]=b.last_contact
            hold(Vector3(30,2,10),false)
            if clock>4.5 and clock<14 and not memo.has("min"):memo["min"]=INF
            if memo.has("min"):memo.min=minf(memo.min,b.position.distance_to(memo.src))
            if clock>18:
                check("Подозрение: after waking it turns to the noise and goes to check it",seen.has("Подозрение") and memo.min<memo.d0*.6,"states=%s closest=%.1f of %.1f m"%[str(seen.keys()),memo.min,memo.d0])
                next()
        6:
            # Engine noise close by while it searches: Исследование toward the bathyscaphe.
            if clock<.05:
                fresh(0)
                b.state="Подозрение"
                b.timer=6
                place(Vector3(-4,1,-28),Vector3(4,1,-22))
            if clock<.05:
                g.craft.position=Vector3(4,1,-22)
                g.lamp=false
            g.stick=Vector2(.9*sign(sin(clock*.9)),0)
            face(b.position)
            if seen.has("Исследование") or clock>25:
                check("engine noise turns suspicion into Исследование",seen.has("Исследование"),"states=%s"%str(seen.keys()))
                next()
        7:
            # Memory: it loses the bathyscaphe and searches around the last contact.
            if clock<.05:
                fresh(0)
                b.state="Исследование"
                place(Vector3(-10,1,-20),Vector3(4,1,-14))
                b.last_contact=Vector3(4,1,-14)
                b.recall=12
                b.timer=9
            hold(Vector3(34,4,30),false)
            if clock>11:
                var search=seen.has("Проверка следа") or seen.has("Круговой поиск")
                check("after losing contact it remembers the last position and searches there",search and b.position.distance_to(Vector3(4,1,-14))<16,"tactics=%s d_last=%.1f"%[str(seen.keys()),b.position.distance_to(Vector3(4,1,-14))])
                next()
        8:
            # Наблюдение -> Окружение (after a sample): it circles the bathyscaphe before striking.
            if clock<.05:
                fresh(1)
                b.state="Исследование"
                place(Vector3(-10,2,-30),Vector3(6,1,-24))
                b.heat=.7
                b.recall=12
                b.last_contact=Vector3(6,1,-24)
            hold(Vector3(6,1,-24),true,.9)
            face(b.position)
            if seen.has("Окружение") or clock>40:
                check("wounded (1 sample): it circles the bathyscaphe (Окружение)",seen.has("Окружение"),"states=%s"%str(seen.keys()))
                next()
        9:
            # Преследование: unwounded and provoked from afar, it chases straight in.
            if clock<.05:
                fresh(0)
                b.state="Исследование"
                place(Vector3(-12,2,-32),Vector3(6,1,-20))
                b.heat=.75
                b.recall=12
                b.last_contact=Vector3(6,1,-20)
            hold(Vector3(6,1,-20),true,.9)
            face(b.position)
            if seen.has("Преследование") or clock>40:
                check("unwounded, provoked from afar: it chases (Преследование)",seen.has("Преследование"),"states=%s"%str(seen.keys()))
                next()
        10:
            # Взгляд (подготовка) -> Атака -> Отход with bite and swallow animation.
            if clock<.05:
                fresh(0)
                b.state="Исследование"
                place(Vector3(-16,1,-30),Vector3(-4,1,-22))
                b.heat=.8
                b.recall=12
                memo["jaw"]=0.
                memo["swallow"]=0.
            hold(Vector3(-4,1,-22),true,.5)
            face(b.position)
            memo.jaw=maxf(memo.jaw,b.jaw)
            memo.swallow=maxf(memo.swallow,b.motion.value("swallow"))
            if (hits>0 and seen.has("Отход") and clock>memo.get("hit_t",1e9)+5) or clock>90:
                check("Взгляд -> Атака -> Отход: it strikes and draws back",hits>0 and seen.has("Взгляд") and seen.has("Атака") and seen.has("Отход"),"hits=%d states=%s"%[hits,str(seen.keys())])
                check("jaw opens wide for the bite, throat swallows after it",memo.jaw>.85 and memo.swallow>.3,"jaw=%.2f swallow=%.2f"%[memo.jaw,memo.swallow])
                next()
            if hits>0 and not memo.has("hit_t"):memo["hit_t"]=clock
        11:
            # A close sonar pulse during the stare makes it recoil instead of striking.
            if clock<.05:
                fresh(0)
                b.state="Исследование"
                place(Vector3(-8,1,-24),Vector3(-4,1,-22)+Vector3(4,0,4))
                b.heat=.8
                b.recall=12
                b.cooldown=0
            hold(Vector3(-4,1,-22),true,.3)
            face(b.position)
            if b.state=="Взгляд" and b.position.distance_to(g.craft.position)<9.5:
                g.sonar=0
                g.ping()
                check("sonar at close range makes it recoil",b.state=="Отход" and b.tactic=="Испуг","state=%s/%s"%[b.state,b.tactic])
                next()
            elif clock>60:
                check("sonar at close range makes it recoil",false,"no close stare, states=%s"%str(seen.keys()))
                next()
        12:
            # Возвращение в глубину: with nothing to hunt it goes back to the trench and sleeps.
            if clock<.05:
                fresh(0)
                b.state="Патруль"
                b.timer=0
                b.calm_clock=30
                place(Vector3(0,2,-26),Vector3(0,2,-44))
            hold(Vector3(0,0,22),false)
            if b.state=="Сон" or clock>120:
                check("Возвращение: it returns to the depth and falls asleep at the lair",seen.has("Возвращение") and b.state=="Сон" and b.position.distance_to(b.LAIR)<9,"states=%s pos=%s t=%.0f"%[str(seen.keys()),b.position.snapped(Vector3.ONE),clock])
                next()
        13:
            # Shelter: inside the grotto the creature may watch but never strike.
            if clock<.05:
                fresh(0)
                b.state="Патруль"
                place(Vector3(-10,2,-14),g.ocean.GROTTO)
            if clock<1.:hits=0
            hold(g.ocean.GROTTO+Vector3(-1,1,0),true)
            if clock>70:
                check("grotto is a refuge (no strikes)",hits==0 and not seen.has("Атака"),"states=%s"%str(seen.keys()))
                next()
        14:
            check("creature body stays out of rocks, wreck and seabed",max_overlap<.35,"worst intrusion %.2f m"%max_overlap)
            check("bathyscaphe never ends up inside the creature",sub_inside<.5,"%.2f s inside"%sub_inside)
            check("no sharp turns: body heading turns at most 2.3 rad/s (strike lunge)",max_turn<=2.3,"max %.2f rad/s"%max_turn)
            check("head turns smoothly (<= 1 rad/s)",max_look<=1.0,"max %.2f rad/s"%max_look)
            var failed=results.filter(func(r):return not r[1]).size()
            print("AI TESTS: %d passed, %d failed"%[results.size()-failed,failed])
            quit(1 if failed>0 else 0)
            return true
    return false
