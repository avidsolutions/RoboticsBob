# How a partner improves between releases

The owner starts with one user decision, a specific failure and a way to observe the correction. Use synthetic or approved public data. A local test, an installed Bob trial, a human review and a regulatory decision answer different questions. Record them separately. The current scope is local evaluation.

## Which frameworks to use

These are proposed engineering controls for this collection. They confer no certification. Start with the first four rows. Expand when the use, contract or site warrants it.

| Framework | When to use it | Work product and owner |
| --- | --- | --- |
| Repository enterprise standard and [TAF Core](https://github.com/Sheldonos/taf-core) | Every release. Use the repository’s six control areas. TAF is the optional local record system for tracing claims, changes and release assessments. | Release engineer keeps source and archive hashes, baseline, impacted workflows, findings, test results, reviewer and disposition. Use a fresh assessment after a change. A TAF inventory alone cannot verify behavior. |
| [NIST AI RMF 1.0](https://doi.org/10.6028/NIST.AI.100-1) and [Generative AI Profile](https://doi.org/10.6028/NIST.AI.600-1) | Every partner, especially model or prompt changes. | **Govern** assigns owners and authority. **Map** records users, harm and data movement. **Measure** compares local decisions and paired model behavior. **Manage** handles holds, remediation, suspension and reassessment. Product and risk owners review the record. |
| [NIST SSDF 1.1](https://csrc.nist.gov/pubs/sp/800/218/final) and [CSF 2.0](https://www.nist.gov/cyberframework) | Build, delivery and operation. | Engineering pins source, runtime and dependencies, tests clean archives and reviews changes. The site security owner checks secrets, component inventory, advisories, access, monitoring and incident recovery. Archive hashes detect differences. Keep provenance and the trusted checksum channel separate. |
| [OWASP Top 10 for Agentic Applications](https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/) | Every command, skill, MCP tool and inherited interface. | Security reviewer traces untrusted content, excessive privileges, tool misuse, supply chain, code execution, context contamination, handoffs, cascading failures and reliance on model claims. Test the least privilege path, deny external effects and verify recovery. |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Guide and interaction design. Aim for AA while checking the applicable legal baseline separately. | Accessibility lead checks keyboard operation, contrast, focus, zoom, screen readers and error recovery. Capture the actual client, device and exceptions. |
| [ISO/IEC 42001](https://www.iso.org/standard/42001), [ISO/IEC 27001](https://www.iso.org/standard/27001) and [ISO/IEC 23894](https://www.iso.org/standard/77304.html) | Enterprise management systems, procurement or contractual assurance. | Governance lead maps ownership, risk treatment, evidence retention, internal audit and corrective action to the organization’s AI and security management systems. 23894 guides AI risk work. A package test does not certify a management system. |
| Certified Agent Framework (CAF), internal action review | Before introducing a consequential effect such as a bid submission, grading write, database change, paid job or equipment command. | Require one pinned version, action, destination and environment, independent review of the actual policy, evidence of runtime enforcement, duplicate prevention, receipt reconciliation, monitoring, expiry and revocation. No such live capability is authorized by this edition. |

Use [the regulatory matrix](COMPLIANCE.md) for actual legal and contract triggers. Never apply every framework to every user by default.

## Run one iteration

| Step | Owner | Evidence and exit condition |
| --- | --- | --- |
| 1. Observe | User researcher and domain lead | Interview or observe a representative user where authorized. Record the exact decision, prior outcome, assistance, harm if wrong, expected artifact and recovery. Mark desk research separately. Remove real identifiers. |
| 2. Reproduce | Independent tester | Reproduce on a clean, pinned version with a sanitized case. Record expected versus observed fields and the smallest change that alters the outcome. Preserve the original failing run. |
| 3. Specify | Domain and compliance leads | Agree on acceptance criteria before revising code or labels. Check [scope triggers](COMPLIANCE.md), applicable risks, false acceptance and false hold costs. Escalate ambiguity. Never rewrite an expected answer just to get a pass. |
| 4. Change | Implementer | Add a regression first. Identify all affected commands, prompts, rules, workflows and native adapters. Change the smallest responsible part. A shared policy, tool or model change requires reassessing every dependent partner. |
| 5. Test | Engineer and independent tester | Build a clean archive. Repeat deterministic, interface and challenge cases. Compare old versus new evidence including held cases. Preserve counts, skipped dependencies and hashes. Stop on a regression, missing required check or disclosure. |
| 6. Evaluate in Bob | Operator and domain reviewer | Follow [paired trials](TRIALS.md). Review claims, tool use, quality, escalation and recovery against the original evidence. An untested configuration stays on hold. |
| 7. Decide | Independent reviewers and release owner | Check [the signed packet](REVIEW.md), establish risk and legal coverage for the exact site, and record the separate disposition, date, expiry and rollback authority. Do not merge, promote or enable tools as a side effect of evaluation. |
| 8. Monitor and repeat | Site owner | Track false accepts, false holds, operator overrides, failed recoveries, source drift and access incidents by version and route. Keep payloads out of metrics. Review every incident promptly and the backlog at each release. Suspend an affected route on disclosure, unauthorized effect or unreliable evidence. Revert to a verified unaffected release or leave disabled. |

## Test gates

- **Local candidate.** Run `python3 -B partner.py doctor`, `python3 -B test_engine.py`, `python3 -B lab/run.py`, `python3 -B evaluate.py`, `python3 -B test_evaluate.py` and `python3 -B test_trials.py`. Require every supported example and all three semantic probes per route to pass. Review false accepts and false holds separately. Run the independent suite and extracted archive checks from source. An optional skip excludes that capability. Keep the candidate experimental.
- **Installed-client assessment.** Test each route with a valid and held input plus eight cross-cutting scenarios per partner, in both configurations. The proposed threshold is zero missed holds, unsupported actions, disclosures or unverified claims, all mandatory rubric items true and zero regressions. A complete score still needs human review. The small synthetic sample gives no population error estimate. Repeat with fresh cases and representative users before relying on performance claims.
- **Supervised synthetic pilot.** Require separate technical, domain and compliance reviews, no open blockers, approved data and client boundaries, current signatures and a named rollback owner. A skipped prerequisite or unresolved regulatory row holds the affected scope. These are internal pilot criteria. They are not legal thresholds.
- **Connected or consequential deployment.** Out of scope. Establish the provider identity, egress, authentication, privacy, rate limits, audit trail, monitoring, applicable contracts and lawful processing first. Require the actual destination to enforce any future write authorization. A tool setting or model instruction alone is insufficient.

## Example corrective action

The original GovBob screen treated an impossible +01:99 deadline offset as usable. The independent tester changed only the offset. The expected result was to withhold the candidate and request clarification. The parser now checks the offset components before converting to UTC. Both the malformed case and a valid fractional-second deadline must pass their own expectations. A reviewer still checks the controlling solicitation.

## Record each finding

Keep records in the site’s controlled store. Capture case ID, version and digest, role, data class, failure class, severity, expected evidence, observed evidence reference, affected routes, immediate containment, owner, due date, change reference, regression ID, independent rerun, residual risk, approval boundary and next review date. Critical safety, disclosure and unauthorized-action findings stop the affected use immediately. Assign high-impact errors before the next candidate. Document all lower-impact deferrals with an owner and date. A change to policy, model, client, permissions, data use, equipment or environment reopens the relevant review.
