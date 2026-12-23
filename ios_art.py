"""Hibachi's sprites and the title label, made from the pictures of the player's own iPhone copy.

pieces(pages) gives {(name, scale): 16-bit picture as it lies on the Xbox 360 sheet}. Scale 2 is for the 4096 sheets, 1 for the 2048 ones.
"""
import struct

import numpy as np
from PIL import Image

PAGES = (47, 304)                                                # sprites, title
BEE = [("L%d" % i, b) for i, b in enumerate([
    (517, 607, 15, 119), (614, 704, 15, 118), (710, 800, 15, 118), (808, 895, 14, 117), (896, 990, 14, 118),
    (521, 608, 141, 245), (617, 704, 145, 250)])] + [("T%d" % i, b) for i, b in enumerate([
        (710, 795, 129, 214), (804, 892, 132, 219), (896, 990, 134, 219)])]
SPARKS = [(1247, 1472, 1353, 1511), (1373, 1472, 1457, 1505), (1152, 1472, 1229, 1515), (1664, 1278, 1859, 1355)]
PETALS = [(704, 224, 742, 264), (768, 224, 806, 264), (832, 224, 870, 264)]
LANCE = (2016, 1024, 2046, 1120)
LABEL = (513, 340, 807, 457)


def page(tga):
    """16-bit TGA of the iPhone version -> RGBA picture"""
    w, h = struct.unpack_from("<HH", tga, 12)
    v = np.frombuffer(tga, "<u2", w * h, 18).reshape(h, w).astype(np.int32)
    if not tga[17] & 0x20:
        v = v[::-1]
    c = [(v >> s & 31) * 255 // 31 for s in (10, 5, 0)]
    return Image.fromarray(np.dstack(c + [(v >> 15) * 255]).astype(np.uint8), "RGBA")


def hard(a, limit=128):
    """alpha on or off, nothing left where it is off"""
    out = np.zeros_like(a)
    m = a[..., 3] >= limit
    out[m, :3] = a[m, :3]
    out[m, 3] = 255
    return out


def colour16(a):
    c = (a[..., :3].astype(np.int32) * 31 + 127) // 255
    return ((a[..., 3] >= 128).astype(np.int32) << 15 | c[..., 0] << 10 | c[..., 1] << 5 | c[..., 2]).astype("<u2")


def sized(im, w, h, how=Image.LANCZOS):
    return np.array(im if im.size == (w, h) else im.resize((w, h), how), dtype=np.uint8)


def body(im, box):
    x0, x1, y0, y1 = box
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    a = np.array(im.crop((cx - 48, cy - 56, cx + 48, cy + 56)))
    m = np.zeros(a.shape[:2], bool)
    m[max(0, y0 - cy + 56):y1 - cy + 56, max(0, x0 - cx + 48):x1 - cx + 48] = True
    a[~m, 3] = 0
    return Image.fromarray(a)


def spark(im, box, scale):
    x0, y0, x1, y1 = box
    a = np.array(im.crop((x0, y0, x1 + 1, y1 + 1)))
    r, g, b = (a[..., i].astype(int) for i in range(3))
    a[(a[..., 3] > 0) & (b > r + 20) & (g > r)] = 0              # parts of the neighbours
    sh, sw = a.shape[:2]
    w, h = -(-sw // 16) * 16, -(-sh // 16) * 16
    c = np.zeros((h, w, 4), np.uint8)
    c[(h - sh) // 2:(h - sh) // 2 + sh, (w - sw) // 2:(w - sw) // 2 + sw] = a
    c = hard(c, 64)
    if scale == 2:
        return c
    q = c.reshape(h // 2, 2, w // 2, 2, 4).transpose(0, 2, 1, 3, 4).reshape(h // 2, w // 2, 4, 4)
    first = q[..., 3].argmax(2)                                  # the first visible one of four
    return hard(np.take_along_axis(q, first[..., None, None], 2)[:, :, 0], 64)


def petal(im, turn):
    a = np.array(im, dtype=np.float32) / 255.0
    a[..., :3] *= a[..., 3:]
    p = Image.fromarray((a * 255.0).clip(0, 255).astype(np.uint8), "RGBA").rotate(-turn * 22.5, resample=Image.BICUBIC, expand=True)
    a = np.array(p, dtype=np.float32) / 255.0
    rgb = np.zeros_like(a[..., :3])
    nz = a[..., 3] > 1e-6
    rgb[nz] = (a[..., :3][nz] / a[..., 3:][nz]).clip(0, 1)
    out = np.dstack([(rgb * 255.0).clip(0, 255).astype(np.uint8), (a[..., 3] * 255.0).clip(0, 255).astype(np.uint8)])
    out[out[..., 3] == 0] = 0
    p = Image.fromarray(out, "RGBA")
    w, h = p.size
    if w > 32:
        p = p.crop(((w - 32) // 2, 0, (w - 32) // 2 + 32, h))
    if h > 32:
        p = p.crop((0, (h - 32) // 2, p.width, (h - 32) // 2 + 32))
    c = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    c.paste(p, ((32 - p.width) // 2, (32 - p.height) // 2), p)
    a = np.array(c)
    a[a[..., 3] == 0] = 0
    return Image.fromarray(a, "RGBA")


def pieces(pages):
    im, title = (pages[n] for n in PAGES)
    out = {}

    def put(name, scale, a, turned=True, cut=False):
        v = colour16(a & 0xF8 | a >> 5 if cut else a)
        out[name, scale] = v.T[::-1, ::-1] if turned else v[::-1]  # the sheets lie on their side, bottom row first

    lance = Image.new("RGBA", (32, 96), (0, 0, 0, 0))
    lance.paste(im.crop(LANCE), (1, 0))
    for s in (2, 1):
        for k in range(24):
            x, y = 96 * (k % 5), 96 * (k // 5)
            put("bee%d" % k, s, hard(sized(im.crop((x, y, x + 96, y + 96)), 48 * s, 48 * s)))
        for name, box in BEE:
            a = np.array(body(im, box))
            if s == 1 and name in ("L1", "L4", "L5"):            # these three sit one pixel lower on the small sheet
                a = np.roll(a, 1, 0)
            put(name, s, hard(sized(Image.fromarray(a), 48 * s, 56 * s)))
        shot = im.crop((480, 32, 512, 64))
        two = Image.new("RGBA", (48, 32), (0, 0, 0, 0))
        two.alpha_composite(shot, (1, 0))
        two.alpha_composite(shot, (15, 0))
        put("shot", s, hard(sized(shot, 16 * s, 16 * s)))
        put("shots", s, hard(sized(two, 24 * s, 16 * s)))
        put("pod", s, hard(sized(im.crop((776, 1702, 808, 1766)), 16 * s, 32 * s)))
        for i, box in enumerate(SPARKS):
            put("spark%d" % i, s, spark(im, box, s))
        for f, box in enumerate(PETALS):
            p = im.crop(box).resize((22, 23), Image.LANCZOS)
            for t in range(16):
                a = sized(petal(p, t), 32 * s, 32 * s)
                a[a[..., 3] == 0] = 0
                put("petal%d.%d" % (t, f), s, a)
        put("lance", s, hard(sized(lance, 16 * s, 48 * s)))
        bee = im.crop((0, 0, 96, 96))
        bee = bee.crop(bee.getbbox())
        a = sized(bee, 32 * s, round(bee.height * 32 * s / bee.width))
        c = np.zeros((40 * s, 32 * s, 4), np.uint8)
        y = (12 + (51 - round(62 * 64 / 92)) // 2) * s // 2
        c[y:y + len(a)] = hard(a, 96)[:len(c) - y]
        put("portrait", s, c, cut=True)
    a = np.array(title.crop(LABEL))
    r, g, b = (a[..., i].astype(int) for i in range(3))
    a[~((b - r > 70) & (b > 150) | (np.minimum(np.minimum(r, g), b) > 215)), 3] = 0   # white, blue and light blue only
    a = hard(sized(Image.fromarray(a), 212, 84))
    put("label", 2, a)
    put("label", 1, sized(Image.fromarray(a), 106, 42))
    c = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    b = bee.resize((round(bee.width * 25 / bee.height), 25), Image.LANCZOS)
    c.paste(b, ((64 - b.width) // 2, 5))
    put("icon", 1, hard(np.array(c)), False)
    return out
