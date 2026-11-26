"""Minimal fal.ai queue client for the PV (key frames, video, music).

Auth: the environment proxy injects the fal key for *.fal.run - this script never adds, prints or stores a key.
Local images are sent as base64 data URIs (the fal storage API on *.fal.ai rejects the injected key here).
Every call appends a record to <out_dir>/manifest.jsonl: endpoint, input (file paths instead of data),
request id, outputs, and the quoted price - for the AI-use disclosure and to keep spending auditable.

usage as a module:
    from tools.fal import run
    res = run("fal-ai/vidu/q4/image-to-video", {"image_url": "@art/x.jpg", "prompt": "...", "duration": 5},
              out="art/generated/lastsong/video/d2_vidu.mp4", quote_usd=0.42)
String values starting with "@" (also inside lists) are local files and are inlined as data URIs.
"""
import base64
import json
import mimetypes
import time
import urllib.error
import urllib.request
from pathlib import Path

QUEUE = "https://queue.fal.run/"
UA = {"User-Agent": "pv-tools/1.0", "Content-Type": "application/json"}


def _http(url, payload=None, timeout=120):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, headers=UA, method="POST" if data else "GET")
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            body = e.read()[:600].decode(errors="replace")
            if e.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(f"HTTP {e.code} {url}: {body}")
        except urllib.error.URLError:
            if attempt == 4:
                raise
            time.sleep(3 * (attempt + 1))


def _inline(v):
    if isinstance(v, str) and v.startswith("@"):
        p = Path(v[1:])
        mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()
    if isinstance(v, list):
        return [_inline(x) for x in v]
    if isinstance(v, dict):
        return {k: _inline(x) for k, x in v.items()}
    return v


def _urls(obj, found=None):
    """Collect media URLs from a result (video.url, images[].url, audio.url ...)."""
    found = [] if found is None else found
    if isinstance(obj, dict):
        if isinstance(obj.get("url"), str) and obj["url"].startswith("http"):
            found.append(obj["url"])
        for v in obj.values():
            _urls(v, found)
    elif isinstance(obj, list):
        for v in obj:
            _urls(v, found)
    return found


def run(endpoint, inputs, out, quote_usd, note="", poll=6, max_wait=1800):
    """Submit, wait, download. `out` is the first output file; further outputs get _2, _3 ... suffixes."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sub = _http(QUEUE + endpoint, _inline(inputs))
    rid = sub["request_id"]
    status_url = sub.get("status_url") or f"{QUEUE}{endpoint}/requests/{rid}/status"
    response_url = sub.get("response_url") or f"{QUEUE}{endpoint}/requests/{rid}"
    t0 = time.time()
    while True:
        st = _http(status_url)
        if st.get("status") == "COMPLETED":
            break
        if st.get("status") in ("FAILED", "CANCELLED") or time.time() - t0 > max_wait:
            raise RuntimeError(f"{endpoint} {rid}: {st}")
        time.sleep(poll)
    res = _http(response_url)
    files = []
    for i, u in enumerate(_urls(res)):
        dest = out if i == 0 else out.with_name(f"{out.stem}_{i + 1}{out.suffix}")
        req = urllib.request.Request(u, headers={"User-Agent": UA["User-Agent"]})
        with urllib.request.urlopen(req, timeout=600) as r:
            dest.write_bytes(r.read())
        files.append(str(dest))
    rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "service": "fal", "endpoint": endpoint, "input": inputs,
           "request_id": rid, "seconds": round(time.time() - t0, 1), "out": files, "quote_usd": quote_usd,
           "note": note, "result_meta": {k: v for k, v in res.items() if isinstance(v, (int, float, str))}}
    with open(out.parent / "manifest.jsonl", "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{endpoint}: {files} ({rec['seconds']} s, quoted ${quote_usd})")
    return res, files
