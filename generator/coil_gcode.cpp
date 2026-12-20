// coil_gcode.cpp - Precision needle-winding G-code generator for a 3-axis CNC (Mach3 or Mach4)
//
// C++17 twin of coil_gcode.py: same algorithms, same options, byte-identical output.
// v2: strict input validation, tooth exit on the coil's outside, --pause-between keeps the
//     crossover arc (v1 drove straight across and could hit the stator clamp nut).
//     v1 is kept in legacy/ and under the git tag generator-v1.
// v3: --controller mach3 (default) | mach4. Mach3 output shows the operator prompts before each
//     M0 as (MSG,...) on the status line and names the controller in the header. Mach4 output is
//     byte-identical to v2 (git tag generator-v2).
// Build:   g++ -O2 -std=c++17 -o coil_gcode coil_gcode.cpp
//          (MSVC: cl /O2 /std:c++17 /EHsc coil_gcode.cpp)
//
// The spindle is NOT used. A ruby winding nozzle on a holder is moved by X/Y/Z around a
// fixed former (axial flux) or around stator teeth (radial flux). Output is G0/G1 only.
// All units mm. Work zero (G54) is taken with the NOZZLE TIP:
//   axial : X0 Y0 = coil centre,   Z0 = bottom of the winding window (lower flange face)
//   radial: X0 Y0 = stator centre, Z0 = top face of the lamination stack
//
// TURN SPACING (the distance between windings)
//   --pitch 0.42                    every turn 0.42 mm centre-to-centre
//   --pitch "10*0.40,5*0.55,0.40"   schedule: value i = distance from turn i to turn i+1,
//                                   N*v repeats v N times, the last value repeats to the end
//   --pitch-file spacing.txt        same syntax, commas/newlines, # comments
//   --layer-pitch                   distance between layers (default = wire)
//   --lay step|helical              flat turns + crossover zone (--step-zone), or helix
//   --lead                          nozzle runs ahead of the wire position (calibrated)
//   --report turns.csv              every turn: tooth, turn, layer, position, pitch, line

#include <algorithm>
#include <cctype>
#include <cerrno>
#include <climits>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>

static const double pi = 3.14159265358979323846;

struct Pt { double x, y; };
struct LoopPt { double x, y, s; };
struct Turn { int L; double pos; int d; };

[[noreturn]] static void die(const std::string& m) { std::cerr << m << "\n"; std::exit(1); }

// ---------------------------------------------------------------- helpers
static double parseDouble(const std::string& s, const std::string& ctx) {
    if (s.empty()) die("Empty number for " + ctx);
    char* end = nullptr;
    double v = std::strtod(s.c_str(), &end);
    while (end && *end && std::isspace(static_cast<unsigned char>(*end))) ++end;
    if (!end || *end != '\0' || !std::isfinite(v))
        die("Invalid numeric value '" + s + "' for " + ctx);
    return v;
}

static int parseInt(const std::string& s, const std::string& ctx) {
    if (s.empty()) die("Empty integer for " + ctx);
    char* end = nullptr;
    errno = 0;
    long v = std::strtol(s.c_str(), &end, 10);
    while (end && *end && std::isspace(static_cast<unsigned char>(*end))) ++end;
    if (!end || *end != '\0' || errno == ERANGE || v < INT_MIN || v > INT_MAX)
        die("Invalid integer value '" + s + "' for " + ctx);
    return static_cast<int>(v);
}

static std::string f3(double v) {
    v = std::copysign(std::floor(std::fabs(v) * 1e6 + 0.5), v) / 1e6;   // same rounding as the Python twin
    char buf[64];
    std::snprintf(buf, sizeof buf, "%.3f", v);
    std::string s(buf);
    if (s.find('.') != std::string::npos) {
        while (!s.empty() && s.back() == '0') s.pop_back();
        if (!s.empty() && s.back() == '.') s.pop_back();
    }
    if (s == "-0" || s.empty()) s = "0";
    return s;
}

static double dist(const Pt& a, const Pt& b) { return std::hypot(a.x - b.x, a.y - b.y); }

static std::vector<double> parseSchedule(const std::string& text) {
    std::vector<double> vals;
    std::stringstream lines(text);
    std::string line;
    while (std::getline(lines, line)) {
        line = line.substr(0, line.find('#'));
        std::replace(line.begin(), line.end(), ',', ' ');
        std::stringstream ts(line);
        std::string tok;
        while (ts >> tok) {
            size_t star = tok.find('*');
            if (star != std::string::npos) {
                int n = parseInt(tok.substr(0, star), "pitch schedule repeat count");
                if (n <= 0) die("Pitch repeat count must be > 0 in '" + tok + "'.");
                double v = parseDouble(tok.substr(star + 1), "pitch schedule value");
                for (int i = 0; i < n; ++i) vals.push_back(v);
            } else {
                vals.push_back(parseDouble(tok, "pitch schedule value"));
            }
        }
    }
    if (vals.empty()) die("Empty pitch schedule.");
    if (*std::min_element(vals.begin(), vals.end()) <= 0) die("Pitch values must be > 0.");
    return vals;
}

// ------------------------------------------------------------- options
struct Args {
    std::map<std::string, std::string> kv;
    std::set<std::string> flags;
    double num(const std::string& k, double def) const {
        auto it = kv.find(k);
        return it == kv.end() ? def : parseDouble(it->second, "--" + k);
    }
    int integer(const std::string& k, int def) const {
        auto it = kv.find(k);
        return it == kv.end() ? def : parseInt(it->second, "--" + k);
    }
    std::string str(const std::string& k, const std::string& def) const {
        auto it = kv.find(k);
        return it == kv.end() ? def : it->second;
    }
    bool flag(const std::string& k) const { return flags.count(k) > 0; }
    bool has(const std::string& k) const { return kv.count(k) > 0; }
};

// Distance from turn k to turn k+1 (k = 0-based turn index within one coil).
struct Pitch {
    std::vector<double> vals;
    std::string desc;
    explicit Pitch(const Args& a) {
        double wire = a.num("wire", 0.5), pf = a.num("pitch-factor", 1.05);
        if (pf <= 0) die("--pitch-factor must be > 0");
        if (a.has("pitch-file")) {
            std::ifstream f(a.str("pitch-file", ""));
            if (!f) die("cannot read " + a.str("pitch-file", ""));
            std::stringstream ss; ss << f.rdbuf();
            vals = parseSchedule(ss.str());
            desc = "schedule from " + a.str("pitch-file", "") + " (" + std::to_string(vals.size()) + " values)";
        } else if (a.has("pitch")) {
            vals = parseSchedule(a.str("pitch", ""));
            desc = vals.size() == 1 ? "fixed " + f3(vals[0]) + " mm"
                                    : "schedule (" + std::to_string(vals.size()) + " values)";
        } else {
            vals = {wire * pf};
            desc = "fixed " + f3(vals[0]) + " mm (wire x " + f3(pf) + ")";
        }
    }
    double operator()(size_t k) const { return vals[std::min(k, vals.size() - 1)]; }
    double minv() const { return *std::min_element(vals.begin(), vals.end()); }
};

class GCode {
public:
    GCode(double feed, double safeZ, int tool, bool exact, bool mach3)
        : feedRate(feed), safeHeight(safeZ), toolNumber(tool), exactStop(exact), mach3Mode(mach3) {}

    size_t lineNo() const { return outLines.size() + 2; }
    void c(const std::string& t) { outLines.push_back("(" + t + ")"); }
    void raw(const std::string& t) { outLines.push_back(t); }
    // operator prompt: Mach3 shows (MSG,...) on its status line; Mach4 gets a plain comment
    void msg(const std::string& t) { outLines.push_back((mach3Mode ? "(MSG," : "(") + t + ")"); }
    void g0z(double z) { outLines.push_back("G0 Z" + f3(z)); }
    void g0xy(double x, double y) { outLines.push_back("G0 X" + f3(x) + " Y" + f3(y)); }
    void g1(double x, double y, double z) {
        std::string w = "G1 X" + f3(x) + " Y" + f3(y) + " Z" + f3(z);
        if (!feedWritten) { w += " F" + f3(feedRate); feedWritten = true; }
        outLines.push_back(w);
    }
    void header(const std::string& title, const std::vector<std::string>& notes) {
        c(title);
        for (auto& n : notes) c(n);
        if (mach3Mode) c("CONTROLLER MACH3");
        raw("G21 G90 G17 G94 G40 G49 G80");
        raw("G54");
        raw("M5 (SPINDLE MUST STAY OFF - NEEDLE WINDING)");
        if (toolNumber) raw("G43 H" + std::to_string(toolNumber) + " (NOZZLE " + std::to_string(toolNumber) + " TIP LENGTH OFFSET)");
        raw(exactStop ? "G61 (EXACT STOP - NEEDLE TRACES SHARP CORNERS)" : "G64");
        g0z(safeHeight);
    }
    void footer() {
        g0z(safeHeight);
        raw("M5");
        if (toolNumber) raw("G49");
        msg("WINDING COMPLETE - SECURE WIRE END, THEN CUT");
        raw("M0");
        raw("M30");
    }
    bool save(const std::string& fn) const {
        std::ofstream f(fn, std::ios::binary);
        if (!f) return false;
        f << "%\r\n";
        for (auto& l : outLines) f << l << "\r\n";
        f << "%\r\n";
        return true;
    }
    size_t count() const { return outLines.size(); }

private:
    std::vector<std::string> outLines;
    double feedRate, safeHeight;
    int toolNumber;
    bool exactStop;
    bool mach3Mode;
    bool feedWritten = false;
};

using Rows = std::vector<std::vector<std::string>>;

// Clearance = wire surface -> needle centre. Auto: needle radius + gap.
static std::vector<std::string> resolveClearance(const Args& a, double& clr, double& layerPitch) {
    std::vector<std::string> w;
    double nd = a.num("needle-d", 1.2);
    if (nd <= 0) die("--needle-d must be > 0");
    if (a.num("gap", 0.25) < 0) die("--gap must be >= 0");
    if (!a.has("clearance")) clr = nd / 2 + a.num("gap", 0.25);
    else {
        clr = a.num("clearance", 0);
        if (clr <= 0) die("--clearance must be > 0");
        if (clr < nd / 2 + 0.05)
            w.push_back("WARNING clearance " + f3(clr) + " < needle radius " + f3(nd / 2) + " - nozzle will rub the coil");
    }
    layerPitch = a.has("layer-pitch") ? a.num("layer-pitch", 0) : a.num("wire", 0.5);
    if (layerPitch <= 0) die("--layer-pitch must be > 0");
    if (a.integer("tool", 0) < 0) die("--tool must be >= 0");
    if (a.integer("pause-every", 0) < 0) die("--pause-every must be >= 0");
    return w;
}

static std::vector<std::string> pitchWarns(const Pitch& p, double wire) {
    if (p.minv() < wire * 0.999)
        return {"WARNING smallest pitch " + f3(p.minv()) + " < wire " + f3(wire) + " - turns will ride on each other"};
    return {};
}

// Nozzle holder (arm) bottom = tip Z + reach. It must stay above the work.
static std::vector<std::string> reachCheck(double reach, double lowestTipZ, double obstacleTopZ) {
    if (reach <= 0) return {};
    double arm = lowestTipZ + reach;
    if (arm < obstacleTopZ + 2.0)
        return {"WARNING holder arm reaches Z " + f3(arm) + " but work top is Z " + f3(obstacleTopZ) +
                " - need longer nozzle reach"};
    return {"Holder arm lowest Z " + f3(arm) + " clears work top Z " + f3(obstacleTopZ)};
}

static void writeReport(const std::string& fn, const Rows& rows) {
    std::ofstream f(fn, std::ios::binary);
    if (!f) die("cannot write " + fn);
    f << "tooth,turn,layer,position_mm,pitch_to_next_mm,gcode_line\r\n";
    for (auto& r : rows) {
        for (size_t i = 0; i < r.size(); ++i) f << (i ? "," : "") << r[i];
        f << "\r\n";
    }
}

static void reportRows(Rows& rows, int tooth, const std::vector<Turn>& turns, const std::vector<size_t>& lines) {
    for (size_t j = 0; j < turns.size(); ++j) {
        std::string nxt = (j + 1 < turns.size() && turns[j + 1].L == turns[j].L)
                              ? f3(std::fabs(turns[j + 1].pos - turns[j].pos)) : "";
        rows.push_back({std::to_string(tooth), std::to_string(j + 1), std::to_string(turns[j].L + 1),
                        f3(turns[j].pos), nxt, std::to_string(lines[j])});
    }
}

static bool isMach3(const Args& a) {
    std::string c = a.str("controller", "mach3");
    if (c != "mach3" && c != "mach4") die("--controller must be mach3 or mach4");
    return c == "mach3";
}

static void pauseCheck(GCode& g, int every, size_t j, size_t n) {
    if (every > 0 && (j + 1) % every == 0 && j + 1 < n) {
        g.msg(std::to_string(j + 1) + " TURNS DONE - INSPECT / MEASURE PITCH, THEN CYCLE START");
        g.raw("M0");
    }
}

static std::string upper(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(),
                   [](unsigned char c) { return static_cast<char>(std::toupper(c)); });
    return s;
}

static std::string joinInts(const std::vector<int>& v, const std::string& sep) {
    std::string s;
    for (size_t i = 0; i < v.size(); ++i) s += (i ? sep : "") + std::to_string(v[i]);
    return s;
}

// ------------------------------------------------------- 2D outline geometry
static std::vector<Pt> lineOffsetPoly(const std::vector<Pt>& poly, double d) {
    size_t n = poly.size();
    struct Ln { Pt p; Pt dir; };
    std::vector<Ln> lines;
    for (size_t i = 0; i < n; ++i) {
        Pt a = poly[i], b = poly[(i + 1) % n];
        double dx = b.x - a.x, dy = b.y - a.y, L = std::hypot(dx, dy);
        if (L < 1e-12) die("Degenerate polygon edge in former geometry.");
        double nx = dy / L, ny = -dx / L;
        lines.push_back({{a.x + nx * d, a.y + ny * d}, {dx, dy}});
    }
    std::vector<Pt> out;
    for (size_t i = 0; i < n; ++i) {
        const Ln& A = lines[(i + n - 1) % n];
        const Ln& B = lines[i];
        double den = A.dir.x * B.dir.y - A.dir.y * B.dir.x;
        if (std::fabs(den) < 1e-12) die("Parallel adjacent edges in former geometry.");
        double t = ((B.p.x - A.p.x) * B.dir.y - (B.p.y - A.p.y) * B.dir.x) / den;
        out.push_back({A.p.x + A.dir.x * t, A.p.y + A.dir.y * t});
    }
    // Verify that inward offset did not invert any edge direction
    for (size_t i = 0; i < n; ++i) {
        Pt a = out[i], b = out[(i + 1) % n];
        double dot = (b.x - a.x) * lines[i].dir.x + (b.y - a.y) * lines[i].dir.y;
        if (dot <= 1e-9) die("--corner-r is too large for the specified former dimensions.");
    }
    return out;
}

static std::vector<Pt> roundedOutline(const std::vector<Pt>& core, double R, int segPer90) {
    std::vector<Pt> pts;
    if (core.size() == 1) {
        int n = segPer90 * 4;
        for (int i = 0; i < n; ++i) {
            double a = 2 * pi * i / n - pi / 2;
            pts.push_back({core[0].x + R * std::cos(a), core[0].y + R * std::sin(a)});
        }
        return pts;
    }
    size_t n = core.size();
    for (size_t i = 0; i < n; ++i) {
        Pt a = core[(i + n - 1) % n], b = core[i], c = core[(i + 1) % n];
        double aIn = std::atan2(-(b.x - a.x), (b.y - a.y));
        double aOut = std::atan2(-(c.x - b.x), (c.y - b.y));
        while (aOut < aIn) aOut += 2 * pi;
        int k = std::max(1, (int)std::ceil((aOut - aIn) / (pi / 2) * segPer90));
        for (int j = 0; j <= k; ++j) {
            double ang = aIn + (aOut - aIn) * j / k;
            pts.push_back({b.x + R * std::cos(ang), b.y + R * std::sin(ang)});
        }
    }
    return pts;
}

// Closed loop with path fraction s, plus a vertex exactly where the crossover zone starts.
static std::vector<LoopPt> loopWithZone(const std::vector<Pt>& pts, double zone) {
    size_t n = pts.size();
    std::vector<double> seg(n);
    double per = 0;
    for (size_t i = 0; i < n; ++i) { seg[i] = dist(pts[i], pts[(i + 1) % n]); per += seg[i]; }
    double s0 = 1.0 - zone, s = 0.0;
    std::vector<LoopPt> out;
    for (size_t i = 1; i <= n; ++i) {
        Pt p0 = pts[i - 1], p1 = pts[i % n];
        double sNew = s + seg[i - 1] / per;
        if (0.0 < zone && zone < 1.0 && s < s0 && s0 < sNew) {
            double t = (s0 - s) / (sNew - s);
            out.push_back({p0.x + (p1.x - p0.x) * t, p0.y + (p1.y - p0.y) * t, s0});
        }
        out.push_back({p1.x, p1.y, i == n ? 1.0 : sNew});
        s = sNew;
    }
    return out;
}

static double layFrac(double s, bool helical, double zone) {
    if (helical || zone >= 1.0) return s;
    double s0 = 1.0 - zone;
    return s <= s0 ? 0.0 : (s - s0) / zone;
}

// ------------------------------------------------------------ AXIAL FLUX
static std::vector<Turn> planAxial(double wire, double height, int wanted, const Pitch& pitch) {
    double lo = wire / 2, hi = height - wire / 2;
    if (hi < lo) die("Winding window is lower than one wire diameter.");
    std::vector<Turn> turns;
    int k = 0, L = 0;
    while (k < wanted) {
        int d = (L % 2 == 0) ? 1 : -1;
        double pos = d > 0 ? lo : hi;
        int n = 0;
        while (k < wanted && lo - 1e-9 <= pos && pos <= hi + 1e-9) {
            turns.push_back({L, pos, d}); ++k; ++n;
            pos += d * pitch(k - 1);
        }
        if (n == 0) die("Pitch schedule does not fit in the winding window.");
        ++L;
    }
    return turns;
}

static GCode genAxial(const Args& a, Rows& rows) {
    std::string shape = a.str("shape", "trapezoid");
    double wire = a.num("wire", 0.5);
    int turnsWanted = a.integer("turns", 60);
    double height = a.num("height", 8), lead = a.num("lead", 0);
    double wIn = a.num("w-inner", 12), wOut = a.num("w-outer", 24), len = a.num("length", 30);
    double cr = a.num("corner-r", 3);
    std::string dir = a.str("direction", "ccw"), lay = a.str("lay", "step");
    std::string pathMode = a.str("path-mode", "blend");
    double zone = a.num("step-zone", 0.1);
    int seg90 = a.integer("seg-per-90", 8), every = a.integer("pause-every", 0);
    double feed = a.num("feed", 600);

    if (wire <= 0) die("--wire must be > 0");
    if (turnsWanted <= 0) die("--turns must be >= 1");
    if (feed <= 0) die("--feed must be > 0");
    if (seg90 < 1) die("--seg-per-90 must be >= 1");
    if (cr < 0) die("--corner-r must be >= 0");
    if (zone < 0.0 || zone > 1.0) die("--step-zone must be 0..1");
    if (dir != "ccw" && dir != "cw") die("--direction must be ccw or cw");
    if (lay != "step" && lay != "helical") die("--lay must be step or helical");
    if (pathMode != "blend" && pathMode != "exact") die("--path-mode must be blend or exact");
    bool helical = (lay == "helical");

    std::vector<Pt> core;
    if (shape == "trapezoid") {
        if (wIn <= 0 || wOut <= 0 || len <= 0) die("--w-inner, --w-outer, and --length must be > 0");
        core = lineOffsetPoly({{-wIn / 2, -len / 2}, {wIn / 2, -len / 2}, {wOut / 2, len / 2}, {-wOut / 2, len / 2}}, -cr);
    } else if (shape == "rect") {
        if (wIn <= 0 || len <= 0) die("--w-inner and --length must be > 0");
        core = lineOffsetPoly({{-wIn / 2, -len / 2}, {wIn / 2, -len / 2}, {wIn / 2, len / 2}, {-wIn / 2, len / 2}}, -cr);
    } else if (shape == "round") {
        double diam = a.num("diameter", 20);
        if (diam <= 0) die("--diameter must be > 0");
        core = {{0, 0}};
        cr = diam / 2;
    } else die("shape must be trapezoid, rect or round");

    double clr = 0, lp = 0;
    auto warns = resolveClearance(a, clr, lp);
    Pitch pitch(a);
    auto pw = pitchWarns(pitch, wire); warns.insert(warns.end(), pw.begin(), pw.end());
    auto turns = planAxial(wire, height, turnsWanted, pitch);
    int layers = turns.back().L + 1;
    double build = (layers - 1) * lp + wire;
    auto rc = reachCheck(a.num("reach", 0), wire / 2 - std::fabs(lead), height + a.num("flange", 2));
    warns.insert(warns.end(), rc.begin(), rc.end());
    for (auto& w : warns) std::cout << w << "\n";

    GCode g(feed, a.num("safe-z", 40), a.integer("tool", 0), pathMode == "exact", isMach3(a));
    std::vector<int> perLayer(layers, 0);
    for (auto& t : turns) perLayer[t.L]++;
    std::vector<std::string> notes = warns;
    notes.push_back("Shape " + shape + "  turns " + std::to_string(turnsWanted) + "  wire " + f3(wire) +
                    " mm  window " + f3(height) + " mm");
    notes.push_back("Pitch " + pitch.desc + "  layer pitch " + f3(lp) + "  lay " + lay +
                    (lay == "step" ? " (crossover zone " + f3(zone * 100) + " % before start point)" : ""));
    notes.push_back(std::to_string(layers) + " layers: " + joinInts(perLayer, " ") + "  build " + f3(build) + " mm");
    notes.push_back("Needle d " + f3(a.num("needle-d", 1.2)) + "  clearance " + f3(clr) + "  lead " + f3(lead) +
                    "  direction " + upper(dir));
    notes.push_back("Z0 = BOTTOM OF WINDING WINDOW  XY0 = COIL CENTRE");
    g.header("AXIAL FLUX COIL - NEEDLE WINDING", notes);

    std::map<int, std::pair<Pt, std::vector<LoopPt>>> loops;
    std::vector<size_t> lines;
    for (size_t j = 0; j < turns.size(); ++j) {
        const Turn& t = turns[j];
        if (!loops.count(t.L)) {
            double off = cr + t.L * lp + wire + clr;
            auto pts = roundedOutline(core, off, seg90);
            if (dir == "cw") std::reverse(pts.begin(), pts.end());
            loops[t.L] = {pts[0], loopWithZone(pts, lay == "step" ? zone : 0.0)};
        }
        const Pt& start = loops[t.L].first;
        const auto& loop = loops[t.L].second;
        double z0 = t.pos + lead * t.d;
        // Only ramp Z within the same layer; on the last turn of a layer stay at z0
        // so we don't flip the lead direction before stepping out to the next layer.
        bool sameLayerNext = (j + 1 < turns.size() && turns[j + 1].L == t.L);
        double z1 = sameLayerNext ? (turns[j + 1].pos + lead * turns[j + 1].d) : z0;
        if (j == 0) {
            g.g0xy(start.x, start.y); g.g0z(z0 + 5);
            g.g1(start.x, start.y, z0);
            g.msg("TIE WIRE START TO ANCHOR PIN, THEN CYCLE START"); g.raw("M0");
        } else if (turns[j - 1].L != t.L) {
            g.c("LAYER " + std::to_string(t.L + 1) + "  " + (t.d > 0 ? "UP" : "DOWN"));
            g.g1(start.x, start.y, z0);
        }
        if (j == 0) g.c("LAYER 1  UP");
        lines.push_back(g.lineNo());
        g.c("T" + std::to_string(j + 1) + " Z" + f3(t.pos));
        for (auto& p : loop) g.g1(p.x, p.y, z0 + (z1 - z0) * layFrac(p.s, helical, zone));
        pauseCheck(g, every, j, turns.size());
    }
    g.c("TOTAL TURNS " + std::to_string(turns.size()));
    g.footer();
    reportRows(rows, 0, turns, lines);
    return g;
}

// ----------------------------------------------------------- RADIAL FLUX
// Stepped layers: layer L may only occupy radii where the nozzle still fits beside it:
// tooth/2 + L*layerPitch + wire + clearance + needle/2 <= r*sin(pi/slots).
static std::vector<Turn> planRadial(double rStart, double rEnd, double wire, double lp, int slots, double toothW,
                                    double clr, double needleD, const Pitch& pitch, int wanted) {
    double lo = std::min(rStart, rEnd), hi = std::max(rStart, rEnd);
    int rsign = rEnd > rStart ? 1 : -1;
    double s = std::sin(pi / slots);
    std::vector<Turn> turns;
    int k = 0, L = 0;
    while (k < wanted) {
        double rFit = (toothW / 2 + L * lp + wire + clr + needleD / 2) / s;
        double loL = std::max(lo, rFit);
        if (loL > hi + 1e-9) break;
        int d = (L % 2 == 0) ? rsign : -rsign;
        double pos = d > 0 ? loL : hi;
        int n = 0;
        while (k < wanted && loL - 1e-9 <= pos && pos <= hi + 1e-9) {
            turns.push_back({L, pos, d}); ++k; ++n;
            pos += d * pitch(k - 1);
        }
        if (n == 0) break;
        ++L;
    }
    return turns;
}

static GCode genRadial(const Args& a, Rows& rows) {
    double wire = a.num("wire", 0.5);
    int turnsWanted = a.integer("turns", 60);
    int slots = a.integer("slots", 12);
    double toothW = a.num("tooth-w", 5), stack = a.num("stack", 20);
    double rStart = a.num("r-start", 16), rEnd = a.num("r-end", 28);
    double angle0 = a.num("angle0", 0), needleD = a.num("needle-d", 1.2), zGap = a.num("z-gap", 0.5);
    double lead = a.num("lead", 0);
    int every = a.integer("pause-every", 0);
    double feed = a.num("feed", 600);
    std::string pathMode = a.str("path-mode", "exact");
    bool pauseBetween = a.flag("pause-between"), separate = a.flag("separate-coils");

    if (wire <= 0) die("--wire must be > 0");
    if (turnsWanted <= 0) die("--turns must be >= 1");
    if (slots < 2) die("--slots must be >= 2");
    if (toothW <= 0) die("--tooth-w must be > 0");
    if (stack <= 0) die("--stack must be > 0");
    if (rStart <= 0 || rEnd <= 0) die("--r-start and --r-end must be > 0");
    if (feed <= 0) die("--feed must be > 0");
    if (pathMode != "exact" && pathMode != "blend") die("--path-mode must be exact or blend");

    std::vector<int> teeth;
    std::string ts = a.str("teeth", "");
    if (ts.empty()) {
        for (int i = 1; i <= slots; ++i) teeth.push_back(i);
    } else {
        std::stringstream ss(ts);
        std::string tok;
        while (std::getline(ss, tok, ',')) {
            int t = parseInt(tok, "--teeth");
            if (t < 1 || t > slots) die("tooth index " + std::to_string(t) + " out of range 1.." + std::to_string(slots));
            teeth.push_back(t);
        }
        if (teeth.empty()) die("--teeth cannot be empty");
    }

    std::vector<int> pattern;
    {
        std::stringstream ss(a.str("pattern", "+,-"));
        std::string tok;
        while (std::getline(ss, tok, ',')) {
            bool hasPlus = tok.find('+') != std::string::npos;
            bool hasMinus = tok.find('-') != std::string::npos;
            if (hasPlus == hasMinus) die("--pattern entries must be '+' or '-'");
            pattern.push_back(hasPlus ? 1 : -1);
        }
        if (pattern.empty()) die("--pattern cannot be empty");
    }
    int rsign = rEnd > rStart ? 1 : -1;

    double clr = 0, lp = 0;
    auto warns = resolveClearance(a, clr, lp);
    Pitch pitch(a);
    auto pw = pitchWarns(pitch, wire); warns.insert(warns.end(), pw.begin(), pw.end());
    size_t capacity = planRadial(rStart, rEnd, wire, lp, slots, toothW, clr, needleD, pitch, 1000000).size();
    auto turns = planRadial(rStart, rEnd, wire, lp, slots, toothW, clr, needleD, pitch, turnsWanted);
    if (turns.empty()) die("No turns fit: the nozzle does not fit in the slot beside the tooth.");
    if ((int)turns.size() < turnsWanted)
        warns.push_back("WARNING only " + std::to_string(turns.size()) + " of " + std::to_string(turnsWanted) +
                        " turns fit beside the nozzle (slot capacity " + std::to_string(capacity) +
                        "). Thinner nozzle, smaller --gap, or fewer turns");
    else
        warns.push_back("Slot capacity with this nozzle: " + std::to_string(capacity) + " turns/tooth");
    int layers = turns.back().L + 1;
    double build = (layers - 1) * lp + wire;
    double rCross = a.has("r-cross") ? a.num("r-cross", 0) : rStart - rsign * 3.0;
    double crossZ = a.has("cross-z") ? a.num("cross-z", 0) : build + zGap + 2.0;

    double top = 0.0, bot = -stack, endcap = a.num("endcap", 0);
    auto rc = reachCheck(a.num("reach", 0), bot - build - zGap, top + build + zGap + endcap);
    warns.insert(warns.end(), rc.begin(), rc.end());

    double safeZ = a.num("safe-z", 40);
    GCode g(feed, safeZ, a.integer("tool", 0), pathMode == "exact", isMach3(a));
    std::vector<int> perLayer(layers, 0);
    for (auto& t : turns) perLayer[t.L]++;
    std::vector<std::string> notes = {
        "Slots " + std::to_string(slots) + "  teeth " + joinInts(teeth, ",") + "  turns/tooth " + std::to_string(turns.size()),
        "Wire " + f3(wire) + " mm  pitch " + pitch.desc + "  layer pitch " + f3(lp),
        std::to_string(layers) + " layers: " + joinInts(perLayer, " ") + "  build " + f3(build) + " mm",
        "Tooth width " + f3(toothW) + "  stack " + f3(stack) + "  r " + f3(rStart) + " -> " + f3(rEnd),
        "Z0 = TOP OF STACK. STATOR MUST BE RAISED: NEEDLE PASSES BELOW BOTTOM FACE",
        "Lowest needle Z = " + f3(bot - build - zGap),
        "Needle d " + f3(needleD) + "  side clearance " + f3(clr) + "  end clearance " + f3(zGap) + "  lead " + f3(lead)};
    notes.insert(notes.end(), warns.begin(), warns.end());
    if (endcap <= 0) notes.push_back("NO END CAPS: STACK MUST BE EPOXY/POWDER COATED OR SLOT-LINED, EDGES DEBURRED");
    g.header("RADIAL FLUX STATOR - TOOTH NEEDLE WINDING", notes);
    for (auto& w : warns) std::cout << w << "\n";

    auto xy = [](double th, double r, double t) {
        return Pt{r * std::cos(th) - t * std::sin(th), r * std::sin(th) + t * std::cos(th)};
    };

    for (size_t k = 0; k < teeth.size(); ++k) {
        int tooth = teeth[k];
        double theta = (angle0 + (tooth - 1) * 360.0 / slots) * pi / 180.0;
        int sgn = pattern[k % pattern.size()];
        g.c("TOOTH " + std::to_string(tooth) + "  angle " + f3(theta * 180.0 / pi) + "  direction " + (sgn > 0 ? "+" : "-"));
        auto aaOf = [&](int L) { return sgn * (toothW / 2 + L * lp + wire + clr); };
        auto ztOf = [&](int L) { return top + L * lp + wire + zGap; };
        auto zbOf = [&](int L) { return bot - L * lp - wire - zGap; };

        std::vector<size_t> lines;
        for (size_t j = 0; j < turns.size(); ++j) {
            const Turn& t = turns[j];
            double aa = aaOf(t.L), zt = ztOf(t.L), zb = zbOf(t.L);
            double r = t.pos + lead * t.d;
            if (j == 0) {
                Pt p = xy(theta, r, aa);
                if (k == 0 || separate) {
                    g.g0xy(p.x, p.y); g.g0z(zt + 3); g.g1(p.x, p.y, zt);
                    g.msg("TOOTH " + std::to_string(tooth) + ": TIE WIRE START TO ANCHOR PIN, THEN CYCLE START"); g.raw("M0");
                } else {
                    g.g1(p.x, p.y, crossZ);
                    g.g1(p.x, p.y, zt);
                }
                g.c("LAYER 1");
            } else if (turns[j - 1].L != t.L) {
                g.c("LAYER " + std::to_string(t.L + 1));
            }
            lines.push_back(g.lineNo());
            g.c("T" + std::to_string(j + 1) + " R" + f3(t.pos));
            const double seq[3][3] = {{r, aa, zb}, {r, -aa, zb}, {r, -aa, zt}};
            for (auto& q : seq) { Pt p = xy(theta, q[0], q[1]); g.g1(p.x, p.y, q[2]); }
            if (j + 1 < turns.size()) {
                const Turn& n = turns[j + 1];
                Pt p = xy(theta, n.pos + lead * n.d, aaOf(n.L)); g.g1(p.x, p.y, ztOf(n.L));
            } else {
                Pt p = xy(theta, r, aa); g.g1(p.x, p.y, zt);
            }
            pauseCheck(g, every, j, turns.size());
        }
        reportRows(rows, tooth, turns, lines);
        // Stay at the outer layer clearance (aaOf(turns.back().L)) while lifting to crossZ
        // so the nozzle does not cut inward through the wound coil.
        Pt p = xy(theta, turns.back().pos, aaOf(turns.back().L));
        g.g1(p.x, p.y, crossZ);
        if (separate && k + 1 < teeth.size()) {
            g.g0z(safeZ);
            g.msg("TOOTH " + std::to_string(tooth) + " DONE: TIE OFF FINISH LEAD, CUT, THEN CYCLE START"); g.raw("M0");
        } else if (k + 1 < teeth.size()) {
            if (pauseBetween) {
                g.msg("ROUTE / TAPE CROSSOVER WIRE, THEN CYCLE START"); g.raw("M0");
            }
            double nth = (angle0 + (teeth[k + 1] - 1) * 360.0 / slots) * pi / 180.0;
            int steps = std::max(2, (int)(std::fabs((nth - theta) * 180.0 / pi) / 10));
            for (int i = 1; i < steps; ++i) {
                double th = theta + (nth - theta) * i / steps;
                Pt q = xy(th, rCross, 0); g.g1(q.x, q.y, crossZ);
            }
        }
    }
    g.footer();
    return g;
}

// ------------------------------------------------------------------ main
static void usage() {
    std::cout <<
R"(coil_gcode - precision needle-winding G-code for a 3-axis CNC (Mach3 or Mach4). Units mm.

  coil_gcode axial  [options]   coil on a fixed former (trapezoid | rect | round)
  coil_gcode radial [options]   concentrated coils wound on stator teeth

Spacing: --pitch 0.42 | --pitch "10*0.40,5*0.55,0.40" | --pitch-file f.txt
         --pitch-factor 1.05 (default pitch = wire*factor)  --layer-pitch (= wire)
         --lead 0  --report turns.csv  --pause-every N
Common:  --wire 0.5  --turns 60  --needle-d 1.2  --gap 0.25
         --clearance (default needle-d/2 + gap)  --feed 600  --safe-z 40
         --tool N (G43 H#)  --reach 0  --controller mach3|mach4  -o coil.tap
Axial:   --shape trapezoid  --w-inner 12  --w-outer 24  --length 30
         --diameter 20  --corner-r 3  --height 8  --flange 2  --direction ccw|cw
         --lay step|helical  --step-zone 0.1  --seg-per-90 8  --path-mode blend|exact
Radial:  --slots 12  --teeth 1,4,7,10  --pattern +,-  --tooth-w 5  --stack 20
         --r-start 16  --r-end 28  --r-cross (auto)  --cross-z (auto)  --z-gap 0.5
         --angle0 0  --endcap 0  --path-mode exact|blend
         --separate-coils  --pause-between
)";
}

int main(int argc, char** argv) {
    if (argc < 2) { usage(); return 1; }
    std::string mode = argv[1];
    if (mode == "-h" || mode == "--help") { usage(); return 0; }
    if (mode != "axial" && mode != "radial") die("mode must be axial or radial");

    const std::set<std::string> commonOpts = {
        "wire", "turns", "pitch", "pitch-file", "pitch-factor", "layer-pitch",
        "lead", "needle-d", "gap", "clearance", "feed", "safe-z", "tool",
        "reach", "pause-every", "report", "out", "path-mode", "controller"
    };
    const std::set<std::string> axialOpts = {
        "shape", "w-inner", "w-outer", "length", "diameter", "corner-r",
        "height", "direction", "flange", "lay", "step-zone", "seg-per-90"
    };
    const std::set<std::string> radialOpts = {
        "slots", "teeth", "pattern", "tooth-w", "stack", "r-start", "r-end",
        "r-cross", "cross-z", "z-gap", "angle0", "endcap"
    };
    const std::set<std::string> radialFlags = {
        "pause-between", "separate-coils"
    };

    Args a;
    for (int i = 2; i < argc; ++i) {
        std::string k = argv[i];
        if (k == "-h" || k == "--help") { usage(); return 0; }
        if (k == "-o") k = "--out";
        if (k.rfind("--", 0) != 0) die("unexpected argument: " + k);
        k = k.substr(2);
        if (radialFlags.count(k)) {
            if (mode != "radial") die("--" + k + " is only valid in radial mode");
            a.flags.insert(k);
            continue;
        }
        bool validKey = commonOpts.count(k) ||
                        (mode == "axial" && axialOpts.count(k)) ||
                        (mode == "radial" && radialOpts.count(k));
        if (!validKey) die("unknown or mode-mismatched option: --" + k);
        if (i + 1 >= argc) die("missing value for --" + k);
        a.kv[k] = argv[++i];
    }

    isMach3(a);     // validate --controller before generating, like the Python argument parser
    Rows rows;
    GCode g = mode == "axial" ? genAxial(a, rows) : genRadial(a, rows);
    std::string out = a.str("out", "coil.tap");
    if (!g.save(out)) die("cannot write " + out);
    std::cout << "Wrote " << out << ": " << g.count() << " lines\n";
    if (a.has("report")) {
        writeReport(a.str("report", ""), rows);
        std::cout << "Report " << a.str("report", "") << ": " << rows.size() << " turns\n";
    }
    return 0;
}
