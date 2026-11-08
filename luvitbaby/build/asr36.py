import numpy as np, soundfile as sf, sherpa_onnx, json, sys
M=sys.argv[1]
a,sr=sf.read('voc16.wav'); a=a.astype(np.float32)
# energy envelope 10ms
hop=160; e=np.sqrt(np.convolve(a**2,np.ones(400)/400,'same'))[::hop]
db=20*np.log10(e+1e-6); thr=db.max()-38
act=db>thr
# segments with min gap 0.25s
segs=[];s=None;gap=0
for i,v in enumerate(act):
    if v and s is None: s=i
    if not v and s is not None:
        gap+=1
        if gap>25: segs.append((s,i-gap));s=None;gap=0
    elif v: gap=0
if s is not None: segs.append((s,len(act)))
segs=[(x*hop/sr,y*hop/sr) for x,y in segs if (y-x)*hop/sr>0.15]
wd=f"{M}/sherpa-onnx-whisper-small"
whisper=sherpa_onnx.OfflineRecognizer.from_whisper(encoder=f"{wd}/small-encoder.int8.onnx",decoder=f"{wd}/small-decoder.int8.onnx",tokens=f"{wd}/small-tokens.txt",language="ja",task="transcribe",num_threads=4)
rd=f"{M}/sherpa-onnx-zipformer-ja-reazonspeech-2024-08-01"
reazon=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=f"{rd}/encoder-epoch-99-avg-1.int8.onnx",decoder=f"{rd}/decoder-epoch-99-avg-1.int8.onnx",joiner=f"{rd}/joiner-epoch-99-avg-1.int8.onnx",tokens=f"{rd}/tokens.txt",num_threads=4,sample_rate=16000,feature_dim=80,decoding_method="greedy_search")
out=[]
for (t0,t1) in segs:
    x=a[int(max(0,t0-0.1)*sr):int((t1+0.15)*sr)]
    r={}
    for name,rec in [('whisper',whisper),('reazon',reazon)]:
        st=rec.create_stream(); st.accept_waveform(sr,x); rec.decode_stream(st)
        r[name]=st.result.text.strip()
        if name=='reazon':
            r['tok']=[(tk, round(max(0,t0-0.1)+ts,2)) for tk,ts in zip(st.result.tokens, st.result.timestamps)]
    print(f'{t0:6.2f}-{t1:6.2f} | W: {r["whisper"]} | R: {r["reazon"]}')
    out.append(dict(t0=t0,t1=t1,**r))
json.dump(out,open('asr.json','w'),ensure_ascii=False,indent=1)
