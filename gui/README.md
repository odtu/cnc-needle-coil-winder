# Coil Winder interface (Windows)

A simple window for the needle-winding G-code generator. It runs `coil_gcode.exe` (the verified
C++ generator) with the values you enter, so its programs are exactly what the command line would
produce. **Axial mode only**: the radial (stator) mode is not offered, because with the vertical
nozzle of the v3 apparatus it would drive the nozzle through the stator teeth.

## Build

Double-click `gui\build.bat`. It finds Visual Studio's C++ compiler, builds
`build\coil_gcode.exe` and `build\coilWinderGui.exe` side by side, and checks the C++ generator
against the Python one (`tests\parity_test.py`). Both programs must stay in the same folder.

## Use

1. Start `build\coilWinderGui.exe`.
2. Enter the former, wire, nozzle and machine values. **Controller** is `mach3` for the RoLab
   machine (pause prompts on the Mach3 status line); choose `mach4` for a Mach4 machine. They start at the v4 example core plus a
   0.2 mm liner (12.4/24.4 x 30.4, R3.2), a top lip of 0, and the placeholder nozzle. Fields that
   do not apply to the chosen shape are greyed out. Leave Pitch, Layer pitch or Gap empty to use
   the generator defaults.
3. Click **Generate**. The status line turns green (OK), orange (warnings: read them) or red
   (invalid input: nothing produced). The preview shows the nozzle tip path from above and from the
   side; the text box shows the program header, any warnings, and the **equivalent command** for
   `coil_gcode.exe`, which reproduces the same program from the command line.
4. Click **Save...** to write the `.tap` program (and, if ticked, the per-turn `_turns.csv` report).
   Changing any value disables Save until you generate again, so a saved program always matches
   the values on screen.

Before running a program on the machine, follow section 5 of `docs/Needle_Winding_System_Guide.md`
(spindle locked out, work zero with the nozzle tip, air run first).

For the full operator workflow, see the [User Manual](../docs/User_Manual.md).
