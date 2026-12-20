# PicoSCARA mechanical traveller · A

**HOLD for fit review.** A static concept assembly is available at the pick position,
open to 32 mm. STEP contains 11 solids including purchased component envelopes.
The assembly STL is for visual inspection only. No slicer, printer, machining centre
or controller is contacted. Do not load this assembly mesh as a printable part.

## Before sourcing

* Use the editable **bill-of-materials.csv** as a purchasing log. Preserve the original
  release and record accepted quantities and lot references in an external working copy.
  USD 1032.55 is an illustrative parts allowance. It excludes the
  entire safety cell, host, cables outside the cell, labour, tax, shipping and test costs.
  It is not a quote. Servo, lift, and gripper rows are procurement constraints. There is
  no evidence that a single stocked part satisfies each complete constraint.
* Check manufacturer drawings, braking performance, independent bearing load, bolt
  engagement, swept connectors, wiring routes, controller feedback and drive power.
  Keep the build on hold until each proposed interface is matched to real hardware.
  Rebuild affected models and repeat the clearance checks after any adapter change.

## Prepare test pieces

1. Use **drawing.svg** and the STEP solids as the dimensional definition. Check the
   50 mm scale bar. Import the individual STL files from **parts/** in millimetres.
   Foot, column, upper and forearm are quantity one each. Make two fingers.
2. The print screen assumes 180 × 180 × 100 mm, flat Z-zero faces down, vertical
   holes, 0.4 mm extrusion width, 0.2 mm layers and at least three walls. Inspect
   every sliced layer. Use a brim or fixture for the narrow fingers. Verify the
   material, density, hole behaviour and warping on coupons before any fit trial.
   Use printed pieces for geometric fit only. At 1.8 GPa, the beam proxy predicts
   3.594 mm deflection against a 2 mm gap.
   Structural links require separate qualification at an effective modulus of at
   least 10 GPa and density no higher than 1.25 g/cm³, or an updated design.
   Sparse infill, laminate direction and fastening details require new checks.
3. Record actual size, pitch, flatness, mass, burrs, thread engagement and through
   clearance. Reject visible delamination, cracking or contact with the deck.
   Printed fits need gauge inspection. Nominal bores do not prove bolt alignment.

## Bench fit sequence under site control

With energy isolated and the tool supported, arrange the following for independent
review. A qualified operator controls assembly and the local isolation procedure.

1. Locate the 80 mm foot to the reviewed fixture via four M5 clearances at ±32 mm.
   The four inner deck holes must leave access to long M3 studs through the foot
   and column into the shoulder stator. Fit the independent bearing and retainer.
2. Attach upper link A to the shoulder output from above. Attach the elbow stator
   to the far pattern from below, then link B to the elbow output from above.
   Datum heights are 105, 115 and 147 mm. Verify rotational indexing and stops.
3. Mount the guided lift under the forearm tip, with the four fasteners from above.
   Match the anti-rotation coupling to the gripper cartridge. The stem envelope
   has 44 mm exposed at zero lift and 4 mm at maximum lift.
4. Dry-fit the finger locating pins to removable shoes with gripper opening along
   local Y. Pins only locate the two fingers. A separately qualified retainer must
   prevent detachment with no projection under the tip. Verify the mount design
   before placing a payload or approaching the bench with any actuator energized.
5. Record both measured link pitches (120 and 100 nominal), tool-tip
   heights at each end, slide travel, beam deflections, backlash, cable service
   space and gap. Demonstrate positive clearance after all tolerance and load
   contributions. Nominal tip clearance is 2 mm. The calculated compliance proxy
   alone consumes 0.647 mm. Physical readiness is unresolved.
6. Record a gauge-based origin and an independent second point for each axis.
   Verify signs, offsets, travel, brake holding and grip release behaviour through
   the approved site acceptance procedure. Reject unexpected motion, disconnected
   sensing or inconsistent records. No output here authorizes commissioning.

## Review evidence

Use **assessment.json** for both joint solutions, sample clearance and sizing values.
The shape tests cover the open, lowered mechanism at the two task endpoints. The
swept analytical screen considers only the shortest projected separations sampled
between these elbow angles. Neither covers wiring, fasteners, guards or dynamic
deformation. Do not rely on these results as physical collision protection.
