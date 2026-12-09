import json, sys, time, urllib.request, urllib.parse
sys.stdout.reconfigure(encoding="utf-8")
T={11:"Shirt",12:"Pants",2:"TShirt"}
for spec in sys.argv[1:]:
    creator, kw, ctype = spec.split("|")
    for sub in (56,57):
        url="https://catalog.roblox.com/v1/search/items/details?"+urllib.parse.urlencode({"Keyword":kw,"Category":3,"Subcategory":sub,"CreatorName":creator,"CreatorType":ctype,"Limit":30})
        for a in range(3):
            try: d=json.load(urllib.request.urlopen(url,timeout=20)); break
            except Exception as e: d={"data":[]}; time.sleep(4)
        for it in d.get("data",[]):
            print(creator[:14], T.get(it["assetType"]), it["id"], it.get("favoriteCount"), "R$",it.get("price"), "|", it["name"])
        time.sleep(1.5)
