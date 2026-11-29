"""Read Blender 5 multilayer EXR (multi-part) passes into numpy: rgba (H,W,4), object index (H,W), depth (H,W)."""
import OpenEXR, numpy as np
def read(path):
    f = OpenEXR.File(path, separate_channels=True); out = {}
    for p in f.parts:
        for k, v in p.channels.items(): out[k.split('.', 1)[1]] = np.asarray(v.pixels)
    return out
def passes(path):
    d = read(path)
    rgba = np.dstack([d['Combined.' + c] for c in 'RGBA']).astype(np.float32)
    return rgba, d.get('Object Index.X'), d.get('Depth.Z')
