#!/usr/bin/env python3
"""Draw the research figure on the home page.

    python3 scripts/make_figure.py

Writes assets/research-overview.svg (three panels, for wide screens) and
assets/research-overview-tall.svg (the same panels stacked, for phones).
The cells are placed from a fixed random seed, so the output does not
change between runs. Standard library only.
"""
import math
import os
import random

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

INK, SOFT, RULE = "#1c1b22", "#5f5c68", "#c9c6d0"

# cell types on a white ground (panels a and c)
MY, ER, LY = "#2f7fb8", "#d8572a", "#2a9d6f"
FAT, FAT_FILL, BONE = "#c08a00", "#f2c94c", "#6d7180"
EARLY, HSPC, OTHER = "#1d3f8f", "#c4317f", "#cdcad4"
ARTERY = "#c9485b"
# the same three markers as they look in a fluorescence image
MY_F, ER_F, LY_F = "#38cfe6", "#ff7043", "#5be08f"
SIGNAL = "#5ef0a0"


def n(x):
    """A number with one decimal at most."""
    s = f"{x:.1f}"
    if s.endswith(".0"):
        s = s[:-2]
    return "0" if s == "-0" else s


class Cell:
    def __init__(self, x, y, r, kind):
        self.x, self.y, self.r, self.kind = x, y, r, kind
        self.poly = None


class Blob:
    """A slightly irregular ellipse: an adipocyte, a piece of bone, a region."""

    def __init__(self, cx, cy, rx, ry, rng, wobble=0.06, rot=0.0):
        self.cx, self.cy, self.rx, self.ry, self.rot = cx, cy, rx, ry, rot
        self.h = [(k, wobble * rng.uniform(0.5, 1) / (k - 1), rng.uniform(0, math.tau))
                  for k in (2, 3, 4)]

    def _scale(self, th):
        return 1 + sum(a * math.sin(k * th + ph) for k, a, ph in self.h)

    def dist(self, x, y):
        """Distance to the edge, negative inside (measured along the radius)."""
        dx, dy = x - self.cx, y - self.cy
        c, s = math.cos(-self.rot), math.sin(-self.rot)
        lx, ly = dx * c - dy * s, dx * s + dy * c
        th = math.atan2(ly / self.ry, lx / self.rx)
        k = self._scale(th)
        edge = math.hypot(self.rx * k * math.cos(th), self.ry * k * math.sin(th))
        return math.hypot(lx, ly) - edge

    def outline(self, count=22):
        c, s = math.cos(self.rot), math.sin(self.rot)
        pts = []
        for i in range(count):
            th = math.tau * i / count
            k = self._scale(th)
            lx, ly = self.rx * k * math.cos(th), self.ry * k * math.sin(th)
            pts.append((self.cx + lx * c - ly * s, self.cy + lx * s + ly * c))
        return pts

    def path(self, count=22):
        return smooth(self.outline(count), closed=True)


def smooth(pts, closed):
    """Catmull-Rom spline through the points, written as cubic Beziers."""
    m = len(pts)
    d = f"M{n(pts[0][0])} {n(pts[0][1])}"
    last = m if closed else m - 1
    for i in range(last):
        if closed:
            p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % m], pts[(i + 2) % m]
        else:
            p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, m - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f"C{n(c1[0])} {n(c1[1])} {n(c2[0])} {n(c2[1])} {n(p2[0])} {n(p2[1])}"
    return d + ("Z" if closed else "")


def scatter(rng, x0, y0, x1, y1, classify, tries):
    """Throw darts. A dart stays if it is far enough from the ones before it."""
    cells, grid, size = [], {}, 20.0
    for _ in range(tries):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        got = classify(x, y)
        if got is None:
            continue
        kind, r = got
        gx, gy = int(x // size), int(y // size)
        near = (q for ix in (gx - 1, gx, gx + 1) for iy in (gy - 1, gy, gy + 1)
                for q in grid.get((ix, iy), ()))
        if all((x - q.x) ** 2 + (y - q.y) ** 2 >= ((r + q.r) / 2) ** 2 for q in near):
            cell = Cell(x, y, r, kind)
            cells.append(cell)
            grid.setdefault((gx, gy), []).append(cell)
    return cells


def cut(poly, nx, ny, c):
    """Keep the part of a convex polygon where nx*x + ny*y <= c."""
    out = []
    for i, (ax, ay) in enumerate(poly):
        bx, by = poly[(i + 1) % len(poly)]
        da, db = nx * ax + ny * ay - c, nx * bx + ny * by - c
        if da <= 0:
            out.append((ax, ay))
        if da * db < 0:
            t = da / (da - db)
            out.append((ax + t * (bx - ax), ay + t * (by - ay)))
    return out


def tessellate(cells, cap=0.76, sides=10):
    """Give each cell a polygon: a Voronoi cell weighted by size, capped in radius."""
    for p in cells:
        start = rng_angle(p)
        poly = [(p.x + cap * p.r * math.cos(start + math.tau * k / sides),
                 p.y + cap * p.r * math.sin(start + math.tau * k / sides)) for k in range(sides)]
        for q in cells:
            if q is p:
                continue
            dx, dy = q.x - p.x, q.y - p.y
            d = math.hypot(dx, dy)
            if d > cap * (p.r + q.r) + 1:
                continue
            w = p.r / (p.r + q.r)
            mx, my = p.x + dx * w, p.y + dy * w
            poly = cut(poly, dx / d, dy / d, dx / d * mx + dy / d * my)
            if len(poly) < 3:
                break
        p.poly = poly


def rng_angle(p):
    """A fixed pseudo-random angle for a cell, so the caps are not all aligned."""
    return (p.x * 12.9898 + p.y * 78.233) % math.tau


def outline_of(p, shrink):
    """A rounded outline inside the cell's polygon."""
    pts = [(p.x + (x - p.x) * shrink, p.y + (y - p.y) * shrink) for x, y in p.poly]
    kept = []
    for q in pts:
        if not kept or math.hypot(q[0] - kept[-1][0], q[1] - kept[-1][1]) > 1.1:
            kept.append(q)
    if len(kept) > 3 and math.hypot(kept[0][0] - kept[-1][0], kept[0][1] - kept[-1][1]) <= 1.1:
        kept.pop()
    m = len(kept)
    mid = [((kept[i][0] + kept[(i + 1) % m][0]) / 2, (kept[i][1] + kept[(i + 1) % m][1]) / 2)
           for i in range(m)]
    d = f"M{n(mid[-1][0])} {n(mid[-1][1])}"
    for i in range(m):
        d += f"Q{n(kept[i][0])} {n(kept[i][1])} {n(mid[i][0])} {n(mid[i][1])}"
    return d + "Z"


def outlines(cells, kind, shrink):
    return "".join(outline_of(p, shrink) for p in cells if p.kind == kind and len(p.poly) >= 3)


def dots(cells, kinds):
    """One path of very short strokes; with round caps each one is a dot."""
    return "".join(f"M{n(p.x)} {n(p.y)}h.01" for p in cells if p.kind in kinds)


def waves(rng, a, b, c):
    """A smooth field that varies slowly across a patch, used to clump cell types."""
    return lambda x, y: math.sin(x / 23 + a) + math.sin(y / 19 + b) + math.sin((x + y) / 31 + c)


def arrow(x1, y, x2):
    return (f'<path d="M{n(x1)} {n(y)}H{n(x2 - 0.6)}M{n(x2 - 5.5)} {n(y - 3.2)}L{n(x2)} {n(y)}'
            f'L{n(x2 - 5.5)} {n(y + 3.2)}" fill="none" stroke="{INK}" stroke-width="1.1" '
            f'stroke-linecap="round" stroke-linejoin="round"/>')


def text(x, y, s, cls="s", anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{n(x)}" y="{n(y)}" class="{cls}"{a}>{s}</text>'


def heading(letter, title):
    return text(0, 13, letter, "L") + text(20, 13, title, "T")


def frame(size_w, size_h):
    return (f'<rect x=".4" y=".4" width="{n(size_w - 0.8)}" height="{n(size_h - 0.8)}" rx="2" '
            f'fill="none" stroke="{RULE}" stroke-width=".8"/>')


# ---------------------------------------------------------------- panel a

def panel_a(rng):
    """Bone marrow in a multiplexed image, and what CelloType returns for it."""
    S, R = 140, 11.5
    fat = [Blob(41, 45, 22, 21, rng, 0.05), Blob(101, 93, 25, 23, rng, 0.05),
           Blob(98, 20, 14, 13, rng, 0.05)]
    bone = Blob(6, 134, 46, 29, rng, 0.12, rot=-0.5)

    def classify(x, y):
        if any(o.dist(x, y) < 0.6 * R + 0.8 for o in fat + [bone]):
            return None
        return "cell", R * rng.uniform(0.9, 1.12)

    cells = scatter(rng, -10, -10, S + 10, S + 10, classify, 40000)
    tessellate(cells)
    ery, lym = waves(rng, 0.4, 2.1, 4.0), waves(rng, 3.3, 5.2, 1.0)
    for p in cells:
        score = {"my": rng.gauss(0.5, 0.8), "er": ery(p.x, p.y) + rng.gauss(0, 0.7),
                 "ly": lym(p.x, p.y) + rng.gauss(-0.4, 0.7)}
        p.kind = max(score, key=score.get)

    defs = "".join(f'<path id="a-{k}" d="{outlines(cells, k, 0.86)}"/>' for k in ("my", "er", "ly"))
    defs += f'<path id="a-nu" d="{dots(cells, ("my", "er", "ly"))}"/>'
    defs += f'<path id="a-fat" d="{"".join(o.path() for o in fat)}"/>'
    defs += f'<path id="a-bone" d="{bone.path(26)}"/>'

    def use(ref, **attrs):
        a = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
        return f'<use xlink:href="#a-{ref}"{a}/>'

    image = (f'<g clip-path="url(#sq)"><rect width="{S}" height="{S}" fill="#0d0b14"/>'
             f'<g filter="url(#soft)">'
             + use("bone", fill="#3a3648")
             + use("fat", fill="#16131f", stroke="#cfc8ad", stroke_opacity=".55", stroke_width=".9")
             + use("nu", fill="none", stroke="#3f45c4", stroke_width="4.4", stroke_linecap="round",
                   opacity=".85")
             + "".join(use(k, fill=c, fill_opacity=".15", stroke=c, stroke_width="1.15")
                       for k, c in (("my", MY_F), ("er", ER_F), ("ly", LY_F)))
             + "</g></g>")
    result = (f'<g clip-path="url(#sq)"><rect width="{S}" height="{S}" fill="#fff"/>'
              + use("bone", fill=BONE, fill_opacity=".25", stroke=BONE, stroke_width="1.2")
              + use("fat", fill=FAT_FILL, fill_opacity=".22", stroke=FAT, stroke_width="1.2")
              + "".join(use(k, fill=c, fill_opacity=".2", stroke=c, stroke_width="1")
                        for k, c in (("my", MY), ("er", ER), ("ly", LY)))
              + "</g>" + frame(S, S))

    key = ""
    for i, (label, colour) in enumerate((("myeloid", MY), ("erythroid", ER), ("lymphoid", LY))):
        y = 44 + i * 17
        key += (f'<circle cx="357" cy="{y}" r="4.2" fill="{colour}" fill-opacity=".2" '
                f'stroke="{colour}"/>' + text(367, y + 4, label))
    key += (f'<circle cx="357" cy="107" r="4.6" fill="{FAT_FILL}" fill-opacity=".22" '
            f'stroke="{FAT}" stroke-width="1.2"/>' + text(367, 111, "adipocyte"))
    key += (f'<rect x="352.4" y="119.6" width="9.2" height="8.8" rx="2.5" fill="{BONE}" '
            f'fill-opacity=".25" stroke="{BONE}" stroke-width="1.2"/>' + text(367, 128, "bone"))

    body = (heading("a", "CelloType: segmentation and classification together")
            + f'<g transform="translate(0 28)">{image}</g>'
            + arrow(147, 98, 193) + text(170, 89, "CelloType", "s i", "middle")
            + f'<g transform="translate(200 28)">{result}</g>'
            + text(0, 184, "multiplexed image of bone marrow")
            + text(200, 184, "outline and type of every object")
            + key)
    return defs, body


# ---------------------------------------------------------------- panel b

def panel_b(rng):
    """A tumor in H&E, a text query, and the map TissueCraftAI generates."""
    S = 140
    nests = [Blob(40, 98, 52, 44, rng, 0.1, rot=0.3), Blob(132, 132, 30, 26, rng, 0.1)]
    aggregate = Blob(101, 39, 31, 27, rng, 0.1, rot=-0.3)

    def classify(x, y):
        if any(o.dist(x, y) < -1 for o in nests):
            return "tumor", rng.uniform(14.5, 17)
        if aggregate.dist(x, y) < 0:
            return "lym", rng.uniform(8.2, 9.4)
        if any(o.dist(x, y) < 5 for o in nests):
            return None
        return ("lym", rng.uniform(8.2, 9.2)) if rng.random() < 0.16 else ("fib", 17)

    cells = scatter(rng, -12, -12, S + 12, S + 12, classify, 40000)
    tessellate(cells)
    for p in cells:
        if p.kind == "tumor" and rng.random() < 0.5:
            p.kind = "tumor2"                       # second shade of pink
        if p.kind == "lym" and rng.random() < (0.62 if aggregate.dist(p.x, p.y) < 0 else 0.75):
            p.kind = "cd8"

    angle = math.radians(-32)
    ca, sa = math.cos(angle), math.sin(angle)
    fibres = ""
    for i in range(19):
        off = -12 + i * 11.5 + rng.uniform(-2, 2)
        pts = []
        for t in range(-84, 150, 13):
            o = off + 3.5 * math.sin(t / 17 + i * 1.3) + rng.uniform(-0.8, 0.8)
            pts.append((t * ca - o * sa, t * sa + o * ca))
        fibres += smooth(pts, closed=False)

    nuclei = ""
    for p in cells:
        if p.kind in ("tumor", "tumor2"):
            nuclei += (f'<ellipse cx="{n(p.x)}" cy="{n(p.y)}" rx="{n(rng.uniform(3.9, 4.9))}" '
                       f'ry="{n(rng.uniform(3.1, 3.8))}" '
                       f'transform="rotate({rng.randrange(180)} {n(p.x)} {n(p.y)})"/>')
    spindles = ""
    for p in cells:
        if p.kind == "fib":
            turn = math.degrees(angle) + rng.uniform(-14, 14)
            spindles += (f'<ellipse cx="{n(p.x)}" cy="{n(p.y)}" rx="5.2" ry="1.5" '
                         f'transform="rotate({n(turn)} {n(p.x)} {n(p.y)})"/>')

    defs = f'<path id="b-t1" d="{outlines(cells, "tumor", 0.94)}"/>'
    defs += f'<path id="b-t2" d="{outlines(cells, "tumor2", 0.94)}"/>'
    defs += f'<path id="b-ly" d="{outlines(cells, "lym", 0.9)}"/>'
    defs += f'<path id="b-cd8" d="{outlines(cells, "cd8", 0.9)}"/>'
    defs += ('<linearGradient id="bar"><stop offset="0" stop-color="#0b0a10"/>'
             f'<stop offset="1" stop-color="{SIGNAL}"/></linearGradient>')

    def use(ref, **attrs):
        a = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
        return f'<use xlink:href="#b-{ref}"{a}/>'

    he = (f'<g clip-path="url(#sq)"><rect width="{S}" height="{S}" fill="#f9e4ec"/>'
          f'<path d="{fibres}" fill="none" stroke="#eeb3cc" stroke-width="2.4" opacity=".7"/>'
          + "".join(f'<path d="{o.path()}" fill="#f4cbdd"/>' for o in nests)
          + use("t1", fill="#eeb0cd", stroke="#e095bb", stroke_width=".5")
          + use("t2", fill="#f1bcd5", stroke="#e095bb", stroke_width=".5")
          + use("ly", fill="#e3c4e0") + use("cd8", fill="#e3c4e0")
          + f'<g fill="#7b68b9" stroke="#49367f" stroke-width=".7">{nuclei}</g>'
          + f'<path d="{dots(cells, ("tumor", "tumor2"))}" fill="none" stroke="#3c2b73" '
            f'stroke-width="1.5" stroke-linecap="round" transform="translate(.9 -.6)"/>'
          + f'<path d="{dots(cells, ("lym", "cd8"))}" fill="none" stroke="#3f2d7b" '
            f'stroke-width="5.9" stroke-linecap="round"/>'
          + f'<g fill="#5d4c9c">{spindles}</g></g>')
    cards = "".join(f'<rect x="{d}" y="{-d}" width="{S}" height="{S}" rx="2" fill="#2b2933" '
                    f'stroke="#fff" stroke-width=".8"/>' for d in (8, 4))
    cd8_map = (cards + f'<g clip-path="url(#sq)"><rect width="{S}" height="{S}" fill="#0b0a10"/>'
               + "".join(use(k, fill="none", stroke="#fff", stroke_opacity=".07", stroke_width=".8")
                         for k in ("t1", "t2", "ly"))
               + '<g filter="url(#soft)">'
               + use("cd8", fill=SIGNAL, fill_opacity=".2", stroke=SIGNAL, stroke_width="1.5")
               + "</g></g>")

    query = (f'<rect x="146" y="50" width="120" height="33" rx="3" fill="#f5f3f8" stroke="{RULE}" '
             f'stroke-width=".8"/>'
             + text(206, 64, "predict CD8", "m", "middle")
             + text(206, 76.5, "protein expression", "m", "middle")
             + f'<path d="M206 83.4V111.4" stroke="{INK}" stroke-width="1.1" stroke-dasharray="2 2.4"/>')

    body = (heading("b", "TissueCraftAI: a molecular map from H&amp;E and a text query")
            + f'<g transform="translate(0 28)">{he}</g>'
            + text(206, 43, "text query", "s", "middle") + query
            + arrow(147, 112, 265) + text(206, 129, "TissueCraftAI", "s i", "middle")
            + f'<g transform="translate(272 28)">{cd8_map}</g>'
            + text(0, 184, "H&amp;E image of a tumor")
            + text(272, 184, "predicted map")
            + text(352, 184, "low", "x") + '<rect x="370" y="177" width="22" height="7" rx="1" '
              f'fill="url(#bar)" stroke="{RULE}" stroke-width=".5"/>' + text(396, 184, "high", "x"))
    return defs, body


# ---------------------------------------------------------------- panel c

def panel_c(rng, W, wide):
    """A stretch of bone marrow with the two neighborhoods from the atlas."""
    H, R = 150, 8.6
    bone = Blob(-14, 78, 58, 118, rng, 0.07)
    artery = (112, 58, 10.5)
    fx = W - 128
    fat = [Blob(fx - 44, 52, 19, 18, rng, 0.05), Blob(fx + 2, 96, 22, 21, rng, 0.05),
           Blob(fx + 40, 44, 17, 16, rng, 0.05), Blob(fx + 62, 108, 18, 17, rng, 0.05),
           Blob(fx - 52, 112, 15, 14, rng, 0.05)]
    reach = 104 if wide else 95                     # the narrow field has less room
    near_bone = Blob(84, 74, reach, 92, rng, 0.07)
    near_fat = Blob(fx + 4, 78, reach, 82, rng, 0.07)

    def classify(x, y):
        if bone.dist(x, y) < 4.2 or any(o.dist(x, y) < 4.2 for o in fat):
            return None
        if math.hypot(x - artery[0], y - artery[1]) < artery[2] + 6.2:
            return None
        touching_fat = any(o.dist(x, y) < 13 for o in fat)
        if near_bone.dist(x, y) < -6 and rng.random() < 0.5:
            return "early", R
        if near_fat.dist(x, y) < -4 and touching_fat and rng.random() < 0.45:
            return "hspc", R
        if rng.random() < 0.02:
            return ("early" if rng.random() < 0.6 else "hspc"), R
        return "other", R

    cells = scatter(rng, -6, -6, W + 6, H + 6, classify, 60000)

    defs = (f'<clipPath id="field"><rect width="{W}" height="{H}" rx="2"/></clipPath>'
            + "".join(f'<path id="c-{k}" d="{dots(cells, (k,))}"/>' for k in ("other", "early", "hspc")))
    lamellae = "".join(
        f'<path d="{Blob(-14, 78, 58 - g, 118 - g * 1.6, random.Random(3), 0.07).path()}" '
        f'fill="none" stroke="{BONE}" stroke-opacity=".5" stroke-width=".6"/>' for g in (9, 18, 27))
    field = (f'<g clip-path="url(#field)"><rect width="{W}" height="{H}" fill="#fff"/>'
             f'<path d="{bone.path(30)}" fill="{BONE}" fill-opacity=".25" stroke="{BONE}" '
             f'stroke-width="1.2"/>' + lamellae
             + f'<path d="{"".join(o.path() for o in fat)}" fill="{FAT_FILL}" fill-opacity=".22" '
               f'stroke="{FAT}" stroke-width="1.2"/>'
             + f'<circle cx="{artery[0]}" cy="{artery[1]}" r="{artery[2] - 1.8}" fill="#fbe6e8" '
               f'stroke="{ARTERY}" stroke-width="3.4"/>'
             + "".join(f'<use xlink:href="#c-{k}" fill="none" stroke="{c}" stroke-width="6.2" '
                       f'stroke-linecap="round"/>'
                       for k, c in (("other", OTHER), ("early", EARLY), ("hspc", HSPC)))
             + f'<path d="{near_bone.path(26)}" fill="none" stroke="{EARLY}" stroke-width="1.3" '
               f'stroke-dasharray="5 3.5"/>'
             + f'<path d="{near_fat.path(26)}" fill="none" stroke="{HSPC}" stroke-width="1.3" '
               f'stroke-dasharray="5 3.5"/>'
             + "</g>" + frame(W, H))

    def entry(x, y, colour, name, cell_label):
        return (f'<path d="M{x} {y - 4}h22" stroke="{colour}" stroke-width="1.3" '
                f'stroke-dasharray="5 3.5"/>' + text(x + 30, y, name, "T")
                + f'<circle cx="{x + 11}" cy="{y + 13}" r="3.1" fill="{colour}"/>'
                + text(x + 30, y + 17.5, cell_label))

    def structures(x, y, gap):
        out = (f'<circle cx="{x + 4}" cy="{y - 3.6}" r="3.1" fill="{OTHER}"/>'
               + text(x + 13, y, "other cells"))
        x += gap
        out += (f'<rect x="{x}" y="{y - 8}" width="9.2" height="8.8" rx="2.5" fill="{BONE}" '
                f'fill-opacity=".25" stroke="{BONE}" stroke-width="1.2"/>' + text(x + 15, y, "bone"))
        x += gap * 0.62
        out += (f'<circle cx="{x + 5}" cy="{y - 3.6}" r="3.6" fill="#fbe6e8" stroke="{ARTERY}" '
                f'stroke-width="2"/>' + text(x + 15, y, "arteriole"))
        x += gap * 0.86
        out += (f'<circle cx="{x + 5}" cy="{y - 3.6}" r="4.6" fill="{FAT_FILL}" fill-opacity=".22" '
                f'stroke="{FAT}" stroke-width="1.2"/>' + text(x + 15, y, "adipocyte"))
        return out

    body = heading("c", "Bone marrow atlas: which cells sit together") + f'<g transform="translate(0 28)">{field}</g>'
    if wide:
        x = W + 26
        body += (entry(x, 56, EARLY, "Arterio-endosteal neighborhood", "early myeloid cells")
                 + entry(x, 104, HSPC, "Adipocytic neighborhood", "early stem and progenitor cells (HSPCs)")
                 + structures(x, 162, 80))
        height = 28 + H
    else:
        body += (entry(0, 205, EARLY, "Arterio-endosteal neighborhood", "early myeloid cells")
                 + entry(0, 249, HSPC, "Adipocytic neighborhood", "early stem and progenitor cells (HSPCs)")
                 + structures(0, 297, 92))
        height = 301
    return defs, body, height


# ---------------------------------------------------------------- pages

STYLE = (f"text{{font-family:Helvetica,Arial,sans-serif;fill:{INK}}}"
         ".L{font-size:16px;font-weight:700}.T{font-size:13.5px}"
         f".s{{font-size:11.5px;fill:{SOFT}}}.x{{font-size:10px;fill:{SOFT}}}"
         f".i{{font-style:italic;fill:{INK}}}"
         f".m{{font-family:Menlo,Consolas,'DejaVu Sans Mono',monospace;font-size:10px;fill:{INK}}}")
SHARED = ('<clipPath id="sq"><rect width="140" height="140" rx="2"/></clipPath>'
          '<filter id="soft" x="-5%" y="-5%" width="110%" height="110%">'
          '<feGaussianBlur stdDeviation=".45"/></filter>')
ALT = ("Schematic in three panels. a, CelloType turns a multiplexed image of bone marrow into an "
       "outline and a type for every cell, adipocyte and piece of bone. b, TissueCraftAI takes an "
       "H&amp;E image of a tumor and the text query 'predict CD8 protein expression' and generates "
       "the CD8 map. c, In the bone marrow atlas, early myeloid cells sit near bone and arterioles "
       "and early stem and progenitor cells sit next to adipocytes.")


def page(width, height, defs, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'viewBox="0 0 {width} {n(height)}" width="{width}" height="{n(height)}" role="img" '
            'aria-labelledby="t">\n'
            f'<title id="t">{ALT}</title>\n'
            f'<style>{STYLE}</style>\n<defs>{SHARED}{defs}</defs>\n{body}\n</svg>\n')


def main():
    a_defs, a_body = panel_a(random.Random(11))
    b_defs, b_body = panel_b(random.Random(5))

    c_defs, c_body, c_h = panel_c(random.Random(23), 560, wide=True)
    body = (f'<g transform="translate(1 1)">{a_body}</g>\n'
            f'<g transform="translate(459 1)">{b_body}</g>\n'
            f'<g transform="translate(1 231)">{c_body}</g>')
    wide = page(880, 232 + c_h + 1, a_defs + b_defs + c_defs, body)

    c_defs, c_body, c_h = panel_c(random.Random(23), 420, wide=False)
    body = (f'<g transform="translate(1 1)">{a_body}</g>\n'
            f'<g transform="translate(1 219)">{b_body}</g>\n'
            f'<g transform="translate(1 437)">{c_body}</g>')
    tall = page(422, 438 + c_h + 1, a_defs + b_defs + c_defs, body)

    for name, svg in (("research-overview.svg", wide), ("research-overview-tall.svg", tall)):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as fh:
            fh.write(svg)
        print(f"{name}: {len(svg) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
