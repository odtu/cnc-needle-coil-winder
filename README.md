# coilWinder

Precision **needle winding of motor coils on a 3-axis CNC mill** (Mach4), for the small axial-flux and radial-flux motors used in robotic actuators.

The spindle stays locked. A ruby-tipped winding nozzle is clamped to the spindle nose, the wire is fed straight down through it, and X/Y/Z move the nozzle around a fixed former or stator. No rotary table is needed. A G-code generator turns coil dimensions into a Mach4 program, with control over the distance between every individual turn.

| | |
|---|---|
| ![Axial coil path](docs/images/preview_axial.png) | ![Radial stator path](docs/images/preview_radial.png) |
| Axial-flux coil on a trapezoid former | Phase A of a 12-slot outrunner stator |

## Repository layout

| Path | Contents |
|---|---|
| `generator/coil_gcode.py` | G-code generator, Python 3 |
| `generator/coil_gcode.cpp` | Same generator in C++17, byte-identical output |
| `generator/spacing_example.txt` | Example per-turn pitch schedule |
| `generator/legacy/` | Generator v1 and the contributed `coil_gcode_fixed.cpp` that v2 was merged from (superseded, kept for reference; also git tag `generator-v1`) |
| `examples/` | Example `.tap` programs and their per-turn CSV reports |
| `docs/Needle_Winding_System_Guide.md` | **Full guide**: how the apparatus and the generator work |
| [`docs/User_Manual.md`](docs/User_Manual.md) | **User manual** for operators: setting up and running a winding job |
| `cad/` | Fusion exports of the winding apparatus (see `cad/README.md`) |
| `tests/parity_test.py` | Checks the Python and C++ generators produce identical output |
| `gui/` | Windows interface for the C++ generator (axial mode); see `gui/README.md` |

## Quick start

```bash
cd generator

# Python
python coil_gcode.py axial --w-inner 12 --w-outer 24 --length 30 --height 8 \
    --wire 0.5 --turns 60 --pitch 0.52 --needle-d 1.6 --reach 32 -o coil.tap

# C++
g++ -O2 -std=c++17 -o coil_gcode coil_gcode.cpp
./coil_gcode radial --slots 12 --tooth-w 4 --stack 10 --r-start 15 --r-end 22 \
    --wire 0.35 --turns 40 --needle-d 1.0 --teeth 1,4,7,10 --pattern "+,-" -o phaseA.tap
```

Run either with `axial --help` or `radial --help` for every option. The main features are:

- **Per-turn spacing.** A fixed pitch, or a schedule such as `--pitch "8*0.36,0.60,0.36"`.
- **Layer pitch, lay pattern and lead.** Set the distance between layers (`--layer-pitch`), choose a flat "step" lay or a helix (`--lay step|helical`), and compensate for wire lag (`--lead`).
- **Stepped layers in radial mode.** The coil follows the widening slot, and the program reports how many turns fit beside the nozzle.
- **Safety and calibration aids.** Holder-reach and nozzle-clearance checks, per-turn CSV reports, inspection pauses, and Mach4 tool-length offsets for each nozzle.

**Windows interface:** double-click `gui\build.bat`, then start `build\coilWinderGui.exe` (axial mode only). See `gui/README.md` and the operator [User Manual](docs/User_Manual.md).

## Safety

The spindle must **never run** while the nozzle and wire are fitted. The program sends `M5`, but also disable the spindle output in Mach4 or disconnect the VFD. Always do an air run without wire, with Z raised, before winding. See section 5 of the guide.

## Status

- The generator is at **v2** and verified: the Python and C++ versions match on every test configuration, and both reject invalid input with the same messages. v2 added strict input validation and fixed a crossover move that could hit the stator clamp nut (see `docs/` and the git history). v1 is kept in `generator/legacy/` and under the git tag `generator-v1`.
- The apparatus is at design iteration **v5**, made mostly by **3D printing** (PETG): one printed head frame clamps the spindle housing (the spindle carries no load), a felt-pad tensioner sets the tension, and coils are wound directly onto the motor core, held in a printed magnetic form-fit nest without screws or clamps. Only the fixture plate is aluminium (holes only). All 28 v5 designs are parametric, with zero interferences and no contact in the collision sweep. Print files: `cad/v5/print/`. Cost: about 2,000 TL in parts ([`docs/Apparatus_v5_Costs.md`](docs/Apparatus_v5_Costs.md)). See section 3.0 of the guide; v4 and v3 are kept in Fusion and in `cad/`.
- Waiting on the real nozzle and stator dimensions, which will set the parametric parts and the examples.

## Licence

Internal research material, **all rights reserved**. Use is limited to the research group and the collaborators it authorises. See [`LICENSE`](LICENSE). Check the university's intellectual-property policy before publishing anything from this repository.
