"""Download the real-recording SFX listed in sfx_manifest.csv into finisher/audio/raw/ (not tracked by git).

Why a script and not the files: soundeffect-lab.info forbids redistributing its files and hotlinking them,
so the repository keeps only this manifest (page URL, name, sha256). Each file is fetched from the page
that hosts it, the same way a browser download works, and checked against the recorded hash.
Wikimedia Commons files are fetched from upload.wikimedia.org with a descriptive User-Agent, as
Wikimedia asks of automated clients, and checked against the Commons sha1.

Standard library only. Usage:
    python3 fetch_sfx.py            # fetch everything missing
    python3 fetch_sfx.py --only hyoushigi1 iron-plate1
Exit code 1 if any file is missing or fails its hash.
"""
import argparse
import csv
import hashlib
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
LAB_UA = "Mozilla/5.0 (X11; Linux x86_64)"
COMMONS_UA = "OC-previs-research/0.1 (personal project; one-time download)"


def get(url, ua, referer=None, tries=6):
    headers = {"User-Agent": ua}
    if referer:
        headers["Referer"] = referer
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503) and k < tries - 1:
                time.sleep(45 * (k + 1))
                continue
            raise
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if k < tries - 1:
                time.sleep(10 * (k + 1))
                continue
            raise


def lab_url(row, page_cache):
    page = row["page_url"]
    if page not in page_cache:
        page_cache[page] = get(page, LAB_UA).decode("utf-8", "replace")
    html = page_cache[page]
    m = re.search(r'["\']([^"\']*/' + re.escape(row["file_name"]) + r')["\']', html) or \
        re.search(r'["\'](' + re.escape(row["file_name"]) + r')["\']', html)
    if m:
        return urllib.parse.urljoin(page, m.group(1))
    return urllib.parse.urljoin("https://soundeffect-lab.info", row["site_path"])


def commons_url(row):
    name = urllib.parse.unquote(row["file_name"]).replace(" ", "_")
    h = hashlib.md5(name.encode("utf-8")).hexdigest()
    return "https://upload.wikimedia.org/wikipedia/commons/%s/%s/%s" % (h[0], h[:2], urllib.parse.quote(name))


def local_name(row):
    prefix = "lab__" if row["source"] == "soundeffect-lab" else "commons__"
    ext = os.path.splitext(row["file_name"])[1]
    return prefix + row["id"] + ext


def check(row, data):
    if row["sha256"] and hashlib.sha256(data).hexdigest() != row["sha256"]:
        return "sha256 mismatch"
    if row["sha1"] and hashlib.sha1(data).hexdigest() != row["sha1"]:
        return "sha1 mismatch"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    os.makedirs(RAW, exist_ok=True)
    rows = list(csv.DictReader(open(os.path.join(HERE, "sfx_manifest.csv"), encoding="utf-8")))
    if a.only:
        rows = [r for r in rows if r["id"] in a.only]
    pages, bad = {}, []
    for r in rows:
        out = os.path.join(RAW, local_name(r))
        if os.path.exists(out) and check(r, open(out, "rb").read()) is None:
            print("have", r["id"])
            continue
        try:
            if r["source"] == "soundeffect-lab":
                url = lab_url(r, pages)
                data = get(url, LAB_UA, referer=r["page_url"])
                time.sleep(1.0)
            else:
                url = commons_url(r)
                data = get(url, COMMONS_UA)
                time.sleep(5.0)
        except Exception as e:  # report and continue with the rest
            print("FAIL", r["id"], e)
            bad.append(r["id"])
            continue
        err = check(r, data)
        if err:
            print("FAIL", r["id"], err)
            bad.append(r["id"])
            continue
        open(out, "wb").write(data)
        print("ok  ", r["id"], len(data))
    if bad:
        print("missing or failed:", " ".join(bad))
        sys.exit(1)


if __name__ == "__main__":
    main()
