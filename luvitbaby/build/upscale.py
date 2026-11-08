"""Real-ESRGAN (ncnn, CPU) tiled upscaler. usage: upscale.py in.png out.png [model] [scale]"""
import sys, numpy as np, ncnn, time
from PIL import Image
MD='../models/esr/models'
def upscale(im, model='realesrgan-x4plus-anime', scale=4, tile=192, pad=12):
    net=ncnn.Net(); net.opt.use_vulkan_compute=False; net.opt.num_threads=4
    net.load_param(f'{MD}/{model}.param'); net.load_model(f'{MD}/{model}.bin')
    rgb=np.asarray(im.convert('RGB')).astype(np.float32)/255.
    alpha=np.asarray(im.getchannel('A')) if im.mode=='RGBA' else None
    H,W,_=rgb.shape; out=np.zeros((H*scale,W*scale,3),np.float32)
    for y in range(0,H,tile):
        for x in range(0,W,tile):
            y0,x0=max(0,y-pad),max(0,x-pad); y1,x1=min(H,y+tile+pad),min(W,x+tile+pad)
            t=np.ascontiguousarray(rgb[y0:y1,x0:x1].transpose(2,0,1))
            ex=net.create_extractor(); ex.input('data',ncnn.Mat(t)); _,o=ex.extract('output')
            o=np.array(o).transpose(1,2,0)
            oy,ox=(y-y0)*scale,(x-x0)*scale; th,tw=min(tile,H-y)*scale,min(tile,W-x)*scale
            out[y*scale:y*scale+th,x*scale:x*scale+tw]=o[oy:oy+th,ox:ox+tw]
    res=Image.fromarray((np.clip(out,0,1)*255+0.5).astype(np.uint8))
    if alpha is not None:
        res.putalpha(Image.fromarray(alpha).resize(res.size,Image.LANCZOS))
    return res
if __name__=='__main__':
    t=time.time(); im=Image.open(sys.argv[1]); m=sys.argv[3] if len(sys.argv)>3 else 'realesrgan-x4plus-anime'; sc=int(sys.argv[4]) if len(sys.argv)>4 else 4
    r=upscale(im,m,sc); r.save(sys.argv[2]); print(sys.argv[2],r.size,f'{time.time()-t:.1f}s')
