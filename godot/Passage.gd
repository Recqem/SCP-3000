extends RefCounted
# Horizontal swept clearance. Points are measured in metres, one cell per metre.
var grid=AStarGrid2D.new()
var zones=[]
var aim=Vector2.ZERO
var wait_time=0.0
var trail=PackedVector3Array()
var spine=PackedVector3Array()
var posed=PackedVector3Array()
var box=Rect2(-34,-53,68,80)

# margin: clearance around obstacles (creature 3.15 m, bathyscaphe autopilot 1.6 m).
func build(ocean,margin=3.15,tower=5.55):
    for item in ocean.blockers:
        var c=item[0]
        var r=7.7 if item[1]>6 else (5.3 if item[1]>2 else .8)
        zones.append([Vector2(c.x,c.z),r+margin])
    for base in ocean.towers:
        for x in [-3,0,3]:
            zones.append([Vector2(base.x+x,base.z+.45),tower])
    for z in ocean.zones:
        zones.append([z[0],z[1]+margin-3.15*.5])
    grid.region=Rect2i(-34,-53,69,81)
    grid.diagonal_mode=AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
    grid.update()
    for x in range(-34,35):
        for y in range(-53,28):
            if not clear(Vector2(x,y),Vector2(x,y),.68):
                grid.set_point_solid(Vector2i(x,y))

func clear(a:Vector2,b:Vector2,pad=0.0):
    for z in zones:
        var p=Geometry2D.get_closest_point_to_segment(z[0],a,b) if a!=b else a
        if p.distance_squared_to(z[0])<(z[1]+pad)*(z[1]+pad):return false
    return true

func cell(p:Vector2):
    var c=Vector2i(p.round())
    if grid.is_in_boundsv(c) and not grid.is_point_solid(c):return c
    var best=INF
    var result=c
    for i in range(1,17):
        for x in range(-i,i+1):
            for y in range(-i,i+1):
                if max(abs(x),abs(y))!=i:continue
                var t=c+Vector2i(x,y)
                if grid.is_in_boundsv(t) and not grid.is_point_solid(t):
                    var d=Vector2(t).distance_squared_to(p)
                    if d<best:
                        best=d
                        result=t
        if best<=(i+0.5)*(i+0.5):break
    return result

func waypoint(p:Vector2,target:Vector2,dt):
    var goal=target.clamp(box.position,box.end)
    wait_time-=dt
    if clear(p,goal,0.0):
        wait_time=0
        return goal
    if wait_time<=0 or aim.distance_to(p)<.55 or not clear(p,aim):
        wait_time=.31
        var path=grid.get_id_path(cell(p),cell(goal))
        aim=p
        for i in range(path.size()-1,-1,-1):
            if clear(p,Vector2(path[i]),0.0):
                aim=Vector2(path[i])
                break
    return aim

# The body is laid out straight behind the head, opposite to its heading.
func seed_path(head,heading=Vector3.RIGHT):
    trail.clear()
    for i in 85:trail.append(head-heading*i*.5)
    spine.resize(40)
    wait_time=0

func pose(model,head,mat,look=Vector2.ZERO,coil=0.0):
    if head.distance_to(trail[0])>=.5:
        trail.insert(0,head)
        trail.resize(85)
    var inv=model.global_transform.affine_inverse()
    var prev=head
    var d=0.
    var idx=0
    for i in 40:
        while idx<84 and d+prev.distance_to(trail[idx])<float(i):
            d+=prev.distance_to(trail[idx])
            prev=trail[idx]
            idx+=1
        spine[i]=inv*prev.move_toward(trail[idx],float(i)-d)
    posed=model.get_node("SerpentRig").articulate(spine,mat,look,coil)
    mat.set_shader_parameter("follow_path",true)
