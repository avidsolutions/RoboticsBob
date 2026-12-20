# Mechanical design and supply review

PicoSCARA uses two horizontal links, a guided lift and opposing fingers. Rotary
centres sit at heights 110 and 152 mm. The lowered fingers stop 2 mm above the
nominal work plane. The forearm determines tool yaw. The pick requires a
prealigned cube. There is no independent wrist rotation.

## Inspect a build

Use the mechanical stage of the local workflow, then open `drawing.svg`,
`assessment.json` and `FABRICATION.md` in its mechanical directory. The A3
sheet defines all five unique make-part profiles. STEP is the solid exchange
format. Each file in `parts/` has its own binary STL in millimetres. The
assembly contains six printed or machined pieces plus five purchased-module
envelopes. Assembly STL shells can touch, so use only individual parts for
slicer review.

The same operation is available to Python callers from the package root.
Use a new directory and discard partial output if a gate raises.

```python
from pathlib import Path
from rb.mechanical import build
report = build(dict(name="PicoSCARA", cube_mm=20, payload_g=10,
                    link1_mm=120, link2_mm=100), Path("mechanical"))
print(report["angles_rad"], report["loads"])
```

Change either link pitch through the validated project specification. Upper
range is 110–130 mm and forearm range is 90–110 mm. Payload is 1–20 g.
Changing a part in a CAD editor invalidates the associated evidence.
Rebuild the project and repeat simulation and qualification.

## Design calculations and limitations

* Planar inverse kinematics select the positive elbow branch and apply both
  rotary limits. The assembly is checked for positive intersection volume at
  both lowered, open poses. The projected wrist-to-link and tool-to-foot
  checks use a capsule and enclosing discs at 41 elbow samples. Use the
  separate dynamic simulation for moving contact. Neither model includes
  cables, bolt heads, individual stops or real joint play.
* The shoulder and elbow yaw calculations use distal point masses, coupled
  inertial terms, 2 rad/s² acceleration, 1 rad/s speed and 0.015 Nm assumed
  drag per axis. Gravity produces bearing overturning loads, reported
  separately. The lift and grip estimates use a factor of two, 0.5 m/s²
  vertical acceleration and assumed static friction of 0.30 at each of two
  contacts. Verify traction on the actual surfaces.
* Geometry mass uses 1.25 g/cm³. Sizing adds 10 g to each link, 80 g for the
  elbow module, 100 g for the lift case and 70 g for the moving tool before
  fingers and payload. Simulation uses a separate idealized inertia model.
  Replace both estimates after weighing the hardware. Motion power allocation
  is 48 W at 12 V for four drives. External equipment needs separate sizing.
* The two links are screened as one straight cantilever with effective
  section 24 × 9.8 mm, terminal force equivalent to the base moment and a
  5 MPa project bending threshold. This ignores bearing compliance, stress
  concentrations, thermal creep and anisotropy. The deflection approximation
  is `M L² / (3 E I)` with `I = width × thickness³ / 12`. A 1.8 GPa fit
  print at nominal dimensions gives approximately **3.59 mm**, greater than
  the 2 mm floor gap. Keep printed fixtures unpowered. A candidate effective
  link stiffness of 10 GPa gives approximately 0.65 mm. Require a verified
  material and attachment system, a measured deflection budget below 1 mm
  and independent qualification before loading. These are sizing targets.
  No structural material or external drive has been qualified.
* The print screen checks build volume, vertical bores by design, an edge
  ligament allowance, triangulated volume, dimensions and directed mesh-edge
  pairing. STEP bodies are read back to check solid count, validity and
  volume. The STEP header date is normalized for comparisons. Check the
  project record for actual run time. Slicer, machine, retention mechanism,
  drive mounts and fixture qualification are outstanding.

## Adapter contracts

Run optional CAD checks manually from the package root with a **trusted,
unaltered mechanical directory**. Each output path must be new and outside
that directory. Use the installed tool's own supported operating system.
No API key, account or device authority is required. Local desktop tools
must be installed on a trusted absolute PATH. Each subprocess receives a
temporary working directory, reduced environment and 120-second timeout.
The caller owns OS isolation and package provenance. Tool discovery, failed
execution, malformed outputs or size mismatch stop the check with nonzero
exit. No operation uploads files or invokes a printer.

| Adapter | Command or entry point | Evidence and limits |
| --- | --- | --- |
| CadQuery 2.8.0 on Python 3.12 | `rb.mechanical.build(spec, out)` | Executed. Parametric B-rep, STEP, STL, SCAD, SVG, BOM and review report. Exceptions stop the mechanical stage. |
| Blender Python 4.5.18 LTS, tested with Python 3.11 | `python -B -m rb.cad_tools blender mechanical model-check` | Executed with the separate bpy wheel. Imports assembly STL, scales to metres, exports GLB, reimports and checks bounds within 0.10 mm. The optional desktop executable path is untested. Colour is by face height for visualization. No material properties or motion controls are encoded. |
| OpenSCAD CLI, target 2021.01 or newer | `python -B -m rb.cad_tools openscad mechanical scad-check` | Optional, native run pending. Regenerates the bundled SCAD source from dimensions, renders all five solids and compares meshes. Existing project SCAD files are never executed. The CLI must support binary STL export. |
| FreeCADCmd, target 1.0 | `python -B -m rb.cad_tools freecad mechanical freecad-check` | Optional, native run pending. Reads the trusted assembly STEP, checks the 11 solids and compares bounds with STL. Distribution must support headless Part scripting. |
| Onshape | Existing `providers.py onshape-document` | Separate metadata read only, using an existing scoped OAuth token. Live account access was not exercised. No cloud CAD write. |

Run the local suite with
`python -B -m unittest discover -s rb_tests -p 'test_mechanical.py' -v`.
The optional desktop checks are separate processes. Native Blender may
fail in restricted environments. A failed import yields no successful
evidence. Never disable security controls to force a pass.

## Receiving ledger

Keep receipts private, outside the release directory. Create an empty
ledger from a verified build and record one line per item and lot in the
JSON receipts array. Never overwrite the BOM or release report.

```sh
python -B -m rb.cad_inventory mechanical > receiving.json
python -B -m rb.cad_inventory mechanical receiving.json
```

Each receipt has `id`, `item`, `quantity`, `lot`, `evidence_sha256` and
`measurements`. An example controller line uses item `DRV`, quantity `1`,
ID `D01`, lot `batch7`, readings `{"nominal_V":12,"axis_limit_A":1}`
and the actual SHA-256 of a distinct local `D01.evidence` file beside the
ledger. Files must be regular, nonlinked, nonempty and at most 4 MiB. IDs
are short alphanumeric aliases allowing internal hyphens and underscores.
Do not include personal records, credentials or executable instructions.

Use the units and fields in `rb/cad_inventory.py` for each measurement.
Make parts need `x_mm`, `y_mm` and `z_mm`. Links also need `pitch_mm`,
`effective_E_MPa` and `density_g_cm3`. Items without measurement rules use
an empty object and appear in `unmeasured_items`. A receipt applies to
parts with the same recorded properties. Use distinct lots for differences.
Over-receipt, unknown items, duplicate lot or evidence, stale revision and
out-of-range measurements are errors. Exit status 2 lists missing quantities,
1 indicates an invalid input and 0 indicates matching counts or template
creation. Matching counts cannot prove authenticity, independent acceptance
or safe fit. Evidence hashes detect changes relative to the supplied ledger.
The ledger and evidence require independent verification.
