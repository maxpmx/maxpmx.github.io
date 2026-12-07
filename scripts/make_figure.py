#!/usr/bin/env python3
"""Draw the figures on the home page and write them into index.html.

    python3 scripts/make_figure.py

Each figure goes between a pair of comments in index.html, for example
<!--fig:lens--> and <!--/fig:lens-->. Whatever is between them is replaced.

The figures are inline SVG so that they can follow the day and night themes:
most colors are CSS classes and variables defined in style.css. Only the
"photographs" (the H&E stain and the fluorescence image) carry fixed colors.

The cells are placed from fixed random seeds, so the output does not change
between runs. Standard library only.
"""
import math
import os
import random
import re

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "index.html")


def n(x):
    """A number with one decimal at most."""
    s = f"{x:.1f}"
    if s.endswith(".0"):
        s = s[:-2]
    return "0" if s == "-0" else s


def r(x):
    """A whole number. The large figure uses these to keep the page small."""
    return str(int(round(x)))


class Cell:
    def __init__(self, x, y, size, kind):
        self.x, self.y, self.r, self.kind = x, y, size, kind
        self.poly = None
        self.place = ""


class Blob:
    """A slightly irregular ellipse: a tumor nest, an adipocyte, a piece of bone."""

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

    def path(self, count=22, f=n):
        return smooth(self.outline(count), closed=True, f=f)


def smooth(pts, closed, f=n):
    """Catmull-Rom spline through the points, written as cubic Beziers."""
    m = len(pts)
    d = f"M{f(pts[0][0])} {f(pts[0][1])}"
    for i in range(m if closed else m - 1):
        if closed:
            p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % m], pts[(i + 2) % m]
        else:
            p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, m - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f"C{f(c1[0])} {f(c1[1])} {f(c2[0])} {f(c2[1])} {f(p2[0])} {f(p2[1])}"
    return d + ("Z" if closed else "")


def scatter(rng, x0, y0, x1, y1, classify, tries, grid_size=20.0):
    """Throw darts. A dart stays if it is far enough from the ones before it."""
    cells, grid = [], {}
    for _ in range(tries):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        got = classify(x, y)
        if got is None:
            continue
        kind, size = got
        gx, gy = int(x // grid_size), int(y // grid_size)
        near = (q for ix in (gx - 1, gx, gx + 1) for iy in (gy - 1, gy, gy + 1)
                for q in grid.get((ix, iy), ()))
        if all((x - q.x) ** 2 + (y - q.y) ** 2 >= ((size + q.r) / 2) ** 2 for q in near):
            cell = Cell(x, y, size, kind)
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
        if p.poly == "skip":
            continue
        start = (p.x * 12.9898 + p.y * 78.233) % math.tau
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


def outline_of(p, shrink, f=n, merge=1.1):
    """A rounded outline inside the cell's polygon."""
    pts = [(p.x + (x - p.x) * shrink, p.y + (y - p.y) * shrink) for x, y in p.poly]
    kept = []
    for q in pts:
        if not kept or math.hypot(q[0] - kept[-1][0], q[1] - kept[-1][1]) > merge:
            kept.append(q)
    if len(kept) > 3 and math.hypot(kept[0][0] - kept[-1][0], kept[0][1] - kept[-1][1]) <= merge:
        kept.pop()
    m = len(kept)
    mid = [((kept[i][0] + kept[(i + 1) % m][0]) / 2, (kept[i][1] + kept[(i + 1) % m][1]) / 2)
           for i in range(m)]
    d = f"M{f(mid[-1][0])} {f(mid[-1][1])}"
    for i in range(m):
        d += f"Q{f(kept[i][0])} {f(kept[i][1])} {f(mid[i][0])} {f(mid[i][1])}"
    return d + "Z"


def outlines(cells, kind, shrink, f=n, merge=1.1):
    return "".join(outline_of(p, shrink, f, merge) for p in cells
                   if p.kind == kind and isinstance(p.poly, list) and len(p.poly) >= 3)


def dots(cells, kinds, f=n):
    """One path of very short strokes; with round caps each one is a dot."""
    return "".join(f"M{f(p.x)} {f(p.y)}h.01" for p in cells if p.kind in kinds)


def waves(a, b, c):
    """A smooth field that varies slowly across a patch, used to clump cell types."""
    return lambda x, y: math.sin(x / 23 + a) + math.sin(y / 19 + b) + math.sin((x + y) / 31 + c)


def use(ref, cls=None, **attrs):
    a = f' class="{cls}"' if cls else ""
    a += "".join(f' {k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    return f'<use href="#{ref}"{a}/>'


def arrow(x1, y, x2):
    return (f'<path class="ln" d="M{n(x1)} {n(y)}H{n(x2 - 0.6)}M{n(x2 - 5.5)} {n(y - 3.2)}'
            f'L{n(x2)} {n(y)}L{n(x2 - 5.5)} {n(y + 3.2)}"/>')


def text(x, y, s, cls=None, anchor=None):
    a = f' class="{cls}"' if cls else ""
    a += f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{n(x)}" y="{n(y)}"{a}>{s}</text>'


def frame(w, h):
    return f'<rect class="fr" x=".4" y=".4" width="{n(w - 0.8)}" height="{n(h - 0.8)}" rx="3"/>'


def svg(cls, w, h, body, label):
    return (f'<svg class="{cls}" viewBox="0 0 {n(w)} {n(h)}" role="img" aria-label="{label}" '
            f'focusable="false">{body}</svg>')


# ------------------------------------------------- the large figure ("lens")

def lens(rng):
    """One piece of tumor tissue, drawn four ways over the same cells.

    Layer 0 is the H&E stain, layer 1 a fluorescence image of predicted
    markers, layer 2 the cells outlined by type, layer 3 the same cells
    colored by the neighborhood they sit in. The page stacks the four layers
    and shows a slanted band of each.
    """
    W, H = 960, 420
    nests = [Blob(150, 268, 140, 118, rng, 0.12, rot=0.25), Blob(548, 122, 124, 92, rng, 0.12, rot=-0.15),
             Blob(852, 288, 122, 104, rng, 0.12, rot=0.2), Blob(470, 398, 96, 56, rng, 0.1)]
    aggregates = [Blob(330, 106, 66, 58, rng, 0.1), Blob(662, 322, 70, 58, rng, 0.1, rot=0.3)]
    vessels = [Blob(356, 268, 23, 15, rng, 0.08, rot=0.5), Blob(736, 164, 18, 12, rng, 0.08, rot=-0.4),
               Blob(905, 84, 20, 13, rng, 0.08), Blob(70, 78, 20, 13, rng, 0.08, rot=0.3)]

    def nearest(group, x, y):
        return min(o.dist(x, y) for o in group)

    def classify(x, y):
        if nearest(vessels, x, y) < 10:
            return None
        to_nest, to_agg = nearest(nests, x, y), nearest(aggregates, x, y)
        if to_nest < -2:
            if rng.random() < 0.045:
                return "t", rng.uniform(14.5, 16)             # a T cell inside the tumor
            return "tumor", rng.uniform(25, 30)
        if to_nest < 5:
            return None                                       # a clean edge around each nest
        if to_agg < 0:
            if to_agg < -22:
                return ("b", rng.uniform(14.5, 16)) if rng.random() < 0.85 else ("t", 15)
            return ("t", rng.uniform(14.5, 16)) if rng.random() < 0.8 else ("b", 15)
        if to_nest < 30:
            pick = rng.random()
            if pick < 0.3:
                return "mac", rng.uniform(21, 23.5)
            if pick < 0.55:
                return "t", rng.uniform(14.5, 16)
            return "fib", 30
        pick = rng.random()
        if pick < 0.08:
            return "t", rng.uniform(14.5, 16)
        if pick < 0.14:
            return "mac", rng.uniform(21, 23.5)
        return "fib", 36

    cells = scatter(rng, -24, -24, W + 24, H + 24, classify, 140000, grid_size=40.0)
    for p in cells:
        if p.kind == "fib":
            p.poly = "skip"                                   # drawn as a spindle, not a polygon
    tessellate(cells)
    for p in cells:
        if nearest(nests, p.x, p.y) < 0:
            p.place = "nest"
        elif nearest(aggregates, p.x, p.y) < 6:
            p.place = "agg"
        elif nearest(vessels, p.x, p.y) < 44:
            p.place = "peri"
        elif nearest(nests, p.x, p.y) < 32:
            p.place = "border"
        else:
            p.place = "stroma"

    def direction(x, y):
        """Which way the stroma runs: a slow drift that bends around the nearest structure."""
        drift = 0.2 + 0.55 * math.sin(x / 190 + 0.8) + 0.3 * math.sin(y / 130 + 2.0)
        vx, vy = math.cos(2 * drift), math.sin(2 * drift)
        d, o = min(((o.dist(x, y), o) for o in nests + aggregates + vessels), key=lambda t: t[0])
        gx = o.dist(x + 3, y) - o.dist(x - 3, y)
        gy = o.dist(x, y + 3) - o.dist(x, y - 3)
        tangent = math.atan2(gx, -gy)
        w = math.exp(-max(d, 0) / 55)
        vx, vy = (1 - w) * vx + w * math.cos(2 * tangent), (1 - w) * vy + w * math.sin(2 * tangent)
        return 0.5 * math.atan2(vy, vx)

    def in_stroma(x, y, margin):
        return (-30 < x < W + 30 and -30 < y < H + 30 and nearest(nests, x, y) > margin
                and nearest(aggregates, x, y) > margin - 2 and nearest(vessels, x, y) > margin + 2)

    def fibre(x, y):
        """Follow the stroma both ways from a seed and return one bundle."""
        def walk(sign):
            pts, px, py = [], x, y
            a = direction(px, py)
            hx, hy = sign * math.cos(a), sign * math.sin(a)
            for _ in range(9):
                px, py = px + 11 * hx, py + 11 * hy
                if not in_stroma(px, py, 3):
                    break
                pts.append((px, py))
                a = direction(px, py)
                dx, dy = math.cos(a), math.sin(a)
                if dx * hx + dy * hy < 0:
                    dx, dy = -dx, -dy
                hx, hy = dx, dy
            return pts
        pts = walk(-1)[::-1] + [(x, y)] + walk(1)
        if len(pts) < 4:
            return ""
        d, (px, py) = f"M{r(pts[0][0])} {r(pts[0][1])}", (round(pts[0][0]), round(pts[0][1]))
        for qx, qy in pts[1:]:
            qx, qy = round(qx), round(qy)
            d += f"l{qx - px} {qy - py}"
            px, py = qx, qy
        return d

    thick, thin = "", ""
    for gy in range(-10, H + 30, 44):
        for gx in range(-10, W + 30, 52):
            x, y = gx + rng.uniform(-16, 16), gy + rng.uniform(-14, 14)
            if in_stroma(x, y, 6):
                if rng.random() < 0.55:
                    thick += fibre(x, y)
                else:
                    thin += fibre(x, y)

    def spindles(place=None):
        d = ""
        for p in cells:
            if p.kind == "fib" and (place is None or p.place == place):
                a = direction(p.x, p.y) + rng.uniform(-0.15, 0.15)
                hx, hy = 7.5 * math.cos(a), 7.5 * math.sin(a)
                d += f"M{r(p.x - hx)} {r(p.y - hy)}l{r(2 * hx)} {r(2 * hy)}"
        return d

    kinds, places = ("tumor", "t", "b", "mac"), ("nest", "border", "agg", "peri", "stroma")
    shrink = {"tumor": 0.93, "t": 0.9, "b": 0.9, "mac": 0.9}
    defs, groups = "", {}
    for k in kinds:
        for pl in places:
            d = "".join(outline_of(p, shrink[k], r, 1.6) for p in cells
                        if p.kind == k and p.place == pl and isinstance(p.poly, list) and len(p.poly) >= 3)
            if d:
                defs += f'<path id="h-{k}-{pl}" d="{d}"/>'
                groups.setdefault(k, []).append(f"h-{k}-{pl}")
                groups.setdefault(pl, []).append(f"h-{k}-{pl}")
    for pl in ("border", "peri", "stroma"):
        defs += f'<path id="h-fib-{pl}" d="{spindles(pl)}"/>'
    defs += ('<g id="h-fib">' + "".join(use(f"h-fib-{pl}") for pl in ("border", "peri", "stroma")) + "</g>")
    for k in kinds:
        defs += f'<g id="h-{k}">' + "".join(use(i) for i in groups[k]) + "</g>"
    jitter = [Cell(p.x + rng.uniform(-1.6, 1.6), p.y + rng.uniform(-1.6, 1.6), 0, p.kind) for p in cells]
    defs += f'<path id="h-nu-tumor" d="{dots(jitter, ("tumor",), r)}"/>'
    defs += f'<path id="h-nu-small" d="{dots(cells, ("t", "b"), r)}"/>'
    defs += f'<path id="h-nu-mac" d="{dots(jitter, ("mac",), r)}"/>'
    defs += f'<path id="h-nests" d="{"".join(o.path(20, r) for o in nests)}"/>'
    defs += f'<path id="h-aggs" d="{"".join(o.path(16, r) for o in aggregates)}"/>'
    defs += f'<path id="h-lumen" d="{"".join(o.path(12, r) for o in vessels)}"/>'
    defs += ('<path id="h-peri" d="' + "".join(
        f"M{r(o.cx - 46)} {r(o.cy)}a46 46 0 1 0 92 0a46 46 0 1 0 -92 0" for o in vessels) + '"/>')
    blood = ""
    for o in vessels:
        for _ in range(4):
            a, k = rng.uniform(0, math.tau), rng.uniform(0, 0.55)
            blood += f"M{r(o.cx + k * o.rx * math.cos(a))} {r(o.cy + k * o.ry * math.sin(a))}h.01"
    defs += f'<path id="h-blood" d="{blood}"/>'
    defs += f'<path id="h-thick" d="{thick}"/><path id="h-thin" d="{thin}"/>'
    defs += '<filter id="h-bloom" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="3.2"/></filter>'

    def layer(i, body):
        return (f'<svg class="layer l{i}" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice" '
                f'aria-hidden="true" focusable="false">{body}</svg>')

    full = f'<rect width="{W}" height="{H}"'
    stain = layer(0, full + ' fill="#fbe6ee"/>'
                  + use("h-thick", fill="none", stroke="#f3bfd5", stroke_width="5", stroke_linecap="round",
                        stroke_linejoin="round")
                  + use("h-thin", fill="none", stroke="#e9a6c4", stroke_width="2", stroke_linecap="round",
                        stroke_linejoin="round")
                  + use("h-nests", fill="#f6cfe0")
                  + use("h-tumor", fill="#efb2ce", stroke="#dc8db6", stroke_width=".8")
                  + use("h-t", fill="#dfc4e4") + use("h-b", fill="#dfc4e4")
                  + use("h-mac", fill="#f5dfea", stroke="#e0a8c5", stroke_width=".8")
                  + use("h-lumen", fill="#fff4f5", stroke="#d87a9f", stroke_width="4")
                  + '<g fill="none" stroke-linecap="round">'
                  + use("h-blood", stroke="#e35d50", stroke_width="5.5")
                  + use("h-nu-tumor", stroke="#4d3a88", stroke_width="11.2")
                  + use("h-nu-tumor", stroke="#8674c4", stroke_width="8.8")
                  + use("h-nu-tumor", stroke="#3b2a72", stroke_width="2.3", transform="translate(1.7 -1.1)")
                  + use("h-nu-small", stroke="#3e2c7a", stroke_width="9.6")
                  + use("h-nu-mac", stroke="#6b59a9", stroke_width="8.4")
                  + use("h-fib", stroke="#5c4b9b", stroke_width="3.2") + "</g>")

    def marker(kind, colour):
        return use(f"h-{kind}", fill=colour, fill_opacity=".15", stroke=colour, stroke_width="1.7")

    glow = (full + ' fill="#06050a"/>' + use("h-fl", filter="url(#h-bloom)", opacity=".8")
            + '<g id="h-fl" fill="none" stroke-linecap="round">'
            + use("h-nu-tumor", stroke="#3445e0", stroke_width="9.4")
            + use("h-nu-small", stroke="#3445e0", stroke_width="8")
            + use("h-nu-mac", stroke="#3445e0", stroke_width="8")
            + use("h-fib", stroke="#2b38b8", stroke_width="3")
            + marker("tumor", "#ff3fa4") + marker("t", "#3dff9b") + marker("b", "#ffd23f")
            + marker("mac", "#ff8833") + use("h-lumen", stroke="#49d6ff", stroke_width="3.2") + "</g>")

    types = (full + ' class="plate"/>'
             + "".join(use(f"h-{k}", f"k k-{k}") for k in kinds)
             + use("h-fib", "kf k-fib") + use("h-fib", "kf2")
             + use("h-lumen", "kv"))

    hoods = (full + ' class="plate"/>'
             + use("h-nests", "under nb-nest") + use("h-aggs", "under nb-agg") + use("h-peri", "under nb-peri")
             + "".join("".join(use(i, f"nb nb-{pl}") for i in groups[pl]) for pl in places)
             + "".join(use(f"h-fib-{pl}", f"nbs nb-{pl}") for pl in ("border", "peri", "stroma"))
             + use("h-lumen", "nbv"))

    count = sum(1 for p in cells if -5 < p.x < W + 5 and -5 < p.y < H + 5)
    print(f"lens: {count} cells")
    return (f'<svg class="lens-defs" width="0" height="0" aria-hidden="true" focusable="false"><defs>{defs}</defs></svg>'
            + stain + layer(1, glow) + layer(2, types) + layer(3, hoods))


# ------------------------------------------------- CelloType panel

def cellotype(rng):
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
    ery, lym = waves(0.4, 2.1, 4.0), waves(3.3, 5.2, 1.0)
    for p in cells:
        score = {"my": rng.gauss(0.5, 0.8), "er": ery(p.x, p.y) + rng.gauss(0, 0.7),
                 "ly": lym(p.x, p.y) + rng.gauss(-0.4, 0.7)}
        p.kind = max(score, key=score.get)

    defs = "".join(f'<path id="a-{k}" d="{outlines(cells, k, 0.86)}"/>' for k in ("my", "er", "ly"))
    defs += f'<path id="a-nu" d="{dots(cells, ("my", "er", "ly"))}"/>'
    defs += f'<path id="a-fat" d="{"".join(o.path() for o in fat)}"/>'
    defs += f'<path id="a-bone" d="{bone.path(26)}"/>'
    defs += f'<clipPath id="a-sq"><rect width="{S}" height="{S}" rx="3"/></clipPath>'
    defs += '<filter id="a-soft" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation=".45"/></filter>'

    image = (f'<g clip-path="url(#a-sq)"><rect width="{S}" height="{S}" fill="#0d0b14"/><g filter="url(#a-soft)">'
             + use("a-bone", fill="#3a3648")
             + use("a-fat", fill="#16131f", stroke="#cfc8ad", stroke_opacity=".55", stroke_width=".9")
             + use("a-nu", fill="none", stroke="#3f45c4", stroke_width="4.4", stroke_linecap="round", opacity=".85")
             + "".join(use(f"a-{k}", fill=c, fill_opacity=".15", stroke=c, stroke_width="1.15")
                       for k, c in (("my", "#38cfe6"), ("er", "#ff7043"), ("ly", "#5be08f")))
             + "</g></g>")
    result = (f'<g clip-path="url(#a-sq)"><rect class="plate" width="{S}" height="{S}"/>'
              + use("a-bone", "p p-bone") + use("a-fat", "p p-fat")
              + "".join(use(f"a-{k}", f"p p-{k}") for k in ("my", "er", "ly"))
              + "</g>" + frame(S, S))

    key = ""
    for i, (label, k) in enumerate((("myeloid", "my"), ("erythroid", "er"), ("lymphoid", "ly"))):
        y = 16 + i * 17
        key += f'<circle class="p p-{k}" cx="357" cy="{y}" r="4.2"/>' + text(367, y + 4, label)
    key += '<circle class="p p-fat" cx="357" cy="79" r="4.6"/>' + text(367, 83, "adipocyte")
    key += '<rect class="p p-bone" x="352.4" y="91.6" width="9.2" height="8.8" rx="2.5"/>' + text(367, 100, "bone")

    body = (f"<defs>{defs}</defs>{image}"
            + arrow(147, 70, 193) + text(170, 61, "CelloType", "it", "middle")
            + f'<g transform="translate(200 0)">{result}</g>'
            + text(0, 156, "multiplexed image of bone marrow")
            + text(200, 156, "outline and type of every object") + key)
    return svg("fig", 420, 162, body,
               "A multiplexed image of bone marrow goes into CelloType, which returns every cell, "
               "adipocyte and piece of bone outlined and labeled by type.")


# ------------------------------------------------- TissueCraftAI panel

def tissuecraft(rng):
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
    defs += f'<clipPath id="b-sq"><rect width="{S}" height="{S}" rx="3"/></clipPath>'
    defs += '<filter id="b-soft" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation=".45"/></filter>'

    he = (f'<g class="stain" clip-path="url(#b-sq)"><rect width="{S}" height="{S}" fill="#f9e4ec"/>'
          f'<path d="{fibres}" fill="none" stroke="#eeb3cc" stroke-width="2.4" opacity=".7"/>'
          + "".join(f'<path d="{o.path()}" fill="#f4cbdd"/>' for o in nests)
          + use("b-t1", fill="#eeb0cd", stroke="#e095bb", stroke_width=".5")
          + use("b-t2", fill="#f1bcd5", stroke="#e095bb", stroke_width=".5")
          + use("b-ly", fill="#e3c4e0") + use("b-cd8", fill="#e3c4e0")
          + f'<g fill="#7b68b9" stroke="#49367f" stroke-width=".7">{nuclei}</g>'
          + f'<path d="{dots(cells, ("tumor", "tumor2"))}" fill="none" stroke="#3c2b73" '
            f'stroke-width="1.5" stroke-linecap="round" transform="translate(.9 -.6)"/>'
          + f'<path d="{dots(cells, ("lym", "cd8"))}" fill="none" stroke="#3f2d7b" '
            f'stroke-width="5.9" stroke-linecap="round"/>'
          + f'<g fill="#5d4c9c">{spindles}</g></g>')
    cards = "".join(f'<rect class="card" x="{d}" y="{-d}" width="{S}" height="{S}" rx="3"/>' for d in (8, 4))
    cd8_map = (cards + f'<g clip-path="url(#b-sq)"><rect width="{S}" height="{S}" fill="#0b0a10"/>'
               + "".join(use(f"b-{k}", fill="none", stroke="#fff", stroke_opacity=".07", stroke_width=".8")
                         for k in ("t1", "t2", "ly"))
               + '<g filter="url(#b-soft)">'
               + use("b-cd8", fill="#5ef0a0", fill_opacity=".2", stroke="#5ef0a0", stroke_width="1.5")
               + "</g></g>")

    query = ('<rect class="chipbox" x="146" y="30" width="120" height="33" rx="4"/>'
             + text(206, 44, "predict CD8", "mono", "middle")
             + text(206, 56.5, "protein expression", "mono", "middle")
             + '<path class="ln" d="M206 63.4V91.4" stroke-dasharray="2 2.4"/>')

    body = (f"<defs>{defs}</defs>"
            + f'<g transform="translate(0 8)">{he}</g>'
            + text(206, 23, "text query", None, "middle") + query
            + arrow(147, 92, 265) + text(206, 109, "TissueCraftAI", "it", "middle")
            + f'<g transform="translate(272 8)">{cd8_map}</g>'
            + text(0, 164, "H&amp;E image of a tumor")
            + text(272, 164, "predicted CD8 map"))
    return svg("fig", 422, 170, body,
               "An H&amp;E image of a tumor and the text query 'predict CD8 protein expression' go into "
               "TissueCraftAI, which returns a map of CD8.")


# ------------------------------------------------- atlas panel

def atlas(rng):
    """A stretch of bone marrow with the two neighborhoods from the atlas."""
    W, H, R = 420, 150, 8.6
    bone = Blob(-14, 78, 58, 118, rng, 0.07)
    artery = (112, 58, 10.5)
    fx = W - 128
    fat = [Blob(fx - 44, 52, 19, 18, rng, 0.05), Blob(fx + 2, 96, 22, 21, rng, 0.05),
           Blob(fx + 40, 44, 17, 16, rng, 0.05), Blob(fx + 62, 108, 18, 17, rng, 0.05),
           Blob(fx - 52, 112, 15, 14, rng, 0.05)]
    near_bone = Blob(84, 74, 95, 92, rng, 0.07)
    near_fat = Blob(fx + 4, 78, 95, 82, rng, 0.07)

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

    defs = (f'<clipPath id="c-field"><rect width="{W}" height="{H}" rx="3"/></clipPath>'
            + "".join(f'<path id="c-{k}" d="{dots(cells, (k,))}"/>' for k in ("other", "early", "hspc")))
    lamellae = "".join(
        f'<path class="lam" d="{Blob(-14, 78, 58 - g, 118 - g * 1.6, random.Random(3), 0.07).path()}"/>'
        for g in (9, 18, 27))
    field = (f'<g clip-path="url(#c-field)"><rect class="plate" width="{W}" height="{H}"/>'
             f'<path class="p p-bone" d="{bone.path(30)}"/>' + lamellae
             + f'<path class="p p-fat" d="{"".join(o.path() for o in fat)}"/>'
             + f'<circle class="art" cx="{artery[0]}" cy="{artery[1]}" r="{artery[2] - 1.8}"/>'
             + "".join(use(f"c-{k}", f"dot d-{k}") for k in ("other", "early", "hspc"))
             + f'<path class="hood d-early" d="{near_bone.path(26)}"/>'
             + f'<path class="hood d-hspc" d="{near_fat.path(26)}"/>'
             + "</g>" + frame(W, H))

    def entry(x, y, k, name, cell_label):
        return (f'<path class="hood d-{k}" d="M{x} {y - 4}h22"/>' + text(x + 30, y, name, "t")
                + f'<circle class="fill d-{k}" cx="{x + 11}" cy="{y + 13}" r="3.1"/>'
                + text(x + 30, y + 17.5, cell_label))

    def structures(x, y, gap):
        out = f'<circle class="fill d-other" cx="{x + 4}" cy="{y - 3.6}" r="3.1"/>' + text(x + 13, y, "other cells")
        x += gap
        out += f'<rect class="p p-bone" x="{x}" y="{y - 8}" width="9.2" height="8.8" rx="2.5"/>' + text(x + 15, y, "bone")
        x += gap * 0.62
        out += f'<circle class="art sm" cx="{x + 5}" cy="{y - 3.6}" r="3.6"/>' + text(x + 15, y, "arteriole")
        x += gap * 0.86
        out += f'<circle class="p p-fat" cx="{x + 5}" cy="{y - 3.6}" r="4.6"/>' + text(x + 15, y, "adipocyte")
        return out

    body = (f"<defs>{defs}</defs>{field}"
            + entry(0, 177, "early", "Arterio-endosteal neighborhood", "early myeloid cells")
            + entry(0, 221, "hspc", "Adipocytic neighborhood", "early stem and progenitor cells (HSPCs)")
            + structures(0, 269, 92))
    return svg("fig", 420, 274, body,
               "A stretch of bone marrow in which early myeloid cells sit near bone and an arteriole, "
               "and early stem and progenitor cells sit next to adipocytes.")


def main():
    figures = {
        "lens": lens(random.Random(41)),
        "cellotype": cellotype(random.Random(11)),
        "tissuecraft": tissuecraft(random.Random(5)),
        "atlas": atlas(random.Random(23)),
    }
    with open(PAGE, encoding="utf-8") as fh:
        page = fh.read()
    for name, markup in figures.items():
        pattern = re.compile(f"(<!--fig:{name}-->).*?(<!--/fig:{name}-->)", re.S)
        if not pattern.search(page):
            raise SystemExit(f"index.html has no <!--fig:{name}--> ... <!--/fig:{name}--> pair")
        page = pattern.sub(lambda m: m.group(1) + "\n" + markup + "\n" + m.group(2), page)
        print(f"{name}: {len(markup) / 1024:.0f} KB")
    with open(PAGE, "w", encoding="utf-8") as fh:
        fh.write(page)


if __name__ == "__main__":
    main()
