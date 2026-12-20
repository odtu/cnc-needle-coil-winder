#!/usr/bin/env python3
"""
parity_test.py - check that coil_gcode.py and coil_gcode.cpp produce identical output.

    python tests/parity_test.py                 # builds the C++ version with g++ (or cl)
    python tests/parity_test.py --cpp PATH      # use an already-built binary

For every configuration below, both generators are run and their G-code, turn report and
console output are compared byte for byte. Invalid inputs must be rejected by both, with the
same message where both use their own validation. Exit code 0 = all checks passed.
"""
import argparse, os, shutil, subprocess, sys, tempfile

hereDir = os.path.dirname(os.path.abspath(__file__))
generatorDir = os.path.join(hereDir, "..", "generator")
pyScript = os.path.join(generatorDir, "coil_gcode.py")
cppSource = os.path.join(generatorDir, "coil_gcode.cpp")
scheduleFile = os.path.join(generatorDir, "spacing_example.txt")

configs = [
    ["axial"],
    ["axial", "--lay", "helical"],
    ["axial", "--shape", "round", "--diameter", "8", "--height", "4", "--wire", "0.2", "--turns", "80",
     "--needle-d", "0.8", "--path-mode", "exact", "--tool", "4", "--reach", "20", "--pitch", "0.21", "--lead", "0.03"],
    ["axial", "--shape", "rect", "--w-inner", "6", "--length", "10", "--corner-r", "1", "--height", "3", "--wire", "0.15",
     "--turns", "120", "--needle-d", "0.6", "--direction", "cw", "--pitch-file", scheduleFile, "--layer-pitch", "0.13", "--step-zone", "0.05"],
    ["axial", "--pitch", "3*0.5,0.8,0.5", "--height", "4", "--turns", "20", "--pause-every", "5", "--clearance", "0.3"],
    ["axial", "--step-zone", "1", "--seg-per-90", "16", "--pitch", "0.45"],
    ["radial"],
    ["radial", "--slots", "12", "--tooth-w", "4", "--stack", "10", "--r-start", "15", "--r-end", "22", "--wire", "0.35",
     "--turns", "30", "--needle-d", "1.0", "--separate-coils", "--teeth", "1,2,3", "--tool", "2", "--reach", "30", "--lead", "0.1"],
    ["radial", "--slots", "12", "--tooth-w", "4", "--stack", "10", "--r-start", "15", "--r-end", "22", "--wire", "0.35",
     "--turns", "60", "--needle-d", "1.0", "--pause-between", "--path-mode", "blend", "--pitch-file", scheduleFile, "--pause-every", "7"],
    ["radial", "--slots", "9", "--tooth-w", "3", "--stack", "8", "--r-start", "20", "--r-end", "13", "--wire", "0.25",
     "--turns", "50", "--needle-d", "0.8", "--gap", "0.15", "--layer-pitch", "0.22", "--pitch", "10*0.26,0.3"],
    ["radial", "--slots", "12", "--tooth-w", "2.5", "--stack", "4", "--r-start", "7", "--r-end", "11", "--wire", "0.15",
     "--turns", "70", "--needle-d", "0.5", "--gap", "0.1", "--pitch", "0.14"],
    ["radial", "--slots", "18", "--tooth-w", "3", "--stack", "6", "--r-start", "28", "--r-end", "21", "--wire", "0.3",
     "--turns", "40", "--needle-d", "0.8", "--teeth", "1,4,7,10,13,16", "--pattern", "+,-"],
    ["radial", "--slots", "12", "--tooth-w", "4", "--stack", "10", "--r-start", "15", "--r-end", "22", "--wire", "0.35",
     "--turns", "40", "--needle-d", "1.0", "--teeth", "1,4,7,10", "--pattern", "+,-", "--pause-between"],
    ["axial", "--controller", "mach4", "--pause-every", "10", "--tool", "1", "--reach", "32"],
    ["radial", "--controller", "mach4", "--slots", "12", "--tooth-w", "4", "--stack", "10", "--r-start", "15", "--r-end", "22",
     "--wire", "0.35", "--turns", "20", "--needle-d", "1.0", "--teeth", "1,4", "--separate-coils", "--pause-every", "5"],
]

# invalid input: both versions must stop with the same message (exit code 1)
errorCases = [
    ["axial", "--turns", "0"], ["axial", "--wire", "-0.5"], ["axial", "--w-inner", "4", "--corner-r", "3"],
    ["axial", "--shape", "round", "--diameter", "0"], ["axial", "--step-zone", "1.5"], ["axial", "--pitch", "0*0.4"],
    ["axial", "--pitch", "4*0,4"], ["axial", "--gap", "-1"], ["axial", "--clearance", "0"], ["axial", "--tool", "-2"],
    ["radial", "--teeth", "1,13"], ["radial", "--teeth", "1,,4"], ["radial", "--pattern", "+,x"],
    ["radial", "--slots", "1"], ["radial", "--stack", "0"], ["radial", "--pause-every", "-1"],
]
# rejected by both, wording may differ (Python argparse formats its own errors)
rejectCases = [["radial", "--wire", "0,35"], ["radial", "--teeht", "1,4"], ["radial", "--height", "8"],
               ["axial", "--wire", "nan"], ["axial", "--turns", "99999999999"], ["axial", "--controller", "mach2"]]

def buildCpp(tmp):
    exe = os.path.join(tmp, "coil_gcode.exe" if os.name == "nt" else "coil_gcode")
    if shutil.which("g++"):
        cmd = ["g++", "-O2", "-std=c++17", "-o", exe, cppSource]
    elif shutil.which("cl"):
        cmd = ["cl", "/O2", "/std:c++17", "/EHsc", f"/Fe:{exe}", f"/Fo:{tmp}{os.sep}", cppSource]
    else:
        sys.exit("No C++ compiler found (g++ or cl). Build it yourself and pass --cpp PATH.")
    subprocess.run(cmd, check=True)
    return exe

def run(cmd, out, rep):
    r = subprocess.run(cmd + ["-o", out, "--report", rep], capture_output=True, text=True)
    text = (r.stdout + r.stderr).replace(out, "<out>").replace(rep, "<rep>")
    data = open(out, "rb").read() if os.path.exists(out) else b""
    report = open(rep, "rb").read() if os.path.exists(rep) else b""
    return data, report, text

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cpp", help="path to a built coil_gcode binary")
    a = ap.parse_args()
    tmp = tempfile.mkdtemp(prefix="coil_parity_")
    exe = a.cpp or buildCpp(tmp)
    fails = 0
    for i, cfg in enumerate(configs):
        p = run([sys.executable, pyScript] + cfg, os.path.join(tmp, f"py{i}.tap"), os.path.join(tmp, f"py{i}.csv"))
        c = run([exe] + cfg, os.path.join(tmp, f"cpp{i}.tap"), os.path.join(tmp, f"cpp{i}.csv"))
        same = p == c
        fails += not same
        lines = p[0].count(b"\n")
        print(f"{'MATCH' if same else 'DIFF '}  {lines:5d} lines  {' '.join(os.path.basename(x) for x in cfg)}")
    for cfg in errorCases + rejectCases:
        p = subprocess.run([sys.executable, pyScript] + cfg + ["-o", os.path.join(tmp, "e.tap")], capture_output=True, text=True)
        c = subprocess.run([exe] + cfg + ["-o", os.path.join(tmp, "e.tap")], capture_output=True, text=True)
        pMsg, cMsg = p.stderr.strip().splitlines()[-1:] , c.stderr.strip().splitlines()[-1:]
        same = p.returncode != 0 and c.returncode != 0 and (cfg in rejectCases or pMsg == cMsg)
        fails += not same
        print(f"{'REJECT' if same else 'FAIL  '}  {' '.join(cfg):40s} {cMsg[0] if cMsg else ''}")
    shutil.rmtree(tmp, ignore_errors=True)
    total = len(configs) + len(errorCases) + len(rejectCases)
    print(f"\n{total - fails}/{total} checks passed ({len(configs)} output configurations, {len(errorCases) + len(rejectCases)} invalid inputs)")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
