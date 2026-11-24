"""
collision_sim.py - sweep the nozzle head along a generated program and check clearances against
the fixtures (static) and the wire already wound (growing, from the generator's turn report).

--apparatus v5 (default): printable v5 head (one printed frame on the housing clamp, spindle axis at
X = 60) over the v5 core fixture. --apparatus v4: v4 head (arm hung from the housing clamp, felt
tensioner) over the v4 axial core fixture (core nest + motor core with base shoe). --apparatus v3: the v3 head and the v3
axial former / outrunner / inrunner fixtures.

All dimensions are the ones used to build the Fusion parts. Work frame = G54 (nozzle tip).
"""
import re, math, sys, csv
import numpy as np, trimesh, fcl
from shapely.geometry import Polygon

# ------------------------------------------------------------------ mesh helpers
def cyl(p0, p1, r, sections=48):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    m = trimesh.creation.cylinder(radius=r, segment=[p0, p1], sections=sections)
    return m

def cone(p0, p1, r0, r1, sections=48):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    h = np.linalg.norm(p1 - p0)
    # frustum along +Z then align
    n = sections
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
    bot = np.c_[r0 * np.cos(ang), r0 * np.sin(ang), np.zeros(n)]
    top = np.c_[r1 * np.cos(ang), r1 * np.sin(ang), np.full(n, h)]
    v = np.vstack([bot, top, [[0, 0, 0], [0, 0, h]]])
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [[i, j, n + j], [i, n + j, n + i], [2 * n, j, i], [2 * n + 1, n + i, n + j]]
    m = trimesh.Trimesh(v, f, process=True)
    T = trimesh.geometry.align_vectors([0, 0, 1], (p1 - p0) / h)
    m.apply_transform(T); m.apply_translation(p0)
    return m

def box(x0, y0, z0, x1, y1, z1):
    m = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0])
    m.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2])
    return m

def obox(cx, cy, z0, z1, ang, L, W):
    m = trimesh.creation.box(extents=[L, W, z1 - z0])
    m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(ang), [0, 0, 1]))
    m.apply_translation([cx, cy, (z0 + z1) / 2])
    return m

def annulus(cx, cy, z0, z1, ri, ro):
    return trimesh.creation.annulus(r_min=ri, r_max=ro, height=z1 - z0, sections=96).apply_translation([cx, cy, (z0 + z1) / 2])

def prism(poly, z0, z1):
    m = trimesh.creation.extrude_polygon(poly, z1 - z0)
    m.apply_translation([0, 0, z0])
    return m

def union(ms):
    return trimesh.util.concatenate(ms)        # triangle soup is fine for collision/distance

# ------------------------------------------------------------------ v3 nozzle head (frame: nozzle tip at origin)
def nozzleHead(needleD=1.6, tubeLen=10.0):
    r = needleD / 2
    parts = {
        'nozzle tip tube': cyl((0, 0, 0), (0, 0, tubeLen), r),
        'nozzle cone': cone((0, 0, tubeLen), (0, 0, tubeLen + 3), max(r, 1.1), 3.0),
        'nozzle shank': cyl((0, 0, tubeLen + 3), (0, 0, 48), 3.0),
        'nozzle sleeve': union([cyl((0, 0, 32), (0, 0, 46), 5), cyl((0, 0, 46), (0, 0, 48), 7)]),
        'holder arm': union([box(-11, -11, 32, 11, 11, 46), box(0, -9, 36, 45, 9, 46), cyl((45, 0, 36), (45, 0, 46), 13),
                             box(-14, 7, 46, -2, 9, 66)]),
        'pinch screw head': cyl((-7, -14, 39), (-7, -11, 39), 2.75),
        'guide pulley': cyl((-8, -2, 58), (-8, 2, 58), 8),
        'holder shank': cyl((45, 0, 36), (45, 0, 61), 6),
        'collet nut / spindle': union([cyl((45, 0, 61), (45, 0, 81), 16), cyl((45, 0, 81), (45, 0, 180), 32.5)]),
        'head bracket ring': union([annulus(45, 0, 100, 115, 32.5, 42.5), box(-27, 10, 100, 5, 14, 115)]),
        'tensioner (plate, pulleys, dancer)': box(-95, -7, 70, -25, 14, 170),
    }
    return parts

# ------------------------------------------------------------------ v4 nozzle head (frame: nozzle tip at origin)
def nozzleHeadV4(needleD=1.6, tubeLen=10.0):
    """v4: no shank in the collet; the arm hangs from the head clamp bracket (NWA4-106/114)."""
    p = nozzleHead(needleD, tubeLen)
    del p['holder shank'], p['tensioner (plate, pulleys, dancer)'], p['head bracket ring']
    p['collet nut / spindle'] = union([cyl((45, 0, 61), (45, 0, 81), 16), cyl((45, 0, 81), (45, 0, 180), 32.5)])
    p.update({
        'arm hanger': union([box(35, -41, 46, 55, 8, 52), box(38, -41, 52, 52, -34, 100)]),
        'hanger screw heads': union([cyl((38, -7, 52), (38, -7, 56), 3.5), cyl((52, -7, 52), (52, -7, 56), 3.5),
                                     cyl((41, -37.5, 115), (41, -37.5, 119), 3.5), cyl((49, -37.5, 115), (49, -37.5, 119), 3.5)]),
        'head clamp bracket': union([annulus(45, 0, 100, 115, 32.5, 42.5), box(85.5, -9, 100, 100.5, 9, 115),
                                     box(-40, 4, 100, 8, 14, 115), box(-75, 10, 85, -30, 14, 130)]),
        'felt tensioner': union([box(-62, -6, 96, -46, 10, 128), cyl((-72, 0, 112), (-57.5, 0, 112), 2),
                                 cyl((-78, 0, 112), (-72, 0, 112), 6),
                                 cyl((-48, 14, 104), (-48, 17, 104), 2.75), cyl((-48, 14, 120), (-48, 17, 120), 2.75)]),
    })
    return p

# ------------------------------------------------------------------ v5 nozzle head (printable; frame: nozzle tip at origin)
def nozzleHeadV5(needleD=1.6, tubeLen=10.0):
    """v5: one printed head frame (clamp ring on the housing, pillar, rear web), printed nozzle clamp,
    U623 pulley, felt tensioner. Spindle axis at X = 60 (NWA5-101)."""
    v3 = nozzleHead(needleD, tubeLen)
    p = {k: v3[k] for k in ('nozzle tip tube', 'nozzle cone', 'nozzle shank')}
    p.update({
        'nozzle clamp': box(-11, -9, 32, 6, 9, 48),
        'pinch screw head + nut': union([cyl((-7, -12, 44), (-7, -9, 44), 2.75), cyl((-7, 9, 44), (-7, 11.4, 44), 2.75)]),
        'clamp screw heads': union([cyl((-8, -6, 36), (-4, -6, 36), 3.5), cyl((-8, 6, 36), (-4, 6, 36), 3.5)]),
        'guide pulley + screw head': union([cyl((-6, -2, 56), (-6, 2, 56), 6), cyl((-6, -5, 56), (-6, -2, 56), 2.75)]),
        'collet nut / spindle': union([cyl((60, 0, 61), (60, 0, 81), 16), cyl((60, 0, 81), (60, 0, 180), 32.5)]),
        'head frame': union([annulus(60, 0, 85, 115, 32.5, 42.5), box(100.5, -12, 85, 116.5, 12, 115), box(6, -20, 32, 26, 20, 115),
                             box(-66, 10, 75, 6, 15, 115), box(-14, 10, 48, 6, 15, 75)]),
        'ring clamp screws + nuts': union([cyl((108.5, -17, z), (108.5, 16, z), 4.25) for z in (93, 107)]),
        'felt tensioner': union([box(-64, -6, 81, -46, 10, 113), cyl((-72, 0, 97), (-57.5, 0, 97), 2), cyl((-78, 0, 97), (-72, 0, 97), 6),
                                 cyl((-48, -9, 89), (-48, -6, 89), 2.75), cyl((-48, -9, 105), (-48, -6, 105), 2.75)]),
    })
    return p

# ------------------------------------------------------------------ v3 fixtures (fixture frame: plate bottom z = 0)
TRAP = Polygon([(-6, -15), (6, -15), (12, 15), (-12, 15)])

def plateAndPosts():
    return {'fixture plate': box(-60, -60, 0, 60, 60, 12),
            'anchor post A': cyl((-40, -45, 2), (-40, -45, 50), 2), 'anchor post B': cyl((40, -45, 2), (40, -45, 50), 2)}

def axialFixture():
    p = plateAndPosts()
    core = TRAP.buffer(-3).buffer(3, quad_segs=16)
    p.update({'former lower flange': prism(TRAP.buffer(8, join_style='mitre'), 12, 15),
              'former core': prism(core, 15, 23),
              'former top lip': prism(TRAP.buffer(-3).buffer(3.3, quad_segs=16), 23, 24.5),
              'M4 screw head': cyl((0, 0, 24.5), (0, 0, 28.5), 3.5)})
    return p, 15.0        # Z0 = window bottom = 15 above plate bottom

def coreFixtureV4():
    """v4 axial core fixture (NWA4-200): core nest on the plate, example motor core with base shoe.
    The nest pocket is filled by the core's base shoe, so the nest is modelled solid."""
    p = plateAndPosts()
    sharp = TRAP.buffer(-3)
    p.update({'core nest': prism(sharp.buffer(3 + 2 + 0.1 + 11, quad_segs=16), 12, 19),
              'core base shoe': prism(sharp.buffer(3 + 2, quad_segs=16), 16.5, 19.5),
              'core tooth': prism(sharp.buffer(3, quad_segs=16), 19.5, 27.5)})
    return p, 19.5        # Z0 = top of the core's base shoe (window bottom)

def coreFixtureV5():
    """v5 axial core fixture (NWA5-200): printed nest (pocket clearance 0.2), same core and Z0 as v4."""
    p, z0 = coreFixtureV4()
    p['core nest'] = prism(TRAP.buffer(-3).buffer(3 + 2 + 0.2 + 11, quad_segs=16), 12, 19)
    return p, z0

def outrunnerFixture():
    p = plateAndPosts()
    st = [annulus(0, 0, 42, 52, 12, 15)]
    for i in range(12):
        a = i * 30.0; c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        st += [obox(18.75 * c, 18.75 * s, 42, 52, a, 7.5, 4), obox(23 * c, 23 * s, 42, 52, a, 2, 7)]
    p.update({'mandrel shoulder': cyl((0, 0, 12), (0, 0, 42), 14), 'mandrel post': cyl((0, 0, 42), (0, 0, 62), 6),
              'bore sleeve': annulus(0, 0, 42, 52, 6, 12), 'stator (yoke, teeth, shoes)': union(st),
              'clamp washer': annulus(0, 0, 52, 54, 6.1, 13), 'M12 nut': cyl((0, 0, 54), (0, 0, 60), 10.97, sections=6)})
    return p, 52.0        # Z0 = stack top

def inrunnerFixture():
    p = plateAndPosts()
    st = [annulus(0, 0, 42, 50, 17, 20)]
    for i in range(9):
        a = i * 40.0; c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        st += [obox(14.25 * c, 14.25 * s, 42, 50, a, 5.5, 3), obox(11 * c, 11 * s, 42, 50, a, 1.5, 5)]
    ring = [annulus(0, 0, 42, 50, 20, 40), box(38, -6, 42, 48, -0.75, 50), box(38, 0.75, 42, 48, 6, 50)]
    p.update({'standoffs': union([cyl((34 * math.cos(math.radians(a)), 34 * math.sin(math.radians(a)), 12),
                                      (34 * math.cos(math.radians(a)), 34 * math.sin(math.radians(a)), 42), 5) for a in (90, 210, 330)]),
              'OD clamp ring': union(ring), 'clamp screw': cyl((44, -10, 46), (44, 6, 46), 2),
              'stator (yoke, teeth, shoes)': union(st)})
    return p, 50.0

# ------------------------------------------------------------------ G-code path
def readPath(fn, step=0.4):
    pos, pts, kinds = [0.0, 0.0, 40.0], [], []
    for line in open(fn):
        m = re.match(r'(G[01])((?:\s+[XYZ][-\d.]+)+)', line.strip())
        if not m: continue
        new = pos[:]
        for ax, v in re.findall(r'([XYZ])([-\d.]+)', m.group(2)):
            new['XYZ'.index(ax)] = float(v)
        a, b = np.array(pos), np.array(new)
        n = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
        for t in np.linspace(0, 1, n + 1)[1:]:
            pts.append(a + (b - a) * t); kinds.append(m.group(1))
        pos = new
    return np.array(pts), kinds

def lineIndexPerSample(fn, step=0.4):
    """G-code line number (1-based, incl. leading %) of the move that produced each sample."""
    pos, out = [0.0, 0.0, 40.0], []
    for ln, line in enumerate(open(fn), start=1):
        m = re.match(r'(G[01])((?:\s+[XYZ][-\d.]+)+)', line.strip())
        if not m: continue
        new = pos[:]
        for ax, v in re.findall(r'([XYZ])([-\d.]+)', m.group(2)):
            new['XYZ'.index(ax)] = float(v)
        n = max(1, int(np.ceil(np.linalg.norm(np.array(new) - np.array(pos)) / step)))
        out += [ln] * n
        pos = new
    return np.array(out)

# ------------------------------------------------------------------ wound wire (from the turn report)
def trapezoid(wInner, wOuter, length):
    """Sharp trapezoid as the generator builds it: narrow end at -Y."""
    return Polygon([(-wInner / 2, -length / 2), (wInner / 2, -length / 2), (wOuter / 2, length / 2), (-wOuter / 2, length / 2)])

def axialWirePoints(rows, wire, lp, cornerR=3.0, step=0.3, poly=TRAP):
    """Per turn: (gcode_line, Nx3 points on the wire centreline). poly = the generator's sharp former outline."""
    core = poly.buffer(-cornerR)
    out = []
    for r in rows:
        L, z = int(r['layer']) - 1, float(r['position_mm'])
        ring = core.buffer(cornerR + L * lp + wire / 2, quad_segs=32).exterior
        n = max(8, int(ring.length / step))
        xy = np.array([ring.interpolate(i / n, normalized=True).coords[0] for i in range(n)])
        out.append((int(r['gcode_line']), np.c_[xy, np.full(n, z)]))
    return out

def radialWirePoints(rows, wire, lp, slots, toothW, stack, angle0=0.0, step=0.3):
    out = []
    for r in rows:
        L, rad, tooth = int(r['layer']) - 1, float(r['position_mm']), int(r['tooth'])
        th = math.radians(angle0 + (tooth - 1) * 360.0 / slots)
        a = toothW / 2 + L * lp + wire / 2
        zt, zb = L * lp + wire / 2, -stack - (L * lp + wire / 2)
        loop = []
        for (t0, z0), (t1, z1) in (((a, zt), (a, zb)), ((a, zb), (-a, zb)), ((-a, zb), (-a, zt)), ((-a, zt), (a, zt))):
            n = max(2, int(math.hypot(t1 - t0, z1 - z0) / step))
            for k in range(n):
                f = k / n; loop.append((t0 + (t1 - t0) * f, z0 + (z1 - z0) * f))
        loop = np.array(loop)
        x = rad * math.cos(th) - loop[:, 0] * math.sin(th)
        y = rad * math.sin(th) + loop[:, 0] * math.cos(th)
        out.append((int(r['gcode_line']), np.c_[x, y, loop[:, 1]]))
    return out

def nozzleRadiusAt(h, needleD, tubeLen=10.0):
    """Nozzle body radius at height h above the tip (array)."""
    r = np.full_like(h, -np.inf)          # -inf = no nozzle at this height (gap becomes +inf)
    r = np.where((h >= 0) & (h <= tubeLen), needleD / 2, r)
    c0 = max(needleD / 2, 1.1)
    r = np.where((h > tubeLen) & (h <= tubeLen + 3), c0 + (3.0 - c0) * (h - tubeLen) / 3, r)
    r = np.where((h > tubeLen + 3) & (h <= 48), 3.0, r)
    return r            # inf outside the nozzle (no constraint)

# ------------------------------------------------------------------ the check
def simulate(name, gcode, report, fixture, needleD, wire, lp, mode, radialArgs=None, priorWire=None, step=0.4,
             apparatus='v3', poly=TRAP, cornerR=3.0):
    parts, z0 = fixture
    pts, kinds = readPath(gcode, step)
    lines = lineIndexPerSample(gcode, step)
    head = {'v5': nozzleHeadV5, 'v4': nozzleHeadV4}.get(apparatus, nozzleHead)(needleD)
    # --- static: FCL distance, head parts vs fixture parts, broad-phase by AABB
    fixObjs = {}
    for k, m in parts.items():
        m = m.copy(); m.apply_translation([0, 0, -z0])
        bvh = fcl.BVHModel(); bvh.beginModel(len(m.vertices), len(m.faces)); bvh.addSubModel(m.vertices, m.faces); bvh.endModel()
        fixObjs[k] = (fcl.CollisionObject(bvh, fcl.Transform()), m.bounds)
    headObjs = {}
    for k, m in head.items():
        bvh = fcl.BVHModel(); bvh.beginModel(len(m.vertices), len(m.faces)); bvh.addSubModel(m.vertices, m.faces); bvh.endModel()
        headObjs[k] = (bvh, m.bounds)
    worst = {}          # (headPart, fixturePart) -> (min distance, sample index)
    MARGIN = 3.0
    for i, p in enumerate(pts):
        for hk, (hbvh, hb) in headObjs.items():
            lo, hi = hb[0] + p, hb[1] + p
            for fk, (fobj, fb) in fixObjs.items():
                if np.any(lo > fb[1] + MARGIN) or np.any(hi < fb[0] - MARGIN): continue
                ho = fcl.CollisionObject(hbvh, fcl.Transform(p))
                req, res = fcl.DistanceRequest(), fcl.DistanceResult()
                d = fcl.distance(ho, fobj, req, res)
                key = (hk, fk)
                if key not in worst or d < worst[key][0]: worst[key] = (d, i)
    # --- dynamic: nozzle body vs wire already laid
    rows = list(csv.DictReader(open(report)))
    wireTurns = (axialWirePoints(rows, wire, lp, cornerR, poly=poly) if mode == 'axial' else radialWirePoints(rows, wire, lp, **radialArgs))
    allWire = (priorWire or []) + [(ln + 10 ** 9 * 0, w) for ln, w in wireTurns]
    turnStart = [ln for ln, _ in wireTurns]
    W = np.vstack([w for _, w in allWire]) if allWire else np.zeros((0, 3))
    owner = np.concatenate([np.full(len(w), j) for j, (_, w) in enumerate(allWire)]) if allWire else np.zeros(0)
    nPrior = len(priorWire or [])
    # a turn's wire exists once the nozzle has started the NEXT turn (the current turn trails from the tip)
    startLines = np.array([-1] * nPrior + turnStart)
    wireGap, wireAt = np.inf, None
    for i, p in enumerate(pts):
        if p[2] > 15: continue
        cur = lines[i]
        nDone = nPrior + int(np.searchsorted(np.array(turnStart), cur, side='right')) - 1   # turns fully laid before the current one
        if nDone <= 0: continue
        sel = owner < nDone
        if not sel.any(): continue
        P = W[sel]
        h = P[:, 2] - p[2]
        near = (np.abs(P[:, 0] - p[0]) < 8) & (np.abs(P[:, 1] - p[1]) < 8) & (h > -wire) & (h < 48)
        if not near.any(): continue
        P, h = P[near], h[near]
        horiz = np.hypot(P[:, 0] - p[0], P[:, 1] - p[1])
        gap = horiz - nozzleRadiusAt(h, needleD) - wire / 2
        # wire centre just below the tip face: overlap only where the wire circle reaches above the tip
        below = (h < 0) & (h > -wire / 2)
        gap = np.where(below, horiz - needleD / 2 - np.sqrt(np.maximum(0, (wire / 2) ** 2 - h ** 2)), gap)
        gap = np.where((h <= -wire / 2), np.inf, gap)
        g = gap.min()
        if g < wireGap: wireGap, wireAt = g, (i, P[gap.argmin()])
    return pts, lines, worst, wireGap, wireAt, wireTurns


# ------------------------------------------------------------------ command line
def main():
    import argparse
    ap = argparse.ArgumentParser(description="Check a generated program against the apparatus: nozzle head vs "
                                             "fixture (static) and vs the wire already wound (from the turn report).")
    ap.add_argument("fixture", choices=["axial", "outrunner", "inrunner"],
                    help="v4: axial only (core nest + motor core). v3: axial former, outrunner or inrunner stator")
    ap.add_argument("program", help=".tap file")
    ap.add_argument("report", help="matching _turns.csv report")
    ap.add_argument("--apparatus", choices=["v5", "v4", "v3"], default="v5", help="apparatus version (default v5)")
    ap.add_argument("--wire", type=float, required=True)
    ap.add_argument("--needle-d", type=float, required=True, help="nozzle tip outer diameter")
    ap.add_argument("--layer-pitch", type=float, default=None, help="default = wire")
    ap.add_argument("--w-inner", type=float, default=None, help="former as given to the generator (axial); "
                    "default v4/v5: 12.4 (example core + 0.2 mm liner), v3: 12")
    ap.add_argument("--w-outer", type=float, default=None, help="default v4/v5: 24.4, v3: 24")
    ap.add_argument("--length", type=float, default=None, help="default v4/v5: 30.4, v3: 30")
    ap.add_argument("--corner-r", type=float, default=None, help="default v4/v5: 3.2, v3: 3")
    ap.add_argument("--slots", type=int, default=12); ap.add_argument("--tooth-w", type=float, default=4)
    ap.add_argument("--stack", type=float, default=10)
    a = ap.parse_args()
    lp = a.layer_pitch or a.wire
    if a.apparatus in ("v4", "v5") and a.fixture != "axial":
        ap.error(f"{a.apparatus} has no radial fixtures (radial winding is shelved); use --apparatus v3 for outrunner/inrunner")
    d = (12.0, 24.0, 30.0, 3.0) if a.apparatus == "v3" else (12.4, 24.4, 30.4, 3.2)
    wi, wo, ln, cr = [v if v is not None else dv for v, dv in zip((a.w_inner, a.w_outer, a.length, a.corner_r), d)]
    fixtures = {"axial": {"v5": coreFixtureV5, "v4": coreFixtureV4}.get(a.apparatus, axialFixture),
                "outrunner": outrunnerFixture, "inrunner": inrunnerFixture}
    fix = fixtures[a.fixture]()
    mode = "axial" if a.fixture == "axial" else "radial"
    ra = dict(slots=a.slots, toothW=a.tooth_w, stack=a.stack) if mode == "radial" else None
    print(f"apparatus {a.apparatus}, fixture {a.fixture}" + (f", former {wi}/{wo} x {ln} R{cr}" if mode == "axial" else ""))
    pts, lines, worst, wg, wat, _ = simulate(a.program, a.program, a.report, fix, a.needle_d, a.wire, lp, mode, ra,
                                             apparatus=a.apparatus, poly=trapezoid(wi, wo, ln), cornerR=cr)
    bad = False
    print(f"{len(pts)} path samples")
    for (h, f), (d, i) in sorted(worst.items(), key=lambda kv: kv[1][0])[:8]:
        flag = "COLLISION" if d <= 0 else ("tight" if d < 0.3 else "")
        bad |= d <= 0
        print(f"  {d:8.3f} mm  {h:34s} -> {f:28s} line {lines[i]:6d} {flag}")
    print(f"  nozzle vs wire already wound: minimum gap {wg:.3f} mm" + ("  COLLISION" if wg <= 0 else ""))
    bad |= wg <= 0
    print("RESULT:", "COLLISION - do not run this program" if bad else "no contact found")
    raise SystemExit(1 if bad else 0)

if __name__ == "__main__":
    main()
