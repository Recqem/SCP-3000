extends SceneTree
# Renders reference screenshots of key situations (run under a real renderer, e.g. xvfb-run).
# godot --rendering-driver opengl3 --script res://tests/shots.gd -- <out_dir> [quality]
var g
var out="user://shots"
var frame=0
var shot=0
var plan=[]
var wait=0
func _initialize():
    var args=OS.get_cmdline_user_args()
    if args.size()>0:out=args[0]
    DirAccess.make_dir_recursive_absolute(out)
    var scene=load("res://Dive.tscn").instantiate()
    root.add_child(scene)
    current_scene=scene
    g=scene
    var q=int(args[1]) if args.size()>1 else 2
    plan=[
        ["intro",func():pass],
        ["prologue_ink",func():g.start();g.settings.quality=q;g.settings.apply(g);g.comic_time=6.],
        ["prologue_painted",func():g.comic_index=1;g.comic_time=5.],
        ["cabin",func():g.mode="cabin";g.comic_index=99],
        ["cabin_devices",func():g.cabin.camera.position=Vector3(-.1,.16,-.35);g.cabin.heading=0.;g.cabin.tilt=-.75],
        ["game_dock",func():g.inside(false);g.yaw=PI],
        ["game_buoy",func():g.craft.position=Vector3(2,0.5,0);g.yaw=0.;g.pitch=-.1],
        ["ship",func():g.craft.position=Vector3(14,3,4);g.yaw=atan2(-(26-14),-(12-4));g.pitch=-.35],
        ["ship_external",func():g.view=2],
        ["grotto",func():g.view=0;g.craft.position=Vector3(-14,0,-10);g.yaw=PI*.5;g.pitch=-.05],
        ["grotto_inside",func():g.craft.position=Vector3(-29,0,-10);g.yaw=PI*.5;g.pitch=-.1],
        ["kelp_floor",func():g.craft.position=Vector3(-6,-1.5,-18);g.yaw=.4;g.pitch=-.6],
        ["beast_close",func():g.beast.position=Vector3(0,1.5,-14);g.beast.direction=Vector3(1,0,.2).normalized();g.beast.nav.seed_path(g.beast.position,g.beast.direction);g.beast.state="Наблюдение";g.craft.position=Vector3(-3,1.5,-2);g.yaw=atan2(3,12);g.pitch=0.],
        ["beast_external",func():g.view=2],
        ["hallucination",func():g.view=0;g.mind.clarity=.2;g.mind.ghost=1.;g.mind.ghost_phase=2;g.mind.ghost_hold=99;g.beast.position=Vector3(30,3,30);g.mind.ghost_at=g.cam.global_position-g.cam.global_basis.z*20.+g.cam.global_basis.x*4.],
        ["fire_leak",func():g.mind.clarity=1.;g.damage();g.emergency.water=.35;g.inside(true)],
        ["note",func():g.pick_note(2)],
        ["radio",func():g.mode="game";g.inside(false);g.radio_line(g.Story.RADIO["second_buoy"]);g.radio_age=3.],
        ["settings",func():g.mode="pause";g.action("settings")],
        ["decision",func():g.mode="decision";g.found={0:true,1:true,2:true,3:true};g.read_paper=true],
        ["ending_ink",func():g.finish(true,g.Story.ENDINGS.truth.text,"truth");g.comic_time=7.],
        ["oblivion_ink",func():g.finish(false,g.Story.ENDINGS.oblivion.text,"oblivion");g.comic_time=7.]]

func _process(dt):
    frame+=1
    if frame<20:return false
    if wait>0:
        wait-=1
        return false
    if shot>0:
        var img=root.get_viewport().get_texture().get_image()
        img.save_png(out+"/%02d_%s.png"%[shot,plan[shot-1][0]])
    if shot>=plan.size():
        quit()
        return true
    plan[shot][1].call()
    shot+=1
    wait=40
    return false
