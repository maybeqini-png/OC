import numpy as np, cv2, sys
sys.path.insert(0,'tools'); from plate_solve import ground, setup, CX, YH
F=1600.0
im=cv2.imread('01_plate_analysis/approved_rain_street_bg.png'); g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype(np.float32)
gs=cv2.GaussianBlur(g,(1,7),0)
rows=[]
for x in range(240,1520,40):
    col=gs[560:820,x]; pk=np.argmax(col[60:]) +60   # white line peak below y=620
    p=col[pk]; base=np.median(col[max(0,pk-25):pk-8])
    half=base+(p-base)/2
    t=pk
    while col[t]>half: t-=1
    b=pk
    while col[b]>half: b+=1
    top=560+t+0.5; bot=560+b-0.5
    rows.append((x,top,bot))
ws=[]; cs=[]
for x,t,b in rows:
    p=ground(x,t,F,1.0); q=ground(x,b,F,1.0)
    phi,Fv,Rv=setup(F); n=np.array([-np.sin(phi)*0,1])  # world Y = across-road in camera-centred frame?
    ws.append((x,b-t))
# transform to road frame: road dir d=(1,0) by construction? check
phi,Fv,Rv=setup(F)
def road_frame(p):   # camera at origin; road direction expressed in this ground frame
    d=Rv*np.cos(phi)+Fv*np.sin(phi)      # unit road direction (cos phi along R, sin phi along F)
    n=np.array([-d[1],d[0]])             # left normal = away from camera
    return np.array([p@d, p@n])
out=[]
for x,t,b in rows:
    a=road_frame(ground(x,t,F,1.0)); c=road_frame(ground(x,b,F,1.0))
    out.append((x, a[1]-c[1], (a[1]+c[1])/2, a[0]))
out=np.array(out)
print('d(across) of white line width per unit h: median',np.median(out[:,1]).round(4),' spread',out[:,1].min().round(4),out[:,1].max().round(4))
print('white line centre across-road offset per unit h: median',np.median(out[:,2]).round(4),' std',out[:,2].std().round(4))
h=0.15/np.median(out[:,1]); print('=> camera height h for a 0.15 m line =',round(h,3),'m ; for 0.20 m line =',round(0.20/np.median(out[:,1]),3))
np.save('01_plate_analysis/wl_rows.npy',np.array(rows))
