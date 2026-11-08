import numpy as np, cv2, sys
sys.path.insert(0,'../build')
import upscale
from PIL import Image
F='../art/final'
A='../art'
def cutout(rgb):
    """white background -> alpha via border flood fill on near-white, feathered"""
    a=rgb.astype(np.int16); white=((a.min(2)>238)&(np.abs(a[...,0]-a[...,2])<14)).astype(np.uint8)
    n,lab=cv2.connectedComponents(white)
    border=set(np.unique(np.r_[lab[0],lab[-1],lab[:,0],lab[:,-1]]))-{0}
    bg=np.isin(lab,list(border)).astype(np.float32)
    bg=cv2.erode(bg,np.ones((2,2),np.uint8)); alpha=1-cv2.GaussianBlur(bg,(0,0),1.0)
    return np.dstack([rgb,(alpha*255).astype(np.uint8)])
# p_shh hue fix (cyan stripes / greenish sweater -> navy/cornflower)
d=np.asarray(Image.open(f'{F}/pose_shh_1x.png').convert('RGB'))
h=cv2.cvtColor(d,cv2.COLOR_RGB2HSV_FULL).astype(np.float32)
m=(h[...,0]>95)&(h[...,0]<152)&(h[...,1]>35)
h[...,0]=np.where(m,h[...,0]+(158-h[...,0])*0.85,h[...,0])
d=cv2.cvtColor(h.astype(np.uint8),cv2.COLOR_HSV2RGB_FULL)
Image.fromarray(d[300:1216,120:832]).save(f'{F}/pose_shh_crop_1x.png')   # below the headphone shell
for n in ['peek','hug','flustered','shh_crop']:
    rgb=np.asarray(Image.open(f'{F}/pose_{n}_1x.png').convert('RGB'))
    up=np.asarray(upscale.upscale(Image.fromarray(rgb),'realesr-animevideov3-x2',2))
    rgba=cutout(up) if n!='shh_crop' else np.dstack([up,np.full(up.shape[:2],255,np.uint8)])
    Image.fromarray(rgba,'RGBA').save(f'{F}/pose_{n}.png'); print(n,rgba.shape)
# wide panel (separate illustration in v14 at 28.25) -> x4
w=Image.open(f'{A}/src/hero_wide_dw.png').convert('RGB')
W4=upscale.upscale(w,'realesr-animevideov3-x4',4); W4.save(f'{F}/hero_wide.png'); print('wide',W4.size)
