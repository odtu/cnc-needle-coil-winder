#!/usr/bin/env python3
"""
coil_gcode.py  -  Precision needle-winding G-code generator for a 3-axis CNC (Mach3 or Mach4)

The spindle is NOT used. A ruby winding nozzle on a holder is moved by X/Y/Z around a
fixed former (axial flux coils) or around stator teeth (radial flux coils).
Output is plain G0/G1 only. C++ twin: coil_gcode.cpp (byte-identical output).

  python coil_gcode.py axial  --help
  python coil_gcode.py radial --help

v2: strict input validation, tooth exit on the coil's outside, --pause-between keeps the
crossover arc (v1 drove straight across and could hit the stator clamp nut).
v1 is kept in legacy/ and under the git tag generator-v1.
v3: --controller mach3 (default) | mach4. Mach3 output shows the operator prompts before each
M0 as (MSG,...) on the status line and names the controller in the header. Mach4 output is
byte-identical to v2 (git tag generator-v2).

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
import argparse, math, re, sys

# ----------------------------------------------------------------- helpers
def toCamel(name):
    """argparse dest (snake_case, from the --kebab-case flag) -> camelCase attribute."""
    head, *rest = name.split("_")
    return head + "".join(w[:1].upper() + w[1:] for w in rest)

def die(msg):
    sys.exit(msg)

_FLOAT = re.compile(r"\s*[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?\s*")
_INT = re.compile(r"\s*([+-]?\d+)?\s*")

def parseDouble(s, ctx):
    """Same rules as the C++ twin: a finite decimal number, surrounding spaces allowed."""
    if s == "": die(f"Empty number for {ctx}")
    if not _FLOAT.fullmatch(s): die(f"Invalid numeric value '{s}' for {ctx}")
    return float(s)

def parseInt(s, ctx):
    """Same rules as the C++ twin (strtol): optional sign, digits, surrounding spaces, 32-bit range."""
    if s == "": die(f"Empty integer for {ctx}")
    m = _INT.fullmatch(s)
    v = int(m.group(1)) if m and m.group(1) else 0
    if not m or not -2 ** 31 <= v <= 2 ** 31 - 1: die(f"Invalid integer value '{s}' for {ctx}")
    return v

def finiteFloat(s):
    """argparse type: reject '0,35', 'nan', 'inf' like the C++ twin does."""
    if not _FLOAT.fullmatch(s): raise argparse.ArgumentTypeError(f"invalid numeric value '{s}'")
    return float(s)

def int32(s):
    m = _INT.fullmatch(s)
    if not m or not m.group(1) or not -2 ** 31 <= int(m.group(1)) <= 2 ** 31 - 1:
        raise argparse.ArgumentTypeError(f"invalid integer value '{s}'")
    return int(m.group(1))

def splitList(s):
    """Split on commas like C++ std::getline: no token after a trailing comma."""
    parts = s.split(",")
    if parts and parts[-1] == "": parts.pop()
    return parts

def f3(v):
    v = math.copysign(math.floor(abs(v) * 1e6 + 0.5), v) / 1e6   # same rounding as the C++ twin
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s

def parseSchedule(text):
    """'10*0.40, 0.5 \\n 3*0.45  # comment' -> [0.40]*10 + [0.5] + [0.45]*3"""
    vals = []
    for line in text.splitlines():
        line = line.split("#")[0]
        for tok in line.replace(",", " ").split():
            if "*" in tok:
                star = tok.find("*")
                n = parseInt(tok[:star], "pitch schedule repeat count")
                if n <= 0: die(f"Pitch repeat count must be > 0 in '{tok}'.")
                v = parseDouble(tok[star + 1:], "pitch schedule value")
                vals += [v] * n
            else:
                vals.append(parseDouble(tok, "pitch schedule value"))
    if not vals: sys.exit("Empty pitch schedule.")
    if min(vals) <= 0: sys.exit("Pitch values must be > 0.")
    return vals

class Pitch:
    """Distance from turn k to turn k+1 (k = 0-based turn index within one coil)."""
    def __init__(self, a):
        if a.pitchFactor <= 0: die("--pitch-factor must be > 0")
        if a.pitchFile:
            with open(a.pitchFile) as fh: self.vals = parseSchedule(fh.read())
            self.desc = f"schedule from {a.pitchFile} ({len(self.vals)} values)"
        elif a.pitch:
            self.vals = parseSchedule(a.pitch)
            self.desc = f"fixed {f3(self.vals[0])} mm" if len(self.vals) == 1 else f"schedule ({len(self.vals)} values)"
        else:
            self.vals = [a.wire * a.pitchFactor]
            self.desc = f"fixed {f3(self.vals[0])} mm (wire x {f3(a.pitchFactor)})"
    def __call__(self, k):
        return self.vals[min(k, len(self.vals) - 1)]

class GCode:
    def __init__(self, feed, safeZ, tool=0, exact=False, controller="mach3"):
        self.lines, self.feed, self.safeZ, self.last = [], feed, safeZ, None
        self.tool, self.exact, self.mach3 = tool, exact, controller == "mach3"
        self.path = []          # for previews: list of (x, y, z, isRapid)
    def lineNo(self): return len(self.lines) + 2       # 1-based file line of the next block
    def c(self, txt): self.lines.append(f"({txt})")
    def raw(self, txt): self.lines.append(txt)
    def msg(self, txt):
        """Operator prompt: Mach3 shows (MSG,...) on its status line; Mach4 gets a plain comment."""
        self.lines.append(f"(MSG,{txt})" if self.mach3 else f"({txt})")
    def g0(self, x=None, y=None, z=None):
        self.lines.append("G0" + "".join(f" {a}{f3(v)}" for a, v in (("X", x), ("Y", y), ("Z", z)) if v is not None))
        self._track(x, y, z, True)
    def g1(self, x, y, z):
        w = "G1 X%s Y%s Z%s" % (f3(x), f3(y), f3(z))
        if self.last != "feed":
            w += f" F{f3(self.feed)}"; self.last = "feed"
        self.lines.append(w); self._track(x, y, z, False)
    def _track(self, x, y, z, rapid):
        p = list(self.path[-1][:3]) if self.path else [0.0, 0.0, self.safeZ]
        for i, v in enumerate((x, y, z)):
            if v is not None: p[i] = v
        self.path.append((p[0], p[1], p[2], rapid))
    def header(self, title, notes):
        self.c(title)
        for n in notes: self.c(n)
        if self.mach3: self.c("CONTROLLER MACH3")
        self.raw("G21 G90 G17 G94 G40 G49 G80")
        self.raw("G54")
        self.raw("M5 (SPINDLE MUST STAY OFF - NEEDLE WINDING)")
        if self.tool:
            self.raw(f"G43 H{self.tool} (NOZZLE {self.tool} TIP LENGTH OFFSET)")
        self.raw("G61 (EXACT STOP - NEEDLE TRACES SHARP CORNERS)" if self.exact else "G64")
        self.g0(z=self.safeZ)
    def footer(self):
        self.g0(z=self.safeZ)
        self.raw("M5")
        if self.tool: self.raw("G49")
        self.msg("WINDING COMPLETE - SECURE WIRE END, THEN CUT")
        self.raw("M0")
        self.raw("M30")
    def save(self, fn):
        with open(fn, "w", newline="\r\n") as fh:
            fh.write("%\n" + "\n".join(self.lines) + "\n%\n")

def resolveClearance(a):
    """Clearance = wire surface -> needle centre. Auto: needle radius + gap."""
    warns = []
    if a.needleD <= 0: die("--needle-d must be > 0")
    if a.gap < 0: die("--gap must be >= 0")
    if a.clearance is None:
        a.clearance = a.needleD / 2 + a.gap
    elif a.clearance <= 0: die("--clearance must be > 0")
    elif a.clearance < a.needleD / 2 + 0.05:
        warns.append(f"WARNING clearance {f3(a.clearance)} < needle radius {f3(a.needleD / 2)} - nozzle will rub the coil")
    if a.layerPitch is None: a.layerPitch = a.wire
    if a.layerPitch <= 0: die("--layer-pitch must be > 0")
    if a.tool < 0: die("--tool must be >= 0")
    if a.pauseEvery < 0: die("--pause-every must be >= 0")
    return warns

def pitchWarns(pitch, wire):
    if min(pitch.vals) < wire * 0.999:
        return [f"WARNING smallest pitch {f3(min(pitch.vals))} < wire {f3(wire)} - turns will ride on each other"]
    return []

def reachCheck(reach, lowestTipZ, obstacleTopZ):
    """Nozzle holder (arm) bottom = tip Z + reach. It must stay above the work."""
    if reach <= 0: return []
    arm = lowestTipZ + reach
    if arm < obstacleTopZ + 2.0:
        return [f"WARNING holder arm reaches Z {f3(arm)} but work top is Z {f3(obstacleTopZ)} - need longer nozzle reach"]
    return [f"Holder arm lowest Z {f3(arm)} clears work top Z {f3(obstacleTopZ)}"]

def writeReport(fn, rows):
    with open(fn, "w", newline="\r\n") as fh:
        fh.write("tooth,turn,layer,position_mm,pitch_to_next_mm,gcode_line\n")
        for r in rows:
            fh.write(",".join(r) + "\n")

def reportRows(tooth, turns, lines):
    rows = []
    for j, (L, pos, d) in enumerate(turns):
        nxt = f3(abs(turns[j + 1][1] - pos)) if j + 1 < len(turns) and turns[j + 1][0] == L else ""
        rows.append([str(tooth), str(j + 1), str(L + 1), f3(pos), nxt, str(lines[j])])
    return rows

def pauseCheck(g, a, j, n):
    if a.pauseEvery > 0 and (j + 1) % a.pauseEvery == 0 and j + 1 < n:
        g.msg(f"{j + 1} TURNS DONE - INSPECT / MEASURE PITCH, THEN CYCLE START"); g.raw("M0")

# ------------------------------------------------------ 2D outline geometry
def lineOffsetPoly(poly, d):
    """Offset a convex CCW polygon by d (negative = inward) by shifting edge lines."""
    n, out = len(poly), []
    lines = []
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy)
        if L < 1e-12: die("Degenerate polygon edge in former geometry.")
        nx, ny = dy / L, -dx / L                     # outward normal for CCW
        lines.append(((x1 + nx * d, y1 + ny * d), (dx, dy)))
    for i in range(n):
        (p, r), (q, s) = lines[i - 1], lines[i]
        den = r[0] * s[1] - r[1] * s[0]
        if abs(den) < 1e-12: die("Parallel adjacent edges in former geometry.")
        t = ((q[0] - p[0]) * s[1] - (q[1] - p[1]) * s[0]) / den
        out.append((p[0] + r[0] * t, p[1] + r[1] * t))
    # an inward offset must not turn any edge around (corner radius too big for the former)
    for i in range(n):
        (ax, ay), (bx, by) = out[i], out[(i + 1) % n]
        if (bx - ax) * lines[i][1][0] + (by - ay) * lines[i][1][1] <= 1e-9:
            die("--corner-r is too large for the specified former dimensions.")
    return out

def roundedOutline(core, R, segPer90):
    """Minkowski sum of a convex CCW 'core' polygon with a disc of radius R, as points."""
    if len(core) == 1:
        n = segPer90 * 4
        cx, cy = core[0]
        return [(cx + R * math.cos(2 * math.pi * i / n - math.pi / 2),
                 cy + R * math.sin(2 * math.pi * i / n - math.pi / 2)) for i in range(n)]
    pts, n = [], len(core)
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = core[i - 1], core[i], core[(i + 1) % n]
        aIn = math.atan2(-(bx - ax), (by - ay))      # outward normal angle of incoming edge
        aOut = math.atan2(-(cx - bx), (cy - by))
        while aOut < aIn: aOut += 2 * math.pi
        k = max(1, int(math.ceil((aOut - aIn) / (math.pi / 2) * segPer90)))
        for j in range(k + 1):
            a = aIn + (aOut - aIn) * j / k
            pts.append((bx + R * math.cos(a), by + R * math.sin(a)))
    return pts

def loopWithZone(pts, zone):
    """Closed loop as (x, y, s) with s = path fraction 0..1, plus an inserted vertex
    exactly where the crossover zone starts (fraction 1-zone)."""
    n = len(pts)
    seg = [math.dist(pts[i], pts[(i + 1) % n]) for i in range(n)]
    per = sum(seg)
    s0 = 1.0 - zone
    out, s = [], 0.0
    for i in range(1, n + 1):
        p0, p1 = pts[i - 1], pts[i % n]
        sNew = s + seg[i - 1] / per
        if 0.0 < zone < 1.0 and s < s0 < sNew:
            t = (s0 - s) / (sNew - s)
            out.append((p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t, s0))
        out.append((p1[0], p1[1], 1.0 if i == n else sNew))
        s = sNew
    return out

def layFrac(s, lay, zone):
    if lay == "helical" or zone >= 1.0: return s
    s0 = 1.0 - zone
    return 0.0 if s <= s0 else (s - s0) / zone

# --------------------------------------------------------------- AXIAL FLUX
def planAxial(a, pitch):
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

def genAxial(a):
    if a.wire <= 0: die("--wire must be > 0")
    if a.turns <= 0: die("--turns must be >= 1")
    if a.feed <= 0: die("--feed must be > 0")
    if a.segPer90 < 1: die("--seg-per-90 must be >= 1")
    if a.cornerR < 0: die("--corner-r must be >= 0")
    if not (0.0 <= a.stepZone <= 1.0): die("--step-zone must be 0..1")
    if a.shape == "trapezoid":
        if a.wInner <= 0 or a.wOuter <= 0 or a.length <= 0: die("--w-inner, --w-outer, and --length must be > 0")
        h = a.length
        sharp = [(-a.wInner / 2, -h / 2), (a.wInner / 2, -h / 2),
                 (a.wOuter / 2, h / 2), (-a.wOuter / 2, h / 2)]          # CCW
        core = lineOffsetPoly(sharp, -a.cornerR)
    elif a.shape == "rect":
        if a.wInner <= 0 or a.length <= 0: die("--w-inner and --length must be > 0")
        sharp = [(-a.wInner / 2, -a.length / 2), (a.wInner / 2, -a.length / 2),
                 (a.wInner / 2, a.length / 2), (-a.wInner / 2, a.length / 2)]
        core = lineOffsetPoly(sharp, -a.cornerR)
    else:  # round
        if a.diameter <= 0: die("--diameter must be > 0")
        core = [(0.0, 0.0)]; a.cornerR = a.diameter / 2

    warns = resolveClearance(a)
    pitch = Pitch(a)
    warns += pitchWarns(pitch, a.wire)
    turns = planAxial(a, pitch)
    layers = turns[-1][0] + 1
    build = (layers - 1) * a.layerPitch + a.wire
    warns += reachCheck(a.reach, a.wire / 2 - abs(a.lead), a.height + a.flange)
    for w in warns: print(w)
    g = GCode(a.feed, a.safeZ, a.tool, a.pathMode == "exact", a.controller)
    perLayer = [sum(1 for t in turns if t[0] == L) for L in range(layers)]
    g.header("AXIAL FLUX COIL - NEEDLE WINDING", warns + [
        f"Shape {a.shape}  turns {a.turns}  wire {f3(a.wire)} mm  window {f3(a.height)} mm",
        f"Pitch {pitch.desc}  layer pitch {f3(a.layerPitch)}  lay {a.lay}"
        + (f" (crossover zone {f3(a.stepZone * 100)} % before start point)" if a.lay == "step" else ""),
        f"{layers} layers: " + " ".join(map(str, perLayer)) + f"  build {f3(build)} mm",
        f"Needle d {f3(a.needleD)}  clearance {f3(a.clearance)}  lead {f3(a.lead)}  direction {a.direction.upper()}",
        "Z0 = BOTTOM OF WINDING WINDOW  XY0 = COIL CENTRE"])

    loops = {}
    lines, done = [], 0
    for j, (L, pos, d) in enumerate(turns):
        if L not in loops:
            off = a.cornerR + L * a.layerPitch + a.wire + a.clearance
            pts = roundedOutline(core, off, a.segPer90)
            if a.direction == "cw": pts = pts[::-1]
            loops[L] = (pts[0], loopWithZone(pts, a.stepZone if a.lay == "step" else 0.0))
        start, loop = loops[L]
        z0 = pos + a.lead * d
        # ramp Z only within a layer; the step onto the next layer happens at the start point
        sameLayerNext = j + 1 < len(turns) and turns[j + 1][0] == L
        z1 = turns[j + 1][1] + a.lead * turns[j + 1][2] if sameLayerNext else z0
        if j == 0:
            g.g0(x=start[0], y=start[1]); g.g0(z=z0 + 5)
            g.g1(start[0], start[1], z0)
            g.msg("TIE WIRE START TO ANCHOR PIN, THEN CYCLE START"); g.raw("M0")
        elif turns[j - 1][0] != L:
            g.c(f"LAYER {L + 1}  {'UP' if d > 0 else 'DOWN'}")
            g.g1(start[0], start[1], z0)
        if j == 0: g.c(f"LAYER 1  UP")
        lines.append(g.lineNo())
        g.c(f"T{j + 1} Z{f3(pos)}")
        for (x, y, s) in loop:
            g.g1(x, y, z0 + (z1 - z0) * layFrac(s, a.lay, a.stepZone))
        pauseCheck(g, a, j, len(turns))
    g.c(f"TOTAL TURNS {len(turns)}")
    g.footer()
    return g, reportRows(0, turns, lines)

# -------------------------------------------------------------- RADIAL FLUX
def planRadial(a, pitch, wanted):
    """Stepped layers. Layer L may only occupy radii where the nozzle still fits beside it:
    tooth/2 + L*layerPitch + wire + clearance + needle/2 <= r*sin(pi/slots).
    Returns [(layer, r, direction)] for one tooth."""
    lo, hi = min(a.rStart, a.rEnd), max(a.rStart, a.rEnd)
    rsign = 1 if a.rEnd > a.rStart else -1
    s = math.sin(math.pi / a.slots)
    turns, k, L = [], 0, 0
    while k < wanted:
        rFit = (a.toothW / 2 + L * a.layerPitch + a.wire + a.clearance + a.needleD / 2) / s
        loL = max(lo, rFit)
        if loL > hi + 1e-9: break
        d = rsign if L % 2 == 0 else -rsign
        pos = loL if d > 0 else hi
        n = 0
        while k < wanted and loL - 1e-9 <= pos <= hi + 1e-9:
            turns.append((L, pos, d)); k += 1; n += 1
            pos += d * pitch(k - 1)
        if n == 0: break
        L += 1
    return turns

def genRadial(a):
    if a.wire <= 0: die("--wire must be > 0")
    if a.turns <= 0: die("--turns must be >= 1")
    if a.slots < 2: die("--slots must be >= 2")
    if a.toothW <= 0: die("--tooth-w must be > 0")
    if a.stack <= 0: die("--stack must be > 0")
    if a.rStart <= 0 or a.rEnd <= 0: die("--r-start and --r-end must be > 0")
    if a.feed <= 0: die("--feed must be > 0")
    if not a.teeth:
        teeth = list(range(1, a.slots + 1))
    else:
        teeth = []
        for tok in splitList(a.teeth):
            t = parseInt(tok, "--teeth")
            if t < 1 or t > a.slots: die(f"tooth index {t} out of range 1..{a.slots}")
            teeth.append(t)
        if not teeth: die("--teeth cannot be empty")
    pattern = []
    for tok in splitList(a.pattern):
        if ("+" in tok) == ("-" in tok): die("--pattern entries must be '+' or '-'")
        pattern.append(1 if "+" in tok else -1)
    if not pattern: die("--pattern cannot be empty")
    rsign = 1 if a.rEnd > a.rStart else -1

    warns = resolveClearance(a)
    pitch = Pitch(a)
    warns += pitchWarns(pitch, a.wire)
    capacity = len(planRadial(a, pitch, 10 ** 6))
    turns = planRadial(a, pitch, a.turns)
    if len(turns) < 1: sys.exit("No turns fit: the nozzle does not fit in the slot beside the tooth.")
    if len(turns) < a.turns:
        warns.append(f"WARNING only {len(turns)} of {a.turns} turns fit beside the nozzle (slot capacity {capacity}). "
                     f"Thinner nozzle, smaller --gap, or fewer turns")
    else:
        warns.append(f"Slot capacity with this nozzle: {capacity} turns/tooth")
    layers = turns[-1][0] + 1
    build = (layers - 1) * a.layerPitch + a.wire
    if a.rCross is None: a.rCross = a.rStart - rsign * 3.0
    if a.crossZ is None: a.crossZ = build + a.zGap + 2.0

    top = 0.0; bot = -a.stack
    warns += reachCheck(a.reach, bot - build - a.zGap, top + build + a.zGap + a.endcap)
    g = GCode(a.feed, a.safeZ, a.tool, a.pathMode != "blend", a.controller)
    perLayer = [sum(1 for t in turns if t[0] == L) for L in range(layers)]
    notes = [f"Slots {a.slots}  teeth {','.join(map(str, teeth))}  turns/tooth {len(turns)}",
             f"Wire {f3(a.wire)} mm  pitch {pitch.desc}  layer pitch {f3(a.layerPitch)}",
             f"{layers} layers: " + " ".join(map(str, perLayer)) + f"  build {f3(build)} mm",
             f"Tooth width {f3(a.toothW)}  stack {f3(a.stack)}  r {f3(a.rStart)} -> {f3(a.rEnd)}",
             "Z0 = TOP OF STACK. STATOR MUST BE RAISED: NEEDLE PASSES BELOW BOTTOM FACE",
             f"Lowest needle Z = {f3(bot - build - a.zGap)}",
             f"Needle d {f3(a.needleD)}  side clearance {f3(a.clearance)}  end clearance {f3(a.zGap)}  lead {f3(a.lead)}"] + warns
    if a.endcap <= 0:
        notes.append("NO END CAPS: STACK MUST BE EPOXY/POWDER COATED OR SLOT-LINED, EDGES DEBURRED")
    g.header("RADIAL FLUX STATOR - TOOTH NEEDLE WINDING", notes)
    for w in warns: print(w)

    def xy(theta, r, t):
        return (r * math.cos(theta) - t * math.sin(theta), r * math.sin(theta) + t * math.cos(theta))

    rows = []
    for k, tooth in enumerate(teeth):
        theta = math.radians(a.angle0 + (tooth - 1) * 360.0 / a.slots)
        sgn = pattern[k % len(pattern)]
        g.c(f"TOOTH {tooth}  angle {f3(math.degrees(theta))}  direction {'+' if sgn > 0 else '-'}")

        def geo(L):
            return (sgn * (a.toothW / 2 + L * a.layerPitch + a.wire + a.clearance),
                    top + L * a.layerPitch + a.wire + a.zGap,
                    bot - L * a.layerPitch - a.wire - a.zGap)

        lines = []
        for j, (L, pos, d) in enumerate(turns):
            aa, zt, zb = geo(L)
            r = pos + a.lead * d
            if j == 0:
                x, y = xy(theta, r, aa)
                if k == 0 or a.separateCoils:
                    g.g0(x=x, y=y); g.g0(z=zt + 3); g.g1(x, y, zt)
                    g.msg(f"TOOTH {tooth}: TIE WIRE START TO ANCHOR PIN, THEN CYCLE START"); g.raw("M0")
                else:
                    g.g1(x, y, a.crossZ)        # crossover arrives above stack
                    g.g1(x, y, zt)
                g.c("LAYER 1")
            elif turns[j - 1][0] != L:
                g.c(f"LAYER {L + 1}")
            lines.append(g.lineNo())
            g.c(f"T{j + 1} R{f3(pos)}")
            for (rr, tt, zz) in ((r, aa, zb), (r, -aa, zb), (r, -aa, zt)):
                x, y = xy(theta, rr, tt); g.g1(x, y, zz)
            if j + 1 < len(turns):              # cross the top face to the next turn's start
                Ln, pn, dn = turns[j + 1]
                an, ztn, _ = geo(Ln)
                x, y = xy(theta, pn + a.lead * dn, an); g.g1(x, y, ztn)
            else:
                x, y = xy(theta, r, aa); g.g1(x, y, zt)
            pauseCheck(g, a, j, len(turns))
        rows += reportRows(tooth, turns, lines)
        # leave tooth: lift to crossover height
        rLast = turns[-1][1]
        # stay on the outside of the finished coil while lifting, so the lead is not dragged across it
        x, y = xy(theta, rLast, geo(turns[-1][0])[0])
        g.g1(x, y, a.crossZ)
        if a.separateCoils and k < len(teeth) - 1:
            g.g0(z=a.safeZ)
            g.msg(f"TOOTH {tooth} DONE: TIE OFF FINISH LEAD, CUT, THEN CYCLE START"); g.raw("M0")
        elif k < len(teeth) - 1:
            if a.pauseBetween:    # pause, then still follow the crossover arc
                g.msg("ROUTE / TAPE CROSSOVER WIRE, THEN CYCLE START"); g.raw("M0")
            nth = math.radians(a.angle0 + (teeth[k + 1] - 1) * 360.0 / a.slots)
            steps = max(2, int(abs(math.degrees(nth - theta)) / 10))
            for i in range(1, steps):
                th = theta + (nth - theta) * i / steps
                x, y = xy(th, a.rCross, 0); g.g1(x, y, a.crossZ)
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
        p.add_argument("--wire", type=finiteFloat, default=0.5, help="wire diameter incl. enamel (mm)")
        p.add_argument("--turns", type=int32, default=60)
        p.add_argument("--pitch", default=None, help="turn pitch mm, or schedule '10*0.40,0.5,...'")
        p.add_argument("--pitch-file", default=None, help="file with a pitch schedule")
        p.add_argument("--pitch-factor", type=finiteFloat, default=1.05, help="default pitch = wire * factor")
        p.add_argument("--layer-pitch", type=finiteFloat, default=None, help="layer-to-layer distance (default = wire)")
        p.add_argument("--lead", type=finiteFloat, default=0.0, help="nozzle leads wire position by this (mm)")
        p.add_argument("--needle-d", type=finiteFloat, default=1.2, help="nozzle tip outer diameter (mm)")
        p.add_argument("--gap", type=finiteFloat, default=0.25, help="gap nozzle surface -> wire (auto clearance)")
        p.add_argument("--clearance", type=finiteFloat, default=None, help="wire surface -> needle centre (default needle-d/2 + gap)")
        p.add_argument("--feed", type=finiteFloat, default=600, help="winding feed mm/min")
        p.add_argument("--safe-z", type=finiteFloat, default=40)
        p.add_argument("--tool", type=int32, default=0, help="Mach3/Mach4 tool number of the nozzle (emits G43 H#)")
        p.add_argument("--controller", choices=["mach3", "mach4"], default="mach3", help="CNC controller: mach3 (prompts as (MSG,...)) or mach4")
        p.add_argument("--reach", type=finiteFloat, default=0, help="nozzle tip to holder-arm bottom (mm), 0 = no check")
        p.add_argument("--pause-every", type=int32, default=0, help="M0 every N turns for inspection")
        p.add_argument("--report", default=None, help="write per-turn CSV report")
        p.add_argument("-o", "--out", default="coil.tap")
        p.add_argument("--preview", help="save a 3D preview PNG")

    p = sub.add_parser("axial", help="air-core / bobbin coil on a fixed former (trapezoid, rect, round)")
    common(p)
    p.add_argument("--shape", choices=["trapezoid", "rect", "round"], default="trapezoid")
    p.add_argument("--w-inner", type=finiteFloat, default=12, help="trapezoid narrow-end width / rect width")
    p.add_argument("--w-outer", type=finiteFloat, default=24, help="trapezoid wide-end width")
    p.add_argument("--length", type=finiteFloat, default=30, help="radial length of trapezoid / rect length")
    p.add_argument("--diameter", type=finiteFloat, default=20, help="round former diameter")
    p.add_argument("--corner-r", type=finiteFloat, default=3, help="former corner radius")
    p.add_argument("--height", type=finiteFloat, default=8, help="axial winding window height (Z)")
    p.add_argument("--direction", choices=["cw", "ccw"], default="ccw")
    p.add_argument("--flange", type=finiteFloat, default=2, help="former top flange thickness above window")
    p.add_argument("--lay", choices=["step", "helical"], default="step", help="flat turns + crossover, or helix")
    p.add_argument("--step-zone", type=finiteFloat, default=0.1, help="crossover zone as fraction of a turn (step lay)")
    p.add_argument("--seg-per-90", type=int32, default=8, help="line segments per 90 deg of corner arc")
    p.add_argument("--path-mode", choices=["exact", "blend"], default="blend", help="G61 exact stop or G64 blending")

    p = sub.add_parser("radial", help="concentrated coils wound directly on stator teeth")
    common(p)
    p.add_argument("--slots", type=int32, default=12)
    p.add_argument("--teeth", default="", help="teeth to wind, e.g. 1,4,7,10 (default all)")
    p.add_argument("--pattern", default="+,-", help="coil direction per wound tooth, cycled")
    p.add_argument("--tooth-w", type=finiteFloat, default=5, help="tooth width (mm)")
    p.add_argument("--stack", type=finiteFloat, default=20, help="lamination stack length (mm)")
    p.add_argument("--r-start", type=finiteFloat, default=16, help="first wire-centre radius (yoke side)")
    p.add_argument("--r-end", type=finiteFloat, default=28, help="last wire-centre radius (tip side)")
    p.add_argument("--r-cross", type=finiteFloat, default=None, help="radius for crossover path (default 3 mm yoke-side of r-start)")
    p.add_argument("--cross-z", type=finiteFloat, default=None, help="Z for crossover moves (default just above end turns)")
    p.add_argument("--z-gap", type=finiteFloat, default=0.5, help="nozzle tip to end-turn gap above/below the stack")
    p.add_argument("--path-mode", choices=["exact", "blend"], default="exact", help="G61 exact stop or G64 blending")
    p.add_argument("--separate-coils", action="store_true", help="each tooth gets its own start/finish leads (no crossovers)")
    p.add_argument("--angle0", type=finiteFloat, default=0, help="angle of tooth 1 (deg, from +X)")
    p.add_argument("--pause-between", action="store_true", help="M0 between teeth")
    p.add_argument("--endcap", type=finiteFloat, default=0, help="end-cap insulator height above stack (mm)")

    a = argparse.Namespace(**{toCamel(k): v for k, v in vars(ap.parse_args()).items()})
    g, rows = genAxial(a) if a.mode == "axial" else genRadial(a)
    g.save(a.out)
    print(f"Wrote {a.out}: {len(g.lines)} lines")
    if a.report:
        writeReport(a.report, rows); print(f"Report {a.report}: {len(rows)} turns")
    if a.preview:
        preview(g, a.preview, a.out); print(f"Preview {a.preview}")

if __name__ == "__main__":
    main()
