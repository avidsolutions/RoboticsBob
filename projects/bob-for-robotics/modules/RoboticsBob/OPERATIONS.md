# Run RoboticsBob for a year

| When | Engineering work | Record and acceptance |
|---|---|---|
| First session | Choose a goal, tier and local fixture. A beginner gets one working example; an expert can bring a manifest, CAD revision, bag or hardware inventory. | Record expected and observed output plus the next required connection. |
| First bench session | Resolve exact board, firmware, bus, power arrangement, calibration, controller and ROS/simulator compatibility. Ask the operator for the bench operating envelope. | Pin part and SDK versions. Record local, simulated and physical checks separately. |
| Every run | Match the bench revision and check the age of the observations needed for this operation. | Retain immutable traces with acquisition time, frame, units, calibration and input hash. A sensor heartbeat, a week-old recording and an inventory lookup have different age requirements. |
| Weekly | Inspect upstream official reference and release changes, endpoint/auth migrations, known deprecations, retention, pricing and license changes. | Record the upstream link, observation date, affected version and changed behavior. A successful HTTP read only proves reachability. Exercise an affected fixture before proposing a pin change. |
| Monthly | Replay a sample of previous runs. Inspect data completeness, schema changes, missing channels, expired provider artifacts, model or dataset revisions and cost trends. | Store a new derived dataset and compare counts, timestamps, units and calibration links. Preserve raw records. |
| Quarterly and after replacement | Test restoring the local catalog and evidence. Review access scopes, firmware/controller compatibility, calibration and data retention with the lab owner. | Re-run the affected smoke checks. Qualify a substitute part or hardware revision independently. |
| Annual handoff | Restore a clean workstation from the recorded environment and replay a benchmark. Inventory retired devices, revoked access, unresolved incidents and active ownership. | A second engineer reproduces an identified result using its exact files and reports remaining variance. |

## Record and resume

Keep the SQLite database and raw artifacts in a private directory outside Git. In this example create a local receipt using the demo, then record the *fixture* scope. Change the context string when hardware, firmware, data source or calibration changes. Reuse the same context for comparisons on the same configuration.

```sh
mkdir -p "$HOME/robotics-lab"
python3 setup_workspace.py --db "$HOME/robotics-lab/evidence.db" --context workshop-r1 start beginner workshop
python3 setup_workspace.py --db "$HOME/robotics-lab/evidence.db" --context workshop-r1 resume
python3 robotics.py demo > "$HOME/robotics-lab/demo.json"
python3 robotics.py record sqlite --db "$HOME/robotics-lab/evidence.db" --context workshop-r1 --scope fixture --version demo-v1 --evidence "$HOME/robotics-lab/demo.json" --ttl-hours 168
python3 robotics.py status --db "$HOME/robotics-lab/evidence.db" --context workshop-r1
```

Set the lifetime from the use case. For imported observations pass the original timezone-qualified timestamp via `--observed`. A fleet heartbeat uses the site's seconds-scale budget; parts stock or pricing is checked again at ordering time; calibration follows instrument and site requirements and expires on remount or configuration changes. The journal reports expired, missing or changed evidence. Supply new evidence after rerunning the relevant check. It never refreshes a measurement from the current wall clock alone.

## Maintain the integration directory

`integrations/catalog.json` is canonical. Each entry needs an ID, family, interface type, access prerequisite, official reference, evidence level, one useful first check and a family skill. Add new vendor-specific interfaces when the actual inventory calls for them. Record source checks and compatibility in dated maintenance changes. Prefer a pinned release over a rolling example. A reference change, compatible fixture result, successful live read and physical qualification are independently dated. Preserve installed pins until an upgrade is justified, tested and reversible.

The weekly upstream review can run without lab access. A private lab's credentials, recordings, physical calibration and device state stay local. Data refresh for a selected cloud source uses that account's permitted read operation, provider retention, pagination and source timestamps. Reconcile overlapping windows by stable record ID and version. Preserve deletions or corrections as new events. If a read stops partway, record the last complete cursor and resume there. Never silently replace missing data with the last reading.

## Quarterly reference coverage

Keep a rolling 13-week review window. Count a row as covered when it contains a substantive capability or compatibility observation and its source. Initial inventory dates alone do not establish coverage. At each weekly review, divide outstanding entries by the number of review weeks left and round up for the minimum cohort. Take the oldest substantive checks first, using catalog order to break ties. Add urgent changed providers separately. Keep unreachable URLs and the last qualified date, and track alternate-source evidence explicitly. Public documentation does not renew an owner's machine, entitlement or calibration evidence.
