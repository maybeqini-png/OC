"""Writes tools/params.json from the plate solve + stated assumptions."""
import json, sys, numpy as np
sys.path.insert(0, 'tools'); from plate_solve import setup, CX, YH
F = 1600.0; HC = 1.05; phi, Fv, Rv = setup(F)
def ray(u, v):
    xc = (u - CX) / F; yc = (v - YH) / F
    return np.array([Fv[0] + xc * Rv[0], Fv[1] + xc * Rv[1], -yc])
def atY(u, v, Y): d = ray(u, v); t = Y / d[1]; p = t * d; p[2] += HC; return p
def X(u, v, Y): return float(atY(u, v, Y)[0])
def Z(u, v, Y): return float(atY(u, v, Y)[2])
YA, YB, YP = 18.5, 19.5, 17.3
P = {
 'solve': {'f_px': F, 'focal_mm_36': F * 36 / 1536, 'camera_height_above_road': HC, 'horizon_row': YH,
           'road_angle_to_image_plane_deg': float(np.degrees(phi)),
           'evidence': 'road VP fit (39 ground segments, median residual 0.09 deg); f from 4 tile joints (mean 90.0 deg); '
                       'height from 0.146 m edge line (std. 0.15 m) and 3-course block wall (0.62 m)'},
 'plate_camera': {'height': HC, 'yaw_deg': float(np.degrees(phi)), 'pitch_deg': 0.0, 'lens_mm': F * 36 / 1536, 'shift_y': (YH - 432) / 1536},
 'street': {'curb_h': 0.05, 'near_curb_face_Y': 4.94, 'white_line_Y': [5.458, 5.604], 'far_curb_face_Y': 11.69,
            'wall_front_Y': 12.35, 'wall_h': 0.62, 'post_h': 0.68,
            'post_X': [1.04, 3.68, 6.30, 8.44, 10.14, 12.70, 14.96], 'pole_XY': [13.66, 12.0], 'pole_h': 3.27},
 'houses': [
   {'name': 'house_A', 'x0': -9.0, 'x1': X(772, 250, YA), 'y0': YA, 'y1': YA + 8, 'eave_z': Z(600, 195, YA), 'ridge_z': Z(600, 100, YA),
    'windows': [[X(140, 350, YA), X(285, 350, YA), Z(200, 410, YA), Z(200, 297, YA)], [X(-60, 350, YA), X(75, 350, YA), Z(20, 410, YA), Z(20, 297, YA)],
                [X(652, 290, YA), X(740, 290, YA), Z(700, 325, YA), Z(700, 258, YA)]],
    'porch': [X(727, 330, YP), X(850, 330, YP), YP, Z(790, 318, YP)]},
   {'name': 'house_B', 'x0': X(780, 300, YB), 'x1': X(1418, 300, YB), 'y0': YB, 'y1': YB + 7, 'eave_z': Z(1100, 295, YB), 'ridge_z': Z(1100, 240, YB),
    'windows': [[X(900, 370, YB), X(990, 370, YB), Z(940, 402, YB), Z(940, 342, YB)], [X(1272, 378, YB), X(1350, 378, YB), Z(1310, 406, YB), Z(1310, 350, YB)]]},
 ],
 'far_buildings': [[24.0, 34.0, 23.0, 30.0, 0.0, 5.6], [-30.0, -12.0, 24.0, 32.0, 0.0, 6.0]],
 'trees': [
   {'name': 'tree_L', 'x': 0.86, 'y': 14.0, 'trunk_r': 0.26, 'trunk_top': 3.4,
    'branches': [[-0.6, 14.0, 4.2], [2.6, 14.0, 4.3], [0.9, 14.4, 5.0]],
    'canopy': [[-0.6, 14.0, 4.7, 1.6], [1.8, 14.0, 4.2, 1.7], [3.7, 14.1, 4.4, 1.3], [0.6, 13.9, 5.8, 1.5], [2.7, 14.2, 5.6, 1.3], [-2.2, 14.0, 5.6, 1.4]]},
   {'name': 'tree_R', 'x': 13.34, 'y': 17.0, 'trunk_r': 0.17, 'trunk_top': 3.7,
    'branches': [[12.0, 17.0, 4.4], [14.8, 17.0, 4.5]],
    'canopy': [[11.6, 17.0, 4.3, 1.2], [13.4, 17.0, 4.9, 1.5], [15.5, 17.0, 4.4, 1.3], [13.1, 17.3, 5.7, 1.0]]},
 ],
 'hedges': [[-14.0, 6.6, 1.15], [8.2, 30.0, 1.2]],
 'fg_bush': [[0.05, 3.9, 0.2, 0.28], [0.38, 3.82, 0.12, 0.2], [-0.3, 3.95, 0.24, 0.3]],
 'light': {'sun_energy': 1.6, 'sun_angle_deg': 40, 'sun_tilt_deg': 42, 'sun_azimuth_deg': 63},
 'umbrella': {'rib_radius': 0.55, 'canopy_depth': 0.26, 'grip_to_apex': 0.78, 'scallop': 0.03, 'runner_drop': 0.2, 'canopy_alpha': 0.28,
              'assume': 'vinyl umbrella, 60-65 cm ribs (open chord ~1.05 m), grip-to-top 0.78 m'},
 'character': {
   'height_m': 1.56, 'source': 'T04 turnaround (uploaded 2026-11-26): 873 px skull-to-sole = 156 cm; head 25 cm (6.2 heads); eyes 1.39 m; hair loops to ~1.68 m',
   'feet_XY': [1.64, 5.24], 'facing_yaw_deg': 5.0,
   'pose_euler_deg': {'spine': [0, 3, 0], 'chest': [0, 4, 0], 'neck': [-2, 8, 0], 'head': [-4, 18, 0],
                      'upper_arm.L': [0, 0, 4], 'forearm.L': [-10, 0, 0], 'thigh.L': [0, 0, 1], 'thigh.R': [0, 0, -1]},
   'grip_local': [-0.20, -0.17, 1.16], 'apex_local': [-0.13, 0.03, 1.94], 'umbrella_roll_deg': 22.5,
   'elbow_pole_local': [-0.45, 0.25, 0.95], 'pole_angle_deg': 0},
 'shot_cameras': {}
}
json.dump(P, open('tools/params.json', 'w'), indent=1)
print(json.dumps({k: P[k] for k in ('plate_camera',)}, indent=1)); print('houses', [(h['name'], round(h['x0'],2), round(h['x1'],2), round(h['eave_z'],2), round(h['ridge_z'],2)) for h in P['houses']])
