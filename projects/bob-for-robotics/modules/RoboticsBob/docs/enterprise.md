# Enterprise operations guide

An inspection is useful only if someone can establish which asset was repaired, whether the repair held and how much it cost. This alpha connects that decision to two other workflows on a shared local runtime. The warehouse checks custody and order receipts. The arm verifies an ordered kit from simulated contact and placement. Each example preserves failures that required a person or prevented completion.

## Run or inspect

Open `Start.html` in the full extracted bundle. No account or installation is needed for playback. Use the **Engineering desk** link for the design, mechanical drawing, controls, training and fault replays. In IBM Bob, open the extracted **roboticsbob** directory with its hidden .bob folder. Keep environments, private inputs and output directories outside it. Use [installation instructions](quickstart.md) for CPython 3.12 on macOS arm64.

From the extracted source folder with the project environment active, run the following. Use fresh destination names. The program refuses overwrites and retains partial runs for diagnosis. A missing manifest means the run did not finish.

```sh
shasum -a 256 -c SHA256SUMS
python -B -m enterprise demo ../flight --seed 42 --benchmark
python -B -m enterprise verify ../flight
python -B tools/check.py ../regression
```

Open `../flight/index.html`. Save the printed revision independently. Use `verify ../flight --revision DIGEST` with that 64-character SHA-256 value to check a copy. The packaged run lives at `../demonstrations`. Its recorded revision is in `../evidence/enterprise/receipt.json`. A consistency result only concerns the artifact. **Production release stays on hold.** In the complete bundle the evidence directory is a sibling of the source folder. Source-only users generate their own evidence.

| IBM Bob command | Direct CLI after `python -B -m enterprise` | Inspect |
|---|---|---|
| `/roboticsbob-enterprise` | `demo ../RB-enterprise --benchmark` | Full dashboard, 20 paired shifts on seeds 1042–1061 and 225 contract checks |
| `/roboticsbob-maintenance` | `maintenance ../RB-maintenance` | [Inspection guide](maintenance.md), records, REST exchanges, 100 scenarios and detector holdout |
| `/roboticsbob-warehouse` | `warehouse ../RB-warehouse` | [Dispatch guide](warehouse.md), warehouse/replay.html, orders, stock, fleet and incidents |
| `/roboticsbob-assembly` | `assembly ../RB-assembly` | [Teaching guide](assembly.md), assembly/teach.html, grasp replay and comparison.html |
| `/roboticsbob-outcomes` | `verify ../RB-enterprise` | File inventory, source, replay, independent counts, issue list and review revision |
| Local operator | `catalog ../cases` or `case inv` | Full workflow matrix and test decisions or the proposed primary and failover assignments |
| Local operator | `benchmark ../paired` | 20 paired shifts starting 1,000 above the CLI seed |
| Local operator | `roi --reviews 1200 --minutes 6 --wage 45 --realization 0.5 --support 18000 --setup 36000` | Incremental cash example in USD |

All three workflow commands use seed 42 by default. The combined runner uses the same entry points. Without `--benchmark` the dashboard shows one paired warehouse shift. A full replay takes wall time separate from the simulated shift length. The optional calibration CSV, virtual operator recording and review API are described in their respective guides. The [OpenShift Job](openshift.md) is a local template awaiting build, admission and network testing.

## Demonstrate the business result

1. In **Maintenance**, open C101. The first alert is joined with another vendor's observation. A lost create response triggers readback. Follow W4 through a failed repair, a stale reading, a successful second inspection and separate supervisor approval. Switch to C102 to see W3 reused. Check the 100-case benchmark and the detector warning separately.
2. In **Warehouse**, open both shifts, jump to the lost link and compare the same time across policies. Look up order status in the CSV. One damaged item in the example was physically delivered but receives no confirmation credit. Compare late and unverified together across every pair. Check the cost before penalties.
3. In **Assembly**, compare the fixed target's rim collision with corrected seating. Replay the assisted grasp, inspect the retention split and open the teaching panel. Record virtual waypoints and corrections with the [operator import procedure](assembly.md). Only reviewed data from this fixture belong in this exercise.
4. In **Opportunities**, change weights or search for the buyer. See the downstream evidence needed for that case. The supplied ratings are judgments. Each score is 20 times the weighted mean of five ratings. Zero total weight selects equal weights. Links to outside research require a separate user action.
5. Change realization to zero in **Economics** and observe the payback result. In **Evidence**, reconcile the journal with outstanding business exceptions. A successful delivery of an event cannot resolve a damaged item.

## System architecture

| Layer | Trusted local inputs and components | Produced evidence |
|---|---|---|
| Build intelligence | `rb.workflow`, bounded requirements, CAD, electronics, monitor firmware, MuJoCo, RGB-D, PyTorch, ONNX and lesson imports | Versioned project stages, plans, generated descriptions, draws, telemetry, model comparisons, regression gates and simulation bundles |
| Operate intelligence | `enterprise.core` and `registry` normalize capability formats. Three orchestrators implement diagnostic policy, fleet scheduling and offline corrections. | Eligible roster, assignments, holds, work transitions, operator interventions, attempted and completed operations |
| Business intelligence | `reconcile` audits each local system. `ledger` persists linked events. `suite` enforces scope and calculates KPIs. | EAM receipt, WMS and inventory counts, MES sequence, ERP cost preview, audit trail and approval revision |

The [engineering pipeline](architecture.md) retains its engine revision for prior project compatibility. `rb.hardware review` can compare signed site captures with reference telemetry offline. No site capture was supplied. Each enterprise module accepts a private output directory and a seed. An independent readback rejects unmatched receipts even when the simulator reports success. The planner can propose a mission. The local physics engine or shift simulator owns movement and validates constraints. No channel turns agent output into device commands. Hypotheses, model revisions, approval records and achieved business outcomes remain distinct.

### Extend a workflow

Use [the registry](../registry/enterprise.json), [opportunity records](../enterprise/opportunities.json) and [vendor review](ecosystems.md). A profile defines owner, business question, robot and software requirements, integration, workflow, failure, recovery, environment review, KPI, illustrative numeric gate and reference function. The 22 additional cases exercise the shared assignment and decision logic. Their fixture payloads and gates are examples only. A new vendor implements `FleetAdapter.discover` and supplies bounded normalized records. Battery reserve, zone, capability, payload, freshness, status and deadline are checked before a proposal. If no unit is eligible the task escalates. The registry fixtures deliberately disconnect the preferred unit.

To replay an inventory check, run both examples separately. The second returns HOLD and exits with code 2. A malformed input also fails closed. Assignment is the independent expected identity. The test packets describe completion, acknowledgment, object match, reviewer, sequence, freshness and quality. Boolean fixture flags are only useful in simulation. Bind real assertions to separately authenticated system readbacks and roles before considering any live adapter.

```sh
python -B -m enterprise evaluate inv --assignment examples/inventory-assignment.json --evidence examples/inventory-confirmed.json
python -B -m enterprise evaluate inv --assignment examples/inventory-assignment.json --evidence examples/inventory-unconfirmed.json
```

To add a full simulation, implement a reviewed module with an explicit entry in the runner allowlist, a measurement summary, event records, an independent receipt check and negative fixtures. Never import modules from a profile, prompt, payload or URL. Extend routing, audit evidence and help together. Run the complete suite in an extracted copy. Use versioned adapters and retain failed experiments.

## Measures and economics

`kpis.csv` and `kpis.json` expose raw denominators and normalized values. Every workflow reports attempted, physically completed and independently verified counts. Maintenance counts incident workflows. Warehouse counts orders. Assembly counts attempts, including one failed grasp, and separately reports two kit steps. Standalone recovery challenges and fixed-target controls are outside the primary assembly cost model. Avoid summing unlike units across workflows.

| Measure | Definition |
|---|---|
| Completion and verification | Completed or verified divided by attempts. Completed minus verified tracks unconfirmed work. |
| Interventions and defects | Events per 100 attempts. Multiple events can occur on one attempt. A defect is scenario-specific. |
| Recovery | Recovered incidents divided by failures. Inspect unresolved holds and mean recovery time separately. |
| Availability and use | Downtime is cumulative unavailable time in seconds. Utilization divides busy seconds by available resource seconds. Elapsed time drives verified tasks per hour. |
| Energy and cost | Scenario kWh and dollars divided by confirmed outcomes. Costs include failed work. Absent denominators yield null. |
| Operating return | (Modeled value minus operating cost) divided by operating cost. This excludes capital and does not establish enterprise ROI. |
| Investment | Annual hours = monthly volume × minutes saved × 12 / 60. Multiply by loaded wage and cash realization, then deduct annual support. Payback divides setup by positive annual net savings. First-year return divides savings after setup by setup. |

The supplied cash example releases 1,440 hours a year. At $45/hour and 50% realization, modeled cash savings are $32,400. After $18,000 annual support, $14,400 remains. A $36,000 setup implies 2.5 years to pay back and a first-year return of −60%. No savings were measured at a customer site. Replace wage, penalty, staffing, power, support and utilization inputs with audited figures. See [governance](governance.md) and the [release assessment](enterprise-readiness.md).
