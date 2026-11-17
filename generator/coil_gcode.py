#!/usr/bin/env python3
"""
coil_gcode.py  -  Precision needle-winding G-code generator for a 3-axis CNC mill (Mach4)

The spindle is NOT used. A ruby winding nozzle on a holder is moved by X/Y/Z around a
fixed former (axial flux coils) or around stator teeth (radial flux coils).
Output is plain G0/G1 only. C++ twin: coil_gcode.cpp (byte-identical output).

  python coil_gcode.py axial  --help
  python coil_gcode.py radial --help

All units mm. Work zero (G54) is taken with the NOZZLE TIP:
  axial : X0 Y0 = coil centre,   Z0 = bottom of the winding window (lower flange face)
  radial: X0 Y0 = stator centre, Z0 = top face of the lamination stack

TURN SPACING (the distance between windings)
  --pitch 0.42                 every turn 0.42 mm centre-to-centre
  --pitch "10*0.40,5*0.55,0.40" a schedule: value i = distance from turn i to turn i+1,
                               N*v repeats v N times, the last value repeats to the end
  --pitch-file spacing.txt     same schedule syntax, any mix of commas/newlines, # comments
  Spacing values that would cross a layer reversal are ignored (the layer turns around).
  --layer-pitch                distance between layers (default = wire; 0.866*wire nests)
  --lay step|helical           step = turns lie flat, the pitch is taken in a short
                               crossover zone (--step-zone) ; helical = continuous ramp
  --lead                       nozzle runs this far AHEAD of the intended wire position in
                               the traverse direction (calibrate: wind, measure, adjust)
  --report turns.csv           every turn: tooth, turn, layer, position, pitch, G-code line
"""
import argparse, math, sys

# ----------------------------------------------------------------- helpers
def f3(v):
    v = math.copysign(math.floor(abs(v) * 1e6 + 0.5), v) / 1e6   # same rounding as the C++ twin
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

def parse_schedule(text):
    """'10*0.40, 0.5 \\n 3*0.45  # comment' -> [0.40]*10 + [0.5] + [0.45]*3"""
    vals = []
    for line in text.splitlines():
        line = line.split("#")[0]
        for tok in line.replace(",", " ").split():
            if "*" in tok:
                n, v = tok.split("*")
                vals += [float(v)] * int(n)
            else:
                vals.append(float(tok))
    if not vals: sys.exit("Empty pitch schedule.")
    if min(vals) <= 0: sys.exit("Pitch values must be > 0.")
    return vals

class Pitch:
    """Distance from turn k to turn k+1 (k = 0-based turn index within one coil)."""
    def __init__(self, a):
        if a.pitch_file:
            with open(a.pitch_file) as fh: self.vals = parse_schedule(fh.read())
            self.desc = f"schedule from {a.pitch_file} ({len(self.vals)} values)"
        elif a.pitch:
            self.vals = parse_schedule(a.pitch)
            self.desc = f"fixed {f3(self.vals[0])} mm" if len(self.vals) == 1 else f"schedule ({len(self.vals)} values)"
        else:
            self.vals = [a.wire * a.pitch_factor]
            self.desc = f"fixed {f3(self.vals[0])} mm (wire x {f3(a.pitch_factor)})"
    def __call__(self, k):
        return self.vals[min(k, len(self.vals) - 1)]

class G:
    def __init__(self, feed, safe_z, tool=0, exact=False):
        self.lines, self.feed, self.safe_z, self.last = [], feed, safe_z, None
        self.tool, self.exact = tool, exact
        self.path = []          # for previews: list of (x, y, z, is_rapid)
    def line_no(self): return len(self.lines) + 2       # 1-based file line of the next block
    def c(self, txt): self.lines.append(f"({txt})")
    def raw(self, txt): self.lines.append(txt)
    def g0(self, x=None, y=None, z=None):
        self.lines.append("G0" + "".join(f" {a}{f3(v)}" for a, v in (("X", x), ("Y", y), ("Z", z)) if v is not None))
        self._track(x, y, z, True)
    def g1(self, x, y, z):
        w = "G1 X%s Y%s Z%s" % (f3(x), f3(y), f3(z))
        if self.last != "feed":
            w += f" F{f3(self.feed)}"; self.last = "feed"
        self.lines.append(w); self._track(x, y, z, False)
    def _track(self, x, y, z, rapid):
        p = list(self.path[-1][:3]) if self.path else [0.0, 0.0, self.safe_z]
        for i, v in enumerate((x, y, z)):
            if v is not None: p[i] = v
        self.path.append((p[0], p[1], p[2], rapid))
    def header(self, title, notes):
        self.c(title)
        for n in notes: self.c(n)
        self.raw("G21 G90 G17 G94 G40 G49 G80")
        self.raw("G54")
        self.raw("M5 (SPINDLE MUST STAY OFF - NEEDLE WINDING)")
        if self.tool:
            self.raw(f"G43 H{self.tool} (NOZZLE {self.tool} TIP LENGTH OFFSET)")
        self.raw("G61 (EXACT STOP - NEEDLE TRACES SHARP CORNERS)" if self.exact else "G64")
        self.g0(z=self.safe_z)
    def footer(self):
        self.g0(z=self.safe_z)
        self.raw("M5")
        if self.tool: self.raw("G49")
        self.c("WINDING COMPLETE - SECURE WIRE END, THEN CUT")
        self.raw("M0")
        self.raw("M30")
    def save(self, fn):
        with open(fn, "w", newline="\r\n") as fh:
            fh.write("%\n" + "\n".join(self.lines) + "\n%\n")

def resolve_clearance(a):
    """Clearance = wire surface -> needle centre. Auto: needle radius + gap."""
    warns = []
    if a.clearance is None:
        a.clearance = a.needle_d / 2 + a.gap
    elif a.clearance < a.needle_d / 2 + 0.05:
        warns.append(f"WARNING clearance {f3(a.clearance)} < needle radius {f3(a.needle_d / 2)} - nozzle will rub the coil")
    if a.layer_pitch is None: a.layer_pitch = a.wire
    return warns

def pitch_warns(pitch, wire):
    if min(pitch.vals) < wire * 0.999:
        return [f"WARNING smallest pitch {f3(min(pitch.vals))} < wire {f3(wire)} - turns will ride on each other"]
    return []

def reach_check(reach, lowest_tip_z, obstacle_top_z):
    """Nozzle holder (arm) bottom = tip Z + reach. It must stay above the work."""
    if reach <= 0: return []
    arm = lowest_tip_z + reach
    if arm < obstacle_top_z + 2.0:
        return [f"WARNING holder arm reaches Z {f3(arm)} but work top is Z {f3(obstacle_top_z)} - need longer nozzle reach"]
    return [f"Holder arm lowest Z {f3(arm)} clears work top Z {f3(obstacle_top_z)}"]

def write_report(fn, rows):
    with open(fn, "w", newline="\r\n") as fh:
        fh.write("tooth,turn,layer,position_mm,pitch_to_next_mm,gcode_line\n")
        for r in rows:
            fh.write(",".join(r) + "\n")

def report_rows(tooth, turns, lines):
    rows = []
    for j, (L, pos, d) in enumerate(turns):
        nxt = f3(abs(turns[j + 1][1] - pos)) if j + 1 < len(turns) and turns[j + 1][0] == L else ""
        rows.append([str(tooth), str(j + 1), str(L + 1), f3(pos), nxt, str(lines[j])])
    return rows

def pause_check(g, a, j, n):
    if a.pause_every > 0 and (j + 1) % a.pause_every == 0 and j + 1 < n:
        g.c(f"{j + 1} TURNS DONE - INSPECT / MEASURE PITCH, THEN CYCLE START"); g.raw("M0")

# ------------------------------------------------------ 2D outline geometry
def line_offset_poly(poly, d):
    """Offset a convex CCW polygon by d (negative = inward) by shifting edge lines."""
    n, out = len(poly), []
    lines = []
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy)
        nx, ny = dy / L, -dx / L                     # outward normal for CCW
        lines.append(((x1 + nx * d, y1 + ny * d), (dx, dy)))
    for i in range(n):
        (p, r), (q, s) = lines[i - 1], lines[i]
        den = r[0] * s[1] - r[1] * s[0]
        t = ((q[0] - p[0]) * s[1] - (q[1] - p[1]) * s[0]) / den
        out.append((p[0] + r[0] * t, p[1] + r[1] * t))
    return out

def rounded_outline(core, R, seg_per_90):
    """Minkowski sum of a convex CCW 'core' polygon with a disc of radius R, as points."""
    if len(core) == 1:
        n = seg_per_90 * 4
        cx, cy = core[0]
        return [(cx + R * math.cos(2 * math.pi * i / n - math.pi / 2),
                 cy + R * math.sin(2 * math.pi * i / n - math.pi / 2)) for i in range(n)]
    pts, n = [], len(core)
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = core[i - 1], core[i], core[(i + 1) % n]
        a_in = math.atan2(-(bx - ax), (by - ay))      # outward normal angle of incoming edge
        a_out = math.atan2(-(cx - bx), (cy - by))
        while a_out < a_in: a_out += 2 * math.pi
        k = max(1, int(math.ceil((a_out - a_in) / (math.pi / 2) * seg_per_90)))
        for j in range(k + 1):
            a = a_in + (a_out - a_in) * j / k
            pts.append((bx + R * math.cos(a), by + R * math.sin(a)))
    return pts

def loop_with_zone(pts, zone):
    """Closed loop as (x, y, s) with s = path fraction 0..1, plus an inserted vertex
    exactly where the crossover zone starts (fraction 1-zone)."""
    n = len(pts)
    seg = [math.dist(pts[i], pts[(i + 1) % n]) for i in range(n)]
    per = sum(seg)
    s0 = 1.0 - zone
    out, s = [], 0.0
    for i in range(1, n + 1):
        p0, p1 = pts[i - 1], pts[i % n]
        s_new = s + seg[i - 1] / per
        if 0.0 < zone < 1.0 and s < s0 < s_new:
            t = (s0 - s) / (s_new - s)
            out.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, s0))
        out.append((p1[0], p1[1], 1.0 if i == n else s_new))
        s = s_new
    return out

def lay_frac(s, lay, zone):
    if lay == "helical" or zone >= 1.0: return s
    s0 = 1.0 - zone
    return 0.0 if s <= s0 else (s - s0) / zone

# --------------------------------------------------------------- AXIAL FLUX
def plan_axial(a, pitch):
    lo, hi = a.wire / 2, a.height - a.wire / 2
    if hi < lo: sys.exit("Winding window is lower than one wire diameter.")
    turns, k, L = [], 0, 0
    while k < a.turns:
        d = 1 if L % 2 == 0 else -1
        pos = lo if d > 0 else hi
        n = 0
        while k < a.turns and lo - 1e-9 <= pos <= hi + 1e-9:
            turns.append((L, pos, d)); k += 1; n += 1
            pos += d * pitch(k - 1)
        if n == 0: sys.exit("Pitch schedule does not fit in the winding window.")
        L += 1
    return turns

def gen_axial(a):
    if a.shape == "trapezoid":
        h = a.length
        sharp = [(-a.w_inner / 2, -h / 2), (a.w_inner / 2, -h / 2),
                 (a.w_outer / 2, h / 2), (-a.w_outer / 2, h / 2)]          # CCW
        core = line_offset_poly(sharp, -a.corner_r)
    elif a.shape == "rect":
        sharp = [(-a.w_inner / 2, -a.length / 2), (a.w_inner / 2, -a.length / 2),
                 (a.w_inner / 2, a.length / 2), (-a.w_inner / 2, a.length / 2)]
        core = line_offset_poly(sharp, -a.corner_r)
    else:  # round
        core = [(0.0, 0.0)]; a.corner_r = a.diameter / 2

    warns = resolve_clearance(a)
    pitch = Pitch(a)
    warns += pitch_warns(pitch, a.wire)
    turns = plan_axial(a, pitch)
    layers = turns[-1][0] + 1
    build = (layers - 1) * a.layer_pitch + a.wire
    warns += reach_check(a.reach, a.wire / 2 - abs(a.lead), a.height + a.flange)
    for w in warns: print(w)
    g = G(a.feed, a.safe_z, a.tool, a.path_mode == "exact")
    per_layer = [sum(1 for t in turns if t[0] == L) for L in range(layers)]
    g.header("AXIAL FLUX COIL - NEEDLE WINDING", warns + [
        f"Shape {a.shape}  turns {a.turns}  wire {f3(a.wire)} mm  window {f3(a.height)} mm",
        f"Pitch {pitch.desc}  layer pitch {f3(a.layer_pitch)}  lay {a.lay}"
        + (f" (crossover zone {f3(a.step_zone * 100)} % before start point)" if a.lay == "step" else ""),
        f"{layers} layers: " + " ".join(map(str, per_layer)) + f"  build {f3(build)} mm",
        f"Needle d {f3(a.needle_d)}  clearance {f3(a.clearance)}  lead {f3(a.lead)}  direction {a.direction.upper()}",
        "Z0 = BOTTOM OF WINDING WINDOW  XY0 = COIL CENTRE"])

    loops = {}
    lines, done = [], 0
    for j, (L, pos, d) in enumerate(turns):
        if L not in loops:
            off = a.corner_r + L * a.layer_pitch + a.wire + a.clearance
            pts = rounded_outline(core, off, a.seg_per_90)
            if a.direction == "cw": pts = pts[::-1]
            loops[L] = (pts[0], loop_with_zone(pts, a.step_zone if a.lay == "step" else 0.0))
        start, loop = loops[L]
        z0 = pos + a.lead * d
        nxt = turns[j + 1] if j + 1 < len(turns) else (L, pos, d)
        z1 = nxt[1] + a.lead * nxt[2]
        if j == 0:
            g.g0(x=start[0], y=start[1]); g.g0(z=z0 + 5)
            g.g1(start[0], start[1], z0)
            g.c("TIE WIRE START TO ANCHOR PIN, THEN CYCLE START"); g.raw("M0")
        elif turns[j - 1][0] != L:
            g.c(f"LAYER {L + 1}  {'UP' if d > 0 else 'DOWN'}")
            g.g1(start[0], start[1], z0)
        if j == 0: g.c(f"LAYER 1  UP")
        lines.append(g.line_no())
        g.c(f"T{j + 1} Z{f3(pos)}")
        for (x, y, s) in loop:
            g.g1(x, y, z0 + (z1 - z0) * lay_frac(s, a.lay, a.step_zone))
        pause_check(g, a, j, len(turns))
    g.c(f"TOTAL TURNS {len(turns)}")
    g.footer()
    return g, report_rows(0, turns, lines)

# -------------------------------------------------------------- RADIAL FLUX
def plan_radial(a, pitch, wanted):
    """Stepped layers. Layer L may only occupy radii where the nozzle still fits beside it:
    tooth/2 + L*layer_pitch + wire + clearance + needle/2 <= r*sin(pi/slots).
    Returns [(layer, r, direction)] for one tooth."""
    lo, hi = min(a.r_start, a.r_end), max(a.r_start, a.r_end)
    rsign = 1 if a.r_end > a.r_start else -1
    s = math.sin(math.pi / a.slots)
    turns, k, L = [], 0, 0
    while k < wanted:
        r_fit = (a.tooth_w / 2 + L * a.layer_pitch + a.wire + a.clearance + a.needle_d / 2) / s
        lo_L = max(lo, r_fit)
        if lo_L > hi + 1e-9: break
        d = rsign if L % 2 == 0 else -rsign
        pos = lo_L if d > 0 else hi
        n = 0
        while k < wanted and lo_L - 1e-9 <= pos <= hi + 1e-9:
            turns.append((L, pos, d)); k += 1; n += 1
            pos += d * pitch(k - 1)
        if n == 0: break
        L += 1
    return turns

def gen_radial(a):
    teeth = [int(t) for t in a.teeth.split(",")] if a.teeth else list(range(1, a.slots + 1))
    pattern = a.pattern.split(",")
    rsign = 1 if a.r_end > a.r_start else -1

    warns = resolve_clearance(a)
    pitch = Pitch(a)
    warns += pitch_warns(pitch, a.wire)
    capacity = len(plan_radial(a, pitch, 10 ** 6))
    turns = plan_radial(a, pitch, a.turns)
    if len(turns) < 1: sys.exit("No turns fit: the nozzle does not fit in the slot beside the tooth.")
    if len(turns) < a.turns:
        warns.append(f"WARNING only {len(turns)} of {a.turns} turns fit beside the nozzle (slot capacity {capacity}). "
                     f"Thinner nozzle, smaller --gap, or fewer turns")
    else:
        warns.append(f"Slot capacity with this nozzle: {capacity} turns/tooth")
    layers = turns[-1][0] + 1
    build = (layers - 1) * a.layer_pitch + a.wire
    if a.r_cross is None: a.r_cross = a.r_start - rsign * 3.0
    if a.cross_z is None: a.cross_z = build + a.z_gap + 2.0

    top = 0.0; bot = -a.stack
    warns += reach_check(a.reach, bot - build - a.z_gap, top + build + a.z_gap + a.endcap)
    g = G(a.feed, a.safe_z, a.tool, a.path_mode != "blend")
    per_layer = [sum(1 for t in turns if t[0] == L) for L in range(layers)]
    notes = [f"Slots {a.slots}  teeth {','.join(map(str, teeth))}  turns/tooth {len(turns)}",
             f"Wire {f3(a.wire)} mm  pitch {pitch.desc}  layer pitch {f3(a.layer_pitch)}",
             f"{layers} layers: " + " ".join(map(str, per_layer)) + f"  build {f3(build)} mm",
             f"Tooth width {f3(a.tooth_w)}  stack {f3(a.stack)}  r {f3(a.r_start)} -> {f3(a.r_end)}",
             "Z0 = TOP OF STACK. STATOR MUST BE RAISED: NEEDLE PASSES BELOW BOTTOM FACE",
             f"Lowest needle Z = {f3(bot - build - a.z_gap)}",
             f"Needle d {f3(a.needle_d)}  side clearance {f3(a.clearance)}  end clearance {f3(a.z_gap)}  lead {f3(a.lead)}"] + warns
    if a.endcap <= 0:
        notes.append("NO END CAPS: STACK MUST BE EPOXY/POWDER COATED OR SLOT-LINED, EDGES DEBURRED")
    g.header("RADIAL FLUX STATOR - TOOTH NEEDLE WINDING", notes)
    for w in warns: print(w)

    def xy(theta, r, t):
        return (r * math.cos(theta) - t * math.sin(theta), r * math.sin(theta) + t * math.cos(theta))

    rows = []
    for k, tooth in enumerate(teeth):
        theta = math.radians(a.angle0 + (tooth - 1) * 360.0 / a.slots)
        sgn = 1 if pattern[k % len(pattern)].strip() == "+" else -1
        g.c(f"TOOTH {tooth}  angle {f3(math.degrees(theta))}  direction {'+' if sgn > 0 else '-'}")

        def geo(L):
            return (sgn * (a.tooth_w / 2 + L * a.layer_pitch + a.wire + a.clearance),
                    top + L * a.layer_pitch + a.wire + a.z_gap,
                    bot - L * a.layer_pitch - a.wire - a.z_gap)

        lines = []
        for j, (L, pos, d) in enumerate(turns):
            aa, zt, zb = geo(L)
            r = pos + a.lead * d
            if j == 0:
                x, y = xy(theta, r, aa)
                if k == 0 or a.separate_coils:
                    g.g0(x=x, y=y); g.g0(z=zt + 3); g.g1(x, y, zt)
                    g.c(f"TOOTH {tooth}: TIE WIRE START TO ANCHOR PIN, THEN CYCLE START"); g.raw("M0")
                else:
                    g.g1(x, y, a.cross_z)        # crossover arrives above stack
                    g.g1(x, y, zt)
                g.c("LAYER 1")
            elif turns[j - 1][0] != L:
                g.c(f"LAYER {L + 1}")
            lines.append(g.line_no())
            g.c(f"T{j + 1} R{f3(pos)}")
            for (rr, tt, zz) in ((r, aa, zb), (r, -aa, zb), (r, -aa, zt)):
                x, y = xy(theta, rr, tt); g.g1(x, y, zz)
            if j + 1 < len(turns):              # cross the top face to the next turn's start
                Ln, pn, dn = turns[j + 1]
                an, ztn, _ = geo(Ln)
                x, y = xy(theta, pn + a.lead * dn, an); g.g1(x, y, ztn)
            else:
                x, y = xy(theta, r, aa); g.g1(x, y, zt)
            pause_check(g, a, j, len(turns))
        rows += report_rows(tooth, turns, lines)
        # leave tooth: lift to crossover height
        r_last = turns[-1][1]
        x, y = xy(theta, r_last, sgn * (a.tooth_w / 2 + a.clearance))
        g.g1(x, y, a.cross_z)
        if a.separate_coils and k < len(teeth) - 1:
            g.g0(z=a.safe_z)
            g.c(f"TOOTH {tooth} DONE: TIE OFF FINISH LEAD, CUT, THEN CYCLE START"); g.raw("M0")
        elif a.pause_between and k < len(teeth) - 1:
            g.c("ROUTE / TAPE CROSSOVER WIRE, THEN CYCLE START"); g.raw("M0")
        elif k < len(teeth) - 1:
            nth = math.radians(a.angle0 + (teeth[k + 1] - 1) * 360.0 / a.slots)
            steps = max(2, int(abs(math.degrees(nth - theta)) / 10))
            for i in range(1, steps):
                th = theta + (nth - theta) * i / steps
                x, y = xy(th, a.r_cross, 0); g.g1(x, y, a.cross_z)
    g.footer()
    return g, rows

# --------------------------------------------------------------- preview
def preview(g, fn, title):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(8, 7)); ax = fig.add_subplot(projection="3d")
    p = g.path
    for i in range(1, len(p)):
        ax.plot([p[i-1][0], p[i][0]], [p[i-1][1], p[i][1]], [p[i-1][2], p[i][2]],
                color="#999" if p[i][3] else "#b8632e", lw=0.4 if p[i][3] else 0.7)
    xs, ys, zs = zip(*[(q[0], q[1], q[2]) for q in p])
    m = max(max(xs) - min(xs), max(ys) - min(ys)) / 2
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    ax.set_xlim(cx - m, cx + m); ax.set_ylim(cy - m, cy + m)
    ax.set_box_aspect((1, 1, max(0.3, (max(zs) - min(zs)) / (2 * m))))
    ax.set_xlabel("X"); ax.set_ylabel("Y"); ax.set_zlabel("Z"); ax.set_title(title)
    fig.tight_layout(); fig.savefig(fn, dpi=130); plt.close(fig)

# ------------------------------------------------------------------ CLI
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)

    def common(p):
        p.add_argument("--wire", type=float, default=0.5, help="wire diameter incl. enamel (mm)")
        p.add_argument("--turns", type=int, default=60)
        p.add_argument("--pitch", default=None, help="turn pitch mm, or schedule '10*0.40,0.5,...'")
        p.add_argument("--pitch-file", default=None, help="file with a pitch schedule")
        p.add_argument("--pitch-factor", type=float, default=1.05, help="default pitch = wire * factor")
        p.add_argument("--layer-pitch", type=float, default=None, help="layer-to-layer distance (default = wire)")
        p.add_argument("--lead", type=float, default=0.0, help="nozzle leads wire position by this (mm)")
        p.add_argument("--needle-d", type=float, default=1.2, help="nozzle tip outer diameter (mm)")
        p.add_argument("--gap", type=float, default=0.25, help="gap nozzle surface -> wire (auto clearance)")
        p.add_argument("--clearance", type=float, default=None, help="wire surface -> needle centre (default needle-d/2 + gap)")
        p.add_argument("--feed", type=float, default=600, help="winding feed mm/min")
        p.add_argument("--safe-z", type=float, default=40)
        p.add_argument("--tool", type=int, default=0, help="Mach4 tool number of the nozzle (emits G43 H#)")
        p.add_argument("--reach", type=float, default=0, help="nozzle tip to holder-arm bottom (mm), 0 = no check")
        p.add_argument("--pause-every", type=int, default=0, help="M0 every N turns for inspection")
        p.add_argument("--report", default=None, help="write per-turn CSV report")
        p.add_argument("-o", "--out", default="coil.tap")
        p.add_argument("--preview", help="save a 3D preview PNG")

    p = sub.add_parser("axial", help="air-core / bobbin coil on a fixed former (trapezoid, rect, round)")
    common(p)
    p.add_argument("--shape", choices=["trapezoid", "rect", "round"], default="trapezoid")
    p.add_argument("--w-inner", type=float, default=12, help="trapezoid narrow-end width / rect width")
    p.add_argument("--w-outer", type=float, default=24, help="trapezoid wide-end width")
    p.add_argument("--length", type=float, default=30, help="radial length of trapezoid / rect length")
    p.add_argument("--diameter", type=float, default=20, help="round former diameter")
    p.add_argument("--corner-r", type=float, default=3, help="former corner radius")
    p.add_argument("--height", type=float, default=8, help="axial winding window height (Z)")
    p.add_argument("--direction", choices=["cw", "ccw"], default="ccw")
    p.add_argument("--flange", type=float, default=2, help="former top flange thickness above window")
    p.add_argument("--lay", choices=["step", "helical"], default="step", help="flat turns + crossover, or helix")
    p.add_argument("--step-zone", type=float, default=0.1, help="crossover zone as fraction of a turn (step lay)")
    p.add_argument("--seg-per-90", type=int, default=8, help="line segments per 90 deg of corner arc")
    p.add_argument("--path-mode", choices=["exact", "blend"], default="blend", help="G61 exact stop or G64 blending")

    p = sub.add_parser("radial", help="concentrated coils wound directly on stator teeth")
    common(p)
    p.add_argument("--slots", type=int, default=12)
    p.add_argument("--teeth", default="", help="teeth to wind, e.g. 1,4,7,10 (default all)")
    p.add_argument("--pattern", default="+,-", help="coil direction per wound tooth, cycled")
    p.add_argument("--tooth-w", type=float, default=5, help="tooth width (mm)")
    p.add_argument("--stack", type=float, default=20, help="lamination stack length (mm)")
    p.add_argument("--r-start", type=float, default=16, help="first wire-centre radius (yoke side)")
    p.add_argument("--r-end", type=float, default=28, help="last wire-centre radius (tip side)")
    p.add_argument("--r-cross", type=float, default=None, help="radius for crossover path (default 3 mm yoke-side of r-start)")
    p.add_argument("--cross-z", type=float, default=None, help="Z for crossover moves (default just above end turns)")
    p.add_argument("--z-gap", type=float, default=0.5, help="nozzle tip to end-turn gap above/below the stack")
    p.add_argument("--path-mode", choices=["exact", "blend"], default="exact", help="G61 exact stop or G64 blending")
    p.add_argument("--separate-coils", action="store_true", help="each tooth gets its own start/finish leads (no crossovers)")
    p.add_argument("--angle0", type=float, default=0, help="angle of tooth 1 (deg, from +X)")
    p.add_argument("--pause-between", action="store_true", help="M0 between teeth")
    p.add_argument("--endcap", type=float, default=0, help="end-cap insulator height above stack (mm)")

    a = ap.parse_args()
    if a.mode == "axial" and not (0.0 <= a.step_zone <= 1.0): sys.exit("--step-zone must be 0..1")
    g, rows = gen_axial(a) if a.mode == "axial" else gen_radial(a)
    g.save(a.out)
    print(f"Wrote {a.out}: {len(g.lines)} lines")
    if a.report:
        write_report(a.report, rows); print(f"Report {a.report}: {len(rows)} turns")
    if a.preview:
        preview(g, a.preview, a.out); print(f"Preview {a.preview}")

if __name__ == "__main__":
    main()
