extends RefCounted
var roll=0.
var impact=0.
var splash=0.
var drift=Vector3.ZERO

func reset():
    roll=0
    impact=0
    splash=0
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

func move(g,dt,aim):
    var old=g.craft.position
    var t=g.elapsed
    splash=maxf(0,splash-dt)
    impact=0
    drift=Vector3(.16*sin(t*.29+old.z*.16),.045*sin(t*1.27),.11*cos(old.x*.3+t*.33))
    var steps=maxi(1,ceili(dt*60))
    var h=dt/steps
    var p=old
    for i in steps:
        var relative=g.velocity-drift
        var accel=(aim-relative)*(1.34+.145*relative.length())
        accel.y+=(aim.y-relative.y)*.65
        g.velocity+=accel*h
        p+=g.velocity*h
        for item in g.ocean.blockers:
            var c=item[0]
            if item[1]<2 or item[1]>6:c.y=clampf(p.y,-6,c.y+1.6)
            p=contact(g,p,c,item[1]+.25)
        for base in g.ocean.towers:
            var c=base+Vector3(clampf(p.x-base.x,-4.24,4.24),p.y,.12)
            p=contact(g,p,c,1.34)
        var bounded=p.clamp(Vector3(-40,-2,-56),Vector3(40,6,36))
        for k in 3:
            if bounded[k]!=p[k]:g.velocity[k]*=-.12
        p=bounded
    g.craft.position=p
    if impact>2.65 and splash<=0:
        splash=1.
        g.play("hull")
        g.flash=maxf(g.flash,.26)
    roll=lerpf(roll,clampf(-g.velocity.dot(g.craft.basis.x)*.016,-.095,.095),1.-exp(-dt*3.))
