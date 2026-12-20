# Prove the repair

Two robots report a fault on one conveyor bearing. The maintenance team gets one order. After the first repair fails, the same order stays open until new measurements pass and an independent supervisor confirms closure.

This is an executable, disconnected simulation. The readings, roster, clock, approvals, labor and costs are synthetic. The Maximo-compatible service runs locally in SQLite. No equipment, Maximo tenant, technician or external endpoint participates in a replay.

## Run from the source directory

Use the project Python environment and a fresh output directory. The scenario runs in virtual time.

```sh
python -B -m enterprise maintenance ../maintenance-run --seed 42
python -B -m unittest discover -s enterprise_tests -p 'test_maint*.py' -v
```

The command creates a verified run. Open `../maintenance-run/maintenance/summary.json` to inspect the scenario. Reusing a populated directory fails to preserve evidence. The scenario seed changes sensor noise. The detector and 100 stress cases have separate, fixed seeds.

## Three-minute walkthrough

| Time | What to show | What to look for in the artifacts |
|---|---|---|
| 0:00 | Match two feeds | On C101, `patrol_A` sees CV-01-N and `survey_B` sees north-conveyor. Their scores at seed 42 are 9.98926 and 9.81616. A repeated capture is ignored. An ambiguous conveyor alias goes to the technician for reconciliation. |
| 0:35 | Lose the reply | A transient 503 delays a read. The site simulator commits order W4 and drops its response. `ack_unknown` leads to a requery and `ack_reconciled`. See the single create in `maximo-exchanges.json`. |
| 1:15 | Reject the first fix | `repair_reported` leaves the order in progress. The second robot scores 9.41617. The record receives a REWORK evidence reference and the technician reviews it again. The older normal sample after the second repair is rejected. |
| 2:00 | Confirm the repair | Scores of 1.11224 and 0.55016 pass. The verifier records the report. A different supervisor approves the specific evidence. The service confirms COMP and then CLOSE. The C102 scenario updates existing order W3. |
| 2:35 | Inspect the tradeoff | Compare review time, costs, false closures and verified resolutions in `summary.json`. Open `benchmark.json` to see the deliberately unresolved cases. |

### What the workflow checks

1. **Inspect and detect.** Each feed has a strict schema. Convert m/s to mm/s and kelvin to Celsius where needed. Check site, physical tag, unique configured alias, bounds and timestamp. Fit two linear regressions on 240 healthy samples of vibration and temperature above ambient against load. The score is the larger absolute standardized residual. A score of at least 4 raises a bearing anomaly hypothesis.
2. **Read the asset and evaluate history.** Require exactly one operating asset. Query its work orders. Prior verified closures raise the planning priority to recurring. Correlate reports of the same incident. The SQLite capture index rejects repeated input. Multiple active orders, unrelated orders and partial collections require review.
3. **Approve the work.** A planner proposes a new corrective order or an update to the eligible RoboticsBob order. A separate approver must reference the digest of the input readings, model, asset and history within 90 virtual seconds of first capture. Read the order again and check the revision before writing.
4. **Repair and reinspect.** The technician reviews the order and reports completion after 600 simulated seconds of work. The verifier must use the other robot relative to the initial inspection. Require the same asset, load within 0.05 of the first reading, acquisition after repair, and age at most 90 seconds. Two readings 10–90 seconds apart must each score at most 3 and improve by at least 60% over the lowest initial anomaly score. A failed sample restarts repair. A pre-repair capture cannot substitute for new evidence.
5. **Record evidence and authorize closure.** Persist the report digest and reconcile the returned state. Only a supervisor distinct from the approver, verifier and technician can approve the exact passing report within 90 seconds of the last check. Only a matching confirmed closed record counts as business completion. `audit_closed` recomputes the scores and evidence chain from `records.json`. The attempted repairs, rejected samples and role decisions are in `events.json`.

Thresholds are fixture choices for this detector. A qualified site owner must define acceptance rules for actual equipment. The local roles demonstrate separation of duties using a fixed roster. They do not authenticate real operators.

## Stress test

The seed table and categories in `CASES` are pinned by a digest assertion in the test suite. Each case starts from a new database with a single historical closure. Acceptance requires the expected state, category-specific event, correct number of newly persisted orders and closures, and valid evidence on every closed repair. Rows marked open indicate cases where the workflow correctly withheld closure.

| Category | Cases | New | Verified | Open | Duplicates | False closures | Baseline duplicates | Baseline false closures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Normal | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Repeated alert | 20 | 20 | 20 | 0 | 0 | 0 | 20 | 0 |
| Lost reply | 20 | 20 | 20 | 0 | 0 | 0 | 20 | 0 |
| Wrong or ambiguous asset | 20 | 20 | 0 | 20 | 0 | 0 | 0 | 20 |
| Failed repair | 20 | 20 | 0 | 20 | 0 | 0 | 0 | 20 |

Wrong-asset trials include 10 nonunique aliases, five aliases mapping to the other conveyor and five conflicting tag IDs. For workflow stress cases, synthetic noise is clipped to two standard deviations so the selected fault drives the result. These are scripted checks of the workflow. Passing all 100 cases provides no field reliability estimate.

### Detector comparison

`detector.json` records training provenance and fitted parameters. `detector-comparison.json` evaluates on a second synthetic conveyor at higher load and ambient temperature using unclipped noise. Both sensors share the same generating equations across conveyors. This experiment contains no machine audio or site data.

| Method | ROC recall at 1% false alarms | Recall at frozen cutoff | False alarms at frozen cutoff |
|---|---:|---:|---:|
| Raw vibration threshold | 62.4% | 60.7% | 9 of 1,000 |
| Load-conditioned residual | 98.5% | 99.1% | 16 of 1,000 |

The ROC column matches 10 false alarms on the evaluation set for descriptive comparison. For the other columns, a separate set of 1,000 healthy samples fixes both cutoffs at a 1% calibration budget before testing on 1,000 healthy and 1,000 abnormal examples. **The fitted model exceeds the frozen false-alarm budget.** Its higher recall warrants more testing. A workflow PASS does not clear that detector issue. These experimental cutoffs are separate from the fixed workflow gate of 4.

### Cost model

The baseline raises a new ticket for every distinct alert, blindly retries an unacknowledged create once and trusts the initial technician claim. It charges one repair per affected incident, 90 review seconds per ticket and the initial probes. It counts a false closure when the first repair fails or the supplied evidence identifies no valid asset. Under the independent verification rule, every affected baseline incident remains unconfirmed. Its cost per confirmed resolution is undefined.

The governed path charges all captures, including rejected ones, and 30 review seconds per authorization, technician review, rejection review or closure decision. Review time is total labor, including reviews that can overlap. Each probe costs $1.50, each new ticket $4, review labor $48/hour and repair labor $84/hour. The seed 42 walkthrough models $64.60 total and two verified repairs at $32.30 each versus $53.30 total and zero confirmations for the baseline. Review labor falls from 360 to 270 seconds. The three avoided duplicate orders come from correlation, reconciliation and reuse. A $110 value per verified incident and 180 W sensor load are illustrative assumptions. Downtime is the sum of incident windows. Robot availability is twice elapsed time.

## IBM Maximo Manage integration boundary

`enterprise.maximo.Maximo` accepts a callable from `Request` to `Response`, a wait function and an incident callback. The shipped demo supplies `LocalManage`. Its SQLite tables store work orders, transaction IDs and captured evidence digests for the life of the database. The replay uses a new in-memory database and exports JSON. It does not resume interrupted incidents across processes.

The candidate site profile uses the [IBM Maximo Manage API catalog](https://developer.ibm.com/apis/catalog/maximo--maximo-manage-rest-api/api/API--maximo--maximo-manage-rest-api). The exact object structures and status aliases must be verified against the target environment.

- Read MXAPIASSET and MXAPIWODETAIL through the site's API root with [site and asset filters](https://ibm-maximo-dev.github.io/maximo-restapi-documentation/query/filtering/). Reject pagination, 100 or more returned members, unknown statuses and inconsistent identities. Retry transient reads twice after one and two virtual seconds.
- Submit a corrective work order by collection POST or add an evidence reference using [POST with PATCH override and MERGE](https://ibm-maximo-dev.github.io/maximo-restapi-documentation/crud/create_and_update/). Only managed corrective orders are eligible. The local profile reserves the description for a stage and a report digest. Raw evidence stays in the run artifacts. Use a site-approved field or linked evidence store before onboarding real orders.
- Attach a deterministic transaction ID. [IBM documents a configurable retention period](https://ibm-maximo-dev.github.io/maximo-restapi-documentation/duplicaterequests/) for duplicate suppression. The local service retains IDs for the database lifetime and enforces one open order per asset. A timeout or conflict triggers a readback. An uncertain result requires reconciliation and blocks progression. The client never blindly repeats a write.
- Status decisions in the demonstration use a simulator-only operator workflow. The REST adapter cannot submit a status change, close a real work order or command a robot.

### Before a supervised integration trial

A site owner must provide an isolated test tenant, permission to use its object structures, approved identity mappings, and a trusted sender implementing TLS, fixed host and path routing, timeouts, response bounds and [site-managed API key handling](https://ibm-maximo-dev.github.io/maximo-restapi-documentation/authentication/apikey/). No network sender or credentials are included. The caller is responsible for requiring the reviewed broker on any such route.

Wrap that sender with `ReviewedGateway` using a pinned Ed25519 public key, site audience, trusted clock, persistent SQLite receipt store and an independent approval service. The broker checks the request shape and a signature over `grant_bytes(audience, request, expiry)` with at most 300 seconds remaining. It consumes the grant before dispatch. Replay and modification tests run against the disconnected service.

Validate asset mappings, field lengths, mandatory attributes, resource IDs, rowstamp handling, concurrent writers, permissions, history visibility, duplicate retention, workflow decisions and evidence retrieval with the site team. Start with read-only comparisons. Require a reviewed failure exercise and human reconciliation procedure before any test write. Physical testing additionally requires authenticated devices, calibrated sensors, synchronized clocks, site-specific limits and a separately authorized safety plan.

## Evaluate private holdout telemetry

Run the local scorer separately from the demonstration in a directory with access to a de-identified CSV.

```sh
python -B -m enterprise.maintenance_replay ../private.csv
```

The Python entry point is `enterprise.maintenance_replay.evaluate(Path("../private.csv"))`. It prints or returns aggregate metrics, file and model digests. It never trains, recalibrates, contacts a service, creates work orders or writes a copy of the input. Keep the results local if the counts or file digest are sensitive.

Use this exact UTF-8 header and column order. The two rows below are synthetic format examples.

```csv
asset_id,tick_s,load,ambient_c,vibration_mm_s,temp_c,label
A7324,0,0.65,21,1.52,33.15,healthy
A7324,10,0.65,21,2.23,37.2,fault
```

- Replace each equipment ID with a random alias consisting of A and 4–8 digits. Exclude dates, location, names, free text, operator IDs and source identifiers. The format check cannot establish anonymity.
- Supply increasing relative whole seconds per asset, 0–9,999,999,999. Use load fraction 0.1–1, ambient 0–45 °C, RMS vibration 0–100 mm/s and bearing temperature −20–150 °C. Use plain decimal numbers. Supply both `healthy` and `fault` labels from a reference independent of the detector.
- Use a regular file up to 4 MiB with at most 50,000 data rows. A repeated asset and tick, extra column, malformed value or missing class rejects the batch.
- Select a separate evaluation period or assets before running. Preserve the original sample distribution. Confirm compatible units, sensor bandwidth and measurement windows. The scorer cannot check selection bias, label quality, overlap with earlier evaluation data or equipment compatibility.

The raw vibration comparator and the load-conditioned classifier retain the synthetic calibration thresholds. The workflow column uses the separate score threshold of 4. Metrics count individual rows. Review false alarms, missed faults, precision, recall, the number of samples outside the training load or ambient ranges and the uncertainty intervals. Wilson intervals assume independent observations. Overlapping windows can give misleadingly narrow bounds. The observed 1% check is descriptive, particularly with fewer than 100 healthy examples. It grants no deployment authority. Tests generate temporary fixtures and verify the frozen coefficients and cutoffs against the reference simulation.

### Offline response to the alarm budget miss

The original comparison stays in the evidence. A separate candidate uses the same residual model with a more conservative threshold. The target for calibration is half of the 1% alarm budget. The candidate used the 4,975th ordered healthy score out of 5,000 fresh samples, seed 27001. Scores above 2.81963 signal a fault. On new healthy and faulty sets of 5,000 each (80001 and 80002), there were 35 false alarms and 50 misses. Recall was 99.0% and the false-alarm rate was 0.70%. The upper 95% Wilson bound for false alarms was 0.972% and the lower bound for recall was 98.68%, passing the local candidate gates of 1% maximum and 95% minimum respectively.

See `candidate.json`. Development followed the first experiment. These are independent noise draws from the same simulator and share its limitations. The candidate has no authority to change the work-order gate, issue a ticket, train from a user's data or update a live model. Keep the original procedure and seek an independently reviewed field holdout.
