import re, sys, html, json, subprocess, urllib.parse
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
def get(u, ref=None):
    cmd=['curl','-sS','-m','25','-A',UA]+(['-H',f'Referer: {ref}'] if ref else [])+[u]
    return subprocess.run(cmd,capture_output=True).stdout
def search(q):
    s=get('https://www.pixivision.net/ja/s/?q='+urllib.parse.quote(q)).decode('utf-8','ignore')
    out=[]
    for m in re.finditer(r'<a href="(/ja/a/(\d+))"[^>]*data-gtm-label="([^"]*)"',s):
        out.append((m.group(2),html.unescape(m.group(3))))
    if not out:
        ids=list(dict.fromkeys(re.findall(r'/ja/a/(\d+)',s)))
        tit=[html.unescape(t) for t in re.findall(r'class="arc__title[^"]*"[^>]*>\s*<a[^>]*>([^<]+)<',s)]
        out=list(zip(ids,tit)) if tit else [(i,'') for i in ids]
    return list(dict.fromkeys(out))
def article(aid):
    s=get(f'https://www.pixivision.net/ja/a/{aid}').decode('utf-8','ignore')
    title=html.unescape((re.findall(r'<title>(.*?)</title>',s) or [''])[0])
    imgs=list(dict.fromkeys(re.findall(r'https://i\.pximg\.net/c/[^"\s]+?\.(?:jpg|png)',s)))
    works=list(dict.fromkeys(re.findall(r'https://www\.pixiv\.net/artworks/(\d+)',s)))
    return title,imgs,works
if __name__=='__main__':
    if sys.argv[1]=='s':
        for q in sys.argv[2:]:
            print('==',q); [print(' ',a,t) for a,t in search(q)[:10]]
    else:
        for aid in sys.argv[2:]:
            t,imgs,works=article(aid); print(aid,t,len(imgs),'imgs',len(works),'works')
            json.dump({'title':t,'imgs':imgs,'works':works},open(f'a_{aid}.json','w'),ensure_ascii=False)
