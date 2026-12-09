import json, sys, io, time, urllib.request
from PIL import Image, ImageDraw, ImageFont
sys.stdout.reconfigure(encoding="utf-8")
items = [l.split("|") for l in open(sys.argv[1], encoding="utf-8").read().strip().splitlines()]
ids = ",".join(i[0] for i in items)
d = json.load(urllib.request.urlopen(f"https://thumbnails.roblox.com/v1/assets?assetIds={ids}&size=250x250&format=Png", timeout=30))
urls = {str(x["targetId"]): (x.get("imageUrl"), x["state"]) for x in d["data"]}
cols = 6; W = 250; H = 290
sheet = Image.new("RGB", (cols * W, ((len(items) + cols - 1) // cols) * H), (40, 42, 46))
f = ImageFont.truetype("segoeui.ttf", 15)
for n, (aid, label) in enumerate(items):
    x, y = (n % cols) * W, (n // cols) * H
    u, st = urls.get(aid, (None, "missing"))
    if u:
        im = Image.open(io.BytesIO(urllib.request.urlopen(u, timeout=30).read())).convert("RGBA")
        sheet.paste(im, (x, y), im)
    ImageDraw.Draw(sheet).text((x + 6, y + 252), f"{label} [{st}]"[:34], font=f, fill=(230, 230, 230))
sheet.save(sys.argv[2]); print("ok", len(items))
