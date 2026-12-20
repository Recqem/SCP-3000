extends SceneTree
# Stages the underwater story scenes inside the real game world and saves raw frames.
# The raw frames are then painted over by tools/paint_arts.py (strokes, deep shadows, grain).
# xvfb-run godot --rendering-driver opengl3 --resolution 1280x720 --script res://tools/art_capture.gd -- <out_dir>
var g
var out="user://art_raw"
var frame=0
var shot=0
var plan=[]
var wait=0
var aim=null      # [eye, target] for a free camera
func _initialize():
    var args=OS.get_cmdline_user_args()
    if args.size()>0:out=args[0]
    DirAccess.make_dir_recursive_absolute(out)
    RenderingServer.frame_pre_draw.connect(apply_camera)
    var scene=load("res://Dive.tscn").instantiate()
    root.add_child(scene)
    current_scene=scene
    g=scene
    plan=[
        ["04_descent",func():
            g.start()
            g.settings.quality=2
            g.settings.apply(g)
            g.launched=true
            g.inside(false)
            g.mode="game"
            g.comic_index=99
            g.hud.visible=false
            g.craft.position=Vector3(2,4.5,10)
            g.yaw=.3
            g.pitch=-.75
            g.lamp=true
            g.view=2
            hold_beast(Vector3(40,-4.6,40))
            aim=[Vector3(5.5,.2,15.5),Vector3(2,4.2,10)]],
        ["05_station",func():
            g.view=0
            g.craft.position=Vector3(22,1.5,-30)
            g.yaw=atan2(-(34-22),-(-44+30))
            g.pitch=-.12
            aim=[Vector3(43,1.8,-33),Vector3(33,-1.2,-44)]],
        ["06_eye",func():
            g.lamp=false
            g.view=0
            hold_beast(g.beast.LAIR)
            g.beast.peek_time=999.
            g.beast.arousal=.9
            g.craft.position=Vector3(16,-1.2,-44)
            g.yaw=atan2(-(4-16),-(-48+44))
            aim="eye"],
        ["07_extract",func():
            g.lamp=true
            g.beast.peek_time=0.
            g.beast.revealed=1.
            g.beast.drilling=2
            g.beast.wound=1.
            var o=g.beast.ore_world(2)
            var out_dir=outward(o)
            var side=out_dir.cross(Vector3.UP)
            g.craft.position=o+out_dir*2.7+Vector3(0,.6,0)
            g.yaw=atan2(out_dir.x,out_dir.z)
            g.pitch=-.25
            g.view=2
            g.arm.out=true
            g.arm.ext=1.
            g.arm.drilling=true
            g.arm.flow=1.
            g.arm.aim=o
            aim=[o+out_dir*6.+side*2.5+Vector3(0,4.2,0),o+out_dir*1.4]],
        ["08_fire",func():
            aim=null
            g.arm.drilling=false
            g.arm.out=false
            g.beast.drilling=-1
            g.inside(true)
            g.mode="cabin"
            g.emergency.ignite()
            g.cabin.camera.position=Vector3(-.15,.12,.25)
            g.cabin.heading=0.25
            g.cabin.tilt=-.2],
        ["10_return",func():
            g.emergency.reset()
            g.inside(false)
            g.mode="game"
            g.view=2
            g.lamp=true
            g.craft.position=Vector3(.5,.6,15)
            g.yaw=PI
            g.pitch=0.
            aim=[Vector3(-3.5,2.4,6),Vector3(.5,0,30)]]]

func outward(at:Vector3)->Vector3:
    var best=Vector3.ZERO
    var reach=INF
    for seg in g.beast.body_points():
        var d=seg[0].distance_to(at)
        if d<reach:
            reach=d
            best=seg[0]
    var v=at-best
    v.y=0
    return v.normalized() if v.length()>.05 else Vector3.BACK

func hold_beast(at:Vector3):
    var b=g.beast
    b.reset()
    b.position=at
    b.nav.seed_path(at,b.LAIR_DIR)

func apply_camera():
    if g==null or shot==0:return
    var view=aim
    if typeof(aim)==TYPE_STRING:
        var eye:Vector3=g.ocean.water_pass.get_shader_parameter("eye_a")
        var head=g.beast.LAIR_DIR
        view=[eye+head*4.2+Vector3(0,.35,1.6),eye+Vector3(0,-.25,0)]
    if view!=null and g.mode=="game":
        g.cam.global_transform=Transform3D(Basis.looking_at(view[1]-view[0],Vector3.UP),view[0])
        g.ocean.update_water(g.torch,g.view,g.low,g.elapsed)

func _process(_dt):
    frame+=1
    if g.beast.state!="Сон":
        g.beast.state="Сон"
    g.beast.stir=0.
    apply_camera()
    if frame<20:return false
    if wait>0:
        wait-=1
        return false
    if shot>0:
        var img=root.get_viewport().get_texture().get_image()
        img.save_png(out+"/%s.png"%plan[shot-1][0])
        if OS.get_environment("ART_DEBUG")!="":
            for n in g.find_children("*","GeometryInstance3D",true,false):
                if n.is_visible_in_tree() and n.global_position.distance_to(g.cam.global_position)<4.:
                    print("  near cam: ",n.get_path()," ",n.global_position-g.cam.global_position)
        print("saved ",plan[shot-1][0])
    if shot>=plan.size():
        quit()
        return true
    plan[shot][1].call()
    shot+=1
    wait=50
    return false
