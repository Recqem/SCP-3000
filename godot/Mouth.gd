extends MeshInstance3D
# Inside of SCP-3000's mouth, built in the head's model space (8 m per unit in the game):
# palate with ridges, gums, two extra rows of uneven recurved teeth (the head mesh carries the
# outer row), a grooved tongue, a deep muscular gullet that darkens with depth, and saliva strands.
# Lower-jaw parts are designed in the closed-mouth frame and turned into the rest pose, so the
# shared Serpent deformation hinges them exactly like the head mesh.
# Vertex colour: r = jaw weight, g = part, b = position along the part (tooth height, strand,
# gullet depth). CUSTOM0 = outward direction of the gullet wall and its radius.
const PALATE=0.0
const GUM=0.2
const TOOTH=0.4
const TONGUE=0.6
const THROAT=0.8
const SALIVA=1.0
const PIVOT=Vector2(-0.32,0.0)
const OPEN_REST=0.58
const UE=[[-0.79,0.02],[-0.77,0.035],[-0.74,0.055],[-0.68,0.072],[-0.62,0.086],[-0.56,0.1],[-0.5,0.112],[-0.44,0.122],[-0.38,0.132]]
const PC=[[-0.79,0.05],[-0.76,0.085],[-0.72,0.108],[-0.65,0.121],[-0.55,0.127],[-0.47,0.127],[-0.42,0.114],[-0.38,0.098]]
const LE=[[-0.79,0.03],[-0.76,0.06],[-0.71,0.07],[-0.68,0.08],[-0.62,0.088],[-0.56,0.099],[-0.5,0.11],[-0.44,0.12],[-0.38,0.135]]
const FC=[[-0.79,-0.055],[-0.74,-0.085],[-0.66,-0.105],[-0.58,-0.1],[-0.5,-0.088],[-0.44,-0.066],[-0.38,-0.035]]
const LG=[[-0.79,-0.05],[-0.74,-0.062],[-0.62,-0.07],[-0.5,-0.066],[-0.44,-0.055],[-0.38,-0.04]]
var st=SurfaceTool.new()
var rng=RandomNumberGenerator.new()
var tris=0

static func table(t:Array,x:float)->float:
    if x<=t[0][0]:return t[0][1]
    for i in range(1,t.size()):
        if x<=t[i][0]:
            var k=(x-t[i-1][0])/(t[i][0]-t[i-1][0])
            return lerpf(t[i-1][1],t[i][1],k*k*(3.-2.*k)*.5+k*.5)
    return t[-1][1]

static func ue(x):return table(UE,x)
static func pc(x):return table(PC,x)
static func ug(x):return pc(x)-.034
static func le(x):return table(LE,x)
static func fc(x):return table(FC,x)
static func lg(x):return table(LG,x)
static func throat_y(x):return lerpf(.04,.022,clampf((x+.4)/.75,0.,1.))
static func throat_r(x):
    if x<-.37:return lerpf(.088,.074,(x+.43)/.06)
    return lerpf(.074,.03,smoothstep(-.37,.33,x))

# Closed-mouth frame -> rest pose for a vertex that follows the jaw with weight w.
static func to_rest(p:Vector3,w:float)->Vector3:
    var a=OPEN_REST*w
    var v=Vector2(p.x,p.y)-PIVOT
    v=v.rotated(a)+PIVOT
    return Vector3(v.x,v.y,p.z)

func build(material:Material,quality:int=2):
    rng.seed=3000
    st.clear()
    st.begin(Mesh.PRIMITIVE_TRIANGLES)
    st.set_custom_format(0,SurfaceTool.CUSTOM_RGBA_FLOAT)
    palate(quality)
    floor_sheet(quality)
    gums()
    teeth(quality)
    tongue(quality)
    gullet(quality)
    saliva()
    st.generate_normals()
    mesh=st.commit()
    material_override=material
    cast_shadow=GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
    extra_cull_margin=46.
    name="Mouth"

func vert(p:Vector3,w:float,part:float,along:float,uv:Vector2,radial:=Vector3.ZERO,radius:=0.):
    st.set_color(Color(w,part,along,1))
    st.set_uv(uv)
    st.set_custom(0,Color(radial.x,radial.y,radial.z,radius))
    st.add_vertex(to_rest(p,w))

# Grid surface: f(u,v) -> [point, weight, along]; u along the jaw, v across.
func sheet(nu:int,nv:int,f:Callable,part:float):
    for i in nu:
        for j in nv:
            var c=[[i,j],[i+1,j],[i+1,j+1],[i,j],[i+1,j+1],[i,j+1]]
            for k in c:
                var u=float(k[0])/nu
                var v=float(k[1])/nv
                var s=f.call(u,v)
                vert(s[0],s[1],part,s[2],Vector2(u*6.,v*2.),s[3] if s.size()>3 else Vector3.ZERO,s[4] if s.size()>4 else 0.)
            tris+=2

func palate(q):
    sheet(24 if q>0 else 14,12,func(u,v):
        var x=lerpf(-.784,-.39,u)
        var s=v*2.-1.
        var z=s*(ue(x)-.012)
        var top=pc(x)-.007
        var y=top-(top-ug(x)-.004)*s*s
        # Transverse palatal ridges.
        y-=.0045*maxf(0.,sin(x*150.))*(1.-s*s)*smoothstep(-.78,-.7,x)*(1.-smoothstep(-.47,-.41,x))
        return [Vector3(x,y,z),0.,u],PALATE)

func floor_sheet(q):
    sheet(22 if q>0 else 12,10,func(u,v):
        var x=lerpf(-.775,-.392,u)
        var s=v*2.-1.
        var z=s*(le(x)-.012)
        var bottom=fc(x)+.005
        var y=bottom+(lg(x)-.003-bottom)*s*s
        return [Vector3(x,y,z),1.,u],PALATE)

func tube(path:Array,radii:Array,weights:Array,part:float,sides:=6):
    for i in path.size()-1:
        var a=path[i]
        var b=path[i+1]
        var axis=(b-a).normalized()
        var side=axis.cross(Vector3.UP)
        if side.length()<.01:side=axis.cross(Vector3.RIGHT)
        side=side.normalized()
        var up=side.cross(axis).normalized()
        for k in sides:
            var corners=[[0,k],[1,k],[1,k+1],[0,k],[1,k+1],[0,k+1]]
            for c in corners:
                var t=TAU*float(c[1])/sides
                var base=a if c[0]==0 else b
                var r=radii[i+c[0]]
                var along=float(i+c[0])/(path.size()-1)
                vert(base+(side*cos(t)+up*sin(t))*r,weights[i+c[0]],part,along,Vector2(along,float(c[1])/sides))
            tris+=2

func gums():
    for jaw in [0,1]:
        for s in [1.,-1.]:
            var path=[]
            var radii=[]
            var weights=[]
            for i in 19:
                var x=lerpf(-.775,-.39,float(i)/18.)
                var y=ug(x)+.004 if jaw==0 else lg(x)-.002
                var e=ue(x) if jaw==0 else le(x)
                path.append(Vector3(x,y,s*(e-.016)))
                radii.append(.0085*smoothstep(-.79,-.74,x)+.002)
                weights.append(float(jaw))
            tube(path,radii,weights,GUM,6)

func tooth(base:Vector3,height:float,down:float,inward:float,w:float,broken:bool):
    var r=height*rng.randf_range(.26,.36)
    var rake=Vector3(height*rng.randf_range(.18,.42),0,0)
    var tip=base+Vector3(0,down*height,0)+rake+Vector3(0,0,inward*height*.25)
    if broken:tip=base.lerp(tip,.55)
    var mid=base.lerp(tip,.5)+Vector3(-height*.06,0,0)
    var twist=rng.randf()*TAU
    var n=5
    var ring0=[]
    var ring1=[]
    for k in n:
        var t=twist+TAU*k/n
        var off=Vector3(cos(t)*r*1.15,0,sin(t)*r)
        ring0.append(base+off-Vector3(0,down*.004,0))
        ring1.append(mid+off*.55)
    for k in n:
        var k2=(k+1)%n
        for p in [[ring0[k],0.],[ring1[k],.5],[ring1[k2],.5],[ring0[k],0.],[ring1[k2],.5],[ring0[k2],0.]]:
            vert(p[0],w,TOOTH,p[1],Vector2(float(k)/n,p[1]))
        for p in [[ring1[k],.5],[tip,1.],[ring1[k2],.5]]:
            vert(p[0],w,TOOTH,p[1],Vector2(float(k)/n,p[1]))
        tris+=3

func teeth(q):
    var rows=[[.017,.024],[.031,.03]] if q>0 else [[.019,.03]]
    for row in rows.size():
        var inset=rows[row][0]
        var gap=rows[row][1]
        for jaw in [0,1]:
            for s in [1.,-1.]:
                var x=-.765+rng.randf()*gap*.5+row*.012
                while x<-.40:
                    var e=ue(x) if jaw==0 else le(x)
                    if e-inset>.012:
                        var size=rng.randf_range(.015,.031)*(1.-.28*row)*lerpf(1.,.62,smoothstep(-.6,-.4,x))
                        if rng.randf()<.12:size*=1.45
                        var y=ug(x)+.004 if jaw==0 else lg(x)-.002
                        var base=Vector3(x,y,s*(e-inset))
                        tooth(base,size,-1. if jaw==0 else 1.,-s,float(jaw),rng.randf()<.1)
                    x+=gap*rng.randf_range(.75,1.3)

func tongue(q):
    var nu=20 if q>0 else 12
    sheet(nu,10,func(u,v):
        var x=lerpf(-.665,-.372,u)
        var s=v*2.-1.
        var half=lerpf(.016,.048,smoothstep(-.67,-.55,x))
        var z=s*half
        var lift=.028*smoothstep(-.67,-.6,x)+.006
        var y=fc(x)+.006+lift*pow(maxf(0.,1.-s*s),.6)-.006*exp(-s*s/.04)
        if x>-.4:y=lerpf(y,throat_y(x)-throat_r(x)+.012,smoothstep(-.4,-.372,x))
        var w=1.-smoothstep(-.4,-.372,x)*.4
        return [Vector3(x,y,z),w,u],TONGUE)

func gullet(q):
    var rings=34 if q>0 else 20
    var sides=14 if q>0 else 10
    var points=[]
    for i in rings+1:
        var x=lerpf(-.43,.33,float(i)/rings)
        var ring=[]
        for k in sides+1:
            var t=TAU*float(k)/sides
            var r=throat_r(x)*(1.+.11*cos(8.*t+x*6.)+.05*sin(x*80.))
            var radial=Vector3(0,sin(t),cos(t))
            var p=Vector3(x,throat_y(x),0)+radial*r
            var w=(1.-smoothstep(-.42,-.33,x))*clampf(-sin(t)*1.6,0.,1.)
            ring.append([p,w,float(i)/rings,radial,r])
        points.append(ring)
    for i in rings:
        for k in sides:
            for c in [[i,k],[i+1,k],[i+1,k+1],[i,k],[i+1,k+1],[i,k+1]]:
                var e=points[c[0]][c[1]]
                vert(e[0],e[1],THROAT,e[2],Vector2(float(c[1])/sides*2.,e[2]*8.),e[3],e[4])
            tris+=2
    # Dark cap closing the far end.
    var end=points[rings]
    var centre=Vector3(.345,throat_y(.33),0)
    for k in sides:
        for e in [end[k],end[k+1]]:
            vert(e[0],0.,THROAT,1.,Vector2.ZERO,e[3],e[4])
        vert(centre,0.,THROAT,1.,Vector2.ZERO)
        tris+=1

func saliva():
    # A few strands near the corners of the mouth, where they would not hide the gullet.
    for i in 4:
        var x=rng.randf_range(-.55,-.44)
        var s=1. if i%2==0 else -1.
        var z=s*rng.randf_range(maxf(.01,minf(ue(x),le(x))-.045),maxf(.012,minf(ue(x),le(x))-.025))
        var top=Vector3(x,pc(x)-.012-.02*absf(z)/maxf(ue(x),.01),z)
        var bottom=Vector3(x+rng.randf_range(-.02,.02),fc(x)+.01,z+rng.randf_range(-.01,.01))
        var path=[]
        var radii=[]
        var weights=[]
        for k in 9:
            var t=float(k)/8.
            path.append(top.lerp(bottom,t))
            radii.append(lerpf(.0032,.0011,sin(t*PI)))
            weights.append(t)
        tube(path,radii,weights,SALIVA,4)
