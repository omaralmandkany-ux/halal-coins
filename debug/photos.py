import re, urllib.request, os, json
UA={"User-Agent":"Mozilla/5.0"}
os.makedirs("imgs",exist_ok=True)
info=[]
for before in [6560, 6450, 4070, 3600, 2530, 1600, 700, 300]:
    h=urllib.request.urlopen(urllib.request.Request(f"https://t.me/s/CrypoIslam?before={before}",headers=UA),timeout=30).read().decode()
    for part in re.split(r'(?=<div class="tgme_widget_message_wrap)',h):
        m=re.search(r'data-post="[^"/]+/(\d+)"',part)
        if not m: continue
        pid=m.group(1)
        imgs=re.findall(r"background-image:url\('([^']+)'\)",part)
        imgs=[u for u in imgs if 'telesco' in u or 'cdn' in u]
        t=re.search(r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',part,re.S)
        txt=re.sub(r'<[^>]+>',' ',t.group(1))[:80] if t else ''
        info.append((pid,len(imgs),txt))
        if imgs and len([x for x in os.listdir("imgs")])<40:
            try: open(f"imgs/{pid}.jpg","wb").write(urllib.request.urlopen(urllib.request.Request(imgs[0],headers=UA),timeout=30).read())
            except Exception as e: print(e)
json.dump(info,open("imgs/info.json","w"),ensure_ascii=False,indent=0)
