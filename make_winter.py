"""Оригинальные зимние петли Качалки. Запуск из корня: python make_winter.py.

GIF и стоп-кадры для приложения, H.264 без звука для sendAnimation.
"""

import math
import random
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
W, H, N = 240, 120, 80
INK, CREAM, SHADE, PINK = "#251832", "#fff4db", "#edbc91", "#f78180"
RED, RUBY, GOLD, ICY = "#fa4d46", "#ad2541", "#ffcb55", "#d9f6fc"
PI = math.pi


def box(d, x, y, w, h, color):
    x, y = round(x), round(y)
    d.rectangle((x, y, x + w - 1, y + h - 1), color)


def oval(d, x, y, w, h, color, stroke=None, width=1):
    x, y = round(x), round(y)
    d.ellipse((x, y, x + w - 1, y + h - 1), color, stroke, width)


def gradient(d, top, bottom, start, end):
    a, b = bytes.fromhex(top), bytes.fromhex(bottom)
    for y in range(start, end):
        t = (y - start) / (end - start)
        box(d, 0, y, W, 1, tuple(round(i + (j - i) * t) for i, j in zip(a, b)))


def star(d, x, y, r, color):
    box(d, x - r, y, 2 * r + 1, 1, color)
    box(d, x, y - r, 1, 2 * r + 1, color)
    if r > 2:
        box(d, x - 1, y - 1, 3, 3, color)
    box(d, x, y, 1, 1, "#fffde6")


def sky(d, f, height, count=46):
    rng = random.Random(43)
    for _ in range(count):
        x, y = rng.randrange(W), rng.randrange(height)
        phase = (rng.randrange(N) + f) % N
        if phase < 8:
            star(d, x, y, 1 + (2 < phase < 6), "#fff4c9")
        else:
            d.point((x, y), "#8fafd7" if phase < 60 else ICY)


def snow(d, f, count, size=1, speed=1):
    rng = random.Random(32 + size)
    for _ in range(count):
        x = (rng.randrange(W) - round(f * W / N * speed)) % W
        y = (rng.randrange(H) + round(f * H / N)) % H
        box(d, x, y, size, size, rng.choice([ICY, "#fffbee", "#adcaee"]))


def pine(d, x, y, h, wood, bough, ice):
    box(d, x - 2, y - 9, 4, 10, wood)
    for n in (3, 2, 1, 0):
        top = y - h + n * h // 6
        w = (10 + 3 * n) * h // 55
        b = top + h * 2 // 5
        d.polygon([(x, top), (x - w, b), (x + w, b)], bough)
        d.polygon(
            [
                (x, top),
                (x - w, b - 2),
                (x - w // 2, b - 4),
                (x - w // 3, b - 3),
                (x, b - 6),
                (x + w // 2, b - 3),
                (x + w, b - 2),
            ],
            ice,
        )
    box(d, x - 1, y - h, 3, 3, ice)


def village(d, f, ground):
    for base in range(-80, W + 81, 80):
        x = base - f
        pine(d, x + 12, ground, 47, "#172542", "#273962", "#678dc1")
        box(d, x + 31, ground - 24, 40, 24, "#473859")
        box(d, x + 52, ground - 24, 19, 24, "#313258")
        box(d, x + 59, ground - 36, 5, 13, "#433253")
        box(d, x + 58, ground - 37, 7, 2, ICY)
        for i in range(4):
            oval(d, x + 59 - i * 2 + (f // 10 + i) % 2, ground - 40 - i * 3, 5 + i, 2, "#90acd1")
        d.polygon(
            [(x + 27, ground - 21), (x + 40, ground - 34), (x + 62, ground - 34), (x + 75, ground - 21)],
            "#a2c6e1",
        )
        box(d, x + 27, ground - 22, 48, 3, "#e1f4ff")
        d.polygon([(x + 31, ground - 19), (x + 41, ground - 30), (x + 52, ground - 19)], "#473859")
        for i in (35, 44, 58):
            box(d, x + i, ground - 15, 6, 9, "#ff9953")
            box(d, x + i + 1, ground - 14, 4, 6, "#ffe09a")
            box(d, x + i - 1, ground - 6, 8, 2, "#a4bee4")
        pine(d, x + 72, ground, 25, "#162948", "#264668", "#9abfde")


def lights(d, f, y, period=60):
    for x in range(W):
        h = y + round(7 * math.sin(PI * x / period) ** 2)
        box(d, x, h, 1, 1, INK)
        if x % 12 == 6:
            c = ["#ff7585", "#ffce55", "#60ead1", "#ffbb5b"][(x // 12) % 4]
            box(d, x - 1, h, 3, 3, INK)
            oval(d, x - 2, h + 2, 5, 5, c)
            if (f // 10 + x // 12) % 4 != 0:
                box(d, x - 1, h + 3, 2, 2, CREAM)


def kitty(d, x, y, f, *, hat=False, glasses=False):
    """Мордочка с центром (x,y). Помпон, уши, подмигивание и наушники."""

    def rect(dx, dy, w, h, c):
        box(d, x + dx, y + dy, w, h, c)

    def disc(dx, dy, w, h, c, outline=None, border=1):
        oval(d, x + dx, y + dy, w, h, c, outline, border)

    def poly(pts, c):
        d.polygon([(x + px, y + py) for px, py in pts], c)

    for s in (-1, 1):
        poly([(s * 26, 0), (s * 23, -28), (s * 18, -28), (s * 4, -15)], INK)
        poly([(s * 24, -2), (s * 21, -26), (s * 18, -26), (s * 5, -13)], CREAM)
        poly([(s * 21, -8), (s * 20, -21), (s * 11, -12)], PINK)
    disc(-27, -17, 55, 38, INK)
    disc(-25, -15, 51, 34, SHADE)
    disc(-25, -15, 51, 31, CREAM)
    for off in (-7, 0, 7):
        rect(off - 2, -15, 4, 5 if off else 7, "#da915b")
    for s in (-1, 1):
        disc(s * 17 - 4, 5, 9, 4, "#ffaaa2")
        rect(s * 10 - 2, -2, 5, 8, INK)
        if f in (46, 47, 48, 49) or (hat and 41 < f < 52):
            rect(s * 10 - 3, -3, 7, 9, CREAM)
            rect(s * 10 - 4, 2, 9, 2, INK)
        else:
            rect(s * 10 - 1, -1, 2, 2, CREAM)
        for k in (0, 4):
            rect(s * 25 - 3, 4 + k, 7, 1, INK)
    rect(-2, 4, 5, 2, "#c46462")
    rect(0, 6, 1, 2, INK)
    rect(-4, 8, 4, 1, INK)
    rect(1, 8, 4, 1, INK)
    if f % 40 in range(10, 21):
        rect(-3, 9, 7, 4, INK)
        rect(-2, 10, 5, 3, PINK)
    if hat:
        bend = round(3 * math.sin(f * PI / 10))
        poly([(-16, -17), (-28, -20 + bend), (-21, -32), (-11, -37), (3, -37), (15, -30), (20, -16)], INK)
        poly([(-14, -16), (-25, -21 + bend), (-19, -31), (-10, -35), (2, -35), (13, -29), (18, -16)], RED)
        poly(
            [
                (-14, -16),
                (-25, -21 + bend),
                (-17, -29),
                (-10, -30),
                (-16, -25),
                (-8, -21),
                (12, -23),
                (18, -16),
            ],
            RUBY,
        )
        rect(-18, -22, 39, 9, INK)
        rect(-16, -20, 35, 6, CREAM)
        rect(-16, -16, 35, 2, "#f1cea6")
        disc(-35, -26 + bend, 14, 14, CREAM, INK, 2)
        rect(-7, -32, 7, 2, "#ff9992")
    else:
        d.arc((x - 28, y - 32, x + 28, y + 15), 180, 360, INK, 7)
        d.arc((x - 26, y - 30, x + 26, y + 12), 180, 360, "#ffc360", 3)
        for l in (-34, 22):
            disc(l, -10, 13, 22, INK)
            disc(l + 2, -8, 9, 18, "#8756c6")
            disc(l + 4, -6, 5, 12, "#e8b0fb")
            rect(l + 5, -2, 3, 4, "#fff5ff")
    if glasses:
        rect(-22, -5, 45, 3, INK)
        for x0 in (-20, 2):
            rect(x0, -4, 19, 8, INK)
            rect(x0 + 3, 4, 13, 2, INK)
            rect(x0 + 2, -3, 15, 2, "#605392")
            poly([(x0 + 9, -3), (x0 + 12, -3), (x0 + 7, 3), (x0 + 4, 3)], "#a0f4fc")


def race(f):
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    gradient(d, "10163b", "467cbc", 0, 72)
    sky(d, f, 54)
    oval(d, 183, 12, 25, 25, "#fbe5aa")
    oval(d, 190, 9, 23, 23, "#253d6c")
    for n in range(0, 240, 16):
        pine(d, n, 76, 23 + (n % 13), "#253c63", "#263c6a", "#577eac")
    village(d, f, 82)
    box(d, 0, 80, W, 40, "#b2d8fa")
    for n in range(-120, 481, 120):
        x = n - 3 * f
        pine(d, x, 94, 77, "#1b324b", "#183e54", "#a7dce9")
        pine(d, x + 23, 94, 43, "#1b324b", "#236071", "#d4f1f8")
        oval(d, x - 39, 85, 91, 23, "#ecfbff")
    box(d, 0, 94, W, 30, "#e5f7fb")
    for i in range(20):
        box(d, (i * 83 - f * 6) % W, 95 + (i * 17) % 25, 6 + i % 16, 1, "#a1caef")
    snow(d, f, 72)
    # Санки подскакивают на кочке, из папки вылетают листы.
    jump = round(15 * max(0, math.sin((f - 25) * PI / 31)))
    x = 102 + round(7 * math.sin(2 * PI * f / N))
    y = 63 - jump + round(1.25 * math.sin(PI * f / 10))
    oval(d, x - 52, 103, 114 - 2 * jump, 7, "#9fbeea")
    for i in range(12):
        dist = (f * 3 + 13 * i) % 38
        oval(d, x - 35 - dist, y + 36 - (dist * (38 - dist)) // (37 + 7 * (i % 3)), 4, 3, "#ffffff")
    for i in (0, 6):
        box(d, x - 43, y + 33 + i, 91, 4, INK)
        box(d, x - 41, y + 34 + i, 89, 2, RED)
        box(d, x + 46, y + 29 + i, 5, 7, INK)
        box(d, x + 48, y + 31 + i, 2, 4, RED)
    for n in (-30, 23):
        box(d, x + n, y + 30, 5, 10, INK)
    box(d, x - 40, y + 28, 85, 6, "#642c40")
    box(d, x - 39, y + 28, 82, 3, "#ef9346")
    oval(d, x - 24, y + 9, 48, 20, "#398e86", INK, 2)
    for i in range(38):
        off = round((i / 38) * 4 * math.sin((f - i / 4) * PI / 10))
        box(d, x - 19 - i, y + 12 + off - i // 6, 1, 8, RUBY)
        box(d, x - 19 - i, y + 12 + off - i // 6, 1, 5, RED if (i // 6) % 2 else GOLD)
    kitty(d, x, y, f, hat=True)
    box(d, x - 21, y + 15, 42, 8, INK)
    box(d, x - 19, y + 16, 38, 5, RED)
    for i in range(5):
        box(d, x - 15 + i * 7, y + 16, 3, 5, GOLD)
    # Папка с треугольником, документы по параболе заходят ровно в неё.
    bx, by = x + 14, y + 3
    box(d, bx, by, 31, 23, INK)
    box(d, bx + 1, by - 3, 14, 5, INK)
    box(d, bx + 2, by + 2, 27, 19, "#e87943")
    box(d, bx + 3, by - 1, 10, 6, GOLD)
    for i in range(2):
        t = ((f + i * 20) % 40) / 40
        px = bx + 7 + round((1 - t) * 111)
        py = by + 6 - round((1 - t) * 27 + math.sin(t * PI) * 25)
        box(d, px, py, 14, 17, INK)
        box(d, px + 1, py + 1, 12, 15, "#fffef8")
        for k in (4, 7, 10):
            box(d, px + 3, py + k, 8, 1, "#75a1e2")
    box(d, bx - 2, by + 6, 32, 20, INK)
    box(d, bx, by + 8, 28, 16, GOLD)
    d.polygon([(bx + 11, by + 11), (bx + 11, by + 21), (bx + 20, by + 16)], RUBY)
    oval(d, x + 6, y + 14, 12, 10, CREAM, INK, 2)
    oval(d, x - 25, y + 20, 14, 9, CREAM, INK, 2)
    if 39 < f < 59:
        for i in range(6):
            a = PI * i / 6
            star(d, x + round((37 + f - 40) * math.cos(a)), y - round((32 + f - 40) * math.sin(a)), 2, GOLD)
    snow(d, f, 16, 2, 2)
    return im


def record(d, x, y, f, r=24):
    oval(d, x - r, y - r // 3, 2 * r, 2 * r // 3, INK)
    for i in (r - 3, r - 7):
        d.ellipse((x - i, y - i // 3, x + i, y + i // 3), outline="#695378")
    oval(d, x - 7, y - 3, 15, 7, RED)
    box(d, x - 1, y - 1, 3, 2, GOLD)
    angle = f * PI / 10
    box(d, x + round((r - 5) * math.cos(angle)), y + round((r - 5) * math.sin(angle) / 3), 3, 1, ICY)


def note(d, x, y, c):
    box(d, x, y, 2, 9, c)
    box(d, x, y, 6, 2, c)
    box(d, x + 5, y, 2, 3, c)
    oval(d, x - 4, y + 7, 6, 4, c)


def cocoa(f):
    im = Image.new("RGB", (W, H), "#56304b")
    d = ImageDraw.Draw(im)
    for x in range(0, W, 12):
        box(d, x, 0, 4, H, "#66304b")
    # За окном — снегопад, пластинка крутится, в кружке кто-то живёт.
    box(d, 9, 7, 148, 78, INK)
    glass = Image.new("RGB", (W, H))
    gd = ImageDraw.Draw(glass)
    gradient(gd, "23265a", "d07591", 0, 79)
    sky(gd, f, 70)
    for i in range(16):
        pine(gd, i * 13, 82, 21 + 17 * (i % 3), "#1d2240", "#28244b", "#6264a3")
    snow(gd, f, 106)
    im.paste(glass.crop((14, 11, 152, 80)), (14, 11))
    for x in (47, 119):
        box(d, x, 9, 4, 74, "#442744")
    box(d, 11, 33, 145, 3, "#442744")
    box(d, 7, 81, 151, 5, "#b46457")
    pine(d, 208, 99, 87, "#321c37", "#0d474c", "#308074")
    for i in range(17):
        y = 33 + (18 * i) % 61
        x = 206 + round((y - 10) * 0.28 * math.cos(3.3 * i))
        oval(d, x, y, 5, 6, (RED, GOLD, "#ff9da7")[i % 3])
        if (f // 8 + i) % 4 == 0:
            star(d, x + 2, y, 2, GOLD)
    star(d, 208, 17, 6, GOLD)
    lights(d, f, 4)
    t = math.sin(f * PI / 10)
    y = 58 + round(3 * t)
    oval(d, 65, 66, 55, 39, "#12535b", INK, 2)
    box(d, 69, 80, 48, 17, "#268472")
    for x in (79, 92, 105):
        star(d, x, 87, 3, CREAM)
    kitty(d, 92 + round(2 * math.cos(f * PI / 20)), y, f)
    for i in (0, 1, 2):
        p = (f + i * 26) % 80
        if p < 70:
            note(
                d, 124 + round(30 * p / 70 + 4 * math.sin(p / 7)), 68 - p * 2 // 3, (GOLD, ICY, "#ff8b89")[i]
            )
    box(d, 0, 96, W, 24, "#a44b43")
    box(d, 0, 98, W, 4, "#df784a")
    box(d, 0, 110, W, 3, "#783040")
    box(d, 0, 113, W, 8, "#4e2236")
    for x in (64, 105):
        oval(d, x, 90 + (3 if (t > 0) == (x == 64) else 0), 17, 10, CREAM, INK, 2)
    box(d, 137, 87, 87, 20, INK)
    box(d, 139, 89, 83, 16, "#ae605f")
    box(d, 139, 89, 83, 10, "#ed9e65")
    record(d, 173, 90, f, 30)
    oval(d, 204, 86, 9, 7, INK)
    d.line([(208, 88), (204, 95), (190, 93)], "#fff3c9", 2)
    box(d, 189, 92, 6, 3, INK)
    for n in range(4):
        box(d, 144 + n * 5, 101, 3, 2, GOLD if f // 5 % 4 >= n else "#66304b")
    # Снеговик-маршмеллоу выныривает из какао.
    a = round(13 * max(0, math.sin((f - 18) * PI / 46)))
    for i in range(3):
        h = (f + 13 * i) % 40
        oval(d, 29 + i * 6 + round(2 * math.sin(h / 4)), 73 - h // 2, 2, 4, "#f3d9bd")
    oval(d, 11, 82, 17, 17, RED, INK, 2)
    oval(d, 15, 86, 8, 8, "#5a2743")
    box(d, 21, 79, 31, 22, INK)
    oval(d, 21, 74, 31, 10, INK)
    oval(d, 23, 76, 27, 7, "#713038", CREAM)
    oval(d, 27, 78 - a, 18, 18, CREAM, INK)
    for x in (31, 40):
        box(d, x, 84 - a, 2, 2, INK)
    box(d, 35, 86 - a, 5, 2, "#ee7832")
    box(d, 21, 81, 31, 21, INK)
    box(d, 23, 82, 27, 18, RED)
    box(d, 23, 82, 4, 16, "#ff9675")
    star(d, 37, 91, 5, CREAM)
    return im


def disco(f):
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    gradient(d, "140f33", "764599", 0, H)
    for i in range(4):
        # Северное сияние
        prev = None
        for x in range(W):
            y = round(19 + 6 * i + 11 * math.sin(PI * (x / 63 + f / 40)) + 6 * math.cos(x / 27 + PI * f / 40))
            if prev:
                d.line([prev, (x, y)], ("#2e336d", "#435394", "#478d9b", "#76dec4")[i], 7 - i)
            prev = (x, y)
    sky(d, f, 78)
    for x in range(0, W, 17):
        pine(d, x, 92, 22 + (x * 7) % 29, INK, "#211c40", "#392a5e")
    box(d, 0, 87, W, 33, "#9ab8e9")
    box(d, 0, 92, W, 28, "#cbdcf8")
    lights(d, f, -2, 80)
    for x in (36, 204):
        beat = math.sin(f * PI / 10 + (PI if x > 100 else 0))
        y = 65 + round(5 * beat)
        box(d, x, 0, 1, 22, INK)
        oval(d, x - 10, 15, 21, 21, "#926cd3", INK)
        for i in range(4):
            for j in range(4):
                if i in (1, 2) or j in (1, 2):
                    box(
                        d,
                        x - 7 + i * 4,
                        18 + j * 4,
                        3,
                        3,
                        ("#5c448f", ICY, "#97b5f9", "#ff97d2")[(i + j + f // 4) % 4],
                    )
        star(d, x + 6, 20, 2 if beat < 0 else 4, ICY)
        for s in (-1, 1):
            d.line([(x, 80), (x + s * 23, y + round(s * 8 * beat))], INK, 3)
        oval(d, x - 18, 69, 37, 32, ICY, INK, 2)
        for i in (81, 88, 95):
            oval(d, x - 1, i, 4, 3, INK)
        box(d, x - 15, y + 7, 31, 7, RED)
        oval(d, x - 14, y - 14, 29, 26, CREAM, INK, 2)
        box(d, x - 15, y - 13, 30, 4, INK)
        box(d, x - 10, y - 21, 20, 10, INK)
        box(d, x - 9, y - 16, 18, 3, GOLD)
        for s in (-1, 1):
            box(d, x + s * 6 - 1, y - 3, 3, 3, INK)
        box(d, x - 1, y + 1, 10, 3, "#ff6a31")
        note(d, x + (23 if x == 36 else -23), 38 + round(3 * beat), GOLD)
    t = math.sin(f * PI / 10)
    oval(d, 92, 62, 54, 37, RUBY, INK, 2)
    kitty(d, 120 + round(3 * math.sin(f * PI / 20)), 53 + round(4 * t), f, glasses=True)
    box(d, 55, 85, 130, 35, INK)
    box(d, 57, 87, 126, 16, "#9557ad")
    box(d, 57, 104, 126, 2, "#e8869c")
    for j in range(29):
        h = 2 + round(8 * abs(math.sin(j * PI / 12 + f * PI / 10)) * abs(math.cos(j * 0.8 - f * PI / 20)))
        box(d, 63 + j * 4, 117 - h, 3, h, ("#ff95ab", GOLD, "#66e9d8")[j % 3])
    for s in (-1, 1):
        record(d, 120 + s * 38, 91, f * s)
        x = 119 + s * 30
        d.line([(120 + s * 16, 74), (x, 87)], RED, 9)
        oval(d, x - 9, 80 + round(3 * s * t), 17, 11, CREAM, INK, 2)
        box(d, 119 + s * 6, 88, 2, 12, INK)
        box(d, 117 + s * 6, 93 + round(t * 3 * s), 6, 3, GOLD)
    snow(d, f, 26, 1)
    return im


def deer(d, x, y, f):
    # Две пары копыт сгибаются в противофазе. Колокольчик на упряжи.
    t = math.sin(f * PI / 8)
    for i in (-1, 1):
        for s in (-1, 1):
            hip = (x + s * 10, y + 1)
            knee = (x + s * 13 + round(i * t * 6), y + 9 - round(s * i * t * 3))
            foot = (knee[0] + s * (5 + round(5 * t * i)), knee[1] + 4 - round(4 * t * i))
            d.line([hip, knee, foot], INK, 5)
            d.line([hip, knee, foot], "#854031" if i < 0 else "#cb7141", 3)
            box(d, foot[0] - 2, foot[1] - 1, 5, 4, INK)
    oval(d, x - 21, y - 8, 11, 7, CREAM, INK)
    oval(d, x - 17, y - 9, 35, 20, INK)
    oval(d, x - 15, y - 7, 31, 16, "#c87540")
    oval(d, x - 7, y + 3, 18, 6, "#efab64")
    for a, b in [(-10, -2), (-5, 0), (-2, -4)]:
        box(d, x + a, y + b, 2, 2, CREAM)
    d.line([(x + 10, y + 2), (x + 18, y - 13)], INK, 14)
    d.line([(x + 10, y + 2), (x + 18, y - 13)], "#d7854b", 10)
    d.line([(x + 8, y - 8), (x + 18, y - 3)], RUBY, 5)
    d.line([(x + 8, y - 9), (x + 18, y - 4)], RED, 3)
    oval(d, x + 14, y - 4, 6, 6, GOLD, INK)
    # Рога и уши
    for s in (0, 10):
        xx, yy = x + s + 13, y - 17
        for path in (
            [(xx, yy), (xx - 5, yy - 9), (xx - 5, yy - 14)],
            [(xx - 5, yy - 8), (xx - 10, yy - 10), (xx - 10, yy - 14)],
            [(xx - 5, yy - 10), (xx - 2, yy - 13)],
        ):
            d.line(path, "#f7b467", 3)
    oval(d, x + 1, y - 22, 13, 9, INK)
    oval(d, x + 3, y - 20, 9, 5, PINK)
    oval(d, x + 10, y - 23, 22, 18, INK)
    oval(d, x + 12, y - 21, 18, 14, "#e89451")
    oval(d, x + 21, y - 15, 16, 11, INK)
    oval(d, x + 22, y - 14, 13, 8, CREAM)
    oval(d, x + 30, y - 18, 9, 8, RED, INK)
    box(d, x + 32, y - 16, 3, 2, "#ffdac1")
    box(d, x + 20, y - 18, 4, 5, INK)
    box(d, x + 21, y - 18, 2, 2, CREAM)
    if f % 20 < 6:
        star(d, x + 42, y - 20, 2, GOLD)


def santa(d, x, y, f, p):
    # Точка отсчёта — лицо. Санта достаёт новый файл, подбрасывает и отпускает.
    def poly(pts, c):
        d.polygon([(x + a, y + b) for a, b in pts], c)

    def rect(a, b, w, h, c):
        box(d, x + a, y + b, w, h, c)

    def disc(a, b, w, h, c, stroke=None, border=1):
        oval(d, x + a, y + b, w, h, c, stroke, border)

    # Полозья, подарки и мешок
    for dx in (-30, 11):
        rect(dx, 24, 4, 8, GOLD)
    rect(-48, 31, 76, 3, GOLD)
    rect(-44, 31, 56, 1, CREAM)
    d.arc((x + 21, y + 21, x + 36, y + 33), -90, 100, GOLD, 3)
    disc(-47, -3, 36, 32, "#8d2846", INK, 2)
    disc(-44, -1, 28, 21, "#cc3051")
    rect(-41, -6, 16, 16, "#3cc6a7")
    rect(-36, -6, 4, 16, GOLD)
    rect(-47, 1, 17, 14, GOLD)
    rect(-43, 1, 3, 14, RED)
    rect(-29, 0, 13, 12, "#8a69e8")
    rect(-25, 0, 3, 12, CREAM)
    # Шуба и варежка.
    disc(-22, 1, 42, 30, RED, INK, 2)
    reach = min(1, max(0, (p - 2) / 6), max(0, (19 - p) / 11))
    hx, hy = x + 16 + round(10 * reach), y + 9 - round(15 * reach)
    d.line([(x + 9, y + 12), (hx, hy)], INK, 13)
    d.line([(x + 9, y + 12), (hx, hy)], RED, 9)
    oval(d, hx - 6, hy - 5, 12, 12, CREAM, INK)
    oval(d, hx - 2, hy - 6, 11, 11, "#368771", INK)
    # Борода и нос
    disc(-17, -13, 34, 32, INK)
    disc(-15, -11, 30, 28, CREAM)
    disc(-12, 2, 21, 18, CREAM)
    disc(-9, -12, 24, 18, "#f69d7d")
    rect(-7, -8, 20, 7, "#ffbb8d")
    rect(-3, -6, 3, 4, INK)
    rect(9, -6, 3, 4, INK)
    rect(-5, -9, 6, 2, CREAM)
    rect(8, -9, 5, 2, CREAM)
    disc(-7, -1, 8, 4, "#ee7672")
    disc(1, 2, 9, 8, "#811f41")
    disc(-5, 0, 12, 6, "#fffcf0")
    disc(7, 0, 12, 6, "#fffcf0")
    disc(4, -3, 7, 6, "#df6353")
    rect(5, -3, 3, 2, PINK)
    # Колпак
    bend = round(2 * math.cos(PI * f / 8))
    poly(
        [(-33, -9 + bend), (-26, -23), (-14, -29), (-3, -29), (9, -24), (15, -12), (-17, -10), (-19, -16)],
        INK,
    )
    poly(
        [(-30, -12 + bend), (-25, -22), (-14, -27), (-4, -27), (8, -22), (13, -12), (-15, -12), (-18, -19)],
        RED,
    )
    poly([(-18, -19), (-14, -23), (-11, -17), (6, -14), (-16, -11)], RUBY)
    rect(-17, -16, 34, 7, INK)
    rect(-16, -15, 32, 5, CREAM)
    disc(-37, -16 + bend, 11, 11, CREAM, INK)
    # Сани с золотым кантом
    poly(
        [(-51, 4), (-42, 5), (-35, 14), (15, 14), (19, 9), (31, 9), (24, 25), (18, 28), (-33, 28), (-42, 23)],
        INK,
    )
    poly(
        [
            (-49, 6),
            (-43, 7),
            (-35, 16),
            (16, 16),
            (21, 11),
            (28, 11),
            (22, 24),
            (16, 26),
            (-32, 26),
            (-40, 22),
        ],
        RUBY,
    )
    rect(-36, 17, 55, 5, RED)
    d.line(
        [
            (x - 49, y + 6),
            (x - 43, y + 7),
            (x - 36, y + 15),
            (x + 16, y + 15),
            (x + 21, y + 10),
            (x + 28, y + 10),
        ],
        GOLD,
        3,
    )
    for off in (-26, -11, 4):
        star(d, x + off, y + 21, 3, GOLD)
    return hx + 12, hy - 5


def video_page(d, x, y):
    # Белый лист с загнутым углом и знаком воспроизведения.
    box(d, x - 9, y - 11, 19, 23, INK)
    box(d, x - 7, y - 9, 15, 19, "#fffdf2")
    box(d, x - 7, y + 8, 15, 2, "#b2d8fa")
    box(d, x + 3, y - 9, 5, 5, "#84aede")
    d.polygon([(x - 4, y - 5), (x - 4, y + 6), (x + 5, y + 1)], RED)


def house(d, x, age):
    # Горловина трубы на высоте 79. Когда файл провалился, в доме загорается свет.
    lit = age >= 29
    box(d, x - 49, 98, 105, 22, "#442642")
    box(d, x - 10, 79, 21, 25, INK)
    box(d, x - 8, 81, 17, 19, "#b34c43")
    for k in range(4):
        box(d, x - 8, 83 + 4 * k, 17, 1, "#7f3946")
        box(d, x - 5 + (k % 2) * 8, 84 + 4 * k, 2, 3, "#7f3946")
    box(d, x - 14, 77, 29, 8, INK)
    box(d, x - 12, 79, 25, 4, "#e67b56")
    box(d, x - 13, 77, 27, 3, CREAM if lit else ICY)
    d.polygon([(x - 57, 106), (x - 39, 91), (x + 37, 91), (x + 58, 106)], "#722e43")
    d.polygon([(x - 57, 102), (x - 39, 90), (x + 37, 90), (x + 58, 102)], "#97b8e4")
    box(d, x - 39, 90, 77, 4, ICY)
    box(d, x - 57, 101, 115, 3, "#f1faff")
    for i in range(-48, 55, 8):
        box(d, x + i, 104, 2, 2, [RED, GOLD, "#42dbad"][i % 3] if lit else "#6c6489")
    for j in (-30, 0, 30):
        box(d, x + j - 10, 107, 21, 13, INK)
        box(d, x + j - 8, 108, 17, 12, "#fe9048" if lit else "#545378")
        box(d, x + j - 7, 109, 15, 10, "#ffe58f" if lit else "#3d4167")
        box(d, x + j - 1, 107, 2, 13, "#722e43")
        box(d, x + j - 9, 112, 19, 2, "#722e43")
    if 29 <= age < 39:
        a = age - 29
        for i in range(7):
            angle = PI * 0.08 + i * PI * 0.14
            star(
                d,
                x + round((5 + a * 2.7) * math.cos(angle)),
                75 - round((3 + a * 2.2) * math.sin(angle)),
                max(1, 3 - a // 3),
                GOLD if i % 2 else CREAM,
            )


def delivery(f):
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    gradient(d, "0d173a", "396aa0", 0, H)
    sky(d, f, 76)
    oval(d, 199, 7, 27, 27, "#ffeabc")
    oval(d, 207, 4, 25, 25, "#192e55")
    village(d, f, 106)
    for n in range(-1, 5):
        pine(d, n * 80 + 31 - f, 116, 44, "#15213f", "#1b4052", "#72acbf")
    snow(d, f, 55)
    p = f % 40
    sx, sy = 71 + round(4 * math.sin(PI * f / 40)), 36 + round(3 * math.sin(PI * f / 20))
    dx, dy = 167 + round(4 * math.sin(PI * f / 40)), 41 + round(4 * math.sin(PI * f / 8))
    for k in range(6):
        xx = sx - 44 - (k * 13 + 2 * f) % 32
        if xx > 0:
            star(d, xx, sy + 10 + (k * 7) % 23, 1 + (k + f // 4) % 2, GOLD)
    for j in (0, 4):
        d.line(
            [(sx + 20, sy + 15 + j), (sx + 45, sy + 17 + j), (dx - 10, dy + 9 + j), (dx + 12, dy - 4 + j)],
            "#f6b560",
            1,
        )
    deer(d, dx, dy, f)
    hand = santa(d, sx, sy, f, p)
    # Свободный полёт после броска. Дом за это время тоже движется.
    if 2 <= p <= 8:
        video_page(d, *hand)
    elif 8 < p < 31:
        release = f - p + 8
        x0 = 109 + round(4 * math.sin(PI * release / 40))
        y0 = 25 + round(3 * math.sin(PI * release / 20))
        t = (p - 8) / 19
        xx = round(x0 + (111 - x0) * t + 15 * math.sin(PI * t))
        yy = round(y0 + 51 * t * t + 10 * t * (t - 1))
        if p < 26:
            star(d, xx - 12, yy - 5, 2, GOLD)
            star(d, xx + 12, yy - 9, 1, CREAM)
        video_page(d, xx, yy)
    for i in range(-2, 3):
        age = p + i * 40
        house(d, 111 + 3 * (27 - age), age)
    snow(d, f, 13, 2, 2)
    return im


def landscape():
    """Тихая зимняя заставка без персонажей, только для ожидания ссылки."""
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    gradient(d, "201930", "463265", 0, H)
    rng = random.Random(7)
    for _ in range(72):
        x, y = rng.randrange(W), rng.randrange(95)
        if 52 < x < 188 and 25 < y < 72:
            continue
        d.point((x, y), rng.choice(["#9883bb", "#695888", "#bcadd3"]))
    for x, y in ((51, 21), (210, 62), (157, 15), (88, 76), (226, 17), (23, 48)):
        star(d, x, y, 1, "#b2a1cf")
    oval(d, 187, 14, 17, 17, "#ffe9b6")
    oval(d, 192, 12, 16, 16, "#271e3c")
    for x in range(-10, W + 10, 4):
        h = round(83 + 7 * math.sin(x / 22))
        box(d, x, h, 4, H - h, "#49396b")
    for x in range(-8, W + 8, 8):
        pine(d, x, 98, rng.randrange(12, 31), "#39335e", "#3c315d", "#66558c")
    for x in range(-8, W + 8, 3):
        h = round(96 + 3 * math.sin(x / 29))
        box(d, x, h, 3, H - h, "#73689b")
    # Две тёплые избушки на снежном склоне.
    for x, y in ((146, 103), (174, 99), (44, 104)):
        box(d, x - 10, y - 11, 23, 12, "#3d294f")
        box(d, x + 7, y - 18, 3, 7, "#362746")
        box(d, x + 6, y - 19, 5, 2, "#b2acd7")
        for i in range(3):
            box(d, x + 7 + i * 2, y - 22 - i * 3, i + 3, 1, "#8270a8")
        d.polygon([(x - 13, y - 10), (x - 7, y - 18), (x + 6, y - 18), (x + 15, y - 10)], "#b4add8")
        box(d, x - 13, y - 11, 29, 2, "#ede6ff")
        for k in (-7, 0, 7):
            box(d, x + k, y - 7, 4, 5, "#f29a60")
            box(d, x + k, y - 7, 3, 3, "#ffe39e")
    for x in (4, 18, 31, 66, 79, 112, 126, 199, 210, 231):
        pine(d, x, 108, rng.choice([17, 28, 34, 41]), "#302344", "#312447", "#8077ae")
    for x in range(W):
        h = round(106 + 4 * math.sin((x - 47) / 17))
        box(d, x, h, 1, H - h, "#978bc2")
        box(d, x, h, 1, 2, "#c0b9dc")
    for x, h in ((-3, 56), (22, 38), (91, 17), (230, 49), (252, 62)):
        pine(d, x, 118, h, "#1b1529", "#211933", "#6c629a")
    for x in range(W):
        h = round(115 + 3 * math.sin(x / 22))
        box(d, x, h, 1, H - h, "#66538b")
    im.resize((480, 240), Image.Resampling.NEAREST).save(ROOT / "ui/winter/valley.png", optimize=True)


def render(name, scene, bot=None):
    target = ROOT / "ui" / "winter"
    target.mkdir(parents=True, exist_ok=True)
    frames = [scene(f).resize((480, 240), Image.Resampling.NEAREST) for f in range(N)]
    frames[19 if name == "santa" else 0].save(target / f"{name}.png", optimize=True)
    path = target / f"{name}.gif"
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=50, loop=0, disposal=1)
    print(name, path.stat().st_size)
    if bot:
        import imageio_ffmpeg

        subprocess.run(
            [
                shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe(),
                "-y",
                "-v",
                "error",
                "-i",
                str(path),
                "-vf",
                "scale=960:480:flags=neighbor,format=yuv420p",
                "-c:v",
                "libx264",
                "-crf",
                "18",
                "-movflags",
                "+faststart",
                "-an",
                str(ROOT / "phone" / f"bot-{bot}-winter.mp4"),
            ],
            check=True,
        )


if __name__ == "__main__":
    render("sled", race, "hello")
    landscape()
    render("santa", delivery, "video")
    render("cocoa", cocoa, "audio")
    render("disco", disco)
