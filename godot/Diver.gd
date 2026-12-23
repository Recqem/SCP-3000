extends Node3D
var fins=[]
var suit=StandardMaterial3D.new()
var metal=StandardMaterial3D.new()
func part(parent,at,dims,mat,angle=0.0):
    var m=MeshInstance3D.new()
    var shell=SphereMesh.new()
    shell.radial_segments=12
    shell.rings=6
    m.mesh=shell
    m.material_override=mat
    parent.add_child(m)
    m.position=at
    m.scale=dims
    m.rotation.z=angle
    return m

func _ready():
    suit.albedo_color=Color("050e12")
    metal.albedo_color=Color("26413e")
    metal.metallic=0.6
    part(self,Vector3(0,.24,0),Vector3(.43,.71,.31),suit)
    part(self,Vector3(0,.65,0),Vector3(.26,.31,.27),suit)
    part(self,Vector3(0,.67,0),Vector3(.27,.13,.28),metal)
    for s in [-1,1]:
        part(self,Vector3(.088*s,.27,.19),Vector3(.16,.61,.17),metal)
        part(self,Vector3(.24*s,.29,0),Vector3(.13,.38,.14),suit,.34*s)
        part(self,Vector3(.28*s,.03,-.07),Vector3(.116,.32,.14),suit,-.15*s)
        part(self,Vector3(.112*s,-.24,0),Vector3(.175,.46,.18),suit,.17*s)
        var knee=Node3D.new()
        add_child(knee)
        knee.position=Vector3(.15*s,-.43,0)
        fins.append(knee)
        part(knee,Vector3(0,-.19,0),Vector3(.124,.42,.14),suit)
        part(knee,Vector3(.04*s,-.53,.03),Vector3(.19,.46,.052),suit,.21*s)
    var cable=CylinderMesh.new()
    cable.top_radius=.012
    cable.bottom_radius=.012
    cable.height=12
    cable.radial_segments=6
    var line=MeshInstance3D.new()
    line.mesh=cable
    line.material_override=suit
    add_child(line)
    line.position=Vector3(3.7,5.16,.18)
    line.rotation.z=-.66

func drift(t):
    position=Vector3(2.35+.23*sin(t*.47),-.94+.14*sin(t*.72),191)
    rotation.z=-.14+.05*sin(t*.51)
    rotation.y=.77
    fins[0].rotation.x=-.63+.41*sin(t*1.6)
    fins[1].rotation.x=-.63-.41*sin(t*1.6)
