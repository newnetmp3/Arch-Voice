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
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"

# Base (walnut or similar).  Blank must be pre-cut square to this size.
BASE_L, BASE_W, BASE_T = 22.0, 7.0, 1.75      # X length, Y depth, Z thickness
END_W = 0.75                                    # full-height end blocks
CENTER_W = 6.0                                  # full-height center block
N_TIERS = 4                                     # coin rows, front -> back
STEP_H = 0.375                                  # height of each step
SLOT_W_TOOL = 0.25                              # slot = one pass of 1/4" bit
SLOT_D = 0.25                                   # slot depth below tier top
BACK_SLOT_Y = 6.0                               # slot centerline on top tier

# Plaque (maple/cherry, contrasting).  Blank 6" x 7" x 1/2".
PLQ_W, PLQ_H, PLQ_T = 5.25, 6.25, 0.50
PLQ_CORNER_R = 0.1875
PLQ_STOCK_W, PLQ_STOCK_H = 6.0, 7.0
RELIEF_D = 0.125                                # background depth (design raised)
POCKET_D = 0.25                                 # plaque pocket depth in base
POCKET_CLEAR = 0.008                            # per side fit clearance
TAB_W, TAB_H = 0.30, 0.10

# Tools
T1 = dict(name='1/4" 2-flute flat end mill (upcut or compression)', d=0.25,
          feed=60.0, plunge=15.0, rpm=18000)
T2 = dict(name='1/16" 2-flute flat end mill', d=0.0625,
          feed=30.0, plunge=8.0, rpm=20000)
SAFE_Z = 0.25
CLEAR_Z = 1.0


# ----------------------------------------------------------------- G-code
def _clean(t):
    return t.replace("(", "[").replace(")", "]")


class GCode:
    def __init__(self, title, tool, notes):
        self.tool = tool
        self.lines = [f"({_clean(title)})", f"(TOOL: {_clean(tool['name'])}, dia {tool['d']:.4f} in)"]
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


def cut_closed(g, coords, z, z_from, ramp_len=1.0, floor_fn=None):
    """Cut a closed loop at depth z, ramping in from z_from along the path."""
    pts = densify(list(coords), 0.03)
    if math.dist(pts[0], pts[-1]) > 1e-6:
        pts.append(pts[0])
    seg = [math.dist(a, b) for a, b in zip(pts[:-1], pts[1:])]
    per = sum(seg)
    if per < 1e-4:
        return
    rl = min(ramp_len, per * 0.5)
    g.rapid_to(*pts[0])
    g._emit("G1", z=z_from + 0.0, f=g.tool['plunge'])
    s = 0.0
    def zf(sv, full):
        zz = z if full else z_from + (z - z_from) * min(1.0, sv / rl)
        if floor_fn is not None:
            zz = max(zz, floor_fn(sv % per))
        return zz
    # loop once with ramp, then re-cut ramp section at full depth
    for i in range(1, len(pts)):
        s += seg[i - 1]
        g.feed(pts[i][0], pts[i][1], zf(s, False))
    s2 = 0.0
    for i in range(1, len(pts)):
        s2 += seg[i - 1]
        g.feed(pts[i][0], pts[i][1], zf(s2, True))
        if s2 >= rl:
            break
    g._emit("G0", z=SAFE_Z)


def cut_open(g, coords, z):
    pts = densify(list(coords), 0.5)
    g.rapid_to(*pts[0])
    g.plunge(z)
    for p in pts[1:]:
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


def text_shape(s, font):
    tp = TextPath((0, 0), s, size=1.0, prop=FontProperties(fname=font))
    shape = Polygon()
    for poly in tp.to_polygons():
        if len(poly) < 3:
            continue
        p = Polygon(poly).buffer(0)
        shape = shape.symmetric_difference(p)
    return shape.buffer(0)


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
    txt = text_shape(NAME_TEXT, FONT)
    b = txt.bounds
    # cap height ~0.72 em for this font; aim for ~0.75" caps, limit width
    sc = min(0.75 / 0.72, (PLQ_W - 0.7) / (b[2] - b[0]))
    txt = affinity.scale(txt, sc, sc, origin=(0, 0))
    b = txt.bounds
    txt = affinity.translate(txt, cx - (b[0] + b[2]) / 2, py0 + 0.40 - b[1])
    design = unary_union([keys, txt]).intersection(plaque)

    R, r = T1['d'] / 2, T2['d'] / 2
    bg = plaque.buffer(R + 0.06).difference(design)
    notes = [f"PLAQUE stock {PLQ_STOCK_W} x {PLQ_STOCK_H} x {PLQ_T} in",
             "ORIGIN X0 Y0 = front-left corner of stock, Z0 = TOP of stock",
             "Long side (7in) runs along Y (front-to-back)"]

    # --- job 1: 1/4 clear background
    g = GCode("PLAQUE 1 of 3 - clear background with 1/4in", T1, notes)
    prev = 0.0
    for z in depth_layers(RELIEF_D, 0.0625):
        g.comment(f"layer Z{z:.4f}")
        rings = [rr for level in offset_pocket_rings(bg, R, 0.10) for rr in level]
        for rr in nn_order(rings, lambda c: c[0]):
            cut_closed(g, rr, z, prev + 0.01, ramp_len=0.75)
        prev = z
    g.finish(os.path.join(HERE, "plaque_1_background_quarter_inch.nc"))
    jobs = [g]

    # --- job 2: 1/16 detail (rest machining + wall finish)
    g2 = GCode("PLAQUE 2 of 3 - detail/cleanup with 1/16in", T2,
               notes + ["Re-zero Z on TOP of stock (an uncut corner) after tool change"])
    cleared = bg.buffer(-R, join_style=1).buffer(R, join_style=1)
    rest = bg.difference(cleared.buffer(-0.003))
    clip = rest.buffer(r + 0.01)
    paths = []
    d = r
    first = True
    while d <= R + 0.03:
        sh = bg.buffer(-d, join_style=1)
        for rr in rings_of(sh):
            if first:
                paths.append(("closed", rr))
            else:
                for ln in lines_of(LineString(rr).intersection(clip)):
                    if LineString(ln).length > 0.01:
                        paths.append(("open", ln))
        first = False
        d += 0.025
    ordered = _order_tagged(paths)
    prev = 0.0
    for z in depth_layers(RELIEF_D, 0.025):
        g2.comment(f"layer Z{z:.4f}")
        for kind, pts in ordered:
            if kind == "closed":
                cut_closed(g2, pts, z, prev + 0.005, ramp_len=0.4)
            else:
                cut_open(g2, pts, z)
        prev = z
    g2.finish(os.path.join(HERE, "plaque_2_detail_sixteenth_inch.nc"))
    jobs.append(g2)

    # --- job 3: profile cut-out with tabs
    g3 = GCode("PLAQUE 3 of 3 - cut out plaque with 1/4in (4 tabs)", T1,
               notes + ["Re-zero Z on TOP of stock after tool change",
                        f"Cuts {PLQ_T + 0.02:.3f} deep - use a spoilboard"])
    path = plaque.buffer(R, quad_segs=16).exterior
    per = path.length
    tab_pts = [(cx, py0 - R), (cx, py0 + PLQ_H + R), (px0 - R, cy), (px0 + PLQ_W + R, cy)]
    tab_s = [path.project(Point(p)) for p in tab_pts]
    half = (TAB_W + T1['d']) / 2
    tab_top = -(PLQ_T - TAB_H)
    def floor_fn(s):
        for ts in tab_s:
            dd = abs(s - ts); dd = min(dd, per - dd)
            if dd < half:
                return tab_top
        return -99
    prev = 0.0
    for z in depth_layers(PLQ_T + 0.02, 0.13):
        cut_closed(g3, list(path.coords), z, prev, ramp_len=1.5,
                   floor_fn=floor_fn if z < tab_top else None)
        prev = z
    g3.finish(os.path.join(HERE, "plaque_3_cutout_quarter_inch.nc"))
    jobs.append(g3)
    return jobs, plaque, design


def _order_tagged(paths):
    out, cur, items = [], (0.0, 0.0), list(paths)
    while items:
        i = min(range(len(items)), key=lambda k: math.dist(cur, items[k][1][0]))
        it = items.pop(i)
        out.append(it)
        cur = it[1][-1]
    return out


# ----------------------------------------------------------------- base job
def base_job():
    R = T1['d'] / 2
    tier_d = BASE_W / N_TIERS
    tops = [-(N_TIERS - 1 - i) * STEP_H for i in range(N_TIERS)]  # front lowest
    sections = [(END_W, (BASE_L - CENTER_W) / 2),
                ((BASE_L + CENTER_W) / 2, BASE_L - END_W)]
    notes = [f"BASE stock {BASE_L} x {BASE_W} x {BASE_T} in (pre-cut square)",
             "ORIGIN X0 Y0 = FRONT-LEFT corner of stock, Z0 = TOP of stock",
             "Long side along X. Front (low step) is Y0.",
             "Tool leaves the stock past the front edge (Y<0) - keep that edge clear of clamps"]
    g = GCode("BASE - steps, coin slots, plaque pocket (1/4in end mill)", T1, notes)

    # 1. stepped tiers: zigzag along Y, starting in air in front of the stock
    g.comment("STEPS")
    max_d = -min(tops)
    for z in depth_layers(max_d, 0.1875):
        n_cleared = sum(1 for t in tops if t <= z + 1e-6)
        yb = n_cleared * tier_d
        if n_cleared == 0:
            continue
        for xa, xb in sections:
            xs = list(np.arange(xa + R, xb - R, 0.10)) + [xb - R]
            y_lo, y_hi = -0.30, yb - R
            g.rapid_to(xs[0], y_lo)
            g.plunge(z)
            up = True
            for i, x in enumerate(xs):
                if i > 0:
                    g.feed(x, g.y, z)
                g.feed(x, y_hi if up else y_lo, z)
                up = not up
            g._emit("G0", z=SAFE_Z)

    # 2. coin slots: ramp back and forth along the slot
    g.comment("COIN SLOTS")
    for i, top in enumerate(tops):
        yc = (i + 1) * tier_d - R if i < N_TIERS - 1 else BACK_SLOT_Y
        for xa, xb in sections:
            x0, x1 = xa + R, xb - R
            g.rapid_to(x0, yc)
            g.plunge(top + 0.02)
            zs = depth_layers(SLOT_D, 0.0625)
            fwd = True
            for z in zs:
                g.feed(x1 if fwd else x0, yc, top + z, 50.0)
                fwd = not fwd
            g.feed(x1 if fwd else x0, yc, top - SLOT_D, 50.0)   # flat clean-up
            g._emit("G0", z=SAFE_Z)

    # 3. pocket for plaque in center block
    g.comment("PLAQUE POCKET")
    pocket = rounded_rect(BASE_L / 2, BASE_W / 2, PLQ_W + 2 * POCKET_CLEAR,
                          PLQ_H + 2 * POCKET_CLEAR, PLQ_CORNER_R + POCKET_CLEAR)
    prev = 0.0
    for z in depth_layers(POCKET_D, 0.125):
        levels = offset_pocket_rings(pocket, R, 0.10)
        for level in reversed(levels):         # inside -> out
            for rr in level:
                cut_closed(g, rr, z, prev + 0.01, ramp_len=1.0)
        prev = z
    g.finish(os.path.join(HERE, "base_steps_slots_pocket_quarter_inch.nc"))
    return g


# ----------------------------------------------------------------- simulation
def simulate(gcodes, w, h, top_z, res, start=None):
    nx, ny = int(w / res) + 1, int(h / res) + 1
    hm = np.zeros((ny, nx)) if start is None else start.copy()
    for g in gcodes:
        rad = g.tool['d'] / 2
        k = int(math.ceil(rad / res))
        oy, ox = np.mgrid[-k:k + 1, -k:k + 1]
        disk = (ox * res) ** 2 + (oy * res) ** 2 <= rad ** 2 + 1e-9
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
                sub[m] = np.minimum(sub[m], z)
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
    for g, fn in [(pj[0], "plaque 1"), (pj[1], "plaque 2"), (pj[2], "plaque 3"), (bj, "base")]:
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
