# Review, integration and operations

Use a verified distribution in a private workspace. Keep records and credentials separate from the assistant, source tree and report. This release is single-user software. File permissions and externally provisioned identities form the local trust boundary. There is no central identity provider, real-time control connection, managed secrets service or production event broker.

## Approval boundaries

The planning layer consumes a constrained record. Only authorized roles can request, approve, repair, verify and close in the maintenance simulator. The fixed roster is synthetic. A caller cannot turn a role string in a sensor reading into authorization. The [Maximo transport profile](maintenance.md) uses a separate signed request grant. The optional gateway requires site-controlled code to inject the actual transport and replay store. It has no built-in credentials or configured remote route.

For an independent review of an already generated simulation, provide two offline Ed25519 signatures. Stage trusted public keys from a separate administrative channel. A trust file beside an untrusted report is insufficient. The verifier checks role, distinct identities and keys, nonces, order, current time, maximum one-hour lifetime, scope and exact manifest revision.

```sh
python -B -m enterprise review ../flight --trust ../approved/identities.json --receipt ../approved/review.json --revision DIGEST
```

- Trust is an array of objects with `name`, `role` (verifier or approver) and `public_hex` (lowercase Ed25519 raw public key hex).
- The receipt object has exactly `verify` and `approve`. Each contains `claim` and `signature` (hex). Sign the bytes `RoboticsBob/enterprise/review/v1` followed by a zero byte and `rb.common.canonical(claim)` using a separately controlled signing service.
- The claim has `actor`, `action` matching its receipt key, `scope` equal to `simulation-report`, `revision`, integer UTC epoch seconds `issued` and `expires`, and `nonce`. See [executable fixture tests](../enterprise_tests/test_foundations.py). No signing keys are shipped.
- Verification is read-only and repeatable during the interval. Store the receipt fingerprint and enforce revocation, time synchronization and one-use consumption in an authoritative site service before any regulated action. This command grants no authority to create an order, operate machinery or authorize release.

## Read-only tool for watsonx Orchestrate evaluation

The [OpenAPI 3 contract](../enterprise/orchestrate.openapi.json) describes three fixed GET operations for summarized maintenance, warehouse and assembly results. Each returns the digest, simulation flag, counts, costs and open issues. It accepts no file path, query, callback or command. The [IBM ADK tool and connection concepts](https://developer.watson-orchestrate.ibm.com/getting_started/concepts) describe using individual operations as tools and handling credentials separately. The tenant import, routing, credentials, permissions and tool invocation remain untested.

```sh
python -B tools/check_review.py ../flight --revision DIGEST
python -B -m enterprise serve ../flight --revision DIGEST --token-file ../private/review-token
```

The first command runs 12 HTTP checks using a local socket pair, without listening. The optional second starts a single-user loopback listener on 127.0.0.1 port 8765. Provision a random token of at least 32 bytes encoded as URL-safe characters in a separate owner-only 0400 or 0600 regular file with one link. Send a single Authorization bearer header. Do not put the token in a command line, URI, repository, event or log. Stop with Ctrl-C and rotate the token on any suspected exposure. The server reads a pinned snapshot once. Stop and restart with a new reviewed digest for each release.

Keep the HTTP listener private. A cloud tenant cannot reach this loopback address. An approved integration needs a separate authenticated TLS gateway, network allowlists, a tenant-specific Connection, scoped client identities, throttling, short-lived credentials, retention limits and auditing before any tenant experiment. The local demo and CI never start that server. The [OpenShift template](openshift.md) disables network access and does not host this API.

## Event and data controls

The producer emits one structured [CloudEvents 1.0](https://github.com/cloudevents/spec/blob/v1.0.2/cloudevents/spec.md) record per NDJSON line. A batch digest namespaces stable source and sequence identifiers. The local journal links canonical event bytes, previous digest and ordered destinations. A transaction appends event and outbox together. A receiver stores a receipt per sink and event ID. A lost acknowledgment is retried after closing and reopening the database. A conflicting replay fails. No external message bus, exactly-once field effect or independent receiver has been certified.

- Use only de-identified fixtures and locally authorized exports. Keys and common credential strings are screened recursively. This filter cannot detect all secrets or personal data. Review inputs and minimize raw values. Do not ingest customer, patient or badge data. No external analytics is enabled.
- Restrict access to generated directories. These may contain sensor and labor details, model files, teaching records and SQLite data. Use site encryption, retention and destruction schedules for all copies, browser downloads, backups and archive exports. The software has no automatic purge or database encryption.
- Reports are plain files. Local digests detect accidental change. A writer can replace an unsigned manifest. Pin its hash out of band and use independent review. Verify a trusted archive before opening HTML or running code. Keep files immutable during checks. Verification compares hashes and replays receipts without opening a supplied SQLite database.
- Never restore an untrusted journal into a service. For a trusted interrupted receiver use `Journal.inspect(head)` with a separately retained tip, investigate pending rows, then replay the same IDs. Preserve evidence of uncertain writes. Reconcile with the system of record before retry. The simulator does not resume half-completed physical work or maintenance incidents.

## Monitoring and incident response

Inspect `report.json`, `metrics.prom`, `events.ndjson`, `erp-preview.json` and native logs together. Text metrics are end-of-run snapshots. Configure an approved collector outside this package for continuous observation. Alert on missing readback, duplicate IDs, stale calibration, a safety hold, a role conflict, inventory variance, negative regression or a failed signature. Escalate an unexplained intervention or cost increase to the named process owner.

1. Suspend new proposals and preserve the latest trusted revision, incident times, evidence and receiver receipts. Use site-owned independent protective procedures for any equipment hazard.
2. Separate a lost acknowledgment from a failed action. Reconcile a matching asset, order, lot or item using independent evidence. Preserve a hold when identity is uncertain.
3. Isolate a suspected data or credential incident, revoke affected access with the site administrator and record who reviewed the event. Consult the relevant [environment review](environment-review.md).
4. Roll back the simulation candidate to its previous hash. Repeat positive, negative and held-out tests in an isolated copy. Apply independent approval to a new revision. A rollback does not undo an external transaction.
5. Require separate site change control, qualified operator authorization, guarding, independent emergency stops, safety-rated controls, motion limits, stop and restart tests, commissioning evidence and an incident exercise before considering any physical deployment. See [engineering safety](safety.md).
