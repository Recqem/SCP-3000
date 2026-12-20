extends Skeleton3D
# In model coordinates: 8 metres per unit. GPU skinning via interpolated joint centres.
# 40 axial joints (skull + spine), jaw, two eye joints and two pectoral fin joints.
const AXIAL=40
func _init():
    name="SerpentRig"
    for i in AXIAL:
        add_bone("Skull" if i==0 else "Spine_%02d"%i)
        if i>0:set_bone_parent(i,i-1)
        set_bone_rest(i,Transform3D(Basis.IDENTITY,Vector3(-.8 if i==0 else .125,0,0)))
    add_bone("Jaw")
    set_bone_parent(40,0)
    set_bone_rest(40,Transform3D(Basis.IDENTITY,Vector3(.48,0,0)))
    for s in [1,-1]:
        add_bone("Eye_L" if s==1 else "Eye_R")
        set_bone_parent(get_bone_count()-1,0)
        set_bone_rest(get_bone_count()-1,Transform3D(Basis.IDENTITY,Vector3(.34,.151,.141*s)))
    for s in [1,-1]:
        add_bone("Fin_L" if s==1 else "Fin_R")
        set_bone_parent(get_bone_count()-1,9)
        set_bone_rest(get_bone_count()-1,Transform3D(Basis.IDENTITY,Vector3(0,-.11,.15*s)))
    reset_bone_poses()

# look.x turns the head toward a target (radians), look.y raises or lowers it.
# coil (0..1) draws the head back and up into an S-curve before a strike.
func articulate(points,material,look=Vector2.ZERO,coil=0.0):
    var pts=PackedVector3Array(points)
    if coil>.001:
        # Neck joints fold back along the body and rise; the bend fades out by joint 9.
        var back=(pts[9]-pts[0])
        back.y=0
        back=back.normalized() if back.length()>.001 else Vector3.RIGHT
        var lateral=back.cross(Vector3.UP)
        for i in 9:
            var k=1.-float(i)/9.
            pts[i]+=back*coil*.07*k+Vector3.UP*coil*.05*sin(k*PI*.5)+lateral*coil*.025*sin(k*PI)
    if look.length_squared()>.00001:
        # Spread the turn over the seven neck joints so the head bends smoothly.
        for j in range(6,-1,-1):
            var pivot=pts[j+1]
            var turn=Basis(Vector3.UP,-look.x/7.)
            for i in j+1:
                pts[i]=pivot+turn*(pts[i]-pivot)
        for i in 7:
            pts[i].y+=pts[7].distance_to(pts[i])*sin(look.y)*.8
    var previous=Transform3D.IDENTITY
    var palette=PackedVector3Array()
    for i in AXIAL:
        var along=pts[mini(39,i+1)]-pts[maxi(i-1,0)]
        var yaw=atan2(-along.z,along.x)
        var joint=Transform3D(Basis(Vector3.UP,yaw),pts[i])
        var local_joint=previous.affine_inverse()*joint
        set_bone_pose_position(i,local_joint.origin)
        set_bone_pose_rotation(i,local_joint.basis.get_rotation_quaternion())
        previous=joint
    var opening=float(material.get_shader_parameter("gape"))
    set_bone_pose_rotation(40,Quaternion(Vector3.BACK,-.58+.66*opening))
    for i in AXIAL:palette.append(get_bone_global_pose(i).origin)
    material.set_shader_parameter("joint_angle",get_bone_pose_rotation(40).get_euler().z)
    material.set_shader_parameter("spine",palette)
    return pts
