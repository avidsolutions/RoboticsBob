"""PicoSCARA printable drawing and fabrication notes. All values are in millimetres."""


def openscad(d):
    return f"""// PicoSCARA. Units mm. Rev A. One support-free nominal part at a time.
part = "upper"; // [upper,forearm,foot,column,finger]
L1 = {d.l1};
L2 = {d.l2};
assert(L1 >= 110 && L1 <= 130 && L2 >= 90 && L2 <= 110);
$fn = 128;
module bore(x,y,d,h) {{ translate([x,y,-1]) cylinder(d=d,h=h+2); }}
module group(h) {{ for(x=[-10,10], y=[-10,10]) bore(x,y,3.6,h); }}
module link(p) {{
  difference() {{
    hull() {{ cylinder(d=40,h=10); translate([p,0,0]) cylinder(d=40,h=10); }}
    group(10); translate([p,0,0]) group(10);
  }}
}}
if (part=="upper") link(L1);
else if (part=="forearm") link(L2);
else if (part=="foot") difference() {{
    translate([-40,-40,0]) cube([80,80,8]);
    group(8);
    for(x=[-32,32], y=[-32,32]) bore(x,y,5.6,8);
}}
else if (part=="column") difference() {{ cylinder(d=48,h=65); group(65); }}
else if (part=="finger") difference() {{
    translate([-8,-3,0]) cube([16,6,24]);
    for(x=[-4,4]) bore(x,0,2.4,24);
}}
else assert(false,"Unknown part");
"""


def fabrication(d, summary):
    return f"""# PicoSCARA mechanical traveller · A

**HOLD for fit review.** A static concept assembly is available at the pick position,
open to 32 mm. STEP contains 11 solids including purchased component envelopes.
The assembly STL is for visual inspection only. No slicer, printer, machining centre
or controller is contacted. Do not load this assembly mesh as a printable part.

## Before sourcing

* Use the editable **bill-of-materials.csv** as a purchasing log. Preserve the original
  release and record accepted quantities and lot references in an external working copy.
  USD {summary["estimated_usd"]:.2f} is an illustrative parts allowance. It excludes the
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
   {summary["loads"]["fit_print_proxy_at_1800_MPa_mm"]:.3f} mm deflection against a 2 mm gap.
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
5. Record both measured link pitches ({d.l1:g} and {d.l2:g} nominal), tool-tip
   heights at each end, slide travel, beam deflections, backlash, cable service
   space and gap. Demonstrate positive clearance after all tolerance and load
   contributions. Nominal tip clearance is 2 mm. The calculated compliance proxy
   alone consumes {summary["loads"]["tip_proxy_mm"]:.3f} mm. Physical readiness is unresolved.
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
"""


def drawing(d):
    """Render a dimensioned A3 shop sheet, top views at 1:1 except the fingers."""
    doc = [
        """<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm"
            viewBox="0 0 1680 1188">
    <style>
    text {font-family:Arial,Helvetica,sans-serif;fill:#142f44;font-size:18px}
    .heading {font-size:23px;font-weight:bold}
    .part {fill:#ddf2f2;stroke:#142f44;stroke-width:2}
    .hole {fill:white;stroke:#142f44;stroke-width:1.6}
    .guide {stroke:#688499;stroke-width:1;stroke-dasharray:12 4 2 4;fill:none}
    .dim {stroke:#00766c;stroke-width:1.6;fill:none}
    .value {font-size:17px;font-weight:bold;fill:#00766c}
    .small {font-size:16px}
    .rule {stroke:#adbfcd;stroke-width:1.2;fill:none}
    </style>
    <rect width="1680" height="1188" fill="white"/>
    <path d="M40 124H1640 M40 1022H1640 M870 150V995 M40 538H840 M910 618H1640"
          class="rule"/>
    <text x="50" y="89" style="font-size:45px;font-weight:bold">PicoSCARA</text>
    <text x="368" y="86" style="font-size:26px">Linkage and mounting profiles</text>
    <text x="1630" y="86" text-anchor="end" style="fill:#a44513;font-weight:bold">
    FIT REVIEW ONLY  /  PRODUCTION HOLD</text>"""
    ]

    def label(x, y, value, css="small", anchor="start"):
        doc.append(
            f'<text x="{x}" y="{y}" text-anchor="{anchor}" class="{css}">{value}</text>'
        )

    def path(cmd, css="guide"):
        doc.append(f'<path d="{cmd}" class="{css}"/>')

    def holes(x, y, ofs=40, r=7.2):
        for sx in (-ofs, ofs):
            for sy in (-ofs, ofs):
                doc.append(
                    f'<circle class="hole" cx="{x + sx}" cy="{y + sy}" r="{r}"/>'
                )

    def width(x, y, len_px, value, h):
        b = x + len_px
        path(
            f"M{x} {y + h}V{y - 7}M{b} {y + h}V{y - 7}M{x} {y}h{len_px} "
            f"M{x + 10} {y - 4}l-10 4 10 4M{b - 10} {y - 4}l10 4 -10 4",
            "dim",
        )
        label((x + b) / 2, y - 10, value, "value", "middle")

    for tag, num, length, y in [
        ("Upper", "01", d.l1, 344),
        ("Forearm", "02", d.l2, 757),
    ]:
        label(
            55, y - 159, f"{num}    {tag}     /     1 ×     /     10 thick", "heading"
        )
        a = 175
        b = a + length * 4
        doc.append(
            f'<rect class="part" x="{a - 80}" y="{y - 80}" width="{length * 4 + 160}" height="160" rx="80"/>'
        )
        for x in [a, b]:
            holes(x, y)
            path(f"M{x} {y - 100}v200")
            for dx in (-40, 40):
                path(f"M{x + dx} {y - 60}v120")
        path(f"M{a - 90} {y}H{b + 90}")
        width(a, y - 106, b - a, f"{length:g}  ±0.15", 65)
        label(
            90,
            y + 129,
            "Ends R20  •  width 40  •  8 × Ø3.6 through  •  pattern P at both centres",
        )
        label(
            90,
            y + 158,
            f"Overall length {length + 40:g}  •  both end axes on the longitudinal centreline",
        )

    label(916, 182, "03    Foot     /     1 ×     /     8 thick", "heading")
    doc.append('<rect class="part" x="946" y="256" width="320" height="320"/>')
    holes(1106, 416, 128, 11.2)
    holes(1106, 416)
    path("M1106 246V586M936 416h340M978 288H1234M978 544H1234")
    width(946, 232, 320, "80", 22)
    label(1312, 300, "Centred square", "heading")
    for i, t in enumerate(
        [
            "80 × 80 outside",
            "4 × Ø5.6 through",
            "64 × 64 anchor spacing",
            "Pattern P at centre",
            "Keep access from below.",
        ]
    ):
        label(1312, 342 + i * 40, t)

    label(916, 666, "04    Column", "heading")
    doc.append('<circle cx="1042" cy="820" r="96" class="part"/>')
    holes(1042, 820)
    path("M932 820h220 M1042 710v220")
    label(935, 963, "1 ×   Ø48 × 65   •   pattern P")
    label(1280, 666, "05    Finger    /    2 ×", "heading")
    doc.append('<rect class="part" x="1314" y="766" width="256" height="96"/>')
    for x in (1378, 1506):
        doc.append(f'<circle cx="{x}" cy="814" r="19.2" class="hole"/>')
    path("M1300 814h284")
    width(1378, 739, 128, "8", 50)
    label(1280, 910, "16 × 6 × 24 high  •  4:1")
    label(1280, 942, "2 × Ø2.4 through, on centreline")
    label(1280, 974, "Hole centres ±4 about midplane")

    label(
        52,
        1066,
        "Pattern P    /    4 × Ø3.6 through, centres at X ±10 and Y ±10 from indicated datum",
        "heading",
    )
    label(
        52,
        1103,
        "Millimetres   •   A3   •   1:1 unless noted   •   Profile target ±0.2   •   Through holes +0.15 / 0   •   Verify fits by gauge",
    )
    label(
        52,
        1142,
        "Flat faces against fixture   /   See FABRICATION.md for materials and inspection holds   /   Do not scale from display",
    )
    width(1400, 1096, 200, "50 mm print check", 7)
    label(1600, 1142, "PS–M01     /     REV A", "value", "end")
    return "\n".join(doc + ["</svg>"])
