import json, sys, time, urllib.request, urllib.parse
sys.stdout.reconfigure(encoding="utf-8")
sub={"shirt":56,"pants":57}
out={}
for kind, qs in (("shirt",sys.argv[1].split(",")),("pants",sys.argv[2].split(","))):
    for q in qs:
        url="https://catalog.roblox.com/v1/search/items/details?"+urllib.parse.urlencode({"Keyword":q,"Category":3,"Subcategory":sub[kind],"Limit":30})
        for a in range(3):
            try: d=json.load(urllib.request.urlopen(url,timeout=20)); break
            except Exception as e: d={"data":[]}; time.sleep(4)
        for it in d.get("data",[]):
            out.setdefault(it["id"],dict(kind=kind,q=q,id=it["id"],name=it["name"],price=it.get("price"),fav=it.get("favoriteCount",0),creator=it.get("creatorName"),type=it["assetType"],status=it.get("itemStatus")))
        time.sleep(1.5)
json.dump(out,open("classic.json","w",encoding="utf-8"),indent=1,ensure_ascii=False)
for r in sorted(out.values(),key=lambda r:(r["kind"],-r["fav"])):
    print(f'{r["kind"]:5} t{r["type"]} {r["id"]:>16} fav{r["fav"]:>6} R${r["price"]} | {r["q"]} | {r["name"]} | {r["creator"]}')
