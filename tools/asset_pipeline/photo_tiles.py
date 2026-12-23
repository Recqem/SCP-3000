"""Photo-based versions of the shared mine tiles. usage: OUT SRC names...   SRC holds Poly Haven (CC0) maps name_{diff,nor,rough,ao,disp}.jpg"""
import sys,numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
import tiles as T
from tiles import S,N,mix,smooth,c,save,_blur
OUT,SRC=sys.argv[1:3]
def ld(n,m,g=False):
    a=np.asarray(Image.open(f'{SRC}/{n}_{m}.jpg').convert('L' if g else 'RGB').resize((S,S),Image.LANCZOS)).astype(np.float32)/255; return a
L=lambda a:a@np.array([.3,.59,.11],np.float32)
flat=lambda a,s=260:a/np.maximum(np.stack([gaussian_filter(a[...,i],s,mode='wrap') for i in range(3)],-1),.02)*a.mean((0,1))      # removes large-scale lighting so tiling does not show
def nh(n):   # normal map -> height by Fourier integration (texels)
    q=ld(n,'nor')*2-1; z=np.maximum(q[...,2],.2); gx=-q[...,0]/z; gy=q[...,1]/z; f=np.fft.fftfreq(S)*2*np.pi; u,v=np.meshgrid(f,f); d=u*u+v*v; d[0,0]=1; H=(-1j*u*np.fft.fft2(gx)-1j*v*np.fft.fft2(gy))/d; H[0,0]=0; return np.real(np.fft.ifft2(H)).astype(np.float32)
hp=lambda h,s:h-gaussian_filter(h,s,mode='wrap')
def rustphoto():
    a=flat(ld('rust_coarse_01','diff')); b=flat(ld('rusty_metal_04','diff')); r=smooth(.02,.16,b[...,0]-b[...,2]); m=(b*r[...,None]).sum((0,1))/r.sum(); d=mix(m+0*b,b,r); t=smooth(-.15,.2,N(6,s=901,o=5)); q=mix(a*.72,d*1.05,t); q=q*(1+.22*N(4,s=902,o=5))[...,None]; g=L(q)[...,None]; return g+(q-g)*.80
def go(n):
    if n=='rust':
        q=rustphoto(); h=hp(nh('rusty_metal_04'),30)*1.1+hp(nh('rust_coarse_01'),30)+2.5*N(24,s=903,o=5); save(OUT,n,np.clip(q,0,1),h,np.clip(.55+.4*ld('rust_coarse_01','rough',1)+.1*N(60,s=904,o=3),0,1),.08+0*h)
    if n=='wood':
        q=flat(ld('rough_wood','diff'),200); g=L(q)[...,None]; q=(g+(q-g)*1.0)*np.array([.86,.74,.60]); q=q*(1+.35*N(3,2,s=911,o=5))[...,None]; q=mix(q,c(30,34,24),smooth(.12,.45,N(5,s=58,o=5))*.45); q=mix(q,c(20,19,19),smooth(.15,.5,N(4,s=59,o=5))*.45); save(OUT,n,np.clip(.91*q,0,1),hp(nh('rough_wood'),60),np.clip(ld('rough_wood','rough',1)*.95+.03,0,1),0,ao=ld('rough_wood','ao',1))
    if n=='rock':
        a=flat(ld('rock_face_03','diff'),300); b=flat(ld('rock_boulder_dry','diff'),300); t=smooth(-.2,.25,N(3,s=921,o=6)); q=mix(a*1.05,b*.62,t); g=L(q)[...,None]; q=(g+(q-g)*.34)*np.array([.80,.80,.82]); q=q*(1+.4*N(2,5,s=922,o=6))[...,None]; wet=smooth(.08,.42,N(3,s=70,o=6)); h=mix(hp(nh('rock_face_03'),110)[...,None],hp(nh('rock_boulder_dry'),110)[...,None],t)[...,0]*1.25
        ro=mix(ld('rock_face_03','rough',1)[...,None],ld('rock_boulder_dry','rough',1)[...,None],t)[...,0]; save(OUT,n,np.clip(.84*q*(1-.30*wet)[...,None],0,1),h,np.clip(ro-.36*wet,.2,1),0)
    if n=='paint':
        b=flat(ld('rusty_metal_04','diff')); rs=smooth(.05,.17,b[...,0]-b[...,2]); pat=.62*N(3,s=31,o=6)+.5*N(14,s=32,o=5); ch=smooth(.66,.80,rs*.55+pat+.05); edge=np.clip(gaussian_filter(ch,5,mode='wrap')*2,0,1)*(1-ch)
        p=flat(ld('green_metal_rust','diff')); l=L(p); l=l/l.mean(); sc=smooth(1.10,1.5,l); q=(np.clip(l,.55,1.35)*.72)[...,None]*c(255,254,246); q=q*(1+.14*N(3,s=931,o=5))[...,None]; q=mix(q,c(138,134,122),smooth(-.05,.45,N(7,s=40,o=5))*.5); st=smooth(.10,.5,N(90,3,s=39,o=4)+.8*_blur(ch.astype(np.float32),40)); q=mix(q,c(112,66,38),st*.45); q=mix(q,c(112,66,42),edge*.6); q=mix(q,rustphoto(),ch)
        h=hp(nh('green_metal_rust'),40)+5*(1-ch)+ch*hp(nh('rusty_metal_04'),20); save(OUT,n,np.clip(q,0,1),h,np.clip(.42+.25*(ld('green_metal_rust','rough',1)-.5)+.40*ch+.12*st,0,1),ch*.10+sc*.1)
if __name__=='__main__':
    for n in sys.argv[3:]: go(n); print(n,flush=True)
