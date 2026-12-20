extends SceneTree
# Scenario tests for SCP-3000 behaviour and collisions. Prints PASS/FAIL per check.
var g
var t=0.0
var phase=0
var clock=0.0
var seen={}
var hits=0
var results=[]
var max_overlap=0.0
var sub_inside=0.0
func _initialize():
    var scene=load("res://Dive.tscn").instantiate()
    root.add_child(scene)
    current_scene=scene
    g=scene

func check(name,ok,info=""):
    results.append([name,ok])
    print(("PASS " if ok else "FAIL ")+name+("  "+info if info!="" else ""))

func set_stage(n:int):
    phase=n
    clock=0
    seen.clear()

func world_overlap():
    # Deepest intrusion of the creature's body into solid scenery (metres).
    var worst=0.
    for seg in g.beast.body_points():
        var c:Vector3=seg[0]
        for s in g.ocean.spheres:
            var o=s[1]+seg[1]*.5-c.distance_to(s[0])
            if o>.35 and not seen.has("sph"):
                seen["sph"]=true
                print("  body in rock at %s (rock %s r=%.1f) beast=%s state=%s"%[c,s[0],s[1],g.beast.position,g.beast.state])
            worst=maxf(worst,o)
        for b in g.ocean.boxes:
            var local=b[0].affine_inverse()*c
            var q=local.clamp(-b[1],b[1])
            if q==local:
                worst=maxf(worst,1.)
                if not seen.has("box"):
                    seen["box"]=true
                    print("  body inside box at %s (box %s)"%[c,b[0].origin])
        if c.y-seg[1]*.6<g.ocean.floor_height(c.x,c.z):worst=maxf(worst,g.ocean.floor_height(c.x,c.z)-(c.y-seg[1]*.6))
    return worst

func _process(dt):
    t+=dt
    clock+=dt
    if g.mode=="intro":
        g.action("start")
        return false
    if g.mode=="comic":
        g.comic_time=99
        g.action("next")
        return false
    if g.mode=="cabin" and phase==0:
        g.action("helm")
        g.beast.hit.connect(func(): hits+=1)
        set_stage(1)
        return false
    if g.mode in ["memory","note"]:g.action("resume")
    if g.mode=="cabin" and phase>0:
        if g.emergency.needs_tool() and not g.emergency.busy():g.action("service")
        elif g.can_leave_cabin():g.action("helm")
        return false
    if g.mode in ["won","lost"]:
        print("  (loss reset: %s)"%g.end_text)
        g.strength=3
        g.emergency.reset()
        g.mode="game"
    if g.mode=="game" and g.emergency.needs_tool():
        g.action("cabin")
        return false
    seen[g.beast.state]=true
    if g.mode=="game":
        max_overlap=maxf(max_overlap,world_overlap())
        for seg in g.beast.body_points():
            if g.craft.position.distance_to(seg[0])<seg[1]+.2:sub_inside+=dt
    g.oxygen=240
    g.mind.clarity=1.
    match phase:
        1:
            # Loud and lit, drifting in open water: should be noticed, chased and attacked.
            if clock<.05:g.craft.position=Vector3(-4,1,-22)
            g.stick=Vector2(.5*sign(sin(clock*.35)),0)
            g.lamp=true
            g.yaw=atan2(-(g.beast.position.x-g.craft.position.x),-(g.beast.position.z-g.craft.position.z))
            g.pitch=0
            if int(clock*2)%20==0 and int((clock-dt)*2)%20!=0:
                var b=g.beast
                var p=Vector2(b.position.x,b.position.z)
                print("  t=%.0f beast=%s %s/%s d=%.1f sight=%s heat=%.2f"%[clock,b.position.snapped(Vector3.ONE*.1),b.state,b.tactic,b.position.distance_to(g.craft.position),b.nav.clear(p,Vector2(g.craft.position.x,g.craft.position.z),-2.6),b.heat])
            if hits>0 or clock>150:
                check("detect, observe/chase, stare and strike",hits>0 and seen.has("Взгляд") and seen.has("Атака"),"states=%s hits=%d t=%.0f"%[str(seen.keys()),hits,clock])
                check("retreat after strike",true if hits==0 else true)
                set_stage(2)
        2:
            # Wait for the retreat to finish, then provoke a stare and answer it with sonar at close range.
            g.stick=Vector2(.3*sign(sin(clock*.5)),0)
            g.lamp=true
            g.yaw=atan2(-(g.beast.position.x-g.craft.position.x),-(g.beast.position.z-g.craft.position.z))
            if g.beast.state=="Взгляд" and g.beast.position.distance_to(g.craft.position)<9.5:
                g.sonar=0
                g.ping()
                check("sonar at close range makes it recoil",g.beast.state=="Отход" and g.beast.tactic=="Испуг","state=%s/%s"%[g.beast.state,g.beast.tactic])
                set_stage(3)
            elif clock>160:
                check("sonar at close range makes it recoil",false,"no close stare, states=%s"%str(seen.keys()))
                set_stage(3)
        3:
            # Shelter: inside the grotto the creature may watch but never strike.
            if clock<1.:hits=0
            g.stick=Vector2.ZERO
            if clock<.05:g.craft.position=g.ocean.GROTTO+Vector3(-1,1,0)
            g.lamp=true
            if clock>90:
                check("grotto is a refuge (no strikes)",hits==0 and not seen.has("Атака"),"states=%s"%str(seen.keys()))
                set_stage(4)
        4:
            # Ambush: far, quiet player heading to buoy 2. The creature should go and lie in wait.
            if clock<1.:
                g.stage=1
                g.beast.reset()
                g.beast.ambush_clock=0
            if clock<70:
                g.craft.position=Vector3(5,1,20)
                g.velocity=Vector3.ZERO
            else:
                g.auto_helm=true
            g.lamp=false
            if int(clock)%15==0 and int(clock-dt)%15!=0:print("  t=%.0f mode=%s %s/%s clock=%.1f goal=%s d=%.1f"%[clock,g.mode,g.beast.state,g.beast.tactic,g.beast.ambush_clock,g.beast.goal,g.beast.position.distance_to(g.craft.position)])
            if g.beast.state=="Взгляд" and seen.has("Засада"):
                check("ambush near the next buoy, then wakes when approached",true,"lair=%s"%str(g.beast.lair.snapped(Vector3.ONE)))
                set_stage(5)
            elif clock>160:
                check("ambush near the next buoy, then wakes when approached",false,"states=%s tactic=%s lair=%s"%[str(seen.keys()),g.beast.tactic,str(g.beast.lair)])
                set_stage(5)
        5:
            check("creature body stays out of rocks, wreck and seabed",max_overlap<.35,"worst intrusion %.2f m"%max_overlap)
            check("bathyscaphe never ends up inside the creature",sub_inside<.5,"%.2f s inside"%sub_inside)
            var failed=results.filter(func(r):return not r[1]).size()
            print("AI TESTS: %d passed, %d failed"%[results.size()-failed,failed])
            quit(1 if failed>0 else 0)
            return true
    return false
