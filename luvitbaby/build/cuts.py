import sys, numpy as np, subprocess
f=sys.argv[1]; off=float(sys.argv[2]) if len(sys.argv)>2 else 0
w,h=160,90
p=subprocess.run(['ffmpeg','-v','error','-i',f,'-vf',f'scale={w}:{h}','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True)
a=np.frombuffer(p.stdout,np.uint8).reshape(-1,h,w,3).astype(np.float32)
d=np.abs(np.diff(a,axis=0)).mean(axis=(1,2,3))
fps=30
out=[]
for i,v in enumerate(d):
    if v>18: out.append(f'{(i+1)/fps-off:.2f}({v:.0f})')
print(len(a),'frames; big changes:',' '.join(out))
# motion profile: mean diff per 0.5s
print('mean diff per second:',' '.join(f'{d[i*30:(i+1)*30].mean():.1f}' for i in range(len(d)//30+1)))
np.save(f+'.diff.npy',d)
