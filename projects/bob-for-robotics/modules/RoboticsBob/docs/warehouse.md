# Warehouse dispatch and shipment evidence

Run a simulated eight-hour shift and a separate 20-pair comparison from the source root with the project Python environment active. Choose a fresh directory outside the source tree.

```sh
python -B -m enterprise warehouse ../warehouse-shift --seed 42 --benchmark
python -B -m unittest enterprise_tests.test_warehouse
```

Open `../warehouse-shift/warehouse/replay.html` locally. Switch policies at the same time, select an AMR, pause, scrub or jump to one of the 12 disruptions. The display uses captured states after each 10-second step. The time beside a disruption marks its onset. For package exceptions it marks order release, and the defect is observed later at the shelf or station.

## How one order moves

1. The local warehouse management system (WMS) releases an order with a serialized unit, SKU, rack, payload and carrier cutoff. Only released tickets are eligible. The 1,000 orders include 60 express tickets and 36 existing tickets whose deadline moves earlier.
2. Dispatch reserves one available, connected robot and one order. Twenty light AMRs accept up to 12 kg. Ten heavy AMRs accept up to 25 kg. The simulated fleet adapter also publishes capabilities, state and battery through the shared discovery interface.
3. The AMR follows directed aisles to a rack. A physical fixture models the serial, shelf, SKU and package seal separately from the mutable ticket. A mismatched location pauses the ticket for a simulated cycle count. A successful pick debits shelf stock once and transfers custody to the assigned AMR.
4. A seven-step dock dwell records physical delivery. The receipt is eligible two steps later. The packing check matches serial, SKU, seal and carrier against the ticket. The simulated WMS credits the order once. A failed check cannot close it. WMS unavailability queues retries every 60 seconds.
5. The closing check accounts for each item on the shelf, held in transit, at packing or confirmed. Unverified cases remain visible. The intentionally damaged unit is quarantined for human review and receives no shipping credit.

### Operational constraints

Five zones share 25 inventory bays, five chargers and five combined conveyor and packing stations. Each flat-grid step traverses at most one 10 m edge in 10 seconds. Starting and destination cells stay reserved throughout the step. Duplicate occupancy, lane reversal, jumps and edge swaps abort the run. The same traffic arbiter gives the longest-blocked robot first choice, breaks ties by ID and permits a free detour after 12 blocked steps. Dock outages suspend processing. Charging is exclusive. Dispatch requires 330 Wh and the shift stops below 35 Wh.

Link loss freezes the disconnected cell. The scheduler can release unpicked work. A loaded unit remains with its carrier. Connectivity checks, cycle counts, rescan review and quarantine incur modeled operator time. The remaining incidents include a conveyor stop, a packing outage, a charger outage, a slow eastbound aisle, an express wave, a revised carrier deadline, a duplicate confirmation and a WMS interruption.

The model uses point occupancy, nominal drive and standby energy, fixed service times and injected sensor or communication faults. It omits braking dynamics, body sweep, pedestrian tracking, battery thermals, radio propagation and real equipment timing. It cannot establish physical clearance or stop a machine.

## How the two schedulers differ

| Decision | Fixed nearest available | Adaptive |
|---|---|---|
| Queue | Oldest feasible release, then order ID | Prioritize interrupted work, urgency, cutoff and age. Score up to 22 feasible orders for travel, expected shelf queue and deadline position |
| Robot | Nearest eligible AMR by directed path length | Add a cost for using a heavy AMR on a light job |
| Packing | Fixed dock for the inventory zone, wait through outages | Choose an open station by distance and outstanding loads. Reassign if the station closes |
| Routing | Shortest nominal directed path | Reweight the congested aisle for its observed slowdown |
| Battery | Charge below the dispatch threshold | Also use spare chargers in quiet periods. Revoke unavailable charger reservations |

Both schedulers use deterministic rules. No online retraining occurs. Neither sees future releases through its ready queue. Every pair uses one immutable demand tape, the same incident schedule, initial batteries, vehicle limits and cost rates. The result includes the tape digest. The runner does not drop unfavorable pairs.

## Read the evidence

| File in the run | Interpretation |
|---|---|
| `warehouse/workload.json` | Shared orders and incident tape. Times are 10-second ticks. A grid ID equals 32 times row plus column |
| `warehouse/orders.csv` and `warehouse/baseline_orders.csv` | All 1,000 orders per arm, individual clocks in seconds, ownership changes, current cutoff, receipt attempts and status |
| `warehouse/fleet.csv` and `warehouse/baseline_fleet.csv` | Energy, minimum battery, travel and queue records for all 30 AMRs |
| `warehouse/events.json` and `warehouse/baseline_events.json` | Intervention, exception, recovery and verification events |
| `warehouse/summary.json` | Both shifts, illustrative rates, acceptance flags and adaptive minus fixed deltas |
| `benchmark/paired.csv`, `benchmark/shifts.json`, `benchmark/summary.json` | Per-pair measures and guardrails, complete shift counters, means and counts of increases, ties and decreases |

Verified throughput divides confirmations by eight hours. Utilization divides seconds spent on assigned work, including waits, by connected fleet seconds. Downtime in the common KPI record counts offline robot time. Repair durations are separate. Mean recovery averages resolved incidents, including equipment restoration, location correction and scan recovery. It excludes the unresolved damage hold. The stock resolution clock continues until confirmation.

Late orders count confirmations after cutoff. Missed cutoffs include all remaining unverified orders as well. Both use 1,000 released tickets as denominator. The nearest-rank 95th percentile wait measures time to first dispatch. Unassigned tickets contribute observed wait through shift end, so their eventual waits can be longer. Cost includes fleet hours, energy and human review plus illustrative charges of $7.50 per late verification and $15 per unverified order. Operating cost excludes those charges. Total cost is divided separately by physical deliveries and WMS confirmations.

Guardrails reject a gain associated with more modeled labor, damage, unresolved stock, or inventory variance. Missing duplicate, damage or stock evidence also prevents acceptance. A stock imbalance or illegal traffic step stops the simulation. Labor and damage largely follow the fault fixtures. These checks cannot estimate human effort or damage rates at a customer site.

### Measured example

The CLI offsets the benchmark seed by 1,000. For seed 42 the 20 paired demand sets span 1042 through 1061, separate from scheduling development seeds 42 through 61. All used the same warehouse and disturbance timing. Means are per shift.

| Measure | Fixed | Adaptive |
|---|---:|---:|
| Late confirmations per 1,000 | 118.85 | 24.80 |
| Late or unverified per 1,000 | 120.65 | 26.05 |
| 95th percentile dispatch wait, seconds | 2,302.5 | 1,921.0 |
| Confirmed orders per hour | 124.775 | 124.844 |
| Utilization | 78.51% | 67.19% |
| Mean recovery, seconds | 1,210 | 1,221.25 |
| Operating cost before penalties | $793.43 | $793.32 |
| Cost per WMS confirmation with penalties | $1.715 | $0.999 |

Both arms recorded 450 seconds of modeled operator labor, one damaged package and zero missing units in every pair. The assumed penalties explain almost all of the cost difference. Adaptive dispatch used more energy in two pairs and recovered more slowly in three. Treat this as a regression exercise on synthetic inputs. A site evaluation would need measured arrival patterns, travel and queue times, battery traces, actual exception labor, station failures, missing-item checks and audited costs.
