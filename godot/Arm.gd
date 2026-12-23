extends Node3D
# Extendable manipulator of BT-07: turret, two hydraulic segments solved with two-bone IK,
# a claw and a core drill. A hose glows amber while Y-909 flows back to the sample tanks.
# Folded under the bow when stowed; reaches about 1.7 m ahead of the hull when deployed.
const L1=.95
const L2=.8
var o
var turret=Node3D.new()
var shoulder=Node3D.new()
var elbow=Node3D.new()
var wrist=Node3D.new()
var drill=Node3D.new()
var fingers=[]
var hose_mat=StandardMaterial3D.new()
var glow=OmniLight3D.new()
var chips:CPUParticles3D
var out=false            # commanded: deployed
var ext=0.0              # 0 stowed .. 1 deployed
var drilling=false
var flow=0.0
var spin=0.0
var aim=null             # world point to reach for, or null
var moving=0.0           # servo activity, for the sound
const REST_TIP=Vector3(0,-.25,.25)
const READY_TIP=Vector3(0,-.42,-1.55)

func build(ocean,parent:Node3D):
    o=ocean
    parent.add_child(self)
    name="Manipulator"
    position=Vector3(.62,-.78,-1.75)
    var dark=Color("26343a")
    var yellow=Color("c9962e")
    add_child(turret)
    o.tube(turret,Vector3(0,.06,0),.16,.16,dark)
    o.tube(turret,Vector3(0,-.02,0),.11,.12,yellow)
    turret.add_child(shoulder)
    o.box(shoulder,Vector3(0,0,-L1*.5),Vector3(.13,.13,L1),yellow)
    var ram=o.tube(shoulder,Vector3(0,.1,-L1*.42),.035,L1*.7,dark)
    ram.rotation.x=PI/2
    shoulder.add_child(elbow)
    elbow.position=Vector3(0,0,-L1)
    var knuckle=o.tube(elbow,Vector3.ZERO,.09,.17,dark)
    knuckle.rotation.z=PI/2
    o.box(elbow,Vector3(0,0,-L2*.5),Vector3(.1,.1,L2),yellow)
    elbow.add_child(wrist)
    wrist.position=Vector3(0,0,-L2)
    o.box(wrist,Vector3(0,0,-.05),Vector3(.18,.12,.1),dark)
    for s in [-1,1]:
        var f=Node3D.new()
        wrist.add_child(f)
        f.position=Vector3(.07*s,0,-.08)
        o.box(f,Vector3(0,0,-.13),Vector3(.03,.05,.26),dark)
        o.box(f,Vector3(-.03*s,0,-.25),Vector3(.06,.05,.05),dark)
        fingers.append(f)
    wrist.add_child(drill)
    drill.position=Vector3(0,0,-.1)
    var bit=CylinderMesh.new()
    bit.top_radius=.0
    bit.bottom_radius=.05
    bit.height=.34
    bit.radial_segments=6
    var tip=o.mesh(drill,bit,Vector3(0,0,-.2),o.material(Color("8b8f8c")))
    tip.rotation.x=-PI/2
    for k in 3:
        var flute=o.box(drill,Vector3(0,0,-.16),Vector3(.11,.012,.02),dark)
        flute.rotation.z=k*PI/3
    # Hose from the wrist back to the hull: it lights up with the sample flow.
    hose_mat.albedo_color=Color("2a2116")
    hose_mat.emission_enabled=true
    hose_mat.emission=Color("ff9a2e")
    hose_mat.emission_energy_multiplier=0.
    for seg in [[shoulder,L1],[elbow,L2]]:
        var hose=CylinderMesh.new()
        hose.top_radius=.025
        hose.bottom_radius=.025
        hose.height=seg[1]
        hose.radial_segments=6
        var m=o.mesh(seg[0],hose,Vector3(-.08,-.04,-seg[1]*.5),hose_mat)
        m.rotation.x=PI/2
    wrist.add_child(glow)
    glow.position=Vector3(0,.1,-.35)
    glow.light_color=Color("ffb04a")
    glow.omni_range=4.
    glow.light_energy=0.
    chips=CPUParticles3D.new()
    wrist.add_child(chips)
    chips.position=Vector3(0,0,-.4)
    chips.amount=24
    chips.lifetime=.9
    chips.emitting=false
    chips.local_coords=false
    chips.direction=Vector3(0,0,1)
    chips.spread=60
    chips.initial_velocity_min=.6
    chips.initial_velocity_max=1.8
    chips.gravity=Vector3(0,.25,0)
    var dot=SphereMesh.new()
    dot.radius=.025
    dot.height=.05
    dot.radial_segments=4
    dot.rings=2
    var dm=StandardMaterial3D.new()
    dm.shading_mode=BaseMaterial3D.SHADING_MODE_UNSHADED
    dm.albedo_color=Color(1.,.72,.3)
    dot.material=dm
    chips.mesh=dot
    for m in find_children("*","MeshInstance3D",true,false):
        m.cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    solve(REST_TIP)

func reset():
    out=false
    ext=0.
    drilling=false
    flow=0.
    aim=null
    visible=false
    solve(REST_TIP)

func deployed()->bool:
    return ext>.97

func tip()->Vector3:
    return drill.to_global(Vector3(0,0,-.37))

# Two-bone IK in the turret plane; elbow bends downward.
func solve(local_tip:Vector3):
    turret.rotation.y=atan2(-local_tip.x,-local_tip.z) if Vector2(local_tip.x,local_tip.z).length()>.2 and local_tip.z<0 else 0.
    var flat=Vector2(Vector2(local_tip.x,local_tip.z).length()*(-1. if local_tip.z>0 else 1.),local_tip.y)
    var d=clampf(flat.length(),.25,L1+L2-.02)
    var elevation=atan2(flat.y,flat.x)
    var c1=clampf((L1*L1+d*d-L2*L2)/(2.*L1*d),-1.,1.)
    var c2=clampf((L1*L1+L2*L2-d*d)/(2.*L1*L2),-1.,1.)
    shoulder.rotation.x=elevation+acos(c1)
    elbow.rotation.x=-(PI-acos(c2))
    wrist.rotation.x=-(shoulder.rotation.x+elbow.rotation.x)*.6 if ext>.5 else .9

func update(dt:float):
    var before=ext
    ext=move_toward(ext,1. if out else 0.,dt*.55)
    # Folded into its bay under the hull when stowed: out of the pilot's view.
    visible=ext>.01
    var want=READY_TIP
    if aim!=null and ext>.6:
        var local=to_local(aim)
        want=local.limit_length(L1+L2-.05) if local.z<0 else READY_TIP
    var goal_tip=REST_TIP.lerp(want,smoothstep(0.,1.,ext))
    solve(goal_tip)
    moving=lerpf(moving,1. if absf(ext-before)>.0001 else 0.,1.-exp(-dt*8.))
    var working=drilling and deployed()
    spin+=dt*(26. if working else 0.)
    drill.rotation.z=spin
    for i in fingers.size():
        fingers[i].rotation.y=(.35 if working else (.12 if out else .02))*(1 if i==0 else -1)
    flow=move_toward(flow,1. if working else 0.,dt*1.5)
    hose_mat.emission_energy_multiplier=2.4*flow*(.75+.25*sin(Time.get_ticks_msec()*.012))
    glow.light_energy=1.6*flow
    chips.emitting=working
