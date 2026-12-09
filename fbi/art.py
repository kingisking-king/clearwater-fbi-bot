"""Draws the department art with Pillow (original design, not the real FBI seal).

  python -m fbi.art   -> assets/badge.png, banner_welcome.png, banner_join.png, role_design.png
"""
import math

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import blueprint as bp
from .core import ASSETS

ASSETS.mkdir(exist_ok=True)
NAVY = (11, 31, 58)
NAVY2 = (20, 52, 96)
GOLD = (244, 197, 66)
GOLD_D = (176, 132, 32)
WHITE = (240, 244, 250)


def font(size, bold=True, italic=False):
    names = ["segoeuib.ttf" if bold else "segoeui.ttf", "arialbd.ttf" if bold else "arial.ttf", "DejaVuSans-Bold.ttf"]
    if italic:
        names.insert(0, "segoeuiz.ttf" if bold else "segoeuii.ttf")
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def star(d, cx, cy, r, fill, rot=-90):
    pts = []
    for i in range(10):
        rr = r if i % 2 == 0 else r * 0.42
        a = math.radians(rot + i * 36)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill)


def badge(size=1024):
    S = size * 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = S / 2
    # outer gold ring with notches
    d.ellipse([S * .03, S * .03, S * .97, S * .97], fill=GOLD_D)
    d.ellipse([S * .05, S * .05, S * .95, S * .95], fill=GOLD)
    d.ellipse([S * .09, S * .09, S * .91, S * .91], fill=NAVY)
    d.ellipse([S * .25, S * .25, S * .75, S * .75], fill=NAVY2)
    # ring of 13 stars
    for i in range(13):
        a = math.radians(-90 + i * 360 / 13)
        star(d, c + S * .37 * math.cos(a), c + S * .37 * math.sin(a), S * .022, GOLD)
    # shield
    w, h = S * .30, S * .36
    top = c - h * .52
    pts = [(c - w / 2, top), (c + w / 2, top)]
    for i in range(1, 40):
        t = i / 40
        ang = math.pi * t
        pts.append((c + (w / 2) * math.cos(ang), top + h * .45 + (h * .55) * math.sin(ang)))
    d.polygon(pts, fill=GOLD)
    inner = [(c + (x - c) * .86, top + (y - top) * .88 + h * .05) for x, y in pts]
    d.polygon(inner, fill=NAVY)
    # stripes inside the shield
    for i in range(5):
        x = c - w * .30 + i * w * .15
        d.rectangle([x, top + h * .42, x + w * .07, top + h * .80], fill=GOLD if i % 2 == 0 else WHITE)
    star(d, c, top + h * .25, S * .05, GOLD)
    im = im.resize((size, size), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    f = font(int(size * .085))
    d.text((size / 2, size * .8), bp.SHORT, font=f, fill=GOLD, anchor="mm")
    return im


def bg(w, h, seed_shift=0):
    im = Image.new("RGB", (w, h), NAVY)
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(NAVY[i] * (1 - t) + (5, 12, 26)[i] * t) for i in range(3)))
    # faint grid + diagonal light like a briefing screen
    for x in range(0, w, 40):
        d.line([(x, 0), (x, h)], fill=(22, 44, 78))
    for y in range(0, h, 40):
        d.line([(0, y), (w, y)], fill=(22, 44, 78))
    glow = Image.new("L", (w, h), 0)
    gd = ImageDraw.Draw(glow)
    gd.ellipse([w * .55 - seed_shift, -h * .6, w * 1.3, h * 1.2], fill=110)
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    im = Image.composite(Image.new("RGB", (w, h), (40, 90, 160)), im, glow)
    return im


def banner(title, sub, out, shift=0):
    w, h = 1200, 400
    im = bg(w, h, shift).convert("RGBA")
    b = badge(320)
    im.alpha_composite(b, (w - 360, 40))
    d = ImageDraw.Draw(im)
    d.rectangle([60, 255, 520, 262], fill=GOLD)
    d.text((60, 70), bp.DEPT.upper(), font=font(30), fill=GOLD)
    size = 92
    while font(size, italic=True).getlength(title) > w - 470 and size > 40:
        size -= 2
    d.text((56, 110 + (92 - size) // 2), title, font=font(size, italic=True), fill=WHITE)
    d.text((60, 285), sub, font=font(30, bold=False), fill=(190, 205, 225))
    d.text((60, 330), bp.MOTTO, font=font(24, bold=False, italic=True), fill=GOLD)
    im.convert("RGB").save(ASSETS / out)


def role_design():
    """Discord member-list style preview of the whole role layout."""
    rows = []
    for spec in bp.ROLES:
        rows.append(spec)
    w, lh = 820, 34
    h = 120 + lh * len(rows)
    im = Image.new("RGB", (w, h), (43, 45, 49))
    d = ImageDraw.Draw(im)
    d.text((30, 30), "FBI — Role Design", font=font(40), fill=WHITE)
    d.text((32, 80), "Top of the list first. Hoisted ranks show as their own member-list groups.",
           font=font(18, bold=False), fill=(181, 186, 193))
    y = 120
    rank_info = {k: v for k, v in bp.RANK.items()}
    for spec in rows:
        col = tuple(int(spec["color"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        name = spec["name"]
        if spec["kind"] == "sep":
            t = name.strip("━ ")
            f = font(18)
            tw = f.getlength(t.upper())
            d.line([(30, y + 17), (60, y + 17)], fill=(98, 105, 114), width=3)
            d.text((70, y + 4), t.upper(), font=f, fill=(148, 155, 164))
            d.line([(80 + tw, y + 17), (110 + tw, y + 17)], fill=(98, 105, 114), width=3)
        else:
            dot = col if col != (0, 0, 0) else (153, 170, 181)
            d.ellipse([34, y + 8, 52, y + 26], fill=dot)
            x = 66
            if not name[0].isascii():  # leading emoji
                emo, name = name.split(" ", 1)
                try:
                    ef = ImageFont.truetype("seguiemj.ttf", 20)
                    d.text((x, y + 4), emo, font=ef, embedded_color=True)
                except OSError:
                    pass
                x += 30
            d.text((x, y + 3), name, font=font(21), fill=dot if col != (0, 0, 0) else (219, 222, 225))
            extra = ""
            if spec["kind"] == "rank":
                r = rank_info[spec["key"]]
                extra = f"{r['abbr']}  •  {r['grade']}"
            elif spec["kind"] == "group":
                extra = "permissions group"
            elif spec["key"] == "personnel":
                extra = "every sworn member"
            d.text((520, y + 6), extra, font=font(17, bold=False), fill=(148, 155, 164))
        y += lh
    im.save(ASSETS / "role_design.png")


def main():
    badge(1024).save(ASSETS / "badge.png")
    badge(512).save(ASSETS / "badge_512.png")
    banner("Clearwater Field Office", "Federal law enforcement for Clearwater County", "banner_welcome.png")
    banner("Join the Bureau", "Applications open • Every agent starts at the Academy", "banner_join.png", 120)
    role_design()
    print("art saved to", ASSETS)


if __name__ == "__main__":
    main()
