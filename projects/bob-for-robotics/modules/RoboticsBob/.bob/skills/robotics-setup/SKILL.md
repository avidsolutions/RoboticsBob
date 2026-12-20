---
name: robotics-setup
description: "Review offline prerequisites using only synthetic or de-identified local simulation exports."
---

# Review offline prerequisites

1. Run only the local example diagnostics with python3 -B partner.py doctor. Identify missing export fields and confirm the simulation identifier before reviewing an observation.
2. Follow the [workflow](../../../workflows/reconcile.md) for the specified input alone. Only for an explicitly requested demonstration, consult the [local field guide](../../../GUIDE.md) and try the synthetic pair with `python3 -B partner.py reconcile examples/reconcile.json` and `python3 -B partner.py reconcile examples/reconcile-hold.json`.
3. Report the actual result, export revision, uncertainty and the evidence needed to clear a hold. If no local route fits, document the gap for the reviewer.

Use offline evidence only. Never contact a provider, retrieve an external reference, open a controller, execute generated instructions, move hardware or infer safety clearance. Native integration manuals document separate capabilities and grant no authority.

For native setup, consult the [operator guide](OPERATOR.md) for interface selection and evidence requirements. Keep software availability, simulator results and site qualification separate. Provider access and hardware operations remain outside the assistant.
