# Enterprise release assessment · 3.1.0-alpha.1

**Available for offline engineering and simulation. Production, unattended operation and physical deployment are on hold.** The [registry](../registry/enterprise.json) records all eight phases, reusable capabilities, implementation references and evidence locations. The full bundle includes local results. The source ZIP can regenerate them.

## Starting implementation

Before extension, all 168 source inventory entries matched. Both saved engineering projects verified. A clean baseline rerun passed 138 tests plus 15 original evaluation checks. The [engineering assessment](readiness.md) records digital results, [the integration audit](../integrations/audit.csv) describes 76 prior tool and workflow entries, and [the lifecycle design](architecture.md) explains the existing pipeline. Its engine files remain unchanged. Earlier evidence lives separately from this release's tests.

| Starting capability | Classification and scope | Change in this release |
|---|---|---|
| Local diagnostic CLI, five ROS export analyses, MCP transports and task resolver | Implemented and tested on local inputs | Preserved all five routes, 21 original skills and 12 prior Bob commands. Added two skills and five commands. |
| Requirements, mechanical exports, parts lists, mock controls and monitor | Tested digital artifacts, partially implemented fabrication process | Prior arm and alternate geometry retained. Physical construction and calibration remain untested. |
| Contact simulation, synthetic vision, teaching, waypoint training, ONNX, staged simulation deployment, rollback and fault replay | Simulation-only with tested digital lifecycle | Reused for shifted scenes, operator lesson input, retention checks and assembly. |
| Signed capture validation and hardware discovery | Tested file interface, partially implemented field connection | Existing signed gateway comparison remains available. No trusted hardware capture or motor controller supplied. |
| Navigation, reinforcement learning and coordinated paths | Small tested simulations | Added discrete-event warehouse scheduling, traffic, charging, two payload classes and downstream verification. |
| External simulators, robotics SDKs, CAD applications and certified control | Guided or partially implemented per tool audit | [Ecosystem review](ecosystems.md) describes candidates and tests still required. |
| Enterprise repair, WMS, MES, outcome accounting and shared incident replay | Missing as an integrated workflow | Executable simulation and read-only evidence layer. Enterprise services remain outside the verified environment. |
| Authenticated IBM Bob inference and physical acceptance | Missing | 18 planned IBM Bob trials remain unscored. No physical acceptance available. |

## What qualifies this build

Use `evidence/enterprise/tests.json` in the full bundle as the authoritative per-test record. The original four suites and enterprise tests run together. Separate evidence includes local HTTP checks, OpenShift rendering, the paired shift comparison, scripted maintenance scenarios, holdout results, inventory verification and browser checks. No network tenant, cloud deployment, human study or production measurement is included.

| Capability | Measurable acceptance | Observed or outstanding |
|---|---|---|
| Maintenance | Correct category response on 100 fixed trials. No duplicate or false closures. | 40 verified, 40 intentionally held and 20 normal. Readback recovered after a lost reply. [Evidence rules](maintenance.md) |
| Sensor generalization | At most 1% false alarms under higher load | The original fixed comparison cutoff reached 1.6%. Separate offline candidate reached 0.7% with 99% recall on fresh synthetic data. No model promoted. |
| Fleet coordination | 20 pairs on identical demand tapes. Reduce mean late and missing without worse damage, missing inventory or operator time. | All 20 pairs reduced lateness. Late or unverified averaged 120.65 to 26.05 per 1,000. Recovery slowed by 11.25 seconds on average. |
| Business verification | Physical records and downstream receipts must reconcile. | Seed 42 recorded 1,000 deliveries and 999 confirmations. One damaged package held. Late penalties drive nearly all modeled savings. |
| Transfer and recovery | Improve held-out shifted targets, retain earlier tests, stop on mismatch, verify insertion and rollback. | 0 to 64 of 64 under synthetic camera shift, 64 retained plus 128 legacy poses, 3 assisted grip recoveries, 3 negative holds, 5.303 mm mechanical insertion. No electrical test or human demonstration dataset. |
| Other workflows | All 25 profiles include a primary and failover proposal and nine evidence cases. | 225 matching decisions, including 200 holds. The 22 secondary profiles are shared contract exercises. Real task execution and industry-specific integrations are missing. |
| Governance | Reject role misuse, repeated identity, stale signatures, changed evidence, receipt conflicts and invalid claims. | Synthetic identities and keyed offline tests. Live directory, trust provisioning, distributed conflict handling and independent penetration review remain external. |
| Reliability | Retry a lost receipt across restart. Reject tampered replay. Demonstrate retained skill after rollback. | Local transactions and repeatable runs. Long-duration soak, nonlocal failures, hardware interlocks and failover remain unqualified. |
| Packaging | Source archive rebuild, independent extraction, all tests without skips, regenerated workflow and digest checks. | Inspect evidence/enterprise/reproduction.json in the complete archive. Installation on additional operating systems remains unverified. |

## Dependencies and next field gates

- **Industrial pilot.** A maintenance sponsor must provide a de-identified labeled holdout, a reviewed Maximo sandbox, object structures, idempotency behavior, site mappings and authorized technician procedures. Begin with read-only comparison. Resolve the detector hold before any production decision.
- **Enterprise services.** An authenticated IBM Bob evaluation, approved watsonx Orchestrate connection, site identity provider, managed key material, event broker and ERP, WMS, MES and inventory sandboxes are absent. The local HTTP contract and Maximo test transport do not establish tenant access.
- **Deployment.** Supply pinned Linux wheels and a reviewed runtime image, validate image provenance, admission, storage, resource limits, observability and network policy on an authorized isolated cluster. The OpenShift example is only statically validated.
- **Physical scope.** A representative machine, real robot, representative parts, measured site layout, instrumentation, independent protective systems and qualified site team are required. [Safety routes](environment-review.md) use US examples only. Require site-specific risk assessment and operator approval before any commissioning. Maintain the engineering [physical evidence boundary](safety.md).
- **Research scope.** The supplied opportunity scores and company links inform prioritization. No customer endorsements or verified market returns are implied. No restricted external machine-audio dataset or third-party model is included.

## Open core and services

The [MIT license](../LICENSE) covers project-owner code under the [scope notice](../NOTICE.md). There is no feature key, mandatory hosted service or artificial restriction on the local runtime. Implementation, systems integration, managed operation, enterprise support, custom adapters and validated deployment can be sold as separate services.

For an outcome-based agreement, agree on the input population, independent system of record, time window, cost model, exceptions, dispute process and safety guardrails in advance. For maintenance, count independently verified repairs, deduct reopenings and retain unresolved evidence. For dispatch, include damaged, late and unconfirmed orders and separate penalties from measured labor and energy. For assembly, separate first pass, assisted yield and scrap. Never pay for bypassing an intervention or suppressing a hold.
