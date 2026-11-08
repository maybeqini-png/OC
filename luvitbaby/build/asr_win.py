import numpy as np, soundfile as sf, sherpa_onnx, sys
M=sys.argv[1]
a,sr=sf.read('voc16.wav'); a=a.astype(np.float32)
wd=f"{M}/sherpa-onnx-whisper-small"
whisper=sherpa_onnx.OfflineRecognizer.from_whisper(encoder=f"{wd}/small-encoder.int8.onnx",decoder=f"{wd}/small-decoder.int8.onnx",tokens=f"{wd}/small-tokens.txt",language="ja",task="transcribe",num_threads=4)
rd=f"{M}/sherpa-onnx-zipformer-ja-reazonspeech-2024-08-01"
reazon=sherpa_onnx.OfflineRecognizer.from_transducer(encoder=f"{rd}/encoder-epoch-99-avg-1.int8.onnx",decoder=f"{rd}/decoder-epoch-99-avg-1.int8.onnx",joiner=f"{rd}/joiner-epoch-99-avg-1.int8.onnx",tokens=f"{rd}/tokens.txt",num_threads=4,sample_rate=16000,feature_dim=80,decoding_method="greedy_search")
def run(rec,x):
    st=rec.create_stream(); st.accept_waveform(sr,x); rec.decode_stream(st); return st.result
for t0 in np.arange(0,36,2.0):
    x=a[int(t0*sr):int((t0+4)*sr)]
    rw=run(whisper,x).text.strip(); rr=run(reazon,x)
    toks=' '.join(f'{tk}@{t0+ts:.2f}' for tk,ts in zip(rr.tokens,rr.timestamps))
    print(f'[{t0:4.1f}-{t0+4:4.1f}] W: {rw} || R: {rr.text}\n      {toks}')
