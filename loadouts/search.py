import json, sys, time, urllib.request, urllib.parse
TYPES={11:"Shirt",12:"Pants",8:"Hat",41:"Hair",42:"Face acc",43:"Neck",44:"Shoulder",45:"Front",46:"Back",47:"Waist",64:"TShirt(3D)",65:"Shirt(3D)",66:"Pants(3D)",67:"Jacket",68:"Sweater",69:"Shorts",2:"T-Shirt"}
qs=sys.argv[1:]
seen={}
for q in qs:
    for cat in (3,11):  # clothing, accessories
        url="https://catalog.roblox.com/v1/search/items/details?"+urllib.parse.urlencode({"Keyword":q,"Category":cat,"Limit":30,"SortType":0})
        for attempt in range(3):
            try:
                d=json.load(urllib.request.urlopen(url,timeout=20)); break
            except Exception as e:
                time.sleep(3); d={"data":[]}
        for it in d.get("data",[]):
            if it.get("itemType")!="Asset": continue
            seen.setdefault(it["id"],(q,TYPES.get(it["assetType"],it["assetType"]),it["name"],it.get("price"),it.get("favoriteCount",0),it.get("creatorName")))
        time.sleep(1.2)
rows=sorted(seen.items(),key=lambda x:(x[1][1].__str__(),-x[1][4]))
json.dump({str(k):v for k,v in seen.items()},open("results.json","w"),indent=0)
for k,(q,t,n,p,f,c) in rows:
    print(f"{t:10} {k:>16} {f:>7} R${p} | {n} | {c}")
