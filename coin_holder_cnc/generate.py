#!/usr/bin/env python3
"""
Challenge-coin holder (stepped, 4 rows) + carved center plaque
(US Navy LS crossed-keys rating mark, "LS1 Kelly") -- G-code generator
for a Onefinity CNC (Buildbotics controller).  All units INCHES.

Re-run after changing parameters:   python3 generate.py
Needs: pip install shapely matplotlib numpy
"""
import math, os
import numpy as np
from shapely.geometry import Polygon, LineString, Point, box, MultiLineString
from shapely.ops import unary_union, substring
from shapely import affinity
from matplotlib.textpath import TextPath
from matplotlib.font_manager import FontProperties

HERE = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------- parameters
NAME_TEXT = "LS1 Kelly"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"   # open letter shapes suit a 1/8in bit
TRACKING = 0.08        # extra space between letters (in, before scaling to size)

# Base (walnut or similar).  Blank must be pre-cut square to this size.
BASE_L, BASE_W, BASE_T = 22.0, 7.0, 1.0       # X length, Y depth, Z thickness
END_W = 0.75                                    # full-height end blocks
CENTER_W = 6.0                                  # full-height center block
N_SLOTS = 4                                     # coin slots per side, evenly spaced
SLOT_D = 0.375                                  # slot depth
SLOT_W = 6.0 / 25.4                             # slot width (2 passes of the ball nose)

# Plaque (maple/cherry, contrasting).  Blank 6" x 7" x 1/2".
PLQ_W, PLQ_H, PLQ_T = 5.25, 6.25, 0.50
PLQ_CORNER_R = 0.1875
PLQ_STOCK_W, PLQ_STOCK_H = 6.0, 7.0
RELIEF_D = 0.125                                # background depth (design raised)
POCKET_D = 0.25                                 # plaque pocket depth in base
POCKET_CLEAR = 0.008                            # per side fit clearance
TAB_W, TAB_H = 0.375, 0.125

# Tools: METRIC bits (G-code itself stays in inches).
# Feeds are set for semi-hardwoods (poplar, alder, soft maple, cherry);
# they are also fine for pine.  FEED_SCALE scales every feed at once
# (e.g. 0.8 for hard maple/walnut).  The Onefinity feed override works too.
MM = 1 / 25.4
FEED_SCALE = 1.0
T1 = dict(name="3.175 mm [1/8in] 2-flute BALL NOSE", d=3.175 * MM, ball=True,
          feed=70.0, plunge=20.0, rpm=18000,
          doc=0.0625,                 # 1.6 mm per pass
          stepover_rough=0.60,        # hidden floors / roughing layers
          stepover_finish=0.35,       # visible plaque background (~0.1 mm scallops)
          doc_pocket=0.085,           # hidden pocket floor: 2.2 mm passes
          stepover_pocket=0.75)       # hidden pocket floor: wide stepover
USE_DETAIL_BIT = False       # True = extra file B with a smaller flat bit (T2)
T2 = dict(name="2 mm 2-flute flat end mill [OPTIONAL detail]", d=2.0 * MM, ball=False,
          feed=40.0, plunge=12.0, rpm=24000, doc=0.06, stepover=0.40)
# A 1.5 mm detail bit also works: d=1.5*MM, feed=35, doc=0.045
for _t in (T1, T2):
    _t["feed"] *= FEED_SCALE
    _t["plunge"] *= FEED_SCALE
SAFE_Z = 0.10          # rapid height inside a job (nothing on top of the work!)
CLEAR_Z = 1.0


# ----------------------------------------------------------------- G-code
def _clean(t):
    return t.replace("(", "[").replace(")", "]")


class GCode:
    def __init__(self, title, tool, notes):
        self.tool = tool
        self.lines = [f"({_clean(title)})", f"(TOOL: {_clean(tool['name'])}, dia {tool['d']*25.4:.2f} mm = {tool['d']:.4f} in)"]
        self.lines += [f"({_clean(n)})" for n in notes]
        self.lines += ["G20 G90 G17 G94 (inches, absolute, XY plane, units/min)",
                       f"G0 Z{CLEAR_Z:.4f}",
                       f"M3 S{tool['rpm']} (router: set dial by hand if no spindle control)",
                       "G4 P3"]
        self.x = self.y = None
        self.z = CLEAR_Z
        self.moves = []          # (x0,y0,z0,x1,y1,z1,feed or None) for sim/time

    def _emit(self, code, x=None, y=None, z=None, f=None):
        x = self.x if x is None else x
        y = self.y if y is None else y
        z = self.z if z is None else z
        parts = [code]
        if x is not None and (self.x is None or abs(x - self.x) > 1e-5): parts.append(f"X{x:.4f}")
        if y is not None and (self.y is None or abs(y - self.y) > 1e-5): parts.append(f"Y{y:.4f}")
        if abs(z - self.z) > 1e-5: parts.append(f"Z{z:.4f}")
        if len(parts) == 1: return
        if f is not None: parts.append(f"F{f:.1f}")
        self.lines.append(" ".join(parts))
        if self.x is not None:
            self.moves.append((self.x, self.y, self.z, x, y, z, f))
        self.x, self.y, self.z = x, y, z

    def rapid_to(self, x, y):
        if self.x is not None and abs(x - self.x) < 1e-5 and abs(y - self.y) < 1e-5:
            return
        self._emit("G0", z=SAFE_Z)
        self._emit("G0", x=x, y=y)

    def feed(self, x, y, z, f=None):
        self._emit("G1", x, y, z, f if f is not None else self.tool['feed'])

    def plunge(self, z):
        self._emit("G1", z=z, f=self.tool['plunge'])

    def comment(self, s):
        self.lines.append(f"({_clean(s)})")

    def finish(self, path):
        self._emit("G0", z=CLEAR_Z)
        self.lines += ["M5", "M2"]
        with open(path, "w") as fh:
            fh.write("\n".join(self.lines) + "\n")

    def run_time_min(self):
        t = 0.0
        for x0, y0, z0, x1, y1, z1, f in self.moves:
            L = math.dist((x0, y0, z0), (x1, y1, z1))
            t += L / (f if f else 200.0)   # ~200 ipm rapids
        return t


def densify(coords, step=0.05):
    out = [coords[0]]
    for a, b in zip(coords[:-1], coords[1:]):
        L = math.dist(a, b)
        n = max(1, int(math.ceil(L / step)))
        for k in range(1, n + 1):
            out.append((a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n))
    return out


def _descend_to(g, z_from):
    """Rapid down to just above the already-cut floor."""
    if g.z > z_from + 0.02:
        g._emit("G0", z=z_from + 0.02)


def cut_closed(g, coords, z, z_from, ramp_len=1.0, floor_fn=None):
    """Cut a closed loop at depth z, ramping in from z_from along the path.
    Leaves the tool down at the end (caller decides on retract)."""
    pts = densify(list(coords), 0.03)
    if math.dist(pts[0], pts[-1]) > 1e-6:
        pts.append(pts[0])
    seg = [math.dist(a, b) for a, b in zip(pts[:-1], pts[1:])]
    per = sum(seg)
    if per < 1e-4:
        return
    rl = min(ramp_len, per * 0.5)
    g.rapid_to(*pts[0])
    _descend_to(g, z_from)
    def zf(sv, full):
        zz = z if full else z_from + (z - z_from) * min(1.0, sv / rl)
        if floor_fn is not None:
            zz = max(zz, floor_fn(sv % per))
        return zz
    s_ = 0.0
    for i in range(1, len(pts)):
        s_ += seg[i - 1]
        g.feed(pts[i][0], pts[i][1], zf(s_, False))
    s_ = 0.0
    for i in range(1, len(pts)):            # re-cut ramp section at full depth
        s_ += seg[i - 1]
        g.feed(pts[i][0], pts[i][1], zf(s_, True))
        if s_ >= rl:
            break


def _rotate_ring(ring, p):
    pts = list(ring)
    if math.dist(pts[0], pts[-1]) < 1e-9:
        pts = pts[:-1]
    arr = np.asarray(pts)
    i = int(np.argmin(((arr - p) ** 2).sum(1)))
    pts = pts[i:] + pts[:i]
    return pts + [pts[0]]


def _link_ok(g, z, target, allowed, max_link):
    if g.x is None or abs(g.z - z) > 1e-6:
        return False
    d = math.dist((g.x, g.y), target)
    if d < 1e-6:
        return True
    if max_link is not None and d > max_link:
        return False
    return allowed.covers(LineString([(g.x, g.y), target]))


def cut_rings_linked(g, rings, z, z_from, allowed, ramp_len, max_link=None):
    """Greedy nearest-ring order; stays down and feeds straight to the next
    ring whenever that link stays inside the area being cleared."""
    rem = [np.asarray(r) for r in rings if len(r) > 2]
    while rem:
        cur = np.array([g.x if g.x is not None else 0.0, g.y if g.y is not None else 0.0])
        dists = [((r - cur) ** 2).sum(1).min() for r in rem]
        k = int(np.argmin(dists))
        ring = _rotate_ring([tuple(p) for p in rem.pop(k)], cur)
        if _link_ok(g, z, ring[0], allowed, max_link):
            g.feed(ring[0][0], ring[0][1], z)
            for p in ring[1:]:
                g.feed(p[0], p[1], z)
        else:
            cut_closed(g, ring, z, z_from, ramp_len)
    g._emit("G0", z=SAFE_Z)


def cut_opens_linked(g, segs, z, z_from, allowed, max_link=0.4):
    rem = [list(s_) for s_ in segs if len(s_) > 1]
    while rem:
        cur = (g.x if g.x is not None else 0.0, g.y if g.y is not None else 0.0)
        best, bk, rev = 1e9, 0, False
        for k, s_ in enumerate(rem):
            d0, d1 = math.dist(cur, s_[0]), math.dist(cur, s_[-1])
            if d0 < best: best, bk, rev = d0, k, False
            if d1 < best: best, bk, rev = d1, k, True
        seg = rem.pop(bk)
        if rev: seg = seg[::-1]
        if _link_ok(g, z, seg[0], allowed, max_link):
            g.feed(seg[0][0], seg[0][1], z)
        else:
            g.rapid_to(*seg[0])
            _descend_to(g, z_from)
            g.plunge(z)
        for p in seg[1:]:
            g.feed(p[0], p[1], z)
    g._emit("G0", z=SAFE_Z)


def rings_of(geom):
    out = []
    if geom.is_empty:
        return out
    polys = getattr(geom, "geoms", [geom])
    for p in polys:
        if p.geom_type != "Polygon" or p.is_empty:
            continue
        out.append(list(p.exterior.coords))
        out += [list(i.coords) for i in p.interiors]
    return out


def lines_of(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [list(geom.coords)]
    if hasattr(geom, "geoms"):
        r = []
        for g_ in geom.geoms:
            r += lines_of(g_)
        return r
    return []


def nn_order(items, key_start):
    """Greedy nearest-neighbour ordering of paths to cut rapids."""
    items = list(items)
    out, cur = [], (0.0, 0.0)
    while items:
        i = min(range(len(items)), key=lambda k: math.dist(cur, key_start(items[k])))
        it = items.pop(i)
        out.append(it)
        cur = it[-1]
    return out


def offset_pocket_rings(region, tool_r, step):
    """Contour-parallel pocket rings for the tool center, outermost first."""
    rings, d = [], tool_r
    while True:
        sh = region.buffer(-d, join_style=1)
        if sh.is_empty or sh.area < 1e-7:
            break
        rings.append(rings_of(sh))
        d += step
    return rings


def depth_layers(total, max_doc):
    n = max(1, math.ceil(total / max_doc - 1e-9))
    return [-total * (k + 1) / n for k in range(n)]


# ----------------------------------------------------------------- artwork
def ellipse(cx, cy, rx, ry, n=96):
    return Polygon([(cx + rx * math.cos(2 * math.pi * k / n),
                     cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)])


SHAFT_LEN = 3.0    # bit end to bottom of bow; keys cross mid-way between bit and bow


def one_key(L=None):
    """US Navy LS (Logistics Specialist) key, standing vertical:
    E-shaped comb bit at bottom (y=0, teeth opening toward +x),
    elongated rounded-rectangle bow at top."""
    sw = 0.26                                   # shaft width
    bow_len, bow_w = 1.75, 0.95                 # bow outside
    if L is None:
        L = SHAFT_LEN + bow_w
    wall = 0.25                                 # bow wall thickness
    # bow lies crosswise to the shaft (T-shape): long axis along local x
    ha = (bow_len - bow_w) / 2
    yc = L - bow_w / 2
    bow_out = LineString([(-ha, yc), (ha, yc)]).buffer(bow_w / 2, quad_segs=24)
    bow_in = LineString([(-ha, yc), (ha, yc)]).buffer(bow_w / 2 - wall, quad_segs=24)
    bow = bow_out.difference(bow_in)
    y_bot = yc
    shaft = box(-sw / 2, 0.0, sw / 2, yc - bow_w / 2 + wall / 2)
    # comb bit: 3 teeth, 2 slots opening outward (+x)
    bit_len, bit_w = 0.80, 0.62
    x0, x1 = sw / 2 - 0.02, sw / 2 + bit_w
    bit = box(x0, 0.0, x1, bit_len)
    slot_w, slot_depth = 0.13, 0.36
    for yc in (bit_len * 0.30, bit_len * 0.66):
        bit = bit.difference(box(x1 - slot_depth, yc - slot_w / 2, x1 + 1, yc + slot_w / 2))
    k = unary_union([bow, shaft, bit])
    y_cross = (bit_len + y_bot - bow_w / 2) / 2  # cross mid-way along the bare shaft
    return affinity.translate(k, 0, -y_cross)


def crossed_keys():
    k1 = affinity.rotate(one_key(), 45, origin=(0, 0))
    k2 = affinity.scale(k1, -1, 1, origin=(0, 0))
    return unary_union([k1, k2]).buffer(0)


def _glyph(ch, font):
    tp = TextPath((0, 0), ch, size=1.0, prop=FontProperties(fname=font, size=1.0))
    shape = Polygon()
    for poly in tp.to_polygons():
        if len(poly) < 3:
            continue
        shape = shape.symmetric_difference(Polygon(poly).buffer(0))
    return shape.buffer(0)


def text_shape(s, font, tracking=0.0):
    from matplotlib.textpath import text_to_path
    prop = FontProperties(fname=font, size=1.0)
    parts, x = [], 0.0
    for ch in s:
        w = text_to_path.get_text_width_height_descent(ch, prop, ismath=False)[0]
        if ch != " ":
            parts.append(affinity.translate(_glyph(ch, font), x, 0))
        x += w + tracking
    return unary_union(parts).buffer(0)


def fit_into(geom, x0, y0, x1, y1):
    b = geom.bounds
    sc = min((x1 - x0) / (b[2] - b[0]), (y1 - y0) / (b[3] - b[1]))
    g = affinity.scale(geom, sc, sc, origin=(0, 0))
    b = g.bounds
    return affinity.translate(g, (x0 + x1) / 2 - (b[0] + b[2]) / 2,
                              (y0 + y1) / 2 - (b[1] + b[3]) / 2)


def rounded_rect(cx, cy, w, h, r):
    return box(cx - w / 2 + r, cy - h / 2 + r, cx + w / 2 - r, cy + h / 2 - r).buffer(
        r, quad_segs=16)


# ----------------------------------------------------------------- plaque jobs
def plaque_jobs():
    cx, cy = PLQ_STOCK_W / 2, PLQ_STOCK_H / 2
    plaque = rounded_rect(cx, cy, PLQ_W, PLQ_H, PLQ_CORNER_R)
    px0, py0 = cx - PLQ_W / 2, cy - PLQ_H / 2
    keys = fit_into(crossed_keys(), px0 + 0.45, py0 + 1.75, px0 + PLQ_W - 0.45, py0 + PLQ_H - 0.30)
    txt = text_shape(NAME_TEXT, FONT, TRACKING)
    b = txt.bounds
    Lb = _glyph("L", FONT).bounds
    cap = Lb[3] - Lb[1]
    # aim for ~0.75" caps, limited by plaque width
    sc = min(0.75 / cap, (PLQ_W - 0.7) / (b[2] - b[0]))
    txt = affinity.scale(txt, sc, sc, origin=(0, 0))
    b = txt.bounds
    txt = affinity.translate(txt, cx - (b[0] + b[2]) / 2, py0 + 0.40 - b[1])
    design = unary_union([keys, txt]).intersection(plaque)

    R, r = T1['d'] / 2, T2['d'] / 2
    bg = plaque.buffer(R + 0.06).difference(design)
    notes = [f"PLAQUE stock {PLQ_STOCK_W} x {PLQ_STOCK_H} x {PLQ_T} in",
             "ORIGIN X0 Y0 = front-left corner of stock, Z0 = TOP of stock",
             "Long side 7in runs along Y, front-to-back"]

    # --- file A: 6 mm: clear background, then cut out with tabs
    g = GCode("PLAQUE - 1/8 ball nose: background + cut out with tabs", T1,
              notes + [f"Cuts {PLQ_T + 0.03:.3f} in deep at the outline - bit needs 14mm+ flute length",
                       "Keep clamps outside the plaque outline + 1/2in"])
    allowed = bg.buffer(-R + 1e-4, join_style=1)
    prev = 0.0
    layers = depth_layers(RELIEF_D, T1['doc'])
    for z in layers:
        g.comment(f"background layer Z{z:.4f}")
        so = T1['stepover_finish'] if z == layers[-1] else T1['stepover_rough']
        rings = [rr for level in offset_pocket_rings(bg, R, T1['d'] * so)
                 for rr in level]
        cut_rings_linked(g, rings, z, prev, allowed, ramp_len=0.75)
        prev = z
    g.comment("cut out - continuous ramp down, 4 tabs")
    path = plaque.buffer(R, quad_segs=16).exterior
    per = path.length
    tab_pts = [(cx, py0 - R), (cx, py0 + PLQ_H + R), (px0 - R, cy), (px0 + PLQ_W + R, cy)]
    tab_s = [path.project(Point(p_)) for p_ in tab_pts]
    half = (TAB_W + T1['d']) / 2
    tab_top = -(PLQ_T - TAB_H)
    def floor_fn(sv):
        for ts in tab_s:
            dd = abs(sv - ts); dd = min(dd, per - dd)
            if dd < half:
                return tab_top
        return -99
    prev = 0.0
    for z in depth_layers(PLQ_T + 0.03, T1['doc']):
        cut_closed(g, list(path.coords), z, prev, ramp_len=2.0,
                   floor_fn=floor_fn if z < tab_top else None)
        prev = z
    g.finish(os.path.join(HERE, "plaque_ballnose_background_and_cutout.nc"))
    jobs = [g]

    if USE_DETAIL_BIT:
        # --- file B: 2 mm detail, only where the 6 mm could not reach
        g2 = GCode("PLAQUE B of 2 - OPTIONAL 2mm flat: crisp corners + square wall bottoms", T2,
                   notes + ["Run AFTER file A. Plaque is held by tabs - do not unclamp.",
                            "Re-zero Z on TOP of the stock - an uncut corner - after tool change"])
        cleared = bg.buffer(-R, join_style=1).buffer(R, join_style=1)
        rest = bg.difference(cleared.buffer(-0.003))
        rest = unary_union([p_ for p_ in getattr(rest, "geoms", [rest]) if p_.area > 2e-5])
        clip = rest.buffer(r + 0.01)
        allowed2 = bg.buffer(-r + 1e-4, join_style=1)
        segs = []
        d = r
        while d <= R + r:
            for rr in rings_of(bg.buffer(-d, join_style=1)):
                for ln in lines_of(LineString(rr).intersection(clip)):
                    if LineString(ln).length > 0.01:
                        segs.append(ln)
            d += T2['d'] * T2['stepover']
        prev = 0.0
        for z in depth_layers(RELIEF_D, T2['doc']):
            g2.comment(f"corners layer Z{z:.4f}")
            cut_opens_linked(g2, segs, z, prev, allowed2)
            prev = z
        g2.comment("square up the ball-nose fillet along every wall, final depth")
        fr, d = [], r
        while d < R + 1e-6:
            fr += rings_of(bg.buffer(-d, join_style=1))
            d += T2['d'] * T2['stepover']
        g2.tool = dict(g2.tool, feed=T2['feed'] * 0.8)
        cut_rings_linked(g2, fr, -RELIEF_D, -RELIEF_D + R, allowed2, ramp_len=0.3)
        g2.finish(os.path.join(HERE, "plaque_B_2mm_detail_optional.nc"))
        jobs.append(g2)
    return jobs, plaque, design


# ----------------------------------------------------------------- base job
def base_job():
    R = T1['d'] / 2
    pitch = BASE_W / N_SLOTS
    sections = [(END_W, (BASE_L - CENTER_W) / 2),
                ((BASE_L + CENTER_W) / 2, BASE_L - END_W)]
    notes = [f"BASE stock {BASE_L} x {BASE_W} x {BASE_T} in, pre-cut square",
             "ORIGIN X0 Y0 = FRONT-LEFT corner of stock, Z0 = TOP of stock",
             "Long side along X. Front is Y0."]
    g = GCode("BASE - coin slots and plaque pocket, 1/8 ball nose", T1, notes)

    # 1. coin slots: snake order, ramping end-to-end with the tool kept down
    g.comment("COIN SLOTS")
    jobs_ = []
    for i in range(N_SLOTS):
        secs = sections if i % 2 == 0 else sections[::-1]
        jobs_ += [(pitch * (i + 0.5), xa + R, xb - R) for xa, xb in secs]
    off = max(0.0, (SLOT_W - T1['d']) / 2)
    sf = T1['feed'] * 0.85
    for yc, x0, x1 in jobs_:
        cur = (g.x if g.x is not None else 0.0, g.y if g.y is not None else 0.0)
        if math.dist(cur, (x1, yc)) < math.dist(cur, (x0, yc)):
            x0, x1 = x1, x0
        ya, yb_ = yc - off, yc + off
        g.rapid_to(x0, ya)
        _descend_to(g, 0.0)
        for z in depth_layers(SLOT_D, T1['doc']):
            g.feed(x0, ya, g.z, sf)                 # step back to lane A
            g.feed(x1, ya, z, sf)                   # ramp down along lane A
            if off > 0:
                g.feed(x1, yb_, z, sf)              # step over to lane B
            g.feed(x0, yb_, z, sf)                  # flat back along lane B
        g.feed(x0, ya, -SLOT_D, sf)
        g.feed(x1, ya, -SLOT_D, sf)                 # flatten lane A ramp
        g._emit("G0", z=SAFE_Z)

    # 2. pocket for plaque in center block
    g.comment("PLAQUE POCKET")
    pocket = rounded_rect(BASE_L / 2, BASE_W / 2, PLQ_W + 2 * POCKET_CLEAR,
                          PLQ_H + 2 * POCKET_CLEAR, PLQ_CORNER_R + POCKET_CLEAR)
    allowed = pocket.buffer(-R + 1e-4, join_style=1)
    rings = [rr for level in offset_pocket_rings(pocket, R, T1['d'] * T1['stepover_pocket'])
             for rr in level]
    prev = 0.0
    for z in depth_layers(POCKET_D, T1['doc_pocket']):
        cut_rings_linked(g, rings, z, prev, allowed, ramp_len=1.0)
        prev = z
    g.finish(os.path.join(HERE, "base_slots_pocket_ballnose.nc"))
    return g


# ----------------------------------------------------------------- simulation
def simulate(gcodes, w, h, top_z, res, start=None):
    nx, ny = int(w / res) + 1, int(h / res) + 1
    hm = np.zeros((ny, nx)) if start is None else start.copy()
    for g in gcodes:
        rad = g.tool['d'] / 2
        k = int(math.ceil(rad / res))
        oy, ox = np.mgrid[-k:k + 1, -k:k + 1]
        rr2 = (ox * res) ** 2 + (oy * res) ** 2
        disk = rr2 <= rad ** 2 + 1e-9
        lift = (rad - np.sqrt(np.maximum(rad ** 2 - rr2, 0))) if g.tool.get("ball") else np.zeros_like(rr2)
        for x0, y0, z0, x1, y1, z1, f in g.moves:
            if f is None or min(z0, z1) >= 0:
                continue
            L = math.hypot(x1 - x0, y1 - y0)
            n = max(1, int(L / (res * 0.7)))
            for t in np.linspace(0, 1, n + 1):
                x, y, z = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t
                ci, cj = int(round(y / res)), int(round(x / res))
                i0, i1, j0, j1 = ci - k, ci + k + 1, cj - k, cj + k + 1
                a0, a1, b0, b1 = max(i0, 0), min(i1, ny), max(j0, 0), min(j1, nx)
                if a0 >= a1 or b0 >= b1:
                    continue
                sub = hm[a0:a1, b0:b1]
                m = disk[a0 - i0:a1 - i0, b0 - j0:b1 - j0]
                lf = lift[a0 - i0:a1 - i0, b0 - j0:b1 - j0]
                sub[m] = np.minimum(sub[m], z + lf[m])
    return hm


def render(hm, res, path, title, crop=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LightSource
    ls = LightSource(azdeg=315, altdeg=40)
    cmap = matplotlib.colormaps["copper"]
    rgb = ls.shade(hm, cmap=cmap, vert_exag=60, blend_mode="soft",
                   vmin=hm.min(), vmax=0)
    ny, nx = hm.shape
    fig_w = 10
    fig, ax = plt.subplots(figsize=(fig_w, fig_w * ny / nx + 0.6), dpi=130)
    ax.imshow(rgb, origin="lower", extent=[0, nx * res, 0, ny * res])
    ax.set_title(title)
    ax.set_xlabel("X (in)"); ax.set_ylabel("Y (in)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    pj, plaque, design = plaque_jobs()
    bj = base_job()
    for g, fn in [(j, f"plaque {'AB'[i]}") for i, j in enumerate(pj)] + [(bj, "base")]:
        print(f"{fn}: {len(g.lines)} lines, est. {g.run_time_min():.0f} min")
    import sys
    if "--nosim" not in sys.argv:
        res = 0.01
        hm = simulate(pj, PLQ_STOCK_W, PLQ_STOCK_H, 0, res)
        render(hm, res, os.path.join(HERE, "preview_plaque.png"),
               "Plaque - simulated result (blank 6 x 7)")
        res = 0.02
        hm = simulate([bj], BASE_L, BASE_W, 0, res)
        render(hm, res, os.path.join(HERE, "preview_base.png"),
               "Base - simulated result (top view, front = bottom edge)")
