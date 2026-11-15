"""
One-off helper: paints the clean illustrated McDonald's exterior used by the menu, the cutscene
and the outside scene (assets/images/outside_mcd_clean.png, 2048x1144).

All coordinates below are in the old 1024x572 photo space so the door position and the walkable
plaza line up with outside_scene.py; everything is drawn at 2x.

Usage:  python tools/make_background.py
"""

import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

K = 2
W, H = 1024, 572
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "images", "outside_mcd_clean.png")
FONT = "C:/Windows/Fonts/arialbd.ttf"

RED = (218, 41, 28)
GOLD = (255, 199, 44)


def s(v):
    return int(round(v * K))


def pts(*p):
    return [(s(x), s(y)) for x, y in p]


def lerp(a, b, f):
    return tuple(int(a[i] + (b[i] - a[i]) * f) for i in range(3))


def vgradient(d, y0, y1, c0, c1, x0=0, x1=W):
    for y in range(s(y0), s(y1)):
        d.line([(s(x0), y), (s(x1), y)], fill=lerp(c0, c1, (y - s(y0)) / max(1, s(y1) - s(y0))))


def arches(d, cx, cy, w, color, thick):
    """Golden M: two joined arches."""
    h = w * 0.95
    for sign in (-1, 1):
        x = cx + sign * w * 0.23
        box = [s(x - w * 0.27), s(cy - h / 2), s(x + w * 0.27), s(cy + h / 2 + h * 0.5)]
        d.arc(box, 180, 360, fill=color, width=s(thick))
        lx = x - w * 0.27 + thick / 2 if sign < 0 else x + w * 0.27 - thick / 2
        d.line([(s(lx), s(cy + h * 0.25)), (s(lx), s(cy + h * 0.25 + h * 0.5))], fill=color, width=s(thick))


def tree(d, x, base, r, trunk=6):
    d.rectangle([s(x - trunk / 2), s(base - r * 1.1), s(x + trunk / 2), s(base)], fill=(96, 70, 48))
    for dx, dy, rr, c in ((0, -r * 1.7, r, (74, 150, 78)), (-r * 0.6, -r * 1.3, r * 0.75, (88, 166, 90)),
                          (r * 0.6, -r * 1.35, r * 0.75, (62, 134, 70))):
        d.ellipse([s(x + dx - rr), s(base + dy - rr), s(x + dx + rr), s(base + dy + rr)], fill=c)


def bush(d, x, y, r, c=(70, 142, 74)):
    for dx in (-r * 0.8, 0, r * 0.8):
        d.ellipse([s(x + dx - r), s(y - r), s(x + dx + r), s(y + r * 0.5)], fill=c)


def pole(d, x, top, base, arm=0):
    d.rectangle([s(x - 2), s(top), s(x + 2), s(base)], fill=(120, 126, 136))
    if arm:
        x0, x1 = sorted((x, x + arm))
        d.rectangle([s(x0), s(top), s(x1), s(top + 4)], fill=(120, 126, 136))
        d.rectangle([s(x + arm - 8), s(top + 2), s(x + arm + 6), s(top + 8)], fill=(90, 96, 106))


def main():
    img = Image.new("RGB", (s(W), s(H)), (255, 255, 255))
    d = ImageDraw.Draw(img)

    # sky + soft clouds
    vgradient(d, 0, 262, (120, 182, 238), (214, 236, 252))
    clouds = Image.new("RGBA", img.size, (255, 255, 255, 0))
    cd = ImageDraw.Draw(clouds)
    for cx, cy, rx, ry in ((150, 70, 120, 26), (260, 90, 100, 20), (620, 55, 140, 28), (820, 110, 110, 22),
                           (940, 60, 90, 20), (470, 120, 90, 16)):
        cd.ellipse([s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)], fill=(255, 255, 255, 190))
    img = Image.alpha_composite(img.convert("RGBA"), clouds.filter(ImageFilter.GaussianBlur(s(9)))).convert("RGB")
    d = ImageDraw.Draw(img)

    # distant tree line and low shops
    d.rectangle([0, s(236), s(W), s(262)], fill=(96, 158, 104))
    for x in range(-20, W + 40, 34):
        r = 16 + (x * 7) % 11
        d.ellipse([s(x - r), s(226 - r * 0.4), s(x + r), s(250)], fill=(84 + (x % 3) * 8, 152 + (x % 5) * 3, 94))
    d.rectangle([s(20), s(228), s(170), s(262)], fill=(206, 192, 170))
    d.rectangle([s(20), s(224), s(170), s(232)], fill=(150, 98, 84))
    d.rectangle([s(800), s(226), s(960), s(262)], fill=(214, 204, 188))
    d.rectangle([s(800), s(222), s(960), s(231)], fill=(120, 126, 150))

    # lot behind the plaza and the paved plaza itself
    vgradient(d, 262, 332, (118, 122, 130), (92, 96, 104))
    vgradient(d, 332, H, (214, 214, 210), (190, 190, 186))
    for x in range(0, W + 1, 60):                       # parking stripes in the lot
        d.line([(s(x), s(270)), (s(x - 22), s(326))], fill=(232, 232, 226), width=s(2))
    d.polygon(pts((0, 326), (W, 326), (W, 334), (0, 334)), fill=(158, 160, 164))   # kerb of the plaza

    # plaza paving: perspective joints
    vp_x, vp_y = W / 2, 250
    for x in range(-1400, 2500, 150):
        d.line([(s(vp_x + (x - vp_x) * 0.12), s(334)), (s(x), s(H))], fill=(176, 176, 172), width=s(1.2))
    for y, a in ((350, 1), (372, 1), (402, 1.2), (442, 1.4), (494, 1.6)):
        d.line([(0, s(y)), (s(W), s(y))], fill=(176, 176, 172), width=s(a))
    # darker walking lane + crosswalk in front of the door
    d.polygon(pts((410, 334), (620, 334), (760, H), (270, H)), fill=(204, 204, 199))
    for i in range(7):
        x0 = 462 + i * 16
        d.polygon(pts((x0, 340), (x0 + 9, 340), (x0 + 12 + (i - 3) * 2, 358), (x0 + 1 + (i - 3) * 2, 358)),
                  fill=(244, 244, 240))
    # tactile pad at the kerb
    d.rectangle([s(430), s(528), s(600), s(550)], fill=(190, 98, 70))
    for x in range(436, 600, 12):
        for y in range(532, 550, 9):
            d.ellipse([s(x), s(y), s(x + 4), s(y + 4)], fill=(166, 78, 54))
    d.rectangle([0, s(556), s(W), s(H)], fill=(120, 124, 130))                       # road beyond the kerb
    d.rectangle([0, s(550), s(W), s(557)], fill=(170, 172, 176))

    # planters flanking the walkway (kept clear of the walk area)
    d.polygon(pts((0, 500), (230, 500), (200, 520), (0, 520)), fill=(120, 180, 112))
    d.polygon(pts((800, 500), (W, 500), (W, 520), (830, 520)), fill=(120, 180, 112))
    for x, y in ((40, 508), (110, 512), (180, 508), (860, 508), (930, 512), (990, 508)):
        bush(d, x, y, 12)

    # building: brick side, red tower, brown sign band, yellow awning, glass front
    d.rectangle([s(322), s(168), s(360), s(332)], fill=(146, 92, 78))
    for y in range(172, 332, 9):
        d.line([(s(322), s(y)), (s(360), s(y))], fill=(126, 76, 64), width=s(1))
    d.rectangle([s(350), s(118), s(426), s(332)], fill=RED)
    d.rectangle([s(350), s(118), s(358), s(332)], fill=(184, 28, 20))
    arches(d, 388, 140, 52, GOLD, 8)
    d.rectangle([s(426), s(152), s(690), s(198)], fill=(88, 72, 62))
    d.rectangle([s(426), s(152), s(690), s(156)], fill=(66, 54, 46))
    font = ImageFont.truetype(FONT, s(25))
    d.text((s(558), s(176)), "McDonald's", fill=(250, 250, 250), font=font, anchor="mm")
    for i, x in enumerate(range(426, 690, 22)):
        d.rectangle([s(x), s(198), s(x + 22), s(224)], fill=GOLD if i % 2 == 0 else (255, 225, 110))
    d.rectangle([s(426), s(224), s(690), s(230)], fill=(232, 232, 232))
    d.rectangle([s(426), s(230), s(690), s(332)], fill=(112, 98, 88))                  # wall behind glass
    # window panes with soft reflections
    for x0, x1 in ((434, 484), (545, 600), (608, 682)):
        d.rectangle([s(x0), s(240), s(x1), s(326)], fill=(60, 78, 96))
        d.polygon(pts((x0 + 6, 326), (x0 + 22, 240), (x0 + 36, 240), (x0 + 20, 326)), fill=(88, 112, 134))
        d.line([(s((x0 + x1) / 2), s(240)), (s((x0 + x1) / 2), s(326))], fill=(150, 160, 170), width=s(2))
    # sliding entrance (the leaves are cut from this exact area by outside_scene)
    d.rectangle([s(488), s(263), s(541), s(328)], fill=(182, 186, 192))
    d.rectangle([s(490), s(265), s(539), s(326)], fill=(52, 68, 84))
    d.polygon(pts((492, 326), (510, 265), (522, 265), (504, 326)), fill=(80, 102, 124))
    d.line([(s(514.5), s(265)), (s(514.5), s(326))], fill=(160, 168, 176), width=s(2))
    d.rectangle([s(426), s(326), s(690), s(332)], fill=(150, 150, 150))
    # awnings above the side tables
    d.rectangle([s(690), s(226), s(716), s(332)], fill=(150, 98, 84))

    # light poles + pylon sign
    pole(d, 176, 150, 330, 30)
    pole(d, 300, 230, 332)
    pole(d, 745, 160, 332, -30)
    pole(d, 692, 20, 330)
    pole(d, 862, 150, 330)
    d.rectangle([s(826), s(76), s(906), s(120)], fill=RED)
    d.rectangle([s(826), s(76), s(906), s(80)], fill=(184, 28, 20))
    arches(d, 866, 52, 46, GOLD, 8)
    d.text((s(866), s(108)), "McDonald's", fill=(255, 255, 255), font=ImageFont.truetype(FONT, s(11)), anchor="mm")
    d.rectangle([s(842), s(120), s(890), s(160)], fill=(232, 232, 232))

    # trees beside the building
    tree(d, 320, 340, 15)
    tree(d, 728, 340, 14)
    tree(d, 242, 336, 11)
    bush(d, 300, 340, 9)
    bush(d, 760, 340, 9)

    # a couple of simple, clean cars in the lot (no real-world plates or people)
    def car(x, y, w, color):
        d.rounded_rectangle([s(x), s(y), s(x + w), s(y + 22)], radius=s(7), fill=color)
        d.rounded_rectangle([s(x + w * 0.2), s(y - 12), s(x + w * 0.78), s(y + 6)], radius=s(6),
                            fill=lerp(color, (255, 255, 255), 0.25))
        d.rounded_rectangle([s(x + w * 0.26), s(y - 8), s(x + w * 0.72), s(y + 4)], radius=s(4), fill=(70, 92, 112))
        for wx in (0.22, 0.78):
            d.ellipse([s(x + w * wx - 6), s(y + 14), s(x + w * wx + 6), s(y + 28)], fill=(38, 38, 42))
    car(40, 292, 74, (210, 60, 52))
    car(150, 296, 70, (60, 94, 160))
    car(735, 298, 72, (236, 236, 238))
    car(850, 300, 76, (60, 64, 72))
    car(930, 306, 74, (196, 168, 70))

    img = img.filter(ImageFilter.GaussianBlur(0.6))        # soften jaggies
    img.save(OUT)
    print("wrote", os.path.abspath(OUT), img.size)


if __name__ == "__main__":
    main()
