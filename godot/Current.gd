extends RefCounted
# Bathyscaphe dynamics: thrust, drag, current, buoyancy from flooding, roll/pitch and collisions.
var roll=0.
var trim=0.
var impact=0.
var splash=0.
var drift=Vector3.ZERO
var heading_rate=0.
const RADIUS=1.15

func reset():
    roll=0
    trim=0
    impact=0
    splash=0
    heading_rate=0
    drift=Vector3.ZERO

func contact(g,p,center,r):
    var away=p-center
    if away.length_squared()>=r*r:return p
    var n=away.normalized() if away.length()>.0001 else Vector3.RIGHT
    var vn=g.velocity.dot(n)
    if vn<0:
        impact=maxf(impact,-vn)
        g.velocity=(g.velocity-vn*n)*.92-n*vn*.19
    return center+n*r

func contact_box(g,p,xf:Transform3D,half:Vector3):
    var local=xf.affine_inverse()*p
    var q=local.clamp(-half,half)
    var n_local=Vector3.UP
    if q==local:
        # Inside the box: leave through the nearest face.
        var gap=half-local.abs()
        var axis=0 if gap.x<=gap.y and gap.x<=gap.z else (1 if gap.y<=gap.z else 2)
        n_local=Vector3.ZERO
        n_local[axis]=1. if local[axis]>=0 else -1.
        q[axis]=n_local[axis]*half[axis]
    else:
        var d=local-q
        if d.length_squared()>=RADIUS*RADIUS:return p
        n_local=d.normalized()
    var n=(xf.basis*n_local).normalized()
    var vn=g.velocity.dot(n)
    if vn<0:
        impact=maxf(impact,-vn)
        g.velocity=(g.velocity-vn*n)*.92-n*vn*.19
    return xf*q+n*RADIUS

func move(g,dt,aim):
    var old=g.craft.position
    var t=g.elapsed
    splash=maxf(0,splash-dt)
    impact=0
    drift=Vector3(.16*sin(t*.29+old.z*.16),.045*sin(t*1.27),.11*cos(old.x*.3+t*.33))
    # Water in the cabin makes the boat heavy; the pump and repairs restore trim.
    var flood=g.emergency.water if g.emergency else 0.
    drift.y-=flood*1.1
    var steps=maxi(1,ceili(dt*60))
    var h=dt/steps
    var p=old
    var ocean=g.ocean
    var body=g.beast.body_points() if g.beast.has_method("body_points") else []
    for i in steps:
        var relative=g.velocity-drift
        var mass=1.+flood*.8
        var accel=(aim-relative)*(1.34+.145*relative.length())/mass
        accel.y+=(aim.y-relative.y)*.65/mass
        g.velocity+=accel*h
        p+=g.velocity*h
        for item in ocean.blockers:
            var c=item[0]
            if item[1]<2 or item[1]>6:c.y=clampf(p.y,-6,c.y+1.6)
            p=contact(g,p,c,item[1]+.25)
        for base in ocean.towers:
            var c=base+Vector3(clampf(p.x-base.x,-4.24,4.24),p.y,.12)
            p=contact(g,p,c,1.34)
        for s in ocean.spheres:
            if absf(p.x-s[0].x)<s[1]+RADIUS and absf(p.z-s[0].z)<s[1]+RADIUS:
                p=contact(g,p,s[0],s[1]+RADIUS*.8)
        for b in ocean.boxes:
            if b[0].origin.distance_squared_to(p)<196:
                p=contact_box(g,p,b[0],b[1])
        # The creature's body is solid too.
        for k in range(0,body.size(),2):
            var seg=body[k]
            if absf(p.x-seg[0].x)<seg[1]+RADIUS and absf(p.z-seg[0].z)<seg[1]+RADIUS:
                var was=p
                p=contact(g,p,seg[0],seg[1]+RADIUS)
                if was!=p and "touch" in g.beast:g.beast.touch=1.
        var ground=ocean.floor_height(p.x,p.z)+RADIUS+.35
        if p.y<ground:
            if g.velocity.y<0:
                impact=maxf(impact,-g.velocity.y)
                g.velocity.y*=-.15
            p.y=ground
        var bounded=p.clamp(Vector3(-40,-5.5,-56),Vector3(40,6,36))
        for k in 3:
            if bounded[k]!=p[k]:g.velocity[k]*=-.12
        p=bounded
    g.craft.position=p
    if impact>2.65 and splash<=0:
        splash=1.
        g.play("hull")
        g.flash=maxf(g.flash,.26)
        g.vibrate(60)
    var side=-g.velocity.dot(g.craft.basis.x)
    roll=lerpf(roll,clampf(side*.016+heading_rate*.05,-.13,.13),1.-exp(-dt*3.))
    # Nose dips when accelerating and with water sloshing aft.
    var surge=g.velocity.dot(-g.craft.basis.z)
    trim=lerpf(trim,clampf(g.velocity.y*.039-surge*.006+flood*.12,-.15,.18),1.-exp(-dt*2.2))
