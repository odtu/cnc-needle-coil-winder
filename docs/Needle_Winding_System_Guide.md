# Needle Winding on a 3-Axis CNC Router

**Design and G-code generator guide**

![Axial coil path](images/preview_axial.png)

Fusion project: `Coil_Winding_System › Needle Winding Apparatus v5` (current; v4 and v3 kept)
Generator: `coil_gcode.py` (Python 3) and `coil_gcode.cpp` (C++17), which produce byte-identical output
Controller: Mach3 (default) or Mach4 (`--controller`), plain G-code (G0/G1 only)

---

## 1. Overview

This system winds the coils of small AC, BLDC and robotic-actuator motors on an ordinary 3-axis CNC mill, without a rotary table. The spindle is locked off and never turns. Instead, a ruby-tipped winding nozzle hangs from a clamp on the spindle housing (apparatus v4/v5; in v3 it sat in the collet), the wire is fed straight down through it, and the mill's X, Y and Z axes move the nozzle around a fixed workpiece. This is the same principle that industrial "needle winders" use, just carried out by a general-purpose machine.

Two kinds of coil are supported:

| Mode | Workpiece | Typical use |
|---|---|---|
| `axial` | A coil wound on a fixed former (trapezoid, rectangle or round) | Air-core or bobbin coils for axial-flux motors |
| `radial` | Concentrated coils wound directly onto the teeth of a stator | Outrunner and inrunner radial-flux stators |

The project has two halves, which are described separately below. The **apparatus** (Section 3) is the hardware that holds the nozzle, tensions the wire and holds the workpiece. The **generator** (Section 4) turns coil dimensions into a Mach3 (or Mach4) program, with control over the distance between every individual turn.

---

## 2. How needle winding works on a 3-axis machine

The nozzle is a hardened steel tube with a polished ruby insert at each end. Wire enters the top ruby, runs down the bore and leaves at the tip ruby. Wherever the tip goes, the wire is laid down just behind it. Winding a coil therefore reduces to moving the nozzle tip along the right path:

- **Axial coil.** The nozzle orbits the former in X and Y, at a height Z that sets where along the winding window the turn lies. After each turn the nozzle steps one pitch in Z. At the end of the window it steps outward by one layer and comes back the other way.
- **Radial (tooth) coil.** For each turn the nozzle travels down the slot on one side of the tooth, passes underneath the stack, comes up the slot on the other side, and crosses over the top of the tooth. While crossing the top it steps one pitch along the tooth, outward or inward.

Because the nozzle never rotates, each orbit puts one twist into the free length of wire between the spool and the nozzle. For coils of up to a few hundred turns this is harmless, as long as the wire path from the spool is long and free. For larger counts, mount the spool on a swivel.

Two geometric facts drive most of the design decisions:

1. **The nozzle is vertical and comes from above.** Anything above the winding position must be smaller than the nozzle's path, or the nozzle body will hit it. This is why the axial former has a thin top lip instead of a full flange (Section 3.8).
2. **In radial mode the nozzle occupies part of the slot.** The coil can only grow until the nozzle no longer fits beside it. This limits the fill factor, and the generator calculates exactly how many turns fit (Section 4.4).

---

## 3. The apparatus

### 3.0 Version 5 (current, printable)

Apparatus v5 (Fusion folder `Needle Winding Apparatus v5`, part numbers `NWA5-`) is v4 redesigned
to be made **mostly by 3D printing** (PETG, 220 x 220 x 250 mm printer), because the v4 head parts
needed 3D milling. The three v4 principles stay: the head hangs from a clamp on the spindle housing,
a felt-pad tensioner sets the tension, and the motor core is held in a magnetic form-fit nest.

![Apparatus v5](images/v5_overview.png)

| What | v4 | v5 |
|---|---|---|
| Head structure | Milled clamp bracket + milled hanger + milled holder arm + brass sleeve (4 parts, 3D milling) | **One printed head frame** (`101`): clamp ring, pillar and rear web; plus a small printed **nozzle clamp** (`102`) |
| Nozzle offset from the spindle axis | 45 mm | **60 mm**: leaves room in front of the housing for a 20 x 40 mm pillar. The G-code does not depend on it (the zero is set with the nozzle tip) |
| Nozzle holding | Brass sleeve in a milled split clamp | Nozzle shank (6 mm) directly in the printed split clamp, M3 pinch screw and nut |
| Guide pulley | Turned D16 pulley on a pin | **Bought U623ZZ** U-groove bearing pulley on an M3 screw with a printed spacer |
| Threads | Tapped in aluminium | **Heat-set inserts** in the prints (M3, M4), or screw + nut |
| Ring clamp | 1 x M4 | **2 x M5** through a 30 mm tall ring, nuts outside (no overtightening needed) |
| Core nest | Milled, spigot underneath | **Printed**, no spigot (it would need supports): located by a D6 steel dowel (`207`) in the plate and the D3 dowel; 2 off-centre ejector holes |
| Fixture plate | Milled pockets/slots | **Aluminium, holes only** (`201`): drilled and tapped in one setup on the mill |

**Wire supply (`NWA5-300`).** The spool does not ride on the head (its weight would load the printed
frame and shake it at every corner). It sits on a **spool stand beside the mill**: a printed base
(`301`, screw or clamp it to the bench) with a 15 mm spool post, a vertical 2020 aluminium pole
(`302`, 750 mm), a printed corner block (`304`) and a horizontal 2020 boom (`303`, 300 mm). Two
printed **eyelet holders** (`305`) slide on the boom and carry ceramic eyelets: one on the spool
axis, so the wire comes off over the end of the stationary spool, and one at the boom end,
**directly above the tensioner's entry eyelet** (about 620 mm drop in the model). Wire path: spool >
eyelet A > eyelet B > felt tensioner > guide pulley > nozzle. With the long drop, head travel barely
changes the wire angle, and the felt tensioner sets the tension. On a mill whose table moves in X/Y,
the stand stands still relative to the head; only Z changes the drop. Pole height, boom length and
eyelet positions are parameters: set them so eyelet B sits above the tensioner on your machine.

![Wire supply stand](images/v5_wire_supply.png)

**Cost** (bought in Turkey, Nov 2026): about **2,000 TL** in parts, about 6,200 TL buying every pack
new (about 3,400 TL with small packs): see `Apparatus_v5_Costs.md`.

**Parts and how they are made**

| Part | Make |
|---|---|
| `101` Head frame | Print, PETG, ring-top face down; every wall is vertical, no supports. 182 x 85 x 83 mm |
| `102` Nozzle clamp | Print, PETG, bottom face down. Ream the bore to the nozzle shank |
| `107` Tensioner body, `108` pressure plate | Print, PETG (body: back face down, cavity up) |
| `118` Pulley spacer | Print, PETG |
| `203` Core nest | Print, PETG, bottom face down. Press and glue the magnets |
| `301` Stand base, `304` corner block, `305` eyelet holders (x2) | Print, PETG (base flat; corner block with the pole socket down, one 20 mm bridge; eyelet holders standing on an end) |
| `201` Fixture plate | Aluminium 120 x 120 x 12: drill, ream the D6 centre hole, tap 2 x M4 |
| Bought | 2020 extrusions 750 + 300 mm, M5 heat-set inserts and screws for the stand, U623ZZ pulley, ceramic eyelets, felt, 4 x D6 x 3 N52 magnets, D6 x 12 and D3 x 8 dowels, M3/M4 heat-set inserts, M3/M4/M5 screws and nuts, M4 thumbscrew, the nozzle |

Print settings (PETG): 0.2 mm layers, **5 perimeters, 40-50 % gyroid infill** for `101` and `102`
(stiffness), 3 perimeters elsewhere. Every print-fit dimension is a user parameter (bores, insert
holes, pocket clearance `clr` = 0.2 mm, magnet seat `mag_d` = 6.1 mm): print the nest once as a
test and adjust them for your printer.

**Stiffness.** PETG is about 30 times less stiff than aluminium, so the load path is short and
thick: wire tension (5 N) at the tip bends the 20 x 40 mm pillar by about **0.02 mm at the tip**
(hand calculation), well inside the 0.25 mm nozzle gap. The clamp ring holds by friction: two M5
screws give far more than the about 0.3 N m the wire applies around the housing, even after PETG
creep. Re-zero with the nozzle tip after any adjustment.

**Assembly order.** Press the heat-set inserts into `101` (2 x M4 in the pillar front, 3 x M3 in
the rear web). Bolt `102` to the pillar (2 x M4 x 20). Mount the pulley on its spacer with an M3 x 20.
Screw the tensioner to the web (2 x M3 x 20 from the front). Slide the frame onto the housing, ring
clamp screws (2 x M5 x 30 + nuts) snug, then fit the nozzle in the clamp, top flush, and tighten the
pinch screw. Set `hous_d` to the **measured** housing diameter before printing `101`.

**Verified.** 28 designs, all parametric (no base features, 62 fully constrained sketches, 206 user
parameters). Head 24 parts / 23 joints, fixture 14 parts / 13 joints, one grounded base each,
0 interferences; top assembly 0 interferences at the outer layer and at the first turn at both ends
and both sides of the core. Collision sweep (`tests/collision_sim.py`, default `--apparatus v5`) on
the example program: no contact; nozzle 0.25 mm above the core's base shoe, 0.75 mm above the nest,
0.90 mm from the tooth, 0.220 mm from the wire already wound; the head frame passes 8.6 mm from an
anchor post. The wire stand adds 0 interferences. Snapshots: `cad/v5/` (STEP of the assembly and every
part, STL of the printed parts in `cad/v5/print/`, and a self-contained `.f3d` of the whole v5 model
that opens without access to the Fusion project).

### 3.0.1 Version 4 (previous)

Apparatus v4 (Fusion folder `Needle Winding Apparatus v4`, part numbers `NWA4-`) changes three
things in v3, after the first review with the group. Sections 3.1 to 3.9 describe v3; everything
not listed here is unchanged.

| Problem in v3 | v4 solution |
|---|---|
| The holder sat in the collet, 45 mm off the spindle axis. Wire tension at the tip (about 4-5 N) gives about 0.2 N m on the spindle, comparable to the drag of a stopped spindle, so the spindle (and the nozzle) could creep or swing. Only an electrical lock-out held it. | The arm **hangs from the head clamp bracket**, which clamps the non-rotating 65 mm spindle housing. Nothing is in the collet; the spindle carries no load and cannot move the nozzle, even if it is switched on by mistake. |
| Eddy-current brake + spring dancer: 7 parts, and an eddy brake gives **no tension at standstill** (pauses, feed hold), so turns could loosen. The dancer was needed for radial winding, which is shelved. | One **felt-pad friction tensioner**: tension also holds when the wire stops, one thumbscrew sets it. |
| Coils were wound on a separate former, held by an M4 screw through its core. | Coils are wound **directly onto the motor core**. The core is held by its base shoe in a **form-fit nest with four magnets**: no screws, holes or clamping force on the core. |

![Apparatus v4](images/v4_overview.png)

| Document | Contents |
|---|---|
| `NWA4-000 Needle Winding Apparatus Top Assembly` | Head assembly over the core fixture (axial mode only) |
| `NWA4-100 Nozzle Head Assembly` | 22 parts, 21 joints: spindle reference, clamp bracket, arm hanger, holder arm, nozzle, guide pulley, felt tensioner, screws |
| `NWA4-200 Axial Core Fixture Assembly` | 13 parts, 12 joints: universal plate, core nest, 4 magnets, example core and coil, dowel, screws, anchor posts |

**Nozzle head.** The new **head clamp bracket (`106`)** is a split ring on the 65 mm housing
(clamped by one M4 screw through its ear), with an arm to a side plate for the tensioner. The
**arm hanger (`114`)** is bolted under the ring (2 x M4 x 20) on the side of the spindle, outside
the housing. Its foot sits on the holder arm's boss: a 12 mm spigot locates in the boss bore (the
old shank bore) and 2 x M4 x 12 screws into new threads in the boss hold it. The holder arm (`101`)
is otherwise unchanged, so the nozzle position, the 45 mm offset and the 32 mm reach stay the same.
The 12 mm shank (`102`) is gone.

**Wire path and tension.** Spool (off the machine, from above) > top ceramic eyelet (`110`) of the
**felt tensioner (`107`)** > between two felt pads (`109`) > bottom eyelet > guide pulley (`105`) >
nozzle. One pad is glued to the fixed jaw; the other sits on a pressure plate (`108`) pushed by an
M4 thumbscrew (`111`). The felt is the only compliance; there is no spring. The tensioner is
screwed to the bracket's side plate (2 x M3), so it moves with Z and the wire length to the nozzle
stays constant.

**Core fixture.** The **core nest (`203`)** sits on the universal plate (`201`): its spigot in the
centre hole, the plate dowel in a blind hole, and two counterbored M4 screws into new threads in the
plate. The nest has a pocket shaped to the core's **base shoe** (0.1 mm clearance, 2.5 mm deep, so
the shoe stands 0.5 mm proud) and four 6 x 3 mm NdFeB magnets (`204`) glued into the pocket floor.
The pocket takes the sideways wire pull and stops rotation; the magnets hold the core down. A 3 mm
ejector hole through the nest centre lets you push the core out from below. The nest is aluminium
(non-magnetic), so the magnets act only on the core.

The example motor core (`205`) is a placeholder axial-flux tooth: the v3 trapezoid (12/24 x 30,
R3) as the tooth with an 8 mm winding window, on a 3 mm base shoe 2 mm wider all round. It has **no
top shoe**, because the vertical nozzle comes from above (design rule in 3.8). The example coil
(`206`) is wound on a 0.2 mm liner, 4 layers of 0.5 mm wire.

**Design rules added in v4**

| Rule | Why |
|---|---|
| The core must be insulated where the wire touches it | The wire is wound directly on the core; edges cut enamel |
| Top shoe overhang < wire + nozzle gap, as for the v3 top lip | The vertical nozzle passes the tooth at that distance |
| Nest is non-magnetic; pocket clearance 0.1 mm | The magnets must act on the core only; the pocket sets the core position |
| One nest per core shape | Set its core parameters (`w_inner`, `w_outer`, `length`, `corner_r`, `shoe_off`, `shoe_t`) to the real core |

**Parametric parts.** Every v4 design is parametric from its first feature: user parameters,
fully constrained sketches, timeline features; no base features (26 designs, 64 sketches, 217 user
parameters). The parts copied from v3 that were fixed solids (nozzle, guide pulley, spindle
reference, pins, screws, anchor post) were rebuilt parametrically. The core parameters are copied
into `203`, `205` and `206` (keep them in step, as for the v3 former).

### 3.1 Project structure (v3)

Every unique part is its own **Part design**. Parts are brought together in **Assembly designs** as referenced components, and everything lives in the folder `Needle Winding Apparatus v3`. Part numbers group the parts by sub-assembly.

| Document | Contents |
|---|---|
| `NWA3-000 Needle Winding Apparatus Top Assembly` | The four sub-assemblies below, each grounded at its working position |
| `NWA3-100 Nozzle Head Assembly` | 19 parts: spindle reference, holder, nozzle, guide pulley, tensioner, dancer |
| `NWA3-200 Axial Former Fixture Assembly` | 9 parts: universal plate, former (3 parts), example coil, hardware |
| `NWA3-300 Outrunner Stator Fixture Assembly` | 9 parts: universal plate, mandrel, bore sleeve, example stator and coil |
| `NWA3-400 Inrunner Stator Fixture Assembly` | 9 parts: universal plate, standoffs, OD clamp ring, example stator |
| `NWA3-1xx` | Nozzle-head parts |
| `NWA3-2xx` | Axial fixture parts (`201` is the universal plate, shared by all fixtures) |
| `NWA3-3xx` | Outrunner fixture parts |
| `NWA3-4xx` | Inrunner fixture parts |
| `NWA3-9xx` | Standard hardware: dowel pins, M3/M4 screws, anchor post |

Parts that occur more than once are a single design inserted several times. The plate is used three times, the anchor post six times, the M4 screw twice, the magnet twice and the standoff three times. Editing one of those designs updates every place it is used.

**Constraints.** Each sub-assembly has one grounded base: the spindle reference for the head, and the plate for each fixture. Every other part is jointed to its neighbour with an as-built joint, 42 joints in total. Most are rigid. Four are revolute because those parts must turn: the guide pulley, the tension pulley (with the brake disc fixed to it), the dancer arm and the dancer pulley. The full top assembly passes Fusion's interference analysis with zero interferences across all 46 parts.

### 3.2 Nozzle head

The nozzles are straight-through ruby nozzles. Wire must enter the top ruby, so the top of the nozzle has to stay open and the nozzle cannot go directly into the collet. The holder works around this:

- **Holder shank (`102`).** A ground 12 mm shank goes in the collet, with the spindle locked out.
- **Holder arm (`101`).** A milled aluminium arm carries the nozzle 45 mm to the side of the spindle axis. At the nozzle end is a split clamp with a 10 mm bore, closed by an M3 pinch screw.
- **Nozzle sleeve (`103`).** Each nozzle sits in its own brass sleeve. The sleeve's bore fits that nozzle's shank, and its top flange is a fixed height stop, so a nozzle always sits at the same height in the clamp. Make one sleeve per nozzle.
- **Guide pulley (`105`).** A 16 mm grooved pulley sits on a bracket directly above the nozzle. Its axis is offset by exactly its own radius (`pulley_x`), so the wire drops vertically into the top ruby without bending over an edge.

The sideways offset of the nozzle does not affect the G-code. The work zero is set by touching off with the nozzle tip itself (Section 5), so every programmed coordinate is a tip coordinate.

The distance from the nozzle tip up to the underside of the holder is called the **reach** (32 mm in the model). The holder arm must stay above the work at the lowest point of every program. The generator checks this when you pass `--reach` (Section 4.7).

### 3.3 Wire path and tension

The tensioning parts are mounted on a bracket (`106`) that clamps around the 65 mm spindle body, so they move up and down with Z and the wire length between tensioner and nozzle never changes. The wire runs as follows:

1. From the supply spool, kept off the machine and fed from above.
2. Once around the **tension pulley (`107`)**. A copper **brake disc (`108`)** on the same axle spins between two neodymium magnets (`110`) in a sliding **magnet holder (`109`)**. The eddy-current drag gives smooth tension without wear. Sliding the holder changes how much of the disc sits between the magnets, and so changes the tension.
3. Over the **dancer pulley (`112`)** on a spring-loaded **dancer arm (`111`)**. The dancer takes up slack. This matters most in radial winding, where the nozzle pulls wire quickly going down a slot and almost none while crossing the top. Without a dancer the wire goes slack and then snaps tight.
4. Over the guide pulley and down into the nozzle.

The dancer's return spring is not modelled. A small torsion spring on the pivot pin (`903`) is sufficient.

### 3.4 Universal fixture plate (`201`)

All three fixtures share one 120 × 120 × 12 mm aluminium plate. It has two slots for vise or T-slot clamping, a 6 mm centre hole that locates whatever is mounted on it, a 3 mm anti-rotation dowel hole 18 mm from centre, and two 4 mm holes for the brass lead anchor posts (`907`). The centre hole defines X0 Y0 for every fixture, so once the plate position is known on the machine, every fixture is located.

### 3.5 Axial former fixture (`200`)

The former is built from three parts. The **lower flange (`203`)** has a 6 mm spigot that locates in the plate's centre hole, plus a dowel that stops it from rotating. The **core (`204`)** defines the coil's inner shape: a trapezoid 12 mm wide at the narrow end, 24 mm at the wide end and 30 mm long, with 3 mm corner radii and an 8 mm winding window. The **top lip (`205`)** is held down by one M4 screw through the core into the flange.

The top lip overhangs the core by only 0.3 mm. A full-width top flange would sit directly in the path of the vertical nozzle (Section 3.8). The lip stops the first turns from riding up. The outer layers are held by wire tension and the step lay pattern, or permanently by using self-bonding wire.

For production formers, give the core a 1° release taper so the finished coil slides off.

### 3.6 Outrunner stator fixture (`300`)

The **universal mandrel (`301`)** stands on the plate's centre hole and lifts the stator 30 mm above the plate. That is what gives the nozzle room to pass underneath the stack. The stator's bore fits over a **bore sleeve (`302`)** on the mandrel's 12 mm post, and a washer and M12 nut clamp it down. A new stator size only needs a new bore sleeve.

The example workpiece is a 12-slot, 48 mm outer-diameter stator with a 10 mm stack, epoxy coated and with no end caps. It carries one example coil built up in stepped layers.

### 3.7 Inrunner stator fixture (`400`)

Inrunner stators have their teeth pointing inward, so they cannot be held by the bore. They are clamped by their outer diameter instead, in a **split-ring clamp (`402`)** that sits on three 30 mm **standoffs (`401`)**. The bore and the space beneath the stack stay open, and the nozzle works inside the bore. A new stator size only needs a new clamp ring.

### 3.8 Design rules

These rules follow from the geometry. Check them whenever you design a new former or fixture.

| Rule | Why | Where it is enforced |
|---|---|---|
| Top lip overhang < wire diameter + nozzle gap | The vertical nozzle body passes at (wire + gap) outside the former surface on the first layer | The `lip_ov` parameter in `205` (default 0.3 mm) |
| Holder arm stays above the work | The arm sits `reach` above the tip at the lowest point of the program | The generator's `--reach` check |
| Stator raised enough for the nozzle to pass underneath | The radial loop goes below the stack | The mandrel and standoff height (30 mm); the generator prints "Lowest needle Z" |
| Radial start radius ≥ mandrel shoulder radius + nozzle radius + gap | The nozzle passes the shoulder under the stack | Choice of `--r-start` (the shoulder is 14 mm in radius) |
| Nozzle tip fits beside the coil in the slot | The coil grows until the nozzle no longer fits | The generator's stepped-layer planner and slot-capacity report |
| Laminations insulated when there are no end caps | Sharp lamination edges cut through the enamel | Use epoxy or powder-coated stacks, or slot liners (Kapton/Nomex); deburr the edges |

### 3.9 Parametric parts

Six machined parts are fully parametric. Each has named user parameters, fully constrained sketches, and features driven only by those parameters. To change one, open the part, go to **Modify › Change Parameters**, edit the value and save. Then click **Refresh** in the assembly.

| Part | Key parameters |
|---|---|
| `101 Holder Arm` | `reach`, `arm_len`, `clamp_w`, `clamp_h`, `sleeve_od`, `slit_w`, `screw_d`, `screw_x`, `screw_z`, `shank_d`, `boss_d`, `pulley_x`, `pulley_h`, `axle_d`, bracket sizes |
| `103 Nozzle Sleeve` | `nozzle_shank_d` (set to your nozzle), `sleeve_od`, `sleeve_len`, `flange_d`, `flange_t`, `reach` |
| `201 Universal Fixture Plate` | `plate_size`, `plate_t`, `slot_w`, `slot_len`, `slot_x`, `spigot_d`, `dowel_d`, `dowel_y`, `post_d`, `post_x`, `post_y` |
| `203 Former Lower Flange` | Shared former parameters, plus `margin_min`, `spigot_d`, `spigot_h`, `tap_d`, `tap_depth`, `dowel_d`, `dowel_y`, `dowel_depth` |
| `204 Former Core` | `w_inner`, `w_outer`, `length`, `corner_r`, `window_h`, `base_z`, `flange_t`, `screw_clear_d` |
| `205 Former Top Lip` | Shared former parameters, plus `lip_t`, `lip_ov`, `screw_clear_d` |

The flange and lip outlines are calculated as an exact offset of the core outline, using the derived side slope `k_side`. The lip overhang therefore stays correct for any trapezoid. The flange margin derives itself as `max(margin_min ; dowel_y + dowel_d − length/2)`, so on a small former the flange grows (from 8 mm to 11 mm on a 20 mm former) and always reaches the plate's dowel.

**The former parameters are copied into each of the three former parts.** When you change the former size, change `w_inner`, `w_outer`, `length` and `corner_r` in all three, or they will not line up.

Still modelled as fixed solids: the mandrel, bore sleeve, OD clamp ring, head bracket and the remaining small parts. Threaded holes are modelled at nominal size (M3, M4). Add thread features or thread callouts on the drawings.

---

## 4. The G-code generator

### 4.1 Two implementations

`coil_gcode.py` needs Python 3 (plus matplotlib if you want the optional `--preview` image). `coil_gcode.cpp` is a single file with no dependencies:

```
g++ -O2 -std=c++17 -o coil_gcode coil_gcode.cpp      (Linux, MinGW)
cl /O2 /std:c++17 /EHsc coil_gcode.cpp                (Visual Studio)
```

The commands in this guide are run from the `generator/` folder. Both take the same options and produce byte-identical G-code, console messages and turn reports. Both round numbers the same way, rounding to the nearest micron before printing, so that tiny floating-point differences between the two languages cannot change the last digit. This is confirmed on thirteen test configurations covering every option, and `tests/parity_test.py` repeats that check. It also checks that both versions reject the same invalid inputs. Only `--preview` is Python-only.

### 4.2 Coordinates and work zero

All units are millimetres. Every programmed coordinate is the **position of the nozzle tip**, and the work zero (G54) is set by touching off with the tip:

| Mode | X0 Y0 | Z0 |
|---|---|---|
| `axial` | Coil centre (the plate's centre hole) | Bottom of the winding window (the top face of the lower flange) |
| `radial` | Stator centre (the plate's centre hole) | Top face of the lamination stack |

In radial mode, tooth 1 lies along +X unless you set `--angle0`. The teeth are numbered counter-clockwise.

### 4.3 Axial mode

The former outline is a sharp-cornered trapezoid, rectangle or circle, with its corners rounded by `--corner-r`. For layer *L* (counting from 0), the nozzle orbits that outline offset outward by:

> offset = corner_r + L × layer_pitch + wire + clearance

`wire` puts the nozzle outside the current layer's wire, and `clearance` (Section 4.6) keeps the nozzle body clear of it.

Turn positions are measured as wire-centre heights inside the window. Layer 0 runs upward from `wire/2` to `height − wire/2`, the next layer runs back down, and so on. Each new turn sits one pitch (Section 4.5) further along. When the next turn would fall outside the window, the layer ends and the next layer starts at the wall it just reached.

**Lay pattern.** With `--lay step` (the default), each turn lies perfectly flat. The whole pitch step happens in a short crossover zone just before the loop's start point (`--step-zone`, 10 % of the loop by default). An extra point is inserted exactly where the zone begins. This is how orthocyclic precision coils are wound, and it keeps all the crossovers on one side of the coil. With the default trapezoid start point, that is along the narrow (inner-radius) end. `--lay helical` ramps Z evenly around the whole turn instead.

`--direction` sets the winding sense (counter-clockwise or clockwise, seen from above). `--seg-per-90` sets how finely the corner arcs are divided into line segments.

### 4.4 Radial mode

For each tooth the generator works in local coordinates: *r* along the tooth, *t* across it, and *z*. It then rotates these into X and Y for that tooth's angle. The stator itself never moves, which is why no rotary axis is needed.

**The loop for one turn** at wire radius *r*, on layer *L*:

1. Go down the slot at t = +a, to below the stack (z_b).
2. Pass under the tooth to t = −a.
3. Come up the other slot to above the stack (z_t).
4. Cross over the top of the tooth to the next turn's start point. This is where the pitch step happens, so the wire on the tooth sides stays straight.

where

> a  = tooth_w/2 + L × layer_pitch + wire + clearance
> z_t = L × layer_pitch + wire + z_gap
> z_b = −stack − (L × layer_pitch + wire + z_gap)

**Stepped layers and slot capacity.** The nozzle travels in the slot beside the coil, so a layer may only occupy radii where the nozzle still fits. The slot gets wider with radius, so each layer is allowed from:

> r_fit(L) = (tooth_w/2 + L × layer_pitch + wire + clearance + needle_d/2) / sin(π / slots)

up to the outer limit. Inner layers are therefore short and outer layers long. The coil builds out in steps, much like a hand-wound coil filling a widening slot. When no further layer fits, the coil is complete. The program header reports the maximum number of turns per tooth for the nozzle you chose. If you ask for more turns than fit, the generator winds what fits and prints a warning, rather than letting the nozzle hit the neighbouring coil.

The nozzle diameter has a large effect. On the example 12-slot, 48 mm stator with 0.35 mm wire, a 1.6 mm nozzle tip fits 46 turns per tooth, a 1.0 mm tip 78, and on a gimbal-size stator only a tip of about 0.5 mm gives a usable count.

**Getting from one tooth to the next** (all teeth listed in `--teeth` are wound in order, with directions taken in turn from `--pattern`):

| Option | Behaviour |
|---|---|
| (default) | A continuous crossover wire runs at radius `--r-cross` and height `--cross-z`. Both are calculated automatically if not given |
| `--pause-between` | Pauses (M0) so you can route or tape the crossover by hand, then follows the same crossover arc. (Before v2 it moved straight across to the next tooth, which on the v3 outrunner fixture passed through the clamp nut.) |
| `--separate-coils` | Each tooth gets its own start and finish leads. The machine pauses to tie off and cut, and pauses again to tie on the next start. Best for bare stators and for prototypes you want to test coil by coil |

For example, phase A of a 12-slot stator wound A, −A, A, −A is `--teeth 1,4,7,10 --pattern "+,-"`.

### 4.5 Turn spacing control

The distance between turns can be set for every individual turn.

**Turn pitch** is the centre-to-centre distance between neighbouring turns along the traverse direction: Z in axial mode, *r* in radial mode.

| Form | Meaning |
|---|---|
| (none) | `wire × --pitch-factor` (default factor 1.05) |
| `--pitch 0.36` | Every gap is 0.36 mm |
| `--pitch "8*0.36,0.60,0.36"` | A schedule. Value *i* is the gap from turn *i* to turn *i*+1. `N*v` repeats `v` N times. The last value repeats until the coil is finished |
| `--pitch-file spacing.txt` | The same schedule syntax, spread over lines, with `#` comments |

A schedule value that falls at a layer reversal is not used, because the layer turns around at the wall instead. The `spacing_example.txt` file shows a tight start, one wider gap left for a centre tap, and tight turns after that.

**Layer pitch** (`--layer-pitch`) is the distance between layers. It defaults to the wire diameter. About 0.87 × the wire diameter lets each layer nest into the grooves of the one below.

**Lead** (`--lead`) moves the nozzle ahead of the intended wire position, in whichever direction the current layer is travelling. The wire lands slightly behind the nozzle, and the lead cancels that lag. Its value depends on wire size, tension and nozzle height, so it must be measured (Section 6).

**Pauses for inspection** (`--pause-every N`) stop the machine every N turns so you can measure the coil.

### 4.6 Nozzle clearance

The clearance is measured from the wire surface to the nozzle centre. By default it is `needle_d/2 + gap`, so the nozzle's surface stays `--gap` (default 0.25 mm) away from the wire. Always give the real tip outside diameter as `--needle-d`. If you set `--clearance` by hand to less than the nozzle radius, the generator warns that the nozzle will rub the coil. In radial mode, the clearance above and below the stack is set separately by `--z-gap` (default 0.5 mm), which keeps the end turns tight against the stack faces.

### 4.7 Checks and warnings

Every warning is printed to the console and also written as a comment in the program header, so it travels with the file.

| Check | Condition |
|---|---|
| Holder reach (`--reach`) | The holder's lowest Z (lowest tip Z + reach) must clear the top of the work by 2 mm. In axial mode the work top is window height + `--flange`; in radial mode it is the end-turn build + `--endcap` |
| Slot capacity | Radial: the turns that fit, and the turns actually wound |
| Pitch below wire diameter | Turns would ride up on each other |
| Clearance below nozzle radius | The nozzle would rub the coil |
| No end caps (`--endcap 0`) | Reminder to insulate and deburr the stack |
| Invalid input | The program stops with a clear message instead of winding. This covers numbers it cannot read (such as `0,35` with a comma), `nan`/`inf`, unknown or misspelt options, options from the other mode, sizes that must be positive, teeth outside 1…slots, invalid `--pattern` entries, and a corner radius too large for the former |

### 4.8 Program structure

Each program has these parts:

1. **Header comments.** Coil summary, pitch description, turns per layer, build height, clearances, warnings and work-zero instructions.
2. **Setup.** `G21 G90 G17 G94 G40 G49 G80`, `G54`, `M5` (the spindle stays off), `G43 H<n>` if `--tool` is given, then the path mode. Axial programs use G64 (blended); radial programs use G61 (exact stop, so the nozzle traces sharp corners precisely). `--path-mode` overrides either.
3. **Approach and first pause.** A rapid move above the start point, a feed move down, then M0 to tie the wire start to an anchor post.
4. **Winding.** In axial mode, the Z step onto the next layer is made at the loop start point, together with the step outward. Every turn is labelled with a comment, for example `(T12 Z5.72)` or `(T12 R18.84)`, followed by G1 moves at `--feed`.
5. **End.** Retract to `--safe-z`, M5, G49 if a tool offset was used, M0 to secure the finish lead, M30.

Files are written with CRLF line endings, wrapped in `%`, with coordinates to 0.001 mm.

### 4.9 Turn report

`--report turns.csv` writes one row per turn: `tooth, turn, layer, position_mm, pitch_to_next_mm, gcode_line`. Position is the wire-centre Z (axial) or r (radial). `gcode_line` is the line of the program where that turn starts, so you can jump straight to it in Mach3 (Run From Here). The report doubles as a record of each wound coil and as the reference for calibration measurements.

### 4.10 Option reference

**Common options**

| Option | Default | Meaning |
|---|---|---|
| `--wire` | 0.5 | Wire diameter including enamel (mm) |
| `--turns` | 60 | Turns per coil (per tooth in radial mode) |
| `--pitch`, `--pitch-file`, `--pitch-factor` | 1.05 × wire | Turn spacing (Section 4.5) |
| `--layer-pitch` | wire | Distance between layers |
| `--lead` | 0 | Nozzle lead ahead of the wire (mm) |
| `--needle-d` | 1.2 | Nozzle tip outside diameter (mm) |
| `--gap` | 0.25 | Nozzle surface to wire gap, used for the automatic clearance |
| `--clearance` | auto | Override: wire surface to nozzle centre |
| `--feed` | 600 | Winding feed rate (mm/min) |
| `--safe-z` | 40 | Retract height |
| `--tool` | 0 | Tool number for the nozzle (emits `G43 H#`) |
| `--controller` | mach3 | `mach3`: operator prompts before each `M0` as `(MSG,...)` on the status line, controller named in the header. `mach4`: plain comments (identical to generator v2) |
| `--reach` | 0 | Nozzle tip to holder bottom; 0 turns the check off |
| `--pause-every` | 0 | M0 every N turns |
| `--report` | none | Per-turn CSV report |
| `-o` | `coil.tap` | Output file |
| `--preview` | none | 3D path preview PNG (Python only) |

**Axial options**

| Option | Default | Meaning |
|---|---|---|
| `--shape` | trapezoid | `trapezoid`, `rect` or `round` |
| `--w-inner`, `--w-outer`, `--length` | 12, 24, 30 | Trapezoid narrow width, wide width and length (`rect` uses `--w-inner` and `--length`) |
| `--diameter` | 20 | Round former diameter |
| `--corner-r` | 3 | Former corner radius |
| `--height` | 8 | Winding window height |
| `--flange` | 2 | Thickness of the top lip or flange above the window (reach check) |
| `--direction` | ccw | Winding sense |
| `--lay`, `--step-zone` | step, 0.1 | Lay pattern and crossover zone |
| `--seg-per-90` | 8 | Arc segments per 90° of corner |
| `--path-mode` | blend | `blend` (G64) or `exact` (G61) |

**Radial options**

| Option | Default | Meaning |
|---|---|---|
| `--slots` | 12 | Number of slots (teeth) |
| `--teeth`, `--pattern` | all, `+,-` | Teeth to wind and their winding directions |
| `--tooth-w`, `--stack` | 5, 20 | Tooth width and stack length |
| `--r-start`, `--r-end` | 16, 28 | First and last wire-centre radius. Start at the yoke side. For an inrunner, `r-start` > `r-end` |
| `--z-gap` | 0.5 | Nozzle to end-turn gap above and below the stack |
| `--r-cross`, `--cross-z` | auto | Crossover path radius and height |
| `--separate-coils`, `--pause-between` | off | Lead handling between teeth |
| `--angle0` | 0 | Angle of tooth 1 from +X |
| `--endcap` | 0 | End-cap height above the stack (reach check) |
| `--path-mode` | exact | `exact` (G61) or `blend` (G64) |

### 4.11 Examples matched to the apparatus

Axial coil wound directly on the v4 example core (no top shoe, so `--flange 0`; Z0 = top of the core's base shoe):

```
python coil_gcode.py axial --shape trapezoid --w-inner 12.4 --w-outer 24.4 --length 30.4 \
    --corner-r 3.2 --height 8 --flange 0 --wire 0.5 --turns 60 --pitch 0.52 \
    --needle-d 1.6 --tool 1 --reach 32 --report coil_turns.csv -o coil.tap
```

The former dimensions include the 0.2 mm liner (tooth + 0.2 mm all round). Result: 4 layers of 15 turns, as on the v3 former.

v3 examples (on the v3 former and stators):

Axial coil on the modelled former, using the modelled nozzle (1.6 mm tip, 32 mm reach, 1.5 mm top lip):

```
python coil_gcode.py axial --shape trapezoid --w-inner 12 --w-outer 24 --length 30 \
    --corner-r 3 --height 8 --flange 1.5 --wire 0.5 --turns 60 --pitch 0.52 \
    --needle-d 1.6 --tool 1 --reach 32 --report coil_turns.csv -o coil.tap
```

Result: 4 layers of 15 turns, 2 mm build, holder arm clears the work by more than 20 mm.

Phase A of the example 12-slot outrunner stator:

```
python coil_gcode.py radial --slots 12 --tooth-w 4 --stack 10 --r-start 15 --r-end 22 \
    --wire 0.35 --turns 60 --pitch 0.36 --needle-d 1.6 --tool 1 --reach 32 \
    --teeth 1,4,7,10 --pattern "+,-" -o phaseA.tap
```

Result: only 46 turns per tooth fit with the 1.6 mm nozzle, and the program says so. A 1.0 mm nozzle raises the capacity to 78.

Example inrunner stator (9 slots, winding from the yoke inward):

```
python coil_gcode.py radial --slots 9 --tooth-w 3 --stack 8 --r-start 17 --r-end 11.75 \
    --wire 0.25 --turns 40 --needle-d 0.8 --reach 32 -o inrunner.tap
```

The C++ build takes exactly the same arguments: replace `python coil_gcode.py` with `coil_gcode`.

---

## 5. Running on Mach3

The RoLab machine is a desktop gantry router driven by **Mach3**; the generator writes Mach3
programs by default (`--controller mach3`). For a Mach4 machine add `--controller mach4`: the
moves are identical, only the operator prompts are written as plain comments.

**Before the first program**

1. **Lock out the spindle.** The program sends M5, but also disable the spindle output in Mach3 (Config > Ports and Pins > Spindle Setup) or disconnect the VFD. A spindle that starts with wire attached is dangerous.
2. **Enter backlash compensation.** Measure the backlash on X, Y and Z with a dial indicator and enter it in Mach3 (Config > Backlash, then enable it). Winding reverses direction constantly: at every layer, and around every tooth.
3. **Set nozzle tool lengths.** Give each nozzle a tool number and enter its tip length in the Mach3 tool table (Config > ToolTable, or the Tool Table button on the Offsets screen). The program calls it with `G43 H#` (`--tool`), so nozzles can be swapped without re-zeroing.
4. **Path mode.** The default `--path-mode blend` writes `G64` (constant velocity): Mach3 rounds tiny corners for smooth motion. Use `--path-mode exact` (`G61`) if a coil needs sharp corners.

**For each job**

1. Mount the fixture plate in the vise or on the T-slots and find its centre hole. That is X0 Y0.
2. Set Z0 with the nozzle tip: on the top face of the core's base shoe (v4/v5), on the top face of the lower flange (v3 former), or on the top face of the stack (radial, v3).
3. Thread the wire: spool on the wire stand > eyelets on the boom > felt tensioner (top eyelet, between the pads, bottom eyelet) > guide pulley > nozzle (v5). In v3: spool > tension pulley (one wrap) > dancer pulley > guide pulley > nozzle.
4. Load the program (File > Load G-Code). **Air run:** raise G54 Z by about 30 mm and run the whole program without wire. Watch the holder, the core's base shoe and the nest rim (v4/v5), or the top lip, the clamp nut and the mandrel shoulder (v3).
5. Restore Z and run the program. At every `M0` the machine stops and the reason is shown on the Mach3 status line (the `(MSG,...)` lines): at the first one, tie the wire start to an anchor post, then press Cycle Start.
6. Wind the first coil at 30-50 % feed override while you set the tension (tensioner thumbscrew; v3: brake). If the core lifts or shifts in the nest, the tension is too high.

---

## 6. Calibrating for precision

The program positions every turn to 1 µm, so the program is not what limits accuracy. The physical limits are backlash, where the wire lands relative to the nozzle, wire tension, and whether spaced turns stay where they were put.

1. Generate a short test coil (about 20 turns) with `--report` and `--pause-every 10`.
2. At each pause, measure the turn positions with a microscope, or with a digital caliper over several turns.
3. Compare the measurements with `position_mm` in the report.
4. A consistent offset in the traverse direction is wire lag. Set `--lead` to cancel it.
5. A consistent stretch or shrink of the spacing means the wire is bedding differently from its nominal diameter. Adjust `--pitch`, or `--layer-pitch` for the layers.
6. Scatter that changes from turn to turn points to tension (check the felt tensioner; in v3 the dancer and brake) or backlash.

Turns spaced wider than the wire diameter can slip, because nothing holds them in place. Where that spacing must be held, use self-bonding wire, or a former with grooves cut at the exact pitch. The grooves can be cut on the same mill.

---

## 7. Verification

| Item | Result |
|---|---|
| Python and C++ outputs | Byte-identical G-code, console output and reports on 15 configurations covering every option (Mach3 and Mach4); the same 22 invalid inputs rejected by both. Mach4 output of v3 is byte-identical to v2 on all 13 earlier configurations |
| Turn spacing | An independent parser confirmed every within-layer gap on a mixed schedule to 0.000 µm, and the lead applied on 60 of 60 turns |
| Step lay | 97 % of moves lie exactly on their turn's Z; the remainder fall inside crossover zones only |
| Assembly interference | 0 interferences across all 46 parts (it was 32 before the v3 rebuild) |
| Constraints | 42 joints, one grounded base per sub-assembly, no unconstrained parts |
| Parametric rebuild | Volumes identical to the originals (within 0.01 mm³); all sketches fully constrained; parameter changes rebuild without errors |
| v4 assemblies | Head 22 parts / 21 joints, fixture 13 parts / 12 joints, one grounded base each: 0 interferences. Top assembly: 0 interferences with the nozzle at the outer layer and at the first turn at both ends and both sides of the core |
| v4 collision sweep | `tests/collision_sim.py --apparatus v4` on the v4 example program (60 turns, 4 layers, 17 689 path samples): no contact. Nozzle tip 0.25 mm above the core's base shoe (bottom turns), 0.75 mm above the nest, 0.90 mm from the tooth; nozzle to wire already wound at least 0.220 mm; holder arm, hanger and bracket far from everything. The v3 results are identical before and after the port |
| v5 (printable) | 28 parametric designs; head 24 parts / 23 joints, fixture 14 / 13, 0 interferences; collision sweep: no contact, same nozzle clearances as v4, head frame 8.6 mm from an anchor post (section 3.0) |
| v4 parametric audit | 26 designs, 64 fully constrained sketches, 217 user parameters, no base features, no unhealthy features; nest and hanger rebuild without errors after parameter changes |

---

## 8. Limitations and next steps

- **Fill factor.** In radial mode the fill factor is limited by the nozzle's share of the slot, so use the thinnest nozzle that suits the wire.
- **Wire twist.** Each turn adds one twist. Use a long, free wire path, or a swivel-mounted spool for large turn counts.
- **Former parameters are duplicated** across the three former parts and must be kept in step by hand.
- **Not yet parametric:** the mandrel, bore sleeve, OD clamp ring and head bracket. Only a bore or outside diameter changes per stator, so the mandrel, bore sleeve and clamp ring are the obvious next conversion.
- **v4 has no radial fixtures.** Radial winding stays shelved; the v3 stator fixtures (`300`, `400`) also clamp the core, which v4 avoids.
- **Magnet hold not measured.** Four 6 x 3 mm N52 magnets on an SMC or laminated core should hold well above normal wire tension, but check the real core (pull-off force, and whether the material may be magnetised).
- **Waiting on measurements:** the real nozzle dimensions (shank diameter, tip outside diameter, bore, length) and the stator dimensions from the research group. These will set `nozzle_shank_d`, `reach`, `--needle-d` and the per-stator fixture parts.

---

## 9. Repository layout

| Path | Purpose |
|---|---|
| `generator/coil_gcode.py` | Generator, Python 3 |
| `generator/coil_gcode.cpp` | Generator, C++17 (byte-identical output) |
| `generator/spacing_example.txt` | Example pitch schedule |
| `examples/example_axial_small_trapezoid.tap` and `_turns.csv` | Example axial program and its turn report |
| `examples/example_radial_5010_phaseA.tap` and `_turns.csv` | Example radial program (phase A) and its turn report |
| `docs/images/` | Path previews |
| `generator/legacy/` | Generator v1 and the contributed `coil_gcode_fixed.cpp` that v2 was merged from, kept for reference (git tags `generator-v1`, `generator-v2`) |
| `gui/` | Windows interface for the C++ generator (axial mode); see `gui/README.md` |
| `tests/parity_test.py` | Builds the C++ generator and checks it against the Python one: 15 output configurations plus 22 invalid inputs. Run it after every generator change |
| `cad/` | Fusion archive, STEP exports and the earlier concept models (see `cad/README.md`) |

The Fusion cloud project `Coil_Winding_System` (folder `Needle Winding Apparatus v5`, plus v4 and v3) is the master copy of the CAD. The files in `cad/` are exported snapshots of it.
