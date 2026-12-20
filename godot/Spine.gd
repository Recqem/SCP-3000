extends Skeleton3D
# In model coordinates: 8 metres per unit. GPU skinning via interpolated joint centres.
func _init():
    name="SerpentRig"
    for i in 40:
        add_bone("Skull" if i==0 else "Spine_%02d"%i)
        if i>0:set_bone_parent(i,i-1)
        set_bone_rest(i,Transform3D(Basis.IDENTITY,Vector3(-.8 if i==0 else .125,0,0)))
    add_bone("Jaw")
    set_bone_parent(40,0)
    set_bone_rest(40,Transform3D(Basis.IDENTITY,Vector3(.48,0,0)))
    reset_bone_poses()

func articulate(points,material):
    var previous=Transform3D.IDENTITY
    var palette=PackedVector3Array()
    for i in 40:
        var along=points[mini(39,i+1)]-points[maxi(i-1,0)]
        var yaw=atan2(-along.z,along.x)
        var joint=Transform3D(Basis(Vector3.UP,yaw),points[i])
        var local_joint=previous.affine_inverse()*joint
        set_bone_pose_position(i,local_joint.origin)
        set_bone_pose_rotation(i,local_joint.basis.get_rotation_quaternion())
        previous=joint
    var opening=float(material.get_shader_parameter("gape"))
    set_bone_pose_rotation(40,Quaternion(Vector3.BACK,-.58+.66*opening))
    for i in 40:palette.append(get_bone_global_pose(i).origin)
    material.set_shader_parameter("joint_angle",get_bone_pose_rotation(40).get_euler().z)
    material.set_shader_parameter("spine",palette)
