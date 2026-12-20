# Independent review for a supervised synthetic pilot

The local lab stays available without signatures. This extra check applies to a proposed supervised synthetic pilot. It verifies signed evidence against a site-controlled roster. It never issues a certificate, connects a provider, enables a device or grants production access.

## Who decides

The change author fixes findings and supplies a candidate. Three different people independent of that author inspect the same immutable package. The site release owner checks identities, conflicts, authority, the trusted date and the applicable roster outside this tool. No AI reviewer can fulfill a human role.

| Reviewer | File | Minimum evidence |
| --- | --- | --- |
| Technical | technical.md | Source revision, ZIP hash, test run, independent counterexample, permission checks, supply chain review, unresolved dependencies, restore rehearsal and limitations |
| Domain | domain.md | Reviewed role and decision, independently replayed evidence, novel edge case, model comparison, conflicts, false accepts and recovery. This person also grades the model trials. |
| Compliance | compliance.md | For every row in [the matrix](COMPLIANCE.md), identify jurisdiction, rule version, applicability, exclusion rationale or controls, owner, evidence reference and next review. Escalate unresolved legal questions to qualified counsel. |

## Prepare a review packet

Use a clean extraction verified against the trusted ZIP digest. Keep the operator-controlled registry and evidence packet in **separate locations outside the package**. Use Python 3.12 and OpenSSH with [SSH signing and verification](https://man.openbsd.org/ssh-keygen.1). Use case-specific aliases and redacted evidence. The three signed roles and the author must use distinct, lowercase identifiers. The domain reviewer's alias must match the trial reviewer. Choose 2–40 lowercase letters, digits, underscores or hyphens beginning with a letter or digit for this alias.

1. Complete [the paired trials](TRIALS.md) on the same release. Leave approved profile JSON and redacted observation notes in reports/. Put a copy of the scored plan in the packet as trials.json. Run the local tests and save the reviewed conclusions in the three Markdown files above. Each reviewer supplies a distinct UTF-8 note with at least 40 characters after whitespace normalization. Check the substance and evidence independently. Length alone cannot establish quality.
2. From the clean scoring folder, run `python3 -B review.py template > ../packet/decision.json` with a new packet folder. Preserve the subject. Enter the site, author and rollback_owner aliases, reviewed_on and expires_on as YYYY-MM-DD dates. The expiry date is exclusive. Select baseline or challenger for pilot_profile. The signed trials.json digest binds both configurations. Identify the selected deployment revision and settings in the domain notes. Any change requires fresh evidence. Fill every control with COVERED or EXCLUDED, a specific reason and an owner alias. The first ten fields correspond in order to the screening topics in COMPLIANCE.md. For sector, address the project’s DOMAIN.md. Record the scope, primary sources, obligations, controls, exceptions, reviewer and next review date in compliance.md. Leave an unresolved decision on hold. Record the actual number of open blockers.
3. Compute the SHA-256 of each of the four evidence files, for example `shasum -a 256 ../packet/trials.json`. Enter the lowercase values by filename. Each reviewer checks the final material, records their own id and decision, and signs only if they accept. Only ACCEPT passes. Freeze the final JSON bytes before signing.
4. Each reviewer uses their own trusted signing environment. For example the domain reviewer runs `ssh-keygen -Y sign -n bob-partner-review-v1 -f /path/to/signing_key decision.json` on their copy and supplies the resulting signature as domain.sig. Collect technical.sig, domain.sig and compliance.sig alongside decision.json. Never copy a private key into a workspace or packet.

## Verify outside the author’s control

The site authority provisions a separate read-only registry with the following JSON layout. Replace all illustrative strings with independently verified values. Pin the exact subject from the trusted distribution. Register Ed25519 public keys as two space-separated fields without a comment. Remove expired or revoked keys. The registry must come from the authority through a trusted channel. Accepting a registry from the applicant defeats the identity check.

```json
{
  "site": "site-alias",
  "author": "author-alias",
  "valid_until": "YYYY-MM-DD",
  "subject": {
    "partner": "govbob",
    "version": "2.0.0",
    "inventory_sha256": "approved SHA-256 of the project's SHA256SUMS file",
    "scope": "supervised-synthetic-pilot"
  },
  "reviewers": {
    "technical": {"id":"technical-alias","key":"ssh-ed25519 PUBLICKEY"},
    "domain": {"id":"domain-alias","key":"ssh-ed25519 PUBLICKEY"},
    "compliance": {"id":"compliance-alias","key":"ssh-ed25519 PUBLICKEY"}
  }
}
```

The release owner verifies the ZIP, runtime, trusted registry, verifier, site clock and evidence independently before running `python3 -B review.py check ../packet --trust /trusted/location/registry.json`. No registry ships with this project. The command checks the installed inventory, reviewed scope, authority assignments, expiry, evidence digests and all three signatures. It reruns the semantic evaluator and trial scorer. It allows local Markdown and JSON notes under reports/ because the trial scorer verifies the referenced evidence there. Do not add other files to the clean copy.

**HOLD (2)** means a required check failed. Preserve earlier records and create a new round after remediation. **EVIDENCE_VERIFIED (0)** means this evidence packet passed local checks. Approval remains a separate decision of the release owner. The checker cannot verify a person's legal competence, truth of the notes, trust in a caller-supplied registry or device clock, or enforce authorization at an external destination.
