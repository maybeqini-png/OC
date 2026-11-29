"""Measure S01 composition numbers on the plate camera for the checklist (pose A and B). Writes checks/composition.json."""
import json, sys, os, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); from plate import project, P, Wp, Hp
S = P['street']; out = {}
for s in ('A_open', 'B'):
    pts = {k: np.array(v) for k, v in json.load(open(f'layers/{s}/points.json')).items()}
    allc = np.concatenate([pts[k] for k in ('body', 'hair', 'loops', 'head', 'face', 'shoes', 'hand', 'headset')])
    cp, _ = project(allc); up_, _ = project(np.concatenate([pts['U_BACK'], pts['U_FRONT']])); lp, _ = project(pts['loops'])
    fp, _ = project(np.concatenate([pts['face'], pts['eyes']])); sp, _ = project(pts['shaft'])
    wall_top = project(np.array([[x, S['wall_front_Y'], S['wall_h']] for x in np.linspace(0, 3, 7)]))[0]
    posts = {X: float(project([X, S['wall_front_Y'], 0.34])[0][0, 0]) for X in S['post_X'][:3]}
    hA = P['houses'][0]; wins = []
    for x0, x1, z0, z1 in hA['windows']:
        q = project(np.array([[x0, hA['y0'], z1], [x1, hA['y0'], z1], [x0, hA['y0'], z0]]))[0]; wins.append(dict(x0=round(q[0, 0], 1), x1=round(q[1, 0], 1), top=round(q[0, 1], 1), bottom=round(q[2, 1], 1)))
    eave = project(np.array([[x, hA['y0'], hA['eave_z']] for x in (0.5, 2.5)]))[0]
    o = dict(figure_x_px1536=[round(cp[:, 0].min(), 1), round(cp[:, 0].max(), 1)], figure_top_row=round(cp[:, 1].min(), 1), sole_row=round(cp[:, 1].max(), 1),
             figure_height_pct_frame=round((cp[:, 1].max() - cp[:, 1].min()) / Hp * 100, 1),
             umbrella_top_row=round(up_[:, 1].min(), 1), headroom_umbrella_pct=round(up_[:, 1].min() / Hp * 100, 1),
             umbrella_x=[round(up_[:, 0].min(), 1), round(up_[:, 0].max(), 1)],
             loops_top_row=round(lp[:, 1].min(), 1), face_centre=[round(fp[:, 0].mean(), 1), round(fp[:, 1].mean(), 1)],
             face_x_pct=round(fp[:, 0].mean() / Wp * 100, 1), space_right_of_face_pct=round((Wp - fp[:, 0].max()) / Wp * 100, 1),
             shaft_x=[round(sp[:, 0].min(), 1), round(sp[:, 0].max(), 1)], horizon_row=440.0, horizon_pct=round(440 / Hp * 100, 1),
             wall_top_row_at_her=round(float(np.interp(fp[:, 0].mean(), wall_top[:, 0], wall_top[:, 1])), 1), post_x=posts, house_A_windows=wins,
             eave_row=[round(v, 1) for v in eave[:, 1]])
    # tangents: features within 4 px (1536 grid) of a silhouette landmark
    t = []
    for name, val in (('loops top vs window top', min(abs(o['loops_top_row'] - w['top']) for w in wins)),
                      ('umbrella top vs eave line', min(abs(o['umbrella_top_row'] - e) for e in o['eave_row'])),
                      ('shaft vs nearest post', min(abs(np.mean(o['shaft_x']) - x) for x in posts.values())),
                      ('figure edge vs nearest post', min(min(abs(o['figure_x_px1536'][0] - x), abs(o['figure_x_px1536'][1] - x)) for x in posts.values())),
                      ('shaft vs window edges', min(min(abs(np.mean(o['shaft_x']) - w['x0']), abs(np.mean(o['shaft_x']) - w['x1'])) for w in wins)),
                      ('umbrella rim ends vs window edges', min(min(abs(o['umbrella_x'][i] - w[k]) for i in (0, 1) for k in ('x0', 'x1')) for w in wins))):
        t.append(dict(pair=name, distance_px1536=round(float(val), 1), tangent=bool(val < 4)))
    o['tangents'] = t; out[s] = o
json.dump(out, open('checks/composition.json', 'w'), indent=1, ensure_ascii=False); print(json.dumps(out['A_open'], ensure_ascii=False)); print(out['B']['tangents'])
