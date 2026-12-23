# CLAUDE.md - coilWinder

Needle winding of motor coils on a 3-axis CNC router (Mach3), for the small axial-flux motors
and actuators of ODTU PowerLab. **Public repository `odtu/cnc-needle-coil-winder`, MIT licence**,
the CNC side of mini project 05 in `odtu/mini-projects` (private, Turkish; mentors Elif,
Abdulkadir, Halit = the owner). Sibling project: `odtu/axial-flux-coil-winder` (browser-based
winder for an Ender 3, MIT). The spindle is locked; a ruby winding nozzle, hung from a clamp on the
spindle housing (apparatus v5, printable), is moved by X/Y/Z around the motor core, which is wound
directly. A G-code generator turns coil dimensions into Mach3 programs (Mach4 optional).

## Layout

- `generator/coil_gcode.py` and `generator/coil_gcode.cpp` - the generator (v3), Python and C++
  twins with **byte-identical output**. `--controller mach3` (default): operator prompts before
  each M0 as `(MSG,...)` and a `(CONTROLLER MACH3)` header line; `mach4`: byte-identical to v2.
  `generator/legacy/` keeps v1 and the contributed `coil_gcode_fixed.cpp`; git tags
  `generator-v1` and `generator-v2` = last commit of each version.
- `gui/coilWinderGui.cpp` - Win32 interface (axial mode only). It runs `build/coil_gcode.exe`;
  it must not contain its own copy of the winding algorithms.
- `tests/parity_test.py` - Python vs C++: 15 output configurations + 22 invalid inputs (37 checks).
- `tests/collision_sim.py` - sweeps the nozzle head along a program against the fixtures and the
  growing coil. `--apparatus v5` (default; printable head + core fixture, axial only), `v4`, or `v3` (v3 head,
  former and stator fixtures); `--w-inner/--w-outer/--length/--corner-r` = the former given to the
  generator (default: v4 example core + 0.2 mm liner). Needs
  `pip install trimesh manifold3d python-fcl shapely mapbox_earcut rtree` (installed on the lab PC).
- `docs/Needle_Winding_System_Guide.md` (design + generator), `docs/User_Manual.md` (operators).
- `docs/Apparatus_v5_Costs.md` - v5 cost list in TL (Turkish shops, Nov 2026).
- `docs/Manual_Winder_MW1.md` - hand-cranked winder MW1, **shelved (will not be built)**: base
  unit + Kit A (axial former) + Kit B (outrunner tooth indexer). CAD in Fusion folder
  `Manual Winder MW1` (one design, a component per part, 51 as-built joints + a dial-to-carriage
  motion link; part geometry is fixed base features, not parametric) and `cad/manual_winder_mw1/`.
- `examples/` - example programs and turn reports. `cad/` - Fusion/STEP snapshots (`cad/v5/` = current: STEP + STL of the printed parts in `cad/v5/print/`; `cad/v4/` =
  v4 as STEP).
- `build/` - build output, git-ignored.

## Commands (Windows, repo root)

- Build both programs and run the parity test: `gui\build.bat nopause`
  (finds MSVC via vswhere; Visual Studio 18 Community is installed on the lab PC). A
  "'vswhere.exe' is not recognized" line from vcvars64/VsDevCmd is harmless: it appears when
  NoDefaultCurrentDirectoryInExePath=1 is set (as in Claude Code's shell) and the build still works.
- Parity test alone: `python tests\parity_test.py --cpp build\coil_gcode.exe` -> must print 37/37.
- Python generator: `python generator\coil_gcode.py axial --help`.

## Rules for every change

1. **Python and C++ generators stay byte-identical.** Any generator change goes into both, then
   run the parity test (37/37) before committing. Add a parity configuration for new options.
2. **Never change G-code output by accident.** For refactors, compare old/new output on all
   parity configurations. Regenerate `examples/` only for intended behaviour changes.
3. **Code identifiers are camelCase** (types PascalCase). Command-line flags stay kebab-case
   (`--w-inner`), CSV report columns and Fusion parameter names stay as they are.
4. **Keep old versions**: superseded generator versions go to `generator/legacy/` and/or a git tag.
5. Keep source and docs **ASCII-only** where practical.
6. **Commit and push** every finished change to `origin/main`, with clear, detailed messages
   (what changed, why, how it was verified). No need to ask first: the owner reverts on GitHub
   if needed. Still never force-push or rewrite pushed history.
7. Write everything directly into this repository.

## The machine (owner's photos, 2026-11-26 and 2026-12-23)

Seen in the photos or measured by the owner:

- RoLab (Afsar hoca's lab) desktop **gantry** router, controller **Mach3** (per the project 05
  README). The table is fixed; the head moves in X, Y and Z relative to the table and to anything
  standing beside the machine. Axes are drawn on the side plate: +Z up, +Y towards the rear, so
  the open front of the spindle faces **-Y**.
- Spindle: AREL high-frequency motor, 2.2 kW, 300 Hz, 18000 rpm, about 7.9 kg, air-cooled, bolted
  by its flat back to the Z carriage plate (no clamp around the body).
- **Clamp surface: the smooth cylinder under the square front flange, 77 mm diameter, 37 mm tall**
  (measured). It is free at the front and on both sides. The flange above is wider, so a ring
  can only go on from below and cannot be taller than 37 mm.
- **Behind the cylinder** are the Z carriage plate, the Z screw's lower bearing block (black,
  fixed) and the Z rails. The v5 ring has its clamp ear and screws on the side opposite the
  nozzle, i.e. exactly there. The ear must move to a side (X), and the ring wall at the back
  must fit the gap.
- Terminal box and cable stick out at the front of the spindle, above the clamp surface. The wire
  dropping to the tensioner has to pass in front of them.
- Table: three T-slots running front to back (Y), M8 T-nuts, machine vise.
- **Rotary axis: a motorised 3-jaw chuck unit stands beside the machine.** Not confirmed that it
  works or is wired to Mach3. It could index a stator for the shelved radial mode.

Estimated from photos, NOT for final dimensions: T-slot spacing about 100-115 mm (the 120 mm v5
plate is too small to bolt to two slots); spindle shaft about 24 mm diameter, sticking out
roughly 20-35 mm below the cylinder with the collet nut off.

Still to measure: gap from the back of the cylinder to the nearest part behind it (at Z top and
bottom), shaft length below the cylinder, terminal box front face to spindle axis, T-slot
spacing and opening width, height of the cylinder's lower edge above the table at Z top and
bottom (v5 needs about 100 mm while winding and 140 mm at safe Z, plate on the table).

v5 is not adapted yet: `hous_d` is still 65 mm; with 77 mm the ring OD becomes 97 and `ax_x` must
go from 60 to at least 67.

## Safety-critical knowledge

- **Radial (stator-tooth) mode is physically unsafe with the current apparatus.** The nozzle is
  vertical and its body extends 48 mm above the tip; passing under a tooth drives the 10 mm tip tube
  through the stator (found with the collision simulator: 9.15 mm into the tooth on line 27 of the
  example program). Do not run or recommend radial programs. The CLI still generates them; locking
  the radial mode (refuse with an explanation) has been proposed but not done yet.
- Axial mode was verified by simulation on the v3 former: no contact; nozzle-to-wire gap 0.23 mm;
  the bottom turns run only **0.25 mm above the lower flange** (v4: above the core's base shoe),
  so Z0 must be set to +/- 0.2 mm. v4 (2026-11-24, v4 example core, 60 turns, 4 layers): no
  contact; tip 0.25 mm above the core's base shoe, 0.75 mm above the nest, 0.90 mm from the tooth;
  nozzle-to-wire gap 0.220 mm. The v3 results are unchanged by the port. v5: the same nozzle
  clearances; the printed head frame passes 8.6 mm from an anchor post.
- v4 winds directly onto the motor core: the core must be insulated where the wire touches it.
- In v3 the spindle could be turned by wire tension (holder in the collet, 45 mm off axis); v4
  hangs the arm from the housing clamp so the spindle carries no load.
- The program contains M5 but operators must also lock out the spindle physically.

## CAD (Autodesk Fusion)

**No hybrid designs.** Model every new design parametrically from the first feature: named user
parameters, fully constrained sketches, extrude/revolve features on the timeline, and joints
between components (one grounded base per assembly). Never build with direct modelling,
temporary B-rep bodies or base features and convert to parametric afterwards - that is a mess to
work with. Applies to quick concepts too (less detail, same method). MW1 was built that way before
this rule and stays as it is for now.

**Current: `Coil_Winding_System > Needle Winding Apparatus v5`** (part numbers `NWA5-`), made
mostly by 3D printing (PETG, 220 mm bed): 28 parametric designs (62 sketches, 206 parameters).
`NWA5-100` head (24 parts, 23 joints): `101` printed head frame (split clamp ring 2 x M5 on the
housing, 20 x 40 pillar, rear web; prints ring-top down without supports), `102` printed nozzle
clamp (6 mm shank, no sleeve), `105` bought U623ZZ pulley + `118` printed spacer, felt tensioner
`107`-`111` (printed body), heat-set inserts. Spindle axis at X = 60 (was 45). `NWA5-200` fixture
(14 parts, 13 joints): aluminium plate `201` with holes only, printed nest `203` located by a D6
dowel `207`, 2 off-centre ejector holes. Print-fit values are user parameters (`clr`, `mag_d`,
bores, insert holes). Set `hous_d` in `101` to the measured housing before printing.
`NWA5-300` wire supply stand (beside the mill, not in the top assembly's machine frame): printed
base `301` with spool post, 2020 pole `302` + boom `303`, printed corner block `304`, 2 sliding
eyelet holders `305` (slider joints), example spool `306`; the boom-end eyelet sits above the
tensioner. `cad/v5/` also has a self-contained `.f3d` (links broken in a temporary copy, never
saved). Save Fusion documents by reference, never via `app.activeDocument` across script calls
(the user may have another design open): that once saved MW1 as `NWA5-300`, now renamed
`ZZ accidental copy of MW1-000 - not part of v5` in the v5 folder (Fusion would not delete it).

Previous: `Coil_Winding_System > Needle Winding Apparatus v4` (part numbers `NWA4-`): 26
designs, all parametric (no base features, 64 fully constrained sketches, 217 user parameters).
`NWA4-000` top = `100` head (22 parts, 21 joints: spindle reference grounded, `106` split clamp
on the 65 mm housing, `114` arm hanger, `101` holder arm with M4 threads in the boss, felt
tensioner `107`-`111`) + `200` axial core fixture (13 parts, 12 joints: plate `201` grounded, `203`
core nest = form-fit pocket for the core's base shoe + 4 x `204` magnets D6x3, ejector hole;
`205` example core, `206` example coil). Core parameters are duplicated in `203`/`205`/`206`.
No radial fixtures in v4. Parts were scripted through the API with a helper that makes fully
constrained, parameter-driven sketches (rectangles, circles, exact rounded-trapezoid offsets as
offset constraint + fillets); the API's rectangle needs explicit horizontal/vertical constraints,
and Fusion sketch offsets keep sharp corners.

Previous: `Coil_Winding_System > Needle Winding Apparatus v3` (kept unchanged): every part is a Part design,
assembled in Assembly designs (NWA3-000 top, 100 nozzle head, 200 axial fixture, 300 outrunner,
400 inrunner); 46 parts, 42 joints, zero interferences. Fully parametric (user parameters, fully
constrained sketches): 101 holder arm, 103 nozzle sleeve, 201 fixture plate, 203/204/205 former
(former parameters are duplicated across the three former parts). Not yet parametric: mandrel,
bore sleeve, OD clamp ring, head bracket. The Fusion MCP connector can drive Fusion; large scripts
(> ~6 KB) through it time out, and non-ASCII characters in scripts get garbled.

## Open items

- Real nozzle measurements (shank, tip OD, bore, length) and the group's stator dimensions are
  still to come; the model and defaults use placeholders (1.6 mm tip, 32 mm reach).
- Radial mode redesign. Preferred option: horizontal (radial) nozzle plus a manual index plate for
  the stator; alternative: wind coils on formers (axial mode) for open-slot/segmented stators.
- Lock the radial mode in both generators until the redesign (needs owner approval).
- Adapt v5 to the real machine (see "The machine"): 77 mm ring, ear moved to a side, `ax_x`
  >= 67, plate bolted to the T-slots, wire path in front of the terminal box. Print a thin
  test ring before the full head frame, plus a fit test of the nest and nozzle clamp.
- Real core dimensions (tooth, base shoe, insulation) for the nest; measure the magnet hold on
  the real core material.
- v3 only: make the mandrel, bore sleeve and OD clamp ring parametric.
- Optional: VS Code build task (Ctrl+Shift+B) for `gui\build.bat`.
