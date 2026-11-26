"""Camera solve for the approved rain-street plate (1536x864).
Pitch 0 (verticals are vertical), horizon row from the road vanishing point fit,
f from the tile-joint second vanishing point, height from the 0.15 m edge-line width."""
import numpy as np, json, sys
W,H=1536,864; CX=768.0; YH=440.0; UVP=4000.0   # fitted road VP (ground lines) ~ (4000,443)
def setup(f):
    phi=np.arctan2(f, UVP-CX)          # angle between road and image plane
    F=np.array([np.sin(phi),np.cos(phi)]); R=np.array([np.cos(phi),-np.sin(phi)])
    return phi,F,R
def ground(u,v,f,h,cam=(0.0,0.0)):
    phi,F,R=setup(f); xc=(u-CX)/f; yc=(v-YH)/f; s=h/yc
    p=np.array(cam)+s*F+xc*s*R; return p
def solve(f):
    # tile joints perpendicular to the road (two painted segments)
    segs=[((703.1,802.0),(826.7,862.3)),((1264.5,820.3),(1401.9,861.7)),((592,751),(854,863)),((1085,763),(1400,863))]
    ang=[]
    for a,b in segs:
        p=ground(*a,f,1.0); q=ground(*b,f,1.0); d=q-p
        ang.append(np.degrees(np.arctan2(d[1],d[0])))
    return ang
if __name__=='__main__':
    for f in [1400,1500,1550,1600,1650,1700,1800]:
        a=solve(f); print(f, 'tile-joint angles vs road (want 90):',[round(x,1) for x in a], 'mean',round(np.mean(np.abs(a)),1))
