import numpy as np, sys, json
sys.path.insert(0,'tools'); from plate_solve import ground, setup, CX, YH
F=1600.0; Hc=1.05
phi,Fv,Rv=setup(F)
d=Rv*np.cos(phi)+Fv*np.sin(phi); n=np.array([-d[1],d[0]])
def W(u,v,z=0.0):
    """image point on a horizontal plane at height z -> road frame (X along road, Y across, away from cam)"""
    p=ground(u,v,F,Hc-z); return np.array([p@d, p@n])
def height(u,vb,vt,zb=0.0):  # vertical object standing at (u,vb) on plane z=zb
    return (Hc-zb)*(vb-vt)/(vb-YH)
res={}
# white line centre (from measured rows)
rows=np.load('01_plate_analysis/wl_rows.npy')
wl=[W(x,(t+b)/2) for x,t,b in rows]; wlw=[W(x,t)[1]-W(x,b)[1] for x,t,b in rows]
res['white_line_centre_Y']=float(np.median([p[1] for p in wl])); res['white_line_width']=float(np.median(wlw))
nc=[W(x,v) for x,v in [(300,772),(700,737),(1100,701),(1450,669)]]
res['near_curb_lip_Y']=[round(float(p[1]),3) for p in nc]
fc=[W(x,v) for x,v in [(200,591.5),(400,583.5),(600,575.5),(800,567.5),(1000,559.5),(1200,551.5),(1400,543.5)]]
res['far_curb_edge_Y']=[round(float(p[1]),3) for p in fc]
posts=[(136,578,483),(496,566.7,479),(791,556,477),(993,548,475.7),(1141,543,474.7),(1336,536,472.7),(1495,531,471.7)]
pw=[]
for u,vb,vt in posts:
    p=W(u,vb,0.05); pw.append((round(float(p[0]),2),round(float(p[1]),2),round(height(u,vb,vt,0.05),3)))
res['posts_X_Y_height(on 5cm sidewalk)']=pw
xs=[p[0] for p in pw]; res['post_spacing']=[round(b-a,2) for a,b in zip(xs,xs[1:])]
pole=W(1470,538,0.05); res['pole_XY']=[round(float(v),2) for v in pole]; res['pole_height']=round(height(1470,538,218,0.05),2)
res['camera_height']=Hc; res['f_px']=F; res['focal_mm_36mm_sensor']=F*36/1536; res['road_angle_to_image_plane_deg']=float(np.degrees(phi))
# frame bottom centre ground distance and bottom corners
res['bottom_left_ground']=[round(float(v),2) for v in W(0,863)]; res['bottom_right_ground']=[round(float(v),2) for v in W(1535,863)]
res['bottom_centre_ground']=[round(float(v),2) for v in W(768,863)]
print(json.dumps(res,indent=1))
