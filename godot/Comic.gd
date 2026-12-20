extends RefCounted
# Drawn story scenes. Painted panels from maps/memory.png pan slowly; ink scenes are
# drawn stroke by stroke with a hand-made wobble, like a sketchbook coming to life.
const ART=preload("res://maps/memory.png")
const FRAME=Rect2(64,36,548,648)
var ci:CanvasItem
var rng=RandomNumberGenerator.new()
var budget=0.0
var count=0
var ink_color=Color("1d1915")
var wash=Color(.16,.42,.42,.22)

var arts={}
var grain_tex:Texture2D

func page_length(page:Dictionary)->float:
    var art=String(page.art)
    return 5.5 if art.begins_with("ink:") else (6.0 if art.begins_with("art:") else 4.0)

func art_texture(n:int)->Texture2D:
    if not arts.has(n):arts[n]=load("res://maps/art_%02d.webp"%n)
    return arts[n]

# Painted illustration across the whole screen: fades in, drifts slowly, film grain on top.
func full_art(n:int,page:Dictionary,t:float,font:Font):
    var tex=art_texture(n)
    var screen=Rect2(-ci.ox,-ci.oy,ci.size.x,ci.size.y)
    var fade=smoothstep(0.,1.6,t)
    ci.draw_rect(screen,Color("030608"))
    if tex:
        var ts=Vector2(tex.get_size())
        var aspect=screen.size.x/screen.size.y
        var src_size=ts if ts.x/ts.y<aspect else Vector2(ts.y*aspect,ts.y)
        if ts.x/ts.y<aspect:src_size=Vector2(ts.x,ts.x/aspect)
        var zoom=1.+.07*smoothstep(0.,14.,t)
        src_size/=zoom
        var spare=ts-src_size
        var drift=Vector2(.5+.18*sin(t*.07+n),.42+.1*sin(t*.05))
        ci.draw_texture_rect_region(tex,screen,Rect2(spare*drift,src_size),Color(fade,fade,fade,1))
    if grain_tex==null:grain_tex=load("res://maps/grain.webp")
    if grain_tex:
        var shift=Vector2(int(t*24.)*37%256,int(t*24.)*91%256)
        ci.draw_texture_rect(grain_tex,Rect2(screen.position-shift,screen.size+Vector2(256,256)),true,Color(1,1,1,.13))
    # Letterbox band with the text; chapter title fades in first.
    var band=Rect2(screen.position.x,520,screen.size.x,screen.size.y-520+ci.oy)
    ci.draw_rect(band,Color(0,0,0,.62*fade))
    if page.has("chapter"):
        var a=smoothstep(.3,1.5,t)*(1.-smoothstep(4.5,6.,t)*.4)
        ci.draw_string(font,Vector2(86,92),String(page.chapter).to_upper(),HORIZONTAL_ALIGNMENT_LEFT,-1,30,Color(1.,.8,.55,a))
        ci.draw_line(Vector2(86,108),Vector2(86+520*a,108),Color(1.,.8,.55,a*.6),2)
    var y=568.
    var lines:Array=page.lines
    for i in lines.size():
        var reveal=clampf(t*1.2-.8-i*.9,0.,1.)
        ci.draw_string(font,Vector2(86,y),lines[i],HORIZONTAL_ALIGNMENT_LEFT,-1,26 if i==0 else 23,Color(.92,.95,.94,reveal) if i>0 else Color(1.,.86,.66,reveal))
        y+=40

func draw(canvas:CanvasItem,page:Dictionary,t:float,font:Font,clarity:float=1.):
    ci=canvas
    var art:String=page.art
    if art.begins_with("art:"):
        full_art(int(art.split(":")[1]),page,t,font)
        return
    if art.begins_with("memory:"):
        painted(int(art.split(":")[1]),t)
    else:
        paper()
        rng.seed=hash(art)
        budget=t*46.
        count=0
        call("scene_"+art.split(":")[1])
    ci.draw_rect(FRAME,Color("c9b48a"),false,3.)
    if page.has("chapter"):
        ci.draw_string(font,Vector2(660,140),String(page.chapter).to_upper(),HORIZONTAL_ALIGNMENT_LEFT,-1,26,Color(1.,.8,.55,clampf(t,0.,1.)))
    var lines:Array=page.lines
    var y=210.
    for i in lines.size():
        var reveal=clampf(t*1.4-i*.8,0.,1.)
        var col=Color(.9,.95,.93,reveal) if i>0 else Color(1.,.82,.6,reveal)
        var size=40 if i==0 and lines.size()==2 and String(lines[0]).length()<18 else 26
        ci.draw_multiline_string(font,Vector2(660,y),lines[i],HORIZONTAL_ALIGNMENT_LEFT,560,size,-1,col)
        y+=(size+12)*ceilf(font.get_string_size(lines[i],HORIZONTAL_ALIGNMENT_LEFT,-1,size).x/560.)+26

func painted(i:int,t:float):
    var zoom=1.+.10*minf(1.,t/9.)
    var src_size=Vector2(506,1024)/zoom
    var drift=Vector2(506,1024)-src_size
    var src=Rect2(Vector2(512*i+3,0)+drift*Vector2(.5,.35+.3*sin(t*.12)),src_size)
    var dest=Rect2(FRAME.position+Vector2((FRAME.size.x-FRAME.size.y*.494)*.5,0),Vector2(FRAME.size.y*.494,FRAME.size.y))
    ci.draw_rect(FRAME,Color("0b1214"))
    ci.draw_texture_rect_region(ART,dest,src,Color(1,1,1,clampf(t*.8,0.,1.)))

func paper():
    ci.draw_rect(FRAME,Color("e6d8b8"))
    for i in 7:
        ci.draw_rect(Rect2(FRAME.position+Vector2(0,FRAME.size.y*i/7.),Vector2(FRAME.size.x,FRAME.size.y/7.)),Color(.55,.45,.3,.03*(i%3)))

func P(x,y)->Vector2:
    return FRAME.position+Vector2(x,y)*FRAME.size

# One hand-drawn stroke; strokes appear in order over time.
func stroke(points:Array,width:float=2.2,col:Color=Color(0,0,0,0)):
    count+=1
    if count>budget+1:return
    var part=clampf(budget-count+1,0.,1.)
    var pts=PackedVector2Array()
    for i in points.size():
        var p:Vector2=points[i]
        if i>0:
            var a:Vector2=points[i-1]
            for k in range(1,4):
                var m=a.lerp(p,k/4.)+Vector2(rng.randf_range(-1.,1.),rng.randf_range(-1.,1.))*1.3
                pts.append(m)
        pts.append(p+Vector2(rng.randf_range(-.8,.8),rng.randf_range(-.8,.8)))
    var n=maxi(2,int(pts.size()*part))
    ci.draw_polyline(pts.slice(0,n),ink_color if col.a==0 else col,width,true)

func circle(c:Vector2,r:float,width=2.2,from=0.,to=TAU):
    var pts=[]
    for i in 25:
        var a=lerpf(from,to,i/24.)
        pts.append(c+Vector2(cos(a),sin(a))*r*(1.+rng.randf_range(-.015,.015)))
    stroke(pts,width)

func hatch(poly:PackedVector2Array,angle:float,gap:float,width=1.2):
    var box=Rect2(poly[0],Vector2.ZERO)
    for p in poly:box=box.expand(p)
    var dir=Vector2.from_angle(angle)
    var normal=dir.orthogonal()
    var reach=box.size.length()
    var c=box.get_center()
    var k=-reach
    while k<reach:
        var a=c+normal*k-dir*reach
        var b=c+normal*k+dir*reach
        for seg in Geometry2D.intersect_polyline_with_polygon(PackedVector2Array([a,b]),poly):
            stroke(Array(seg),width)
        k+=gap

func fill(poly:PackedVector2Array,col:Color):
    count+=1
    if count>budget+1:return
    ci.draw_colored_polygon(poly,Color(col.r,col.g,col.b,col.a*clampf(budget-count+1,0.,1.)))

func poly(points:Array)->PackedVector2Array:
    var out=PackedVector2Array()
    for p in points:out.append(P(p.x,p.y))
    return out

func scene_station():
    fill(poly([Vector2(0,.34),Vector2(1,.34),Vector2(1,1),Vector2(0,1)]),wash)
    fill(poly([Vector2(0,.6),Vector2(1,.6),Vector2(1,1),Vector2(0,1)]),Color(.05,.15,.16,.35))
    stroke([P(0,.34),P(.3,.335),P(.6,.345),P(1,.34)],2.6)
    for x in [.3,.42,.58,.7]:
        stroke([P(x,.2),P(x+.01,.52)],3.)
    stroke([P(.24,.2),P(.76,.2)],3.)
    stroke([P(.26,.13),P(.74,.13),P(.74,.2)],2.2)
    stroke([P(.26,.13),P(.26,.2)],2.2)
    stroke([P(.5,.13),P(.5,.02)],2.)
    for i in 3:stroke([P(.47,.04+i*.03),P(.53,.04+i*.03)],1.4)
    stroke([P(.5,.2),P(.49,.5),P(.51,.8),P(.5,.86)],1.1)
    circle(P(.5,.88),12.,2.4)
    stroke([P(.5,.88),P(.32,1.)],1.,Color(.9,.85,.6,.8))
    stroke([P(.5,.88),P(.6,1.)],1.,Color(.9,.85,.6,.8))
    hatch(poly([Vector2(0,.62),Vector2(1,.62),Vector2(1,1),Vector2(0,1)]),.7,14.)
    for i in 5:stroke([P(.05+i*.2,.42),P(.12+i*.2,.43)],1.)

func scene_hatch():
    fill(poly([Vector2(0,0),Vector2(1,0),Vector2(1,1),Vector2(0,1)]),Color(.45,.3,.16,.18))
    var c=P(.5,.45)
    circle(c,190.,3.2)
    circle(c,160.,2.4)
    for i in 12:
        var a=TAU*i/12.
        circle(c+Vector2(cos(a),sin(a))*175.,6.,1.8)
    circle(c,80.,3.)
    for i in 3:
        var a=PI*i/3.
        stroke([c+Vector2(cos(a),sin(a))*80.,c-Vector2(cos(a),sin(a))*80.],3.)
    circle(c,16.,2.6)
    for i in 7:
        var x=.12+i*.03
        stroke([P(x,.82),P(x+.02,.93)],2.8 if i==6 else 2.)
    hatch(poly([Vector2(0,.75),Vector2(.06,.75),Vector2(.06,1),Vector2(0,1)]),1.2,9.)

func scene_broadcast():
    fill(poly([Vector2(0,.55),Vector2(1,.55),Vector2(1,1),Vector2(0,1)]),wash)
    stroke([P(.5,.15),P(.47,.62)],3.)
    stroke([P(.5,.15),P(.53,.62)],3.)
    for i in 5:stroke([P(.48-.005*i,.2+.08*i),P(.52+.005*i,.24+.08*i)],1.4)
    for r in [60.,110.,170.,240.]:circle(P(.5,.15),r,1.6,-PI*.85,-PI*.15)
    stroke([P(0,.62),P(1,.62)],2.6)
    for fx in [.3,.38]:
        circle(P(fx,.68),10.,2.)
        stroke([P(fx,.69),P(fx,.78)],2.6)
        stroke([P(fx,.78),P(fx-.02,.86)],2.2)
        stroke([P(fx,.78),P(fx+.02,.86)],2.2)
    stroke([P(.31,.72),P(.37,.72)],1.8)
    hatch(poly([Vector2(0,.88),Vector2(1,.88),Vector2(1,1),Vector2(0,1)]),.3,10.)

func scene_tally():
    fill(poly([Vector2(.18,.25),Vector2(.84,.22),Vector2(.88,.78),Vector2(.2,.8)]),Color(.95,.9,.75,.9))
    stroke([P(.18,.25),P(.84,.22),P(.88,.78),P(.2,.8),P(.18,.25)],2.4)
    for i in 7:
        var x=.28+i*.075
        stroke([P(x,.4),P(x+.03,.62)],3.4 if i==6 else 2.6)
    stroke([P(.25,.7),P(.75,.68)],1.4)
    stroke([P(.65,1.),P(.7,.86),P(.78,.82),P(.86,.84),P(.92,1.)],2.4)
    hatch(poly([Vector2(0,0),Vector2(1,0),Vector2(1,.15),Vector2(0,.17)]),.9,12.)

func scene_names():
    fill(poly([Vector2(.3,0),Vector2(.7,0),Vector2(.8,1),Vector2(.2,1)]),Color(1.,.85,.5,.25))
    circle(P(.5,.35),150.,3.)
    for side in [-1.,1.]:
        var x=.5+side*.17
        circle(P(x,.52),14.,2.2)
        stroke([P(x,.54),P(x,.7)],2.8)
        stroke([P(x,.7),P(x-.03,.82)],2.4)
        stroke([P(x,.7),P(x+.03,.82)],2.4)
        stroke([P(x,.6),P(.5,.62)],2.2)
    stroke([P(.1,.86),P(.9,.86)],2.2)
    hatch(poly([Vector2(0,0),Vector2(.2,0),Vector2(.12,1),Vector2(0,1)]),1.3,11.)
    hatch(poly([Vector2(.8,0),Vector2(1,0),Vector2(1,1),Vector2(.88,1)]),1.8,11.)

func scene_oblivion():
    fill(poly([Vector2(0,0),Vector2(1,0),Vector2(1,1),Vector2(0,1)]),Color(.03,.12,.12,.55))
    var pts=[]
    for i in 40:
        var a=i/39.*TAU*1.4
        pts.append(P(.5,.62)+Vector2(cos(a),sin(a)*.55)*(240.-i*3.2))
    stroke(pts,7.)
    stroke(pts,3.,Color(.5,.9,.8,.6))
    circle(P(.62,.42),26.,3.)
    fill(PackedVector2Array([P(.62,.4),P(.64,.42),P(.62,.44),P(.6,.42)]),Color(.2,1.,.8,.85))
    circle(P(.3,.25),9.,2.)
    stroke([P(.3,.25),P(.48,.36)],1.,Color(.95,.9,.6,.7))
    hatch(poly([Vector2(0,.8),Vector2(1,.75),Vector2(1,1),Vector2(0,1)]),.5,8.)

func scene_release():
    fill(poly([Vector2(0,0),Vector2(1,0),Vector2(1,1),Vector2(0,1)]),Color(.03,.1,.11,.6))
    # Three open tanks sinking; amber threads drift down toward a vast eye.
    for i in 3:
        var c=P(.28+i*.12,.22+i*.05)
        stroke([c+Vector2(-14,-26),c+Vector2(14,-26),c+Vector2(14,26),c+Vector2(-14,26),c+Vector2(-14,-26)],2.4)
        for k in 4:
            var a=c+Vector2(rng.randf_range(-8,8),30)
            stroke([a,a+Vector2(rng.randf_range(-30,30),120+k*30),P(.62,.78)],1.4,Color(1.,.7,.3,.75))
    circle(P(.62,.78),70.,3.4,PI,TAU)
    stroke([P(.62,.78)+Vector2(-70,0),P(.62,.78)+Vector2(70,0)],3.)
    fill(PackedVector2Array([P(.62,.74),P(.64,.78),P(.62,.82),P(.6,.78)]),Color(.2,1.,.8,.85))
    hatch(poly([Vector2(0,.88),Vector2(1,.86),Vector2(1,1),Vector2(0,1)]),.4,9.)
