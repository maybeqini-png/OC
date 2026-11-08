import numpy as np, cv2, sys
sys.path.insert(0,'../build')
from PIL import Image
G='../art/gen'
F='../art/final'
def flat(n):
    im=Image.open(f'{G}/{n}.png').convert('RGBA'); bg=Image.new('RGBA',im.size,(255,255,255,255)); bg.alpha_composite(im); return np.asarray(bg.convert('RGB')).copy()
hero=np.asarray(Image.open(f'{F}/hero_plate.png').convert('RGB'))
def hsv(a): return cv2.cvtColor(a,cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
def hairmask(a):
    h=hsv(a); return (h[...,0]>140)&(h[...,0]<185)&(h[...,1]>85)&(h[...,2]<215)&(h[...,2]>78)
hh=hsv(hero)[hairmask(hero)]; HREF=np.median(hh,0); print('hero hair HSV median',HREF)
def match_hair(a):
    m=hairmask(a); h=hsv(a); med=np.median(h[m],0); print(' pose hair median',med)
    out=h.copy(); w=cv2.GaussianBlur(m.astype(np.float32),(0,0),1.2)
    out[...,0]=h[...,0]+(HREF[0]-med[0])*w
    out[...,1]=np.clip(h[...,1]*(1+(HREF[1]/med[1]-1)*w*0.5),0,255)
    out[...,2]=np.clip(h[...,2]*(1+(HREF[2]/med[2]-1)*w*0.45),0,255)
    out[...,0]%=256
    return cv2.cvtColor(out.astype(np.uint8),cv2.COLOR_HSV2RGB_FULL)
def inpaint(a,mask,r=5): return cv2.inpaint(a,mask,r,cv2.INPAINT_TELEA)
def ss_draw(a,fn,box,scale=4):
    """supersampled RGBA drawing over region box=(x0,y0,x1,y1)"""
    x0,y0,x1,y1=box; W,H=(x1-x0)*scale,(y1-y0)*scale
    from PIL import ImageDraw
    L=Image.new('RGBA',(W,H),(0,0,0,0)); fn(ImageDraw.Draw(L),scale)
    L=L.resize((x1-x0,y1-y0),Image.LANCZOS)
    reg=Image.fromarray(a[y0:y1,x0:x1]).convert('RGBA'); reg.alpha_composite(L); a[y0:y1,x0:x1]=np.asarray(reg.convert('RGB'))
BONE=(112,152,228); BLUSH=(246,170,180)
def bone(cx,cy,length,th,ang):
    def f(d,s):
        import math
        c=math.cos(math.radians(ang)); si=math.sin(math.radians(ang))
        L=length*s/2; T=th*s/2
        def P(u,v): return (cx*s+u*c-v*si, cy*s+u*si+v*c)
        d.polygon([P(-L,-T*0.55),P(L,-T*0.55),P(L,T*0.55),P(-L,T*0.55)],fill=BONE+(255,))
        for u in (-L,L):
            for v in (-T*0.55,T*0.55):
                x,y=P(u,v); r=T*0.62; d.ellipse([x-r,y-r,x+r,y+r],fill=BONE+(255,))
    return f
def draw_at(a,f,cx,cy,rad):
    x0,y0=int(cx-rad),int(cy-rad); x1,y1=int(cx+rad),int(cy+rad)
    def g(d,s,f=f,x0=x0,y0=y0):
        # shift drawing origin
        class D:
            def polygon(self,pts,**k): d.polygon([(x-x0*s,y-y0*s) for x,y in pts],**k)
            def ellipse(self,b,**k): d.ellipse([b[0]-x0*s,b[1]-y0*s,b[2]-x0*s,b[3]-y0*s],**k)
        f(D(),s)
    ss_draw(a,g,(x0,y0,x1,y1))
def blush(cx,cy,rx,ry):
    def f(d,s):
        d.ellipse([(cx-rx)*s,(cy-ry)*s,(cx+rx)*s,(cy+ry)*s],fill=BLUSH+(150,))
    return f
def dot(cx,cy,r,col=(70,70,82)):
    def f(d,s): d.ellipse([(cx-r)*s,(cy-r)*s,(cx+r)*s,(cy+r)*s],fill=col+(255,))
    return f
# ---------- t2_peek
a=flat('t2_peek')
m=np.zeros(a.shape[:2],np.uint8)
for (cx,cy) in [(310,718),(520,720)]: cv2.circle(m,(cx,cy),22,255,-1)
roi=a[700:840,180:660]; blue=((roi[...,2].astype(int)-roi[...,0])>25)
mm=np.zeros(a.shape[:2],np.uint8); mm[700:840,180:660]=blue.astype(np.uint8)*255
mm[700:740,280:550]=0   # keep only whisker zones from blue test (eyes handled above)
m|=cv2.dilate(mm,np.ones((5,5),np.uint8))
mouth=np.zeros_like(m); cv2.rectangle(mouth,(392,738),(426,756),255,-1)
dark=(a[...,0]<200)&(mouth>0); m|=cv2.dilate(dark.astype(np.uint8)*255,np.ones((3,3),np.uint8))
# hair pin through the clip
pin=np.zeros_like(m); cv2.rectangle(pin,(600,340),(626,356),255,-1); pinpx=(pin>0)&(np.abs(a[...,0].astype(int)-a[...,2])<60)&(a[...,0]>90)
a=inpaint(a,m,6); a=inpaint(a,cv2.dilate(pinpx.astype(np.uint8)*255,np.ones((3,3),np.uint8)),4)
for (cx,cy,ang) in [(310,720,-18),(520,722,18)]:
    draw_at(a,bone(cx,cy,64,24,ang),cx,cy,48)
for (cx,cy) in [(262,770),(568,772)]:
    def g(d,s,cx=cx,cy=cy): d.ellipse([ (cx-26-(cx-40))*s,(cy-12-(cy-40))*s,(cx+26-(cx-40))*s,(cy+12-(cy-40))*s],fill=BLUSH+(140,))
    ss_draw(a,g,(cx-40,cy-40,cx+40,cy+40))
def g(d,s): d.ellipse([(20-5)*s,(20-4)*s,(20+5)*s,(20+4)*s],fill=(72,72,86,255))
ss_draw(a,g,(409-20,742-20,409+20,742+20))
a=match_hair(a); Image.fromarray(a).save(f'{F}/pose_peek_1x.png')
# ---------- p_hug
b=flat('p_hug')
pink=(b[...,0].astype(int)>b[...,1]+28)&(b[...,0].astype(int)>b[...,2]+10)
reg=np.zeros(pink.shape,bool); reg[520:720,80:230]=True
pm=pink&reg
hb=hsv(b); tgt=hsv(np.uint8([[[160,200,242]]]))[0,0]
hb[pm,0]=tgt[0]; hb[pm,1]=np.clip(hb[pm,1]*0.9,0,255)
b=cv2.cvtColor(hb.astype(np.uint8),cv2.COLOR_HSV2RGB_FULL)
m=np.zeros(b.shape[:2],np.uint8); 
for (x0,y0,x1,y1) in [(272,652,342,702),(392,656,452,706),(350,694,396,724)]:
    sub=b[y0:y1,x0:x1]; dk=(sub.mean(2)<170); mm=np.zeros(b.shape[:2],np.uint8); mm[y0:y1,x0:x1]=dk.astype(np.uint8)*255; m|=cv2.dilate(mm,np.ones((5,5),np.uint8))
b=inpaint(b,m,6)
for (cx,cy,ang) in [(306,678,-15),(420,682,15)]: draw_at(b,bone(cx,cy,58,22,ang),cx,cy,44)
def g(d,s): d.ellipse([(20-5)*s,(20-4)*s,(20+5)*s,(20+4)*s],fill=(72,72,86,255))
ss_draw(b,g,(372-20,708-20,372+20,708+20))
# shift existing sky-blue bones toward hero bone colour
hb=hsv(b); bl=(hb[...,0]>130)&(hb[...,0]<165)&(hb[...,1]>70)&(hb[...,2]>170)
reg=np.zeros(bl.shape,bool); reg[560:1100,60:640]=True; bl&=reg
tb=hsv(np.uint8([[list(BONE)]]))[0,0]; hb[bl,0]=tb[0]; hb[bl,1]=np.clip(hb[bl,1]*1.1,0,255); hb[bl,2]=hb[bl,2]*0.92
b=cv2.cvtColor(hb.astype(np.uint8),cv2.COLOR_HSV2RGB_FULL)
b=match_hair(b); Image.fromarray(b).save(f'{F}/pose_hug_1x.png')
# ---------- p_flustered, p_shh
c=match_hair(flat('p_flustered')); Image.fromarray(c).save(f'{F}/pose_flustered_1x.png')
d=match_hair(flat('p_shh')); Image.fromarray(d).save(f'{F}/pose_shh_1x.png')
prev=Image.new('RGB',(416*5,608),'white'); prev.paste(Image.fromarray(hero[300:1500,900:1720]).resize((416,608)),(416*4,0))
for i,arr in enumerate([a,b,c,d]): prev.paste(Image.fromarray(arr).resize((416,608)),(416*i,0))
prev.save(f'{F}/poses_retouched.jpg',quality=90)
Image.fromarray(np.hstack([a[560:1000,150:690],b[560:1000,60:600]])).save(f'{F}/plush_retouched.jpg')
