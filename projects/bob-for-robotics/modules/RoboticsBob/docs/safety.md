# Trust, release and physical boundaries

**No powered robot or fabrication equipment was connected. This package grants no authority for physical motion.** A site-qualified team must assess the actual application, hardware, hazards and protective measures. The [OSHA robot systems overview](https://www.osha.gov/otm/section-4-safety-hazards/chapter-4) provides background for that review. Local requirements and actual manufacturer documentation must be established separately. No compliance or safety certification is claimed.

## Separation of environments

| Environment | Permitted by this software | Evidence required to progress |
|---|---|---|
| Development | Fixed local source builds, synthetic tests, documentation | Source inventory, dependency lock, compiler identity and recorded test ledger |
| Simulation | Bounded local MuJoCo jobs and separate mock controller assets | Model and input digests, motion limits, contact tests, failed-case evidence, replay |
| Hardware in the loop | No physical connection in this release. Offline verifier reads inert, signed exports | Site isolation and separate hardware validation with actuators disabled under a qualified procedure |
| Physical operation | No transport, write, enable, reset, motor, firmware flash or approval endpoint | Independent controller, risk assessment, documented safeguards, authorization and observed acceptance outside the platform |

[The physical checklist](../rb/controls_assets/ACCEPTANCE.md) records power isolation, calibrated instruments, emergency stopping, interlocks, speed and travel limits, secure load retention, prevention of unexpected restart, failure recovery and operator sign-off. A qualified reviewer must independently verify those functions. Software stop tests in MuJoCo and a mirrored contact on the diagnostic board cannot implement or validate protective functions. Never infer readiness from clearance in a rigid-body model.

## Security model

- The mode is guidance. Isolate terminals, dependencies and native parsers in a trusted workspace with no sensitive data, credentials or actuator network. Terminal permissions exceed file edit restrictions. Keep MCP automatic consent empty. Restrict commands at the host. Do not treat model refusal as isolation.
- The engineering MCP surface accepts only structured read-only calls. The project runner uses fixed operations. It never runs a user formula, downloaded graph, externally supplied script or tool named in the prompt. Treat user records and upstream instructions as untrusted. Work only with reviewed exports. The package does not provide a general hostile-file sandbox.
- Python imports, the system C++ compiler, native libraries, optional approved toolchain paths and their installed configuration are trusted code. Keep them administrator-controlled. Never give end users write access to executable paths in a shared deployment.
- Tripo and Onshape retain separate read-only client probes. They are never invoked by this build. Use scoped credentials through approved secret injection only. Never place tokens, private keys, live traces, access profiles or identifiable records in the package, agent input or CI. Access to the review key store belongs outside the application.
- Local manifests check consistency, not authorship. A user with write access could rewrite a project and its hashes. Keep accepted digests independently, use a protected evidence store and verify signed receipts. Logs contain stages, status and UTC time. They are local records, not tamper-proof audit infrastructure.

## Review roles

Run `python -B -m rb.review PROJECT` on a fully measured revision to obtain an expiring review request. Three external key holders are required for this optional report check. The keys represent a simulation engineer, safety reviewer and operator. The local engineer may run a simulation without those signatures. This role check covers the report alone.

Site administrators maintain a trusted JSON map from `simulation_engineer`, `safety_reviewer` and `operator` to distinct raw Ed25519 public keys in hexadecimal. Each external signer signs the exact bytes returned by `rb.review.message(request, role)`. Keep private keys outside the workspace. Return the unchanged request in a JSON object alongside `signatures`, a role-to-hex-signature map. Use `python -B -m rb.review PROJECT --trust SITE_KEYS --review RECEIPT`. Unknown roles, reused keys, stale requests, wrong project identity, modified scope and invalid signatures are rejected. The trust map must be provisioned and pinned independently. A self-selected key file proves no authority. This check always returns physical authority false.

The separate original [pilot review](../REVIEW.md) requires technical, domain and compliance evidence and paired trials. Neither receipt enables hardware. Gateway observation keys use a separate scope and packet format described in [controls](controls.md). Losing state, disagreement between physical and simulated sensors or a changed configuration requires a new investigation. No autonomous restart or redeployment is implemented.
