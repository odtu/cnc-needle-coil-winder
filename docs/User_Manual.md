# Coil Winder - User Manual

This manual explains how to wind a coil with the needle-winding system: from entering the coil in
the Windows interface to winding it on the CNC mill. For how the apparatus and the generator are
designed, see `docs/Needle_Winding_System_Guide.md`.

---

## 1. What the system does

The CNC mill becomes a coil winder. The spindle stays **locked and never turns**. A ruby-tipped
winding nozzle hangs from a clamp around the spindle housing (apparatus v5; nothing is held in the
collet), the wire runs down through it, and the mill's X, Y and Z axes move the nozzle around the
**motor core**, which sits in a fixture on the table. The interface turns your coil dimensions into
a Mach3 program (`.tap` file) that makes those moves (Mach4 is also supported).

**Supported:** axial-flux coils wound **directly onto the motor core** (trapezoid, rectangle or
round tooth outline). The core is held by its base in a shaped pocket with magnets: no screws and
no clamps touch it.

**Not supported:** winding directly onto stator teeth (radial mode). With the vertical nozzle of
the current apparatus, that path would drive the nozzle through the stator. The interface does not
offer it, and radial programs must not be run.

---

## 2. Safety - read before every session

1. **Lock out the spindle.** The program sends M5, but also disable the spindle output in Mach3 or
   disconnect the VFD. A spindle that starts with wire attached can cause serious injury.
2. **Always do an air run first** (section 8.1), with Z raised and no wire.
3. **Keep hands clear while the program runs.** Only reach in when the machine is stopped at a
   pause (M0) and the status shows it is waiting for Cycle Start.
4. **Wind the first coil of any new setup slowly** (30-50 % feed override).
5. The bottom turns run only **0.25 mm** above the core's base shoe. Set Z0 accurately
   (section 7.3) or the nozzle will drag on the shoe.
6. **The core must be insulated** where the wire touches it (coating, powder coat or a liner).
   The wire is wound directly onto it, and sharp edges cut through the enamel.

---

## 3. What you need

- The CNC router with Mach3, the v5 needle-winding apparatus (printed head frame on the housing
  clamp, felt tensioner, printed core nest for your core) and a ruby winding nozzle in its sleeve.
- The motor core to wind, insulated, and a core nest made for its base outline.
- Magnet wire, a micrometer or digital caliper, and a dial indicator for setting up.
- A Windows PC with the repository (`D:\coilWinder\coilWinder` on the lab PC).
- To build the programs: Visual Studio with the C++ tools. Python 3 is optional (it runs the
  self-check during the build).

---

## 4. Starting the interface

1. Open the repository folder, then the **`build`** folder.
2. Double-click **`coilWinderGui.exe`**. `coil_gcode.exe` must be in the same folder.
   Tip: right-click `coilWinderGui.exe` > **Send to** > **Desktop (create shortcut)**.

**If the `build` folder or the programs are missing** (fresh copy from GitHub, another PC, or after
a code change): double-click **`gui\build.bat`**. It builds both programs into `build\` and checks
them. Wait for `Done.` and, if Python is installed, `37/37 checks passed`. If it reports
`PARITY TEST FAILED`, do not use that build - report it.

---

## 5. The interface

The window has four areas:

| Area | What it shows |
|---|---|
| Left and middle: input fields | The coil, the winding and the machine settings (section 5.1) |
| Right: preview | The nozzle tip path seen from above (top) and from the side (bottom). Copper lines are winding moves, dotted grey lines are rapid moves |
| Status line | Green: program OK. Orange: generated, but with warnings you must read. Red: invalid input, nothing was produced |
| Message box (bottom) | The equivalent command line, the program header with all checks and warnings, and the generator's messages |

Buttons: **Generate** makes the program from the values on screen. **Save...** writes it to a file.
**Defaults** restores the starting values.

### 5.1 Fields

All lengths are in millimetres. Always use a **decimal point** (`0.35`), never a comma (`0,35`):
a comma is rejected. Fields that do not apply to the chosen shape are greyed out.

**Former** - in v4/v5 this is the **motor core**: measure the tooth the wire goes around, **including
its insulation** (add the liner or coating thickness on every side, and to the corner radius). The
defaults are the v4 example core (12/24 x 30, R3) plus a 0.2 mm liner. For the v3 former enter
12 / 24 / 30, R3 and a top lip of 1.5.

| Field | What to enter | Default |
|---|---|---|
| Former shape | `trapezoid`, `rect` or `round` | trapezoid |
| Narrow / rect width | Trapezoid: width at the narrow end. Rectangle: its width | 12.4 |
| Wide-end width | Trapezoid only: width at the wide end | 24.4 |
| Length | Trapezoid or rectangle: length from end to end | 30.4 |
| Diameter, round | Round former only: its diameter | 20 |
| Corner radius | Radius of the former's corners | 3.2 |
| Winding window height | Height from the top of the core's base shoe to the top of the tooth, i.e. the axial thickness of the coil | 8 |
| Top lip thickness | **0** for a core without a top shoe (v4/v5). Only used to check that the holder clears the work. Enter 1.5 for the v3 former | 0 |
| Winding direction | `ccw` or `cw`, seen from above | ccw |

**Nozzle and machine**

| Field | What to enter | Default |
|---|---|---|
| Nozzle tip OD | Outer diameter of the nozzle **tip** - measure your nozzle | 1.6 (placeholder) |
| Nozzle-to-wire gap | Gap kept between the nozzle surface and the wire. Leave empty for 0.25 | empty |
| Tip to holder underside | Distance from the nozzle tip up to the underside of the holder arm. Used to check the holder never hits the work | 32 |
| Tool number (G43 H) | The tool number under which this nozzle's length is stored in the Mach3 tool table | 1 |
| Feed | Winding speed in mm/min | 600 |
| Safe Z | Height for rapid moves above the work | 40 |
| Path mode | `blend` (smooth, G64) or `exact` (stops at every corner, G61). Use blend for formers | blend |
| Controller | `mach3` (the RoLab machine): the reason for each pause is shown on the Mach3 status line. `mach4`: for a Mach4 machine | mach3 |

**Winding**

| Field | What to enter | Default |
|---|---|---|
| Wire dia. incl. enamel | Measure the wire **with** its enamel, using a micrometer | 0.5 |
| Turns | Number of turns | 60 |
| Pitch or schedule | Centre-to-centre distance between turns. One value (`0.52`) or a schedule (section 5.2). Leave empty for wire x 1.05 | 0.52 |
| Pitch schedule file | A text file with a schedule (button `...`). Overrides the Pitch field | empty |
| Layer pitch | Distance between layers. Leave empty for the wire diameter. About 0.87 x wire lets layers nest | empty |
| Lay pattern | `step`: each turn lies flat and moves to the next position in a short crossover zone (best for neat coils). `helical`: a continuous spiral | step |
| Crossover zone (0-1) | Fraction of each turn used for the step to the next turn (step lay only) | 0.1 |
| Lead compensation | Moves the nozzle slightly ahead of where the wire should land, to cancel wire lag. Leave 0 until you have calibrated it (section 9) | 0 |
| Pause every N turns | Stops the machine every N turns so you can inspect or measure. 0 = no pauses | 0 |

### 5.2 Pitch schedules

To control the spacing of individual turns, type a schedule into **Pitch or schedule**:

- `0.52` - every turn 0.52 mm apart
- `8*0.52,0.80,0.52` - eight gaps of 0.52, one gap of 0.80, then 0.52 to the end

Value number *i* is the gap from turn *i* to turn *i*+1. `N*v` repeats `v` N times. The last value
repeats until the coil is finished. Where a layer ends at the window wall, the layer simply turns
around. The same notation works in a text file (one or more values per line, `#` for comments);
see `generator/spacing_example.txt`.

---

## 6. Making a program

1. Enter the values (section 5.1).
2. Click **Generate**.
3. Read the **status line**:
   - **Green** - OK. Check the preview and the message box.
   - **Orange** - a program was made, but there are warnings. Read every line that starts with
     `WARNING` in the message box and fix the cause before using the program (section 10).
   - **Red** - an input is invalid. The message names the problem. Nothing was produced.
4. Look at the **preview**: the top view should show the former outline, and the side view the
   layers stacking in Z.
5. Click **Save...**, choose a name (for example `coilA_60t_0.5mm.tap`) and save. If the report box
   is ticked, a `..._turns.csv` file is saved next to it, listing every turn's position.

If you change any value after generating, **Save is switched off** until you click Generate again.
A saved program therefore always matches the values on screen.

The first line of the message box is the **equivalent command**. Paste it into a command window in
the `build` folder to make exactly the same program without the interface - useful for
documenting a coil in a lab book.

---

## 7. Setting up the machine

### 7.1 Before mounting anything

1. Disable the spindle (section 2).
2. In Mach3 (Config > ToolTable), enter the nozzle's **tip length** under the tool number you used
   in the interface.

### 7.2 Mounting the core

1. Mount the universal fixture plate in the vise or on the T-slots.
2. Fit the core nest for your core: the D6 dowel in the plate's centre hole locates it, the D3
   dowel stops it rotating, and two M4 screws (heads sunk below the top face) hold it to the plate. The nest
   stays on the plate between coils.
3. Wipe the pocket clean (no chips: the magnets attract steel swarf).
4. Check the core's insulation, then drop the core into the pocket base first. The four magnets
   pull it down; it must sit flat, with its base shoe 0.5 mm proud of the nest. Do not clamp or
   screw it.
5. To take a finished core out, lift it straight up, or push it out from below with a pin through
   the two ejector holes beside the plate's centre hole.

### 7.3 Setting the work zero (G54)

The program's coordinates are **nozzle tip** positions. Set the zero with the nozzle tip itself:

- **X0 Y0** = the centre of the plate's centre hole (= the centre of the coil).
- **Z0** = the top face of the core's base shoe (the bottom of the winding window). Touch off
  carefully: it must be accurate to about +/- 0.2 mm.

The program header (top of the `.tap` file and the message box) repeats these instructions.

### 7.4 Threading the wire

Spool on the **spool stand** beside the mill > up through **eyelet A** (on the boom, above the
spool) > along the boom to **eyelet B** (above the head) > down through the **felt tensioner** (top eyelet,
between the two felt pads, bottom eyelet) > over the **guide pulley** > down through the
**nozzle**. Start with the tensioner's thumbscrew only lightly tightened.

---

## 8. Winding

### 8.1 Air run (always first)

1. Without wire, raise G54 Z by **30 mm**.
2. Load the `.tap` file in Mach3 (File > Load G-Code) and run it completely. Press Cycle Start at
   each pause.
3. Watch the nozzle and the holder arm around the core, the core's base shoe, the nest rim and
   the anchor posts. Nothing may come close.
4. Set G54 Z back to its correct value.

### 8.2 Winding the coil

1. Load the program and press **Cycle Start**. The nozzle moves to the start point and the
   machine **stops (M0)**. The status line says what to do (`TIE WIRE START TO ANCHOR PIN...`).
2. Tie the wire end to an anchor post and press **Cycle Start**.
3. Wind at **30-50 % feed override** for the first coil. Turn the tensioner's thumbscrew until
   the wire stays taut without stretching. If the core lifts or shifts in the nest, the tension
   is too high.
4. If you set *Pause every N turns*, the machine stops after each N turns: inspect, then press
   Cycle Start.
5. At the end the nozzle rises and the machine **stops (M0)**. Secure the finish lead, cut the
   wire, press Cycle Start to end the program.

---

## 9. Calibrating for precise spacing

1. Wind a short test coil (about 20 turns, *Pause every N turns* = 10) with the report box ticked.
2. At each pause, measure the turn positions (microscope, or a caliper over several turns).
3. Compare them with the `position_mm` column of the `_turns.csv` report.
4. **Every turn shifted by the same amount** (in the direction of travel): enter that amount as
   *Lead compensation*.
5. **Spacing steadily too large or too small**: adjust *Pitch* (or *Layer pitch* for the layers).
6. **Scatter from turn to turn**: check the tension (felt tensioner) and the machine's backlash
   compensation in Mach3 (Config > Backlash).
7. Generate again and wind a new test coil.

Turns spaced wider than the wire diameter can slip. To hold such spacing, use self-bonding wire or
a former with grooves cut at the exact pitch.

---

## 10. Messages and what to do

| Message | Meaning | What to do |
|---|---|---|
| `Invalid numeric value '0,5' for --wire` | A number could not be read | Use a decimal point, no units or spaces inside the number |
| `--corner-r is too large for the specified former dimensions.` | The corner radius does not fit the former | Check the former measurements and the radius |
| `... must be > 0`, `--turns must be >= 1`, `--step-zone must be 0..1` | A value is out of range | Correct the named field |
| `Empty number for pitch schedule value` / `Pitch values must be > 0.` | The schedule is malformed | Check the schedule notation (section 5.2) |
| `WARNING holder arm reaches Z ... but work top is Z ...` | The holder would come within 2 mm of (or hit) the former | Check *Tip to holder underside* and *Top lip thickness*; use a longer nozzle or a lower former |
| `WARNING smallest pitch ... < wire ...` | Turns would sit on top of each other | Increase the pitch, or check the wire diameter |
| `WARNING clearance ... < needle radius ...` | The nozzle would rub the wire | Leave *Nozzle-to-wire gap* empty or increase it; check *Nozzle tip OD* |
| `coil_gcode.exe not found` | The generator is not next to the interface | Run `gui\build.bat`, start the interface from the `build` folder |
| `Inputs changed - click Generate again before saving.` | A value changed after generating | Click Generate again |

---

## 11. Limits to keep in mind

- **Axial coils only.** Radial (stator tooth) winding needs a redesigned apparatus.
- The **nozzle values are placeholders** (1.6 mm tip, 32 mm reach) until the real nozzle is
  measured, and the core nest and example core use placeholder core dimensions. Each core shape
  needs its own nest (its parameters are in the Fusion design `NWA4-203 Core Nest`).
- The magnets hold the core against normal wire tension. A core that moves means too much
  tension (or a core material the magnets hold weakly).
- The program cannot know how the wire behaves (where exactly it lands, tension, twist): the first
  coils of every new setup are tests. Each turn adds one twist to the wire; for large turn counts,
  mount the spool on a swivel.
- The interface checks the holder against the former, but not your machine's travel limits:
  check those in Mach3.
