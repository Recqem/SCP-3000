extends SceneTree
# Close-up renders of the mouth interior at several jaw openings (real renderer, needs a display).
var f=0
var out
var skin=ShaderMaterial.new()
var mouth
var cam=Camera3D.new()
var creature
var views=[]
var lamp=SpotLight3D.new()
func _initialize():
    out=OS.get_cmdline_user_args()[0]
    var root3d=Node3D.new()
    root.add_child(root3d)
    var env=WorldEnvironment.new()
    env.environment=Environment.new()
    env.environment.background_mode=Environment.BG_COLOR
    env.environment.background_color=Color("02141a")
    env.environment.ambient_light_source=Environment.AMBIENT_SOURCE_COLOR
    env.environment.ambient_light_color=Color("1d4a52")
    env.environment.ambient_light_energy=.6
    env.environment.tonemap_mode=Environment.TONE_MAPPER_FILMIC
    env.environment.fog_enabled=true
    env.environment.fog_light_color=Color("05303a")
    env.environment.fog_density=.012
    root3d.add_child(env)
    creature=preload("res://Leviathan.tscn").instantiate()
    root3d.add_child(creature)
    creature.scale=Vector3.ONE*8
    skin.shader=preload("res://Skin.gdshader")
    for part in creature.find_children("*","MeshInstance3D",true,false):
        var mat=part.mesh.surface_get_material(0)
        skin.set_shader_parameter("hide_map",mat.albedo_texture)
        skin.set_shader_parameter("bumps",mat.normal_texture)
        skin.set_shader_parameter("rough_map",mat.roughness_texture)
        part.material_override=skin
    var mm=ShaderMaterial.new()
    mm.shader=preload("res://Mouth.gdshader")
    mouth=preload("res://Mouth.gd").new()
    mouth.build(mm,2)
    creature.add_child(mouth)
    print("mouth triangles ",mouth.tris)
    root3d.add_child(cam)
    cam.fov=60
    cam.add_child(lamp)
    lamp.spot_range=40
    lamp.spot_angle=40
    lamp.light_energy=14
    lamp.light_color=Color("defff5")
    lamp.shadow_enabled=true
    var key=DirectionalLight3D.new()
    key.rotation_degrees=Vector3(-50,30,0)
    key.light_energy=.25
    key.light_color=Color("6fb7c2")
    root3d.add_child(key)
    # [gape, camera position, look-at, swallow, throat_open]
    views=[[1.0,Vector3(-9.2,-0.6,0.0),Vector3(-3,-0.2,0),0.,0.],
        [1.0,Vector3(-8.6,1.2,4.2),Vector3(-3.6,-.3,0),0.,0.],
        [.35,Vector3(-9,-.2,3.2),Vector3(-4,-.2,0),0.,0.],
        [1.2,Vector3(-6.4,-0.4,0.3),Vector3(0,.25,0),0.,1.],
        [.9,Vector3(-8.8,-.3,1.4),Vector3(-2,0,0),.3,0.],
        [.0,Vector3(-7,0.5,6.5),Vector3(-3.6,-.3,0),0.,0.],
        [1.0,Vector3(-2,3.5,9),Vector3(1,0,0),.55,0.]]
func _process(dt):
    var i=f/12
    if i>=views.size():
        quit()
        return false
    var v=views[i]
    skin.set_shader_parameter("gape",v[0])
    skin.set_shader_parameter("swallow",v[3])
    skin.set_shader_parameter("throat_open",v[4])
    skin.set_shader_parameter("breath",.5)
    for k in ["gape","swallow","throat_open","breath"]:
        mouth.material_override.set_shader_parameter(k,skin.get_shader_parameter(k))
    cam.position=v[1]
    cam.look_at(v[2])
    if f%12==11:
        root.get_viewport().get_texture().get_image().save_png(out+"/mouth_%d.png"%i)
    f+=1
    return false
