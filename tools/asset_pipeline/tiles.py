"""Seamless PBR tiles + Soviet label atlas. usage: out_dir name..."""
import sys,os,numpy as np
from numba import njit,prange
from PIL import Image,ImageDraw,ImageFont,ImageFilter
from sdf import hsh,smooth
S=2048
@njit(parallel=True,fastmath=True,cache=True)
def pn(S,fx,fy,sd,o,wx,wy):
    r=np.zeros((S,S),np.float32)
    for j in prange(S):
        for i in range(S):
            a=0.;g=.5;px=fx;py=fy; X=(i/S+wx[j,i]);Y=(j/S+wy[j,i])
            for k in range(o):
                x=X*px;y=Y*py;ix=int(np.floor(x));iy=int(np.floor(y));u=x-ix;v=y-iy;u=u*u*u*(u*(u*6-15)+10);v=v*v*v*(v*(v*6-15)+10)
                h=lambda a_,b_:hsh(a_%px,b_%py,k,sd)
                a+=g*(((h(ix,iy)*(1-u)+h(ix+1,iy)*u)*(1-v)+(h(ix,iy+1)*(1-u)+h(ix+1,iy+1)*u)*v)*2-1); g*=.5;px*=2;py*=2
            r[j,i]=a
    return r
@njit(parallel=True,fastmath=True,cache=True)
def pw(S,fx,fy,sd,wx,wy):
    r=np.zeros((S,S,3),np.float32)
    for j in prange(S):
        for i in range(S):
            x=(i/S+wx[j,i])*fx;y=(j/S+wy[j,i])*fy;ix=int(np.floor(x));iy=int(np.floor(y));a=9.;b=9.;c=0.
            for dx in(-1,0,1):
                for dy in(-1,0,1):
                    p=(ix+dx)%fx;q=(iy+dy)%fy;d=(ix+dx+hsh(p,q,0,sd)-x)**2+(iy+dy+hsh(p,q,1,sd)-y)**2
                    if d<a: b=a;a=d;c=hsh(p,q,2,sd)
                    elif d<b: b=d
            r[j,i,0]=np.sqrt(a);r[j,i,1]=np.sqrt(b);r[j,i,2]=c
    return r
Z=np.zeros((S,S),np.float32)
N=lambda fx,fy=None,s=0,o=4,wx=Z,wy=Z:pn(S,fx,fy or fx,s,o,wx,wy)
W=lambda fx,fy=None,s=0,wx=Z,wy=Z:pw(S,fx,fy or fx,s,wx,wy)
c=lambda *a:np.array(a,float)/255
def mix(a,b,t): t=t[...,None]; return a*(1-t)+b*t
def save(OUT,n,alb,h,ro,me,ao=None,str_=1.):
    """h in texels"""
    d=lambda ax:(np.roll(h,-1,ax)-np.roll(h,1,ax))*.5*str_
    nx,ny=-d(1),d(0); l=np.sqrt(nx*nx+ny*ny+1); nt=np.dstack([nx/l,ny/l,1/l])*.5+.5
    if ao is None:
        ao=0
        for r in (4,16,48):
            I=np.asarray(Image.fromarray(np.tile(h,(1,1)).astype(np.float32)).filter(ImageFilter.BoxBlur(r)) if False else _blur(h,r)); ao=ao+np.clip((I-h)/(r*.55+1.5),0,1)
        ao=np.clip(1-ao*.42,.2,1)
    for sub,z in (('pc_2048',2048),('android_1024',1024)):
        D=f'{OUT}/{sub}'; os.makedirs(D,exist_ok=True); im=lambda a:Image.fromarray(np.clip(a*255+.5,0,255).astype(np.uint8)).resize((z,z),Image.LANCZOS)
        im(alb).save(f'{D}/mine_{n}_albedo.jpg',quality=92,subsampling=0); im(nt).save(f'{D}/mine_{n}_normal.jpg',quality=93,subsampling=0); im(np.dstack([ao,ro,me+Z])).save(f'{D}/mine_{n}_orm.jpg',quality=92,subsampling=0)
        for k,a in (('ao',ao),('roughness',ro),('metallic',me+Z)): im(a).save(f'{D}/mine_{n}_{k}.jpg',quality=90)
def _blur(h,r):
    from scipy.ndimage import uniform_filter
    return uniform_filter(h,2*r+1,mode='wrap')
def rust_cols(s):
    a=N(5,s=s,o=6);b=N(24,s=s+1,o=5);f=N(180,s=s+2,o=3); q=mix(c(86,44,24)+Z[...,None],c(48,29,21),smooth(-.25,.35,a+.3*b)); q=mix(q,c(132,72,34),smooth(.05,.45,b-.4*a)*.75); q=mix(q,c(28,20,18),smooth(.2,.5,-b-.3*f)*.7); return q*(1+.35*f)[...,None],a,b,f
def tile(OUT,n):
    if n=='rust':
        q,a,b,f=rust_cols(11); w=W(26,s=15,wx=.02*a,wy=.02*b); pit=np.clip(1-w[...,0]*1.7,0,1)*(w[...,2]>.45); flake=smooth(.02,.10,N(9,s=17,o=5)); h=5*flake+6*b+3.2*f-6*pit
        save(OUT,n,np.clip(mix(q,c(62,56,52),flake*.35),0,1),h,np.clip(.80+.12*f-.10*flake,0,1),.25*flake*(f<.1)+Z)
    if n=='steel':
        a=N(4,s=21,o=5);b=N(30,s=22,o=4);sx=N(6,700,s=23,o=2);sc=smooth(.62,.70,N(3,260,s=24,o=2,wy=.06*N(3,s=25,o=2))+.25); r_,ra,rb,rf=rust_cols(26); rm=smooth(.12,.34,ra+.55*rb+.15*rf)
        q=mix(c(112,110,106)+Z[...,None],c(74,73,73),smooth(-.3,.35,a+.4*b))*(1+.13*sx)[...,None]; q=mix(q,c(170,166,158),sc*.5); q=mix(q,c(34,31,29),smooth(.05,.4,-a+.4*b)*.55); q=mix(q,r_,rm*.9)
        save(OUT,n,q,1.0*sx-1.5*sc+2.5*rm*rb*2+1.2*b,np.clip(.40+.10*b+.08*sx+.42*rm,0,1),np.clip(.92*(1-rm),0,1))
    if n=='paint':
        a=N(3,s=31,o=6);b=N(16,s=32,o=5);f=N(120,s=33,o=4); r_,ra,rb,rf=rust_cols(34); chip=a*.62+b*.55+f*.20; ch=smooth(.27,.30,chip); pr=smooth(.225,.245,chip)*(1-ch); sc=smooth(.66,.71,N(2,190,s=35,o=2,wy=.10*N(2,s=36,o=2))+.22)+smooth(.68,.72,N(150,2,s=37,o=2,wx=.08*N(3,s=38,o=2))+.2); sc=np.clip(sc,0,1)*smooth(.02,.30,N(5,s=39,o=4)-.05)
        dr=N(90,3,s=39,o=4,wx=.004*b); streak=smooth(.12,.5,dr+.7*_blur(ch.astype(np.float32),40))
        q=(c(196,196,188)+Z[...,None])*(1+.10*a+.05*f)[...,None]; q=mix(q,c(138,134,122),smooth(-.05,.45,N(7,s=40,o=5))*.55); q=mix(q,c(112,66,38),streak*.42*smooth(-.1,.35,N(4,s=42,o=4))); q=mix(q,c(126,72,52),pr*.85); q=mix(q,c(128,118,106),sc*.45); q=mix(q,r_,ch)
        hh=7*(1-ch)-1.5*pr+ch*(3*rb+2*rf)+.8*N(60,s=41,o=3)-1.4*sc; save(OUT,n,q,hh,np.clip(.46+.10*b+.36*ch+.12*streak-.05*sc,0,1),ch*.12+sc*.35)
    if n=='wood':
        a=N(2,5,s=51,o=4); wx=.030*N(3,2,s=52,o=3); g=N(26,2,s=53,o=5,wx=wx); fi=N(260,5,s=54,o=3,wx=wx); ring=np.sin((np.arange(S)[None]/S+wx+.035*g)*2*np.pi*14)*.5; cr=smooth(.80,.90,1-np.abs(N(22,2,s=55,o=3,wx=wx*.4))*2.4)*smooth(-.05,.25,N(7,3,s=56,o=2)); k=W(3,2,s=57,wx=wx*.6); kn=np.exp(-(k[...,0]*6.5)**2)*(k[...,2]>.55); kr=np.sin(k[...,0]*95)*np.exp(-(k[...,0]*4)**2)*(k[...,2]>.55)
        q=mix(c(104,82,58)+Z[...,None],c(62,47,34),smooth(-.4,.45,g+.35*ring)); q=mix(q,c(126,116,100),smooth(.0,.45,a+.3*fi)*.45); q=q*(1+.26*fi)[...,None]; q=mix(q,c(24,18,14),np.clip(cr+kn*.85,0,1)); q=mix(q,c(34,38,28),smooth(.12,.45,N(5,s=58,o=5))*.6); q=mix(q,c(22,21,21),smooth(.15,.5,N(4,s=59,o=5))*.55)
        save(OUT,n,q,4*g+3*fi+1.6*ring-16*cr+4*kr,np.clip(.80+.1*fi-.1*smooth(.1,.4,a),0,1),0)
    if n=='rock':
        wx,wy=.10*N(3,s=61,o=5),.06*N(4,s=62,o=5); a=N(3,s=65,o=7,wx=wx*.4,wy=wy*.4); f=N(110,s=66,o=4); r1=1-np.abs(N(4,6,s=63,o=5,wx=wx*.5,wy=wy*.5))*2.6; r2=1-np.abs(N(11,17,s=64,o=4,wx=wx*.4,wy=wy*.4))*2.4; st=N(2,22,s=67,o=5,wy=wy*1.1); step=np.floor(st*7)/7+np.clip((st*7)%1,0,.25)/7*4
        w=W(6,13,s=60,wx=wx*1.6,wy=wy*1.6); fac=(w[...,2]-.5)*smooth(0,.05,w[...,1]-w[...,0]); crk=smooth(.86,1.,r1)*smooth(-.2,.2,a); h=40*a+13*step+18*fac+7*f+10*N(40,s=59,o=5)-15*crk-5*smooth(.85,1,r2)
        q=mix(c(104,100,95)+Z[...,None],c(54,53,54),smooth(-.35,.35,a+.5*st)); q=mix(q,c(98,84,66),smooth(.08,.5,.5*step+.7*N(6,s=68,o=5))*.5); q=mix(q,c(15,15,17),np.clip(crk+smooth(.16,.5,N(4,s=69,o=6))*.7,0,1)*.62); q=q*(1+.34*f)[...,None]*(1+.45*fac)[...,None]; wet=smooth(.10,.45,N(3,s=70,o=6)-.2*a)
        save(OUT,n,q*(1-.30*wet)[...,None],h,np.clip(.88-.34*wet+.10*f,.2,1),0,str_=.55)
    if n=='rubber':
        a=N(5,s=71,o=5);f=N(200,s=72,o=3); d=smooth(.0,.45,a); q=mix(c(26,26,27)+Z[...,None],c(66,60,53),d*.65)*(1+.2*f)[...,None]; save(OUT,n,q,1.8*f+2*a,np.clip(.58+.25*d+.1*f,0,1),0)
    if n=='decal': decal(OUT)
CELL={}
def decal(OUT):
    B='/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'; F=lambda z,b='-Bold':ImageFont.truetype(B%b,z)
    I=Image.new('RGB',(S,S),(60,60,58)); D=ImageDraw.Draw(I); R=Image.new('L',(S,S),150); RD=ImageDraw.Draw(R); H=Image.new('L',(S,S),128); HD=ImageDraw.Draw(H); M=Image.new('L',(S,S),0); MD=ImageDraw.Draw(M)
    def gauge(x,y,z,lab,mx,step,red=None,arc=(135,405),fmt='%g'):
        D.rectangle([x,y,x+z,y+z],fill=(24,24,24)); D.ellipse([x+4,y+4,x+z-4,y+z-4],fill=(214,206,178)); cx=x+z/2;cy=y+z/2;r=z/2-16; HD.ellipse([x+4,y+4,x+z-4,y+z-4],fill=120)
        if red: D.arc([cx-r,cy-r,cx+r,cy+r],arc[0]+(arc[1]-arc[0])*red,arc[1],fill=(150,24,18),width=int(z*.03))
        n=int(round(mx/step))*5
        for i in range(n+1):
            a=np.radians(arc[0]+(arc[1]-arc[0])*i/n); l=.80 if i%5==0 else .88; D.line([cx+np.cos(a)*r*l,cy+np.sin(a)*r*l,cx+np.cos(a)*r*.97,cy+np.sin(a)*r*.97],fill=(20,20,20),width=max(2,int(z*(.012 if i%5==0 else .006))))
            if i%5==0: D.text((cx+np.cos(a)*r*.62,cy+np.sin(a)*r*.62),fmt%(i/5*step),font=F(int(z*.068)),fill=(20,20,20),anchor='mm')
        D.text((cx,cy+z*.20),lab,font=F(int(z*.085)),fill=(20,20,20),anchor='mm'); D.text((cx,cy+z*.33),'ГОСТ 2405-72',font=F(int(z*.034),''),fill=(50,50,50),anchor='mm'); RD.rectangle([x,y,x+z,y+z],fill=70)
    def pl(x,y,w,h,bg,fg,lines,bd=None):
        D.rectangle([x,y,x+w,y+h],fill=bg); D.rectangle([x+8,y+8,x+w-9,y+h-9],outline=bd or fg,width=5); HD.rectangle([x+8,y+8,x+w-9,y+h-9],outline=165,width=5)
        n=len(lines); hh=(h-40)/sum(z for _,z in lines); yy=y+20
        for t,z in lines:
            f=F(int(hh*z*.80)); 
            while D.textlength(t,font=f)>w-56: f=F(f.size-1)
            D.text((x+w/2,yy+hh*z/2),t,font=f,fill=fg,anchor='mm'); HD.text((x+w/2,yy+hh*z/2),t,font=f,fill=160,anchor='mm'); yy+=hh*z
        for px in (x+20,x+w-21):
            for py in (y+20,y+h-21): D.ellipse([px-7,py-7,px+7,py+7],fill=(70,64,58)); HD.ellipse([px-7,py-7,px+7,py+7],fill=190)
        RD.rectangle([x,y,x+w,y+h],fill=95)
    gauge(0,0,512,'МПа',2.5,.5,.8); gauge(512,0,512,'А',300,100,.85,(200,340)); gauge(1024,0,512,'В',600,200,.9,(200,340)); gauge(1536,0,512,'мР/ч',50,10,.6,(205,335))
    yl=(196,152,30); wh=(196,190,172); bk=(22,22,22); rd=(140,26,20); gr=(38,58,48)
    pl(0,512,768,256,yl,bk,[('ВЫСОКОЕ НАПРЯЖЕНИЕ',1.2),('ОПАСНО ДЛЯ ЖИЗНИ',1)]); pl(768,512,640,256,wh,rd,[('НЕ ВКЛЮЧАТЬ!',1.2),('РАБОТАЮТ ЛЮДИ',1)]); pl(1408,512,640,256,(30,44,70),wh,[('СТВОЛ № 4',1.1),('ГОРИЗОНТ −620 м',1)])
    pl(0,768,512,256,(120,116,104),bk,[('ДИЗЕЛЬ-ГЕНЕРАТОР',1),('30 кВт  400 В  50 Гц',.9),('1500 об/мин',.8),('ЗАВ. № 0417   1974',.8)]); pl(512,768,512,256,(120,116,104),bk,[('НАСОС ВОДООТЛИВА',1),('Q 60 м³/ч   H 120 м',.9),('15 кВт   1978',.8)]); pl(1024,768,512,256,gr,wh,[('ЩИТ СИЛОВОЙ',1.1),('ЩС-3   380 В',1)]); pl(1536,768,512,256,rd,wh,[('ВЗРЫВООПАСНО',1.2),('НЕ КУРИТЬ',1)])
    # hazard stripes
    D.rectangle([0,1024,1024,1152],fill=yl); [D.polygon([(x,1152),(x+64,1152),(x+192,1024),(x+128,1024)],fill=bk) for x in range(-192,1024,128)]; RD.rectangle([0,1024,1024,1152],fill=120)
    pl(1024,1024,256,128,bk,wh,[('ПУСК',1)]); pl(1280,1024,256,128,rd,wh,[('СТОП',1)]); pl(1536,1024,512,128,(120,116,104),bk,[('ГРУЗ НЕ БОЛЕЕ 1500 кг',1)])
    # oscilloscope screen
    x,y=0,1152; D.rectangle([x,y,x+511,y+447],fill=(16,34,24)); RD.rectangle([x,y,x+511,y+447],fill=25)
    for i in range(1,10): D.line([x+i*51,y,x+i*51,y+447],fill=(34,64,46),width=2)
    for i in range(1,8): D.line([x,y+i*56,x+511,y+i*56],fill=(34,64,46),width=2)
    t=np.linspace(0,1,511); s=y+224-90*np.sin(t*24)*np.exp(-((t-.5)/.22)**2)-10*np.sin(t*130); D.line([(x+i,float(v)) for i,v in enumerate(s)],fill=(120,240,150),width=5)
    # speaker grille
    x=512; D.rectangle([x,y,x+447,y+447],fill=(58,54,46)); 
    for i in range(16):
        for j in range(16):
            if (i-7.5)**2+(j-7.5)**2<62: q=(x+16+i*28,y+16+j*28); D.ellipse([q[0]-9,q[1]-9,q[0]+9,q[1]+9],fill=(8,8,8)); HD.ellipse([q[0]-9,q[1]-9,q[0]+9,q[1]+9],fill=40)
    # telephone dial
    x=960; z=448; cx,cy=x+224,y+224; D.rectangle([x,y,x+447,y+447],fill=(20,20,20)); D.ellipse([x+10,y+10,x+437,y+437],fill=(40,40,40)); D.ellipse([cx-90,cy-90,cx+90,cy+90],fill=(196,190,172)); D.text((cx,cy),'ШАХТА\n№ 4',font=F(38),fill=bk,anchor='mm',align='center')
    for i in range(10): a=np.radians(-60-i*28); px,py=cx+np.cos(a)*160,cy+np.sin(a)*160; D.ellipse([px-34,py-34,px+34,py+34],fill=(196,190,172)); D.text((px,py),str((i+1)%10),font=F(40),fill=bk,anchor='mm'); HD.ellipse([px-34,py-34,px+34,py+34],fill=70)
    # radiometer / console panel lettering
    pl(1408,1152,640,448,(74,82,72),wh,[('РАДИОМЕТР',1.2),('ПОДДИАПАЗОН',.8),('200   5000   500   50   5   0,5',.7),('ВКЛ.     КОНТР.     СБРОС',.7),('1976',.6)])
    pl(0,1600,768,192,gr,wh,[('СИГНАЛ     СПУСК     ПОДЪЁМ',1),('СТОП     АВАРИЯ',1)]); pl(768,1600,512,192,(120,116,104),bk,[('ГАЗОАНАЛИЗАТОР',1),('CH₄   CO   O₂',1)]); pl(1280,1600,768,192,yl,bk,[('БЕРЕГИСЬ ВАГОНЕТКИ',1)])
    pl(0,1792,512,256,(150,120,78),bk,[('АММОНИТ № 6',1.2),('ОСТОРОЖНО!',1),('24 кг   1979',.8)],bd=(80,50,30)); pl(512,1792,512,256,wh,bk,[('ОСЦИЛЛОГРАФ',1.1),('УСИЛЕНИЕ  РАЗВЁРТКА',.7),('ЯРКОСТЬ  ФОКУС',.7)]); pl(1024,1792,512,256,wh,rd,[('АВАРИЙНЫЙ ВЫХОД',1),('———►',1)]); pl(1536,1792,512,256,gr,wh,[('КЛЕТЬ',1.2),('ПАССАЖИРОВ 6 ЧЕЛ.',.8)])
    a=np.asarray(I).astype(float)/255; r_,ra,rb,rf=rust_cols(81); g=N(9,s=84,o=6); q=mix(a,c(60,50,40),smooth(-.05,.5,g)*.45); ch=smooth(.56,.585,ra*.6+rb*.6+rf*.2); q=mix(q,r_,ch); sc=smooth(.66,.70,N(3,170,s=85,o=2,wy=.08*N(2,s=86,o=2))+.2); q=mix(q,c(150,142,126),sc*.4)
    save(OUT,'decal',q,(np.asarray(H).astype(np.float32)-128)*.05-3*ch,np.clip(np.asarray(R)/255.+.25*smooth(-.05,.5,g)+.35*ch,0,1),0*ch,ao=np.ones((S,S)))
if __name__=='__main__':
    for n in sys.argv[2:]: tile(sys.argv[1],n); print(n)
