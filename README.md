# CNC needle coil winder (coilWinder)

Precision **needle winding of motor coils on a 3-axis CNC router** (Mach3), for the small
axial-flux motors and actuators of the ODTU PowerLab research group.

The spindle stays locked. A ruby-tipped winding nozzle hangs from a clamp on the spindle housing,
the wire is fed straight down through it, and X/Y/Z move the nozzle around the motor core. No
rotary table is needed. A G-code generator turns coil dimensions into a Mach3 program (Mach4 is
also supported), with control over the distance between every individual turn.

This repository is the CNC side of **mini project 05, "CNC'den igneli bobin sarma makinesi"** in
[odtu/mini-projects](https://github.com/odtu/mini-projects/tree/main/projeler/05-bobin-sarma-makinesi)
(ODTU members). It holds the winding head and fixture designs (CAD, print files, cost list), a
Mach3 G-code generator with a Windows interface, a collision simulator and the operator manual.
Its sibling project, [odtu/axial-flux-coil-winder](https://github.com/odtu/axial-flux-coil-winder),
is the browser-based winder for an Ender 3 printer; ideas and code can move freely between the two.

| | |
|---|---|
| ![Apparatus v5](docs/images/v5_overview.png) | ![Axial coil path](docs/images/preview_axial.png) |
| Apparatus v5: printed head on the spindle housing, magnetic core nest | Nozzle path for an axial-flux coil |

## Repository layout

| Path | Contents |
|---|---|
| `generator/coil_gcode.py` | G-code generator, Python 3 |
| `generator/coil_gcode.cpp` | Same generator in C++17, byte-identical output |
| `generator/spacing_example.txt` | Example per-turn pitch schedule |
| `generator/legacy/` | Generator v1 and the contributed `coil_gcode_fixed.cpp` (superseded, kept for reference; git tags `generator-v1`, `generator-v2`) |
| `gui/` | Windows interface for the generator (axial mode); see `gui/README.md` |
| `examples/` | Example `.tap` programs (Mach3) and their per-turn CSV reports |
| [`docs/User_Manual.md`](docs/User_Manual.md) | **User manual** for operators: setting up and running a winding job |
| `docs/Needle_Winding_System_Guide.md` | **Full guide**: how the apparatus and the generator work |
| [`docs/Apparatus_v5_Costs.md`](docs/Apparatus_v5_Costs.md) | Cost list of apparatus v5 (Turkish prices) |
| `cad/` | CAD snapshots: STEP, STL print files and a self-contained Fusion file (see `cad/README.md`) |
| `tests/parity_test.py` | Checks that the Python and C++ generators produce identical output |
| `tests/collision_sim.py` | Sweeps the nozzle head along a program and checks clearances |
| `CLAUDE.md` | Project notes for AI-assisted work (Claude Code): rules, machine facts, design history |

## Quick start

```bash
cd generator

# Python
python coil_gcode.py axial --w-inner 12.4 --w-outer 24.4 --length 30.4 --corner-r 3.2 --height 8 \
    --flange 0 --wire 0.5 --turns 60 --pitch 0.52 --needle-d 1.6 --reach 32 -o coil.tap

# C++
g++ -O2 -std=c++17 -o coil_gcode coil_gcode.cpp
./coil_gcode axial --wire 0.5 --turns 60 --pitch 0.52 -o coil.tap
```

The output is for **Mach3** by default: operator prompts before each pause appear on the Mach3
status line as `(MSG,...)`. Add `--controller mach4` for Mach4. Run `axial --help` for every
option. The main features are:

- **Per-turn spacing.** A fixed pitch, or a schedule such as `--pitch "8*0.36,0.60,0.36"`.
- **Layer pitch, lay pattern and lead.** Set the distance between layers (`--layer-pitch`), choose a flat "step" lay or a helix (`--lay step|helical`), and compensate for wire lag (`--lead`).
- **Safety and calibration aids.** Holder-reach and nozzle-clearance checks, per-turn CSV reports, inspection pauses, and tool-length offsets (`G43 H#`) for each nozzle.

**Windows interface:** double-click `gui\build.bat`, then start `build\coilWinderGui.exe`. See
`gui/README.md` and the [User Manual](docs/User_Manual.md).

The generator also has a `radial` mode (coils wound on stator teeth). **Do not run radial programs
on the current apparatus**: the vertical nozzle would be driven through the stator (see the guide).

## Safety

The spindle must **never run** while the nozzle and wire are fitted. The program sends `M5`, but
also disable the spindle output in Mach3 or disconnect the VFD. Always do an air run without wire,
with Z raised, before winding. See section 5 of the guide.

## Status

- **Generator v3:** Mach3 output (default) and Mach4 output. The Python and C++ versions match on every test configuration and reject invalid input with the same messages (37 checks). Mach4 output is byte-identical to v2. v1 and v2 are kept under git tags.
- **Apparatus v5**, made mostly by **3D printing** (PETG): one printed head frame clamps the spindle housing, a felt-pad tensioner sets the tension, a wire stand beside the machine feeds the wire from above, and coils are wound directly onto the motor core, held in a printed magnetic form-fit nest without screws or clamps. Only the fixture plate is aluminium (holes only). All designs are parametric, with zero interferences and no contact in the collision sweep. Print files: `cad/v5/print/`. Cost: about 2,000 TL in parts.
- **Next:** adapt v5 to the RoLab machine's measured spindle mount (77 mm), measure the real nozzle, and design a fixture for a complete axial-flux stator (teeth pointing up). See the open items in `CLAUDE.md`.

## Contributing

Issues and pull requests are welcome, from ODTU students and anyone else. Before changing the
generator, read the rules in `CLAUDE.md`: the Python and C++ versions must stay byte-identical,
and `python tests/parity_test.py` must pass. CAD changes go into the Fusion designs (parametric,
no base features) and are re-exported to `cad/`.

## Licence

[MIT](LICENSE). Running G-code on a machine tool is at your own risk: check every program with an
air run first.
