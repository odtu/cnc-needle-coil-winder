# Manual Coil Winder MW1 - concept and dimensions

Short-term companion to the CNC needle-winding system: a hand-cranked bench winder for the same two
coil topologies, built from 3D-printed parts and stock hardware in about a week.

![MW1 with Kit A mounted and Kit B in front](images/mw1_overview.png)

Blue = printed, light grey = aluminium, steel = stock hardware, copper = example coils.

Cost, buying locally in Turkey: about 4,800 TL in parts (about 2,620 TL with a plywood base and a
printed fork), about 8,510 TL to buy all stock new. Per-part costs and the shopping list:
[Manual_Winder_MW1_Costs.md](Manual_Winder_MW1_Costs.md).

| Topology | Workholder | Status |
|---|---|---|
| Axial-flux coil on a trapezoid former (12/24 x 30 mm, 8 mm window) | Kit A: former on the work hub | Covered |
| Concentrated coil on an outrunner stator tooth (12-slot, 48 mm OD, 10 mm stack) | Kit B: tooth-indexing fork | Covered |
| Inrunner stator (teeth inward) | - | Not covered: the stator body surrounds the tooth axis |

## 1. Principle

The workpiece turns; the wire supply stays still. A hand crank turns a horizontal spindle. The
wire comes from a fixed spool, through a felt tensioner, and through a ceramic eyelet on a guide
carriage. The carriage moves parallel to the spindle on a lead screw, so the operator sets the
position of every turn with a graduated dial.

- **Axial coil:** the former is mounted coaxially on the spindle (coil axis = spindle axis).
- **Stator tooth:** the stator is held so that the axis of **one tooth lies on the spindle axis**.
  Turning the crank wraps the wire around that tooth through the two neighbouring slots. An index
  plate moves the stator on to the next tooth (30 deg steps for 12 slots).

Compared with the needle system: no nozzle sits in the slot, so the fill factor is not limited by
a nozzle; the spool does not orbit, so the wire is not twisted; and the end-turn flanges can be full
size, because nothing comes in from above.

## 2. Coordinates

Spindle axis = X (positive towards the work), at **Z = 60 mm** above the top of the base. Y positive
towards the guide-carriage side. The work hub face is at X = 0.

## 3. Base unit

| No. | Part | Make | Key dimensions |
|---|---|---|---|
| MW1-001 | Base plate | Aluminium or 12 mm plywood | 270 x 150 x 10 (X -200..70, Y -60..90); 2 clamp slots at the left end, 2 x D 6.5 bench holes at the right; 4 rubber feet |
| MW1-002 | Bearing block (x2) | Print, PETG, 60 % infill | 14 thick, 50 wide; 608-2RS seat 22 H7 x 7; centre height 60; at X = -80 and -25; 2 x M4 to the base |
| MW1-003 | Spindle | 8 mm h6 ground shaft | 147 long (X -150..-3) |
| MW1-902 / 905 | Shaft collar / hub spacer | Stock / aluminium tube D 12 | Collar left of block 1 and spacer between bearing 2 and the hub take up the end play |
| MW1-004 | Hand wheel | Print | D 80 x 10 at X -110..-100; 24 graduations on the rim (15 deg); crank handle (MW1-903) at R 32 |
| MW1-005 | Turn counter | Stock | 5-digit rotary counter, 1 count/rev, 4 mm input shaft |
| MW1-006 | Counter bracket + 8-4 mm flexible coupling (MW1-904) | Print + stock | Counter coaxial with the spindle at the left end (X -195..-170) |
| MW1-007 | Work hub | Aluminium | D 40 x 15; 8 mm bore + M4 grub screw; face: 12 H7 x 3 pilot recess, 4 x M3 on PCD 28 |
| MW1-008 | Brake post | Print + stock | At X -7.5, Y -40 (side away from the carriage); M5 thumbscrew (MW1-906) pushes a brass pad (MW1-907) radially onto the hub rim, 0.5 mm clear when released. Holds tension while indexing or cutting |
| MW1-011 | Rail end block (x2) | Print | Two 8 mm rods at Y = 60, Z = 45 and 75; lead screw at Y = 60, Z = 60; blocks at X -22..-12 and 72..82 |
| MW1-012 | Guide rods (x2) | 8 mm h6 shaft | 104 long |
| MW1-013 | Lead screw | M6 x 1 threaded rod (stainless) | 118 long, running in a 6 mm bushing in each end block |
| MW1-014 | Carriage | Print + 2 x LM8UU (MW1-908) | 40 x 30 x 54; spring-loaded double M6 nut (MW1-909, anti-backlash) |
| MW1-015 | Pitch dial | Print | D 40 knob on the lead screw (right end); **50 divisions = 0.02 mm per division**, 1 mm per revolution; zero ring held by an O-ring |
| MW1-016 | Guide arm | Aluminium strip 3 x 12, bent to an L | Slotted (37 mm adjustment towards the spindle axis), clamped on the carriage by one M3 screw (MW1-910); the bent leg carries the eyelet at spindle height |
| MW1-017 | Wire eyelet | Stock ceramic eyelet, 2 mm bore | On the guide-arm leg, axis along Y |
| MW1-018 | Tensioner | Print + felt + spring | Felt pads (MW1-911) squeezed by an M4 screw and thumb nut (MW1-912); post at X 50, Y 85 |
| MW1-019 | Spool holder | Print + 8 mm rod | Vertical spool axis at X -60, Y 65 |

Carriage travel: carriage centre X = 8 to 52, which covers both winding zones (Kit A window
X 8..16, Kit B tooth coil X 47..54).

## 4. Kit A - axial former

| No. | Part | Make | Key dimensions |
|---|---|---|---|
| MW1-101 | Former adapter | Aluminium | D 40 x 6; 12 mm pilot into the hub; 4 x M3 to the hub; central M4 thread |
| MW1-102 | Inner cheek | Aluminium 2 mm | Core outline offset by 5 mm; lead-out slot 1 mm wide at the narrow end |
| MW1-103 | Core | Aluminium | Trapezoid 12 (narrow) / 24 (wide) x 30, corner R 3, window 8, **1 deg release taper** towards the outer cheek; geometric centre on the spindle axis |
| MW1-104 | Outer cheek | Aluminium 2 mm | Same outline as 102 |
| MW1-121 / 122 | M4 x 16 screw / 2 dowel pins 3 x 12 | Stock | Screw clamps 102-103-104 to the adapter; dowels 8 mm either side of the axis stop rotation |

Swing radius about 23 mm (cheeks). The core outline matches the v3 former (`204`), so coils from
the two systems are interchangeable.

## 5. Kit B - outrunner stator tooth indexer

| No. | Part | Make | Key dimensions |
|---|---|---|---|
| MW1-201 | Fork bracket | Aluminium (or PETG, 100 % infill) | Back flange D 40 x 6 to the hub (4 x M3, 12 mm pilot); two arms 16 wide x 5 thick, inner faces 14 above and below the axis, reaching to X = 39 |
| MW1-202 | Arbor | 12 mm steel pin with D 18 head, M12 thread at the top | Vertical, through both arms at X = 32, Y = 0 |
| MW1-207 / 208 | Lower / upper spacer | Aluminium | Set the stator between the arms |
| MW1-203 | Index plate | Aluminium 3 mm | D 28; 12 x D 3 holes at R 11 (30 deg); keyed to the stator by the bore sleeve |
| MW1-204 | Bore sleeve | Aluminium, one per stator | Stator bore (18 on the example) to 12 mm (as v3 `302`) |
| MW1-205 | Index plunger | M6 spring plunger, 3 mm pin | In the lower arm at X = 21 (R 11 from the arbor), engages the index plate |
| MW1-206 / 209 | Clamp washer D 24 / M12 nut | Stock | Washer kept inside the coil start radius |

Geometry: stator centre at X = 32 on the spindle axis, stator plane horizontal. The tooth being
wound points along +X, so its coil occupies X = 47 to 54 (R 15 to 22). The tip of the opposite tooth
clears the fork flange by 2 mm, and the arms clear the finished coil on that tooth by 6.5 mm. Swing
radius is about 25 mm (stator half-OD).

## 6. Purpose of each part

What every part is for, grouped by what it does. The tables in sections 3 to 5 give the sizes.

### 6.1 Frame

| No. | Part | Purpose |
|---|---|---|
| MW1-001 | Base plate | Carries everything in fixed positions, so the spindle and the rails stay parallel. The left-end slots clamp it to the bench; the right-end holes screw it down. |
| MW1-002 | Bearing blocks (x2) | Hold the two spindle bearings at the right height (60 mm) and in line. Two blocks 55 mm apart keep the spindle from tilting when the wire pulls on the work. |
| MW1-901 | 608-2RS bearings (x2) | Let the spindle turn smoothly and without play, so every turn lies where the dial says. |

### 6.2 Turning the work

| No. | Part | Purpose |
|---|---|---|
| MW1-003 | Spindle | The axis everything turns about. Carries the hub (and the kit) at its right end and the hand wheel and counter at its left end. |
| MW1-902 | Shaft collar | Stops the spindle sliding to the right. |
| MW1-905 | Hub spacer | Fills the gap between bearing 2 and the hub and stops the spindle sliding to the left. With the collar it removes end play, so the work cannot shift along the axis. |
| MW1-004 | Hand wheel | What the operator turns. Its weight smooths the motion; its 24 marks (15 deg each) show part turns, for example to stop every turn at the same angle. |
| MW1-903 | Crank handle | Grip on the hand wheel. Turns freely on its pin, so the hand does not twist. |
| MW1-007 | Work hub | The common mounting face for both kits. The 12 mm pilot centres a kit on the spindle axis and the 4 x M3 screws hold it; the grub screw fixes the hub to the spindle. |
| MW1-008 | Brake post | Holds the brake screw beside the hub. |
| MW1-906 | Brake thumbscrew M5 | Locks the spindle when tightened, so the wire stays tight while the operator cuts the wire, anchors a lead, or indexes the stator. |
| MW1-907 | Brake pad (brass) | Soft pad between the screw and the hub, so the screw does not mark the hub. |

### 6.3 Counting turns

| No. | Part | Purpose |
|---|---|---|
| MW1-005 | Turn counter | Counts whole turns of the spindle, so the operator does not have to count. |
| MW1-904 | Flexible coupling 8-4 | Connects the 8 mm spindle to the 4 mm counter shaft and absorbs small misalignment, so the counter is not loaded. |
| MW1-006 | Counter bracket | Holds the counter in line with the spindle. |

### 6.4 Placing each turn (wire guide)

| No. | Part | Purpose |
|---|---|---|
| MW1-011 | Rail end blocks (x2) | Hold the guide rods and the lead screw parallel to the spindle. |
| MW1-012 | Guide rods (x2) | Straight track for the carriage. Two rods stop it from tilting or rotating. |
| MW1-908 | LM8UU linear bearings (x2) | Let the carriage slide on the rods with almost no play or friction. |
| MW1-013 | Lead screw M6 x 1 | Moves the carriage 1 mm per revolution. This turns a small, readable dial movement into a precise wire position. |
| MW1-015 | Pitch dial | Sets the turn-to-turn pitch: one division = 0.02 mm. The zero ring is set to 0 at the start of each layer. |
| MW1-014 | Carriage | Carries the guide arm along the rods. |
| MW1-909 | Anti-backlash nut M6 | Two nuts pushed apart by a spring, so the carriage follows the screw immediately when the dial direction is reversed (at the end of a layer). |
| MW1-016 | Guide arm | Holds the eyelet next to the work at spindle height. Its slot sets how far the eyelet is from the axis, moved out by one wire diameter per layer. |
| MW1-910 | Arm clamp screw M3 | Locks the guide arm at the set distance. |
| MW1-017 | Ceramic eyelet | The point the wire leaves from on its way to the work. It sets where each turn lands; ceramic does not scratch the enamel. |

### 6.5 Wire supply

| No. | Part | Purpose |
|---|---|---|
| MW1-019 | Spool holder | Holds the wire spool so it unwinds freely, with its axis upright. |
| MW1-920 | Wire spool | Example spool (stock item). |
| MW1-018 | Tensioner post | Holds the felt pads in the wire path between the spool and the eyelet. |
| MW1-911 | Felt pads | Squeeze the wire gently. The friction gives a steady tension, so turns lie tight and flat. |
| MW1-912 | Tension screw M4 + thumb nut | Sets how hard the pads squeeze, i.e. the wire tension. |

### 6.6 Kit A - axial former

| No. | Part | Purpose |
|---|---|---|
| MW1-101 | Former adapter | Mounts the former on the hub, centred by the 12 mm pilot; its central thread takes the former screw. |
| MW1-102 | Inner cheek | Side wall of the winding window on the hub side. Its slot lets the start lead out of the coil. |
| MW1-103 | Core | Gives the coil its inner shape (the trapezoid) and the window width (8 mm). The release taper lets the coil slide off. |
| MW1-104 | Outer cheek | Removable side wall of the window. Taken off to remove the finished coil. |
| MW1-121 | Former screw M4 x 16 | Clamps cheek, core and cheek to the adapter. |
| MW1-122 | Dowel pins (x2) | Stop the cheeks and core from turning against each other, so the outline stays aligned. |
| MW1-120 | Example coil | Shows the finished coil (60 turns, 4 layers); not a part to make. |

### 6.7 Kit B - stator tooth indexer

| No. | Part | Purpose |
|---|---|---|
| MW1-201 | Fork bracket | Mounts on the hub and holds the arbor across the spindle axis, so one tooth of the stator lies on the axis. The two arms keep clear of the coils already wound. |
| MW1-202 | Arbor | Vertical pin the stator turns on when it is indexed. Its head and the nut clamp the stack between the arms. |
| MW1-207 | Lower spacer | Sets the stator height so the tooth centre is exactly on the spindle axis. |
| MW1-208 | Upper spacer | Fills the space between the clamp washer and the upper arm, so the nut clamps everything solid. |
| MW1-203 | Index plate | Has one hole per tooth position (12 x 30 deg). Turns with the stator, so the plunger can lock each tooth on the axis. |
| MW1-204 | Bore sleeve | Fits the stator bore onto the 12 mm arbor and keys the stator to the index plate. One sleeve per stator size. |
| MW1-205 | Index plunger | Spring pin that locks the index plate. Pull it to turn to the next tooth; let go and it snaps into the next hole. |
| MW1-206 | Clamp washer | Spreads the nut force on the stator, kept small so it does not touch the coils. |
| MW1-209 | Nut M12 | Clamps the stack. Loosened slightly to index. |
| MW1-220 | Example stator | The 12-slot, 48 mm example workpiece; not a part to make. |
| MW1-221 | Example tooth coil | Shows a finished tooth coil; not a part to make. |

## 7. Operating summary

1. Mount the kit. Thread the wire: spool, tensioner, eyelet, then anchor the start lead.
2. Set the guide arm so the eyelet is 2 mm outside the current layer.
3. Wind turn by turn. After each turn, turn the dial by the pitch (for example 26 divisions =
   0.52 mm for the 0.5 mm wire). Always turn the dial the same way within a layer (backlash).
4. At the end of a layer, step the eyelet out by one layer and reverse the dial direction.
5. Read the counter for the turn count. Lock the brake before cutting or indexing.
6. Stator: lock the brake, pull the index plunger, turn the stator 30 deg (or as the winding
   pattern requires), release the plunger, and wind the next tooth.

## 8. Open points

- Spindle height and swing assume the 48 mm example stator; a larger stator needs higher bearing
  blocks (check swing < 55 mm).
- Real stator bore and slot-opening dimensions set the bore sleeve and confirm that the wire passes
  the tooth shoes.
- The part geometry is **not parametric**: each part is a fixed base feature (no user parameters or
  sketches), built quickly for this first version. Make the former and the bore sleeve parametric
  before making many sizes.
- The core's 1 deg release taper is not modelled (straight core in CAD).

## 9. CAD

Fusion: project `Coil_Winding_System`, folder `Manual Winder MW1`, design
`MW1-000 Manual Coil Winder` (master copy). Snapshots in `cad/manual_winder_mw1/` (`.f3d` and
STEP). Each part is its own component; Kit A (`MW1-100`) and Kit B (`MW1-200`) are sub-assemblies.
In the saved design Kit A is mounted on the hub and Kit B sits on the bench in front of the
machine.

**Constraints** (parametric design, as in v3): one grounded base per assembly, `MW1-001` for the
machine and `MW1-201` (fork bracket) for Kit B. Every other part is jointed to its neighbour with an
as-built joint, 51 in total:

| Joint | Type | Limits |
|---|---|---|
| Spindle in bearing block 2 | Revolute about X | - |
| Crank handle on the hand wheel | Revolute | - |
| Lead screw in rail end block 1 | Revolute about X | - |
| Spool on the spool holder | Revolute about Z | - |
| Index plate on the arbor (Kit B) | Revolute about the arbor | - |
| Carriage on guide rod 1 | Slider along X | -4 to +40 mm |
| Guide arm on the carriage | Slider along Y | -30 to +3 mm (negative = away from the axis) |
| Brake screw in the brake post | Slider along Y | +/-0.5 mm |
| All other parts | Rigid | - |

A motion link couples the lead screw to the carriage: **1 revolution = 1 mm**, so dragging the
dial or the carriage in Fusion moves the other. Turning the spindle turns the hub, the hand wheel,
the coupling and the mounted Kit A. To mount Kit B in the model: unground `MW1-201`, suppress or
remove Kit A's joint to the hub (`MW1-101 > MW1-007`), and add a rigid joint from `MW1-201` to the
hub face.

Part numbers: `0xx` base unit, `1xx` Kit A, `2xx` Kit B, `9xx` stock hardware and example
workpieces (608 bearings, collar, coupling, LM8UU, nut, screws, spool, example coils and stator).

Interference analysis (2026-11-21): **zero interferences** for the base unit with Kit A mounted
(44 bodies) and for the base unit with Kit B mounted (47 bodies). Threaded holes are modelled at
nominal size. The model has the carriage at the Kit A position (X = 12), where the eyelet clears
the wound coil by about 2 mm. At the Kit B winding position (X about 50) the eyelet clears the
neighbouring tooth shoes by about 4 mm (calculated from the swing, not checked in the model).
