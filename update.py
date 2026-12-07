#!/usr/bin/env python3
"""Сборщик данных юнитов с game.guide.
Режимы: --fast (Value и Exist, каждые 5 минут), --full (всё, раз в неделю по воскресеньям).
Если разбор страницы не удался (меньше 300 юнитов или подозрительные скачки), live.json НЕ перезаписывается,
а HTML сохраняется в scraper/last_page.html для отладки."""
import json, sys, re, datetime, urllib.request, os
from html.parser import HTMLParser

URL = "https://www.game.guide/toilet-tower-defense/units"
ROOT = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(ROOT, "live.json")
RARITY = ["Basic","Uncommon","Rare","Epic","Legendary","Mythic","Godly","Exclusive","Ultimate","Celestial"]
ROLES = ["Damage","Farm","Support","Booster","Spawner"]

class Rows(HTMLParser):
    def __init__(s):
        super().__init__(); s.rows=[]; s.row=None; s.cell=None
    def handle_starttag(s,t,a):
        if t=="tr": s.row=[]
        elif t in("td","th") and s.row is not None: s.cell=[]
    def handle_endtag(s,t):
        if t in("td","th") and s.cell is not None and s.row is not None:
            s.row.append(" ".join("".join(s.cell).split())); s.cell=None
        elif t=="tr" and s.row is not None:
            if len(s.row)>=7: s.rows.append(s.row)
            s.row=None
    def handle_data(s,d):
        if s.cell is not None: s.cell.append(d)

def num(x):
    x=re.sub(r"[^\d]","",x or "")
    return int(x) if x else None

def parse(html):
    p=Rows(); p.feed(html); out=[]
    for c in p.rows:
        # колонки: Название | Rarity · Type · Tags | Max DPS | DPS/1K | Cash to max | Cap | Exist | Value
        meta=[m.strip() for m in c[1].replace("·","|").split("|")]
        rar=next((m for m in meta if m in RARITY),None); role=next((m for m in meta if m in ROLES),None)
        if not rar or not role or not c[0]: continue
        cap_txt=c[5].lower()
        out.append({"n":c[0],"r":rar,"t":role,"aoe":"AOE" in meta,"dps":num(c[2]),"cost":num(c[4]),
                    "cap":0 if "no cap" in cap_txt else (num(c[5]) or 0),"exist":num(c[6]) or 0,"v":num(c[7])})
    return out

def main():
    mode="--full" if "--full" in sys.argv else "--fast"
    req=urllib.request.Request(URL,headers={"User-Agent":"Mozilla/5.0 (ttd-wiki updater)"})
    html=urllib.request.urlopen(req,timeout=40).read().decode("utf-8","replace")
    new=parse(html)
    if len(new)<300:
        open(os.path.join(ROOT,"last_page.html"),"w",encoding="utf-8").write(html)
        print("ОШИБКА РАЗБОРА: найдено юнитов",len(new),"— данные не тронуты"); sys.exit(0)
    old=json.load(open(LIVE,encoding="utf-8")); oldmap={u["n"]:u for u in old["units"]}
    merged=[]; bad=0
    for n in new:
        o=oldmap.get(n["n"])
        if o:
            # быстрые поля обновляем всегда, остальные — только в полном режиме
            if mode!="--full":
                for k in("r","t","aoe","dps","cost","cap"): n[k]=o.get(k)
            ov,nv=o.get("v"),n.get("v")
            if ov and nv and (nv>ov*50 or nv<ov/50): n["v"]=ov; bad+=1   # защита от мусора при разборе
            for k in("v2","demand","trend"):
                if k in o: n[k]=o[k]
        merged.append(n)
    changed = json.dumps(merged,sort_keys=True)!=json.dumps(old["units"],sort_keys=True)
    if changed:
        json.dump({"updated":datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),"units":merged},
                  open(LIVE,"w",encoding="utf-8"),ensure_ascii=False,separators=(",",":"))
    print("режим",mode,"юнитов",len(merged),"изменено",changed,"отброшено скачков",bad)
    gh=os.environ.get("GITHUB_OUTPUT")
    if gh: open(gh,"a").write("changed=%s\n"%str(changed).lower())

if __name__=="__main__": main()
