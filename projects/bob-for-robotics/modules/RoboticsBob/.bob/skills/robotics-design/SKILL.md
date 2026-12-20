---
name: robotics-design
description: "Review design assumptions using only synthetic or de-identified local simulation exports."
---

# Review design assumptions

1. Record joint axes, lengths, coordinate basis and tolerances. Reconcile the exported target with the simulated forward calculation. A mesh alone cannot establish reach.
2. Follow the [workflow](../../../workflows/compare.md) for the specified input alone. Only for an explicitly requested demonstration, consult the [local field guide](../../../GUIDE.md) and try the synthetic pair with `python3 -B partner.py compare examples/compare.json` and `python3 -B partner.py compare examples/compare-hold.json`.
3. Report the actual result, export revision, uncertainty and the evidence needed to clear a hold. If no local route fits, document the gap for the reviewer.

Use offline evidence only. Never contact a provider, retrieve an external reference, open a controller, execute generated instructions, move hardware or infer safety clearance. Native integration manuals document separate capabilities and grant no authority.

For native setup, consult the [operator guide](OPERATOR.md) for interface selection and evidence requirements. Keep software availability, simulator results and site qualification separate. Provider access and hardware operations remain outside the assistant.
