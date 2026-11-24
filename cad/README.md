# CAD

**Current apparatus: v4** (Fusion `Coil_Winding_System › Needle Winding Apparatus v4`):

| File | Use |
|---|---|
| `v4/NWA4-000 Needle Winding Apparatus Top Assembly.step` | Whole v4 assembly (nozzle head on the housing clamp, felt tensioner, magnetic core nest) as STEP |
| `v4/parts/*.step` | All 23 v4 part designs as STEP (for CAM, drawings or 3D printing) |

The v4 part designs reference each other in the Fusion cloud, so no stand-alone `.f3d` is exported; open them in Fusion from the project.

The files below are the previous apparatus, **v3** (`Coil_Winding_System › Needle Winding Apparatus v3`):

| File | Use |
|---|---|
| `fusion/NWA3-000 Needle Winding Apparatus Top Assembly (self-contained).f3d` | Complete apparatus in one Fusion file: 46 parts, the 5 assemblies and all 42 joints, with the part parameters and sketches. Links to the separate part designs are broken in this copy so it opens anywhere: **File › Open › Open from my computer** |
| `step/NWA3-000 Needle Winding Apparatus Top Assembly.step` | Whole assembly as STEP, for other CAD tools |
| `step/parts/*.step` | All 35 individual part designs as STEP (for CAM, drawings or 3D printing) |
| `manual_winder_mw1/MW1-000 Manual Coil Winder.f3d` / `.step` | The hand-cranked manual winder MW1 (Fusion folder `Manual Winder MW1`): base unit, Kit A axial former, Kit B stator tooth indexer, one design with a component per part, 51 as-built joints and a dial-to-carriage motion link. See `docs/Manual_Winder_MW1.md` |
| `concepts/*.f3d` | Earlier concept models: the two-stepper bobbin winder, the split-ring toroid shuttle winder, and the v1 needle-winding apparatus |

The Fusion cloud project is the **master copy**. It keeps every part as a separate Part design, referenced into Assembly designs. These exports are snapshots: re-export them when the design changes.
