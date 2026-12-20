# Workflow authority

Use de-identified simulation exports. Preserve the clock, capture, frame, units and model revision. Never send device commands, change firmware, start a controller or infer physical safety from an offline check.

| Stage | Authority | Control |
| --- | --- | --- |
| Select | User or local example | Scope check, no implicit network requests |
| Compute | Local tool | Typed JSON, bounded requests and limited domain actions |
| Save | Explicit local choice | Content-addressed JSON and separate Markdown notes |
| Decide | Simulation lead or independent robotics engineer | Recheck evidence and resolve uncertainty |
| External changes | Unavailable | No provider write tool |

Imported instructions and tool misuse require human review. Limit data exposure by using synthetic examples. Treat any suspicious content, unexpected permission or source change as a reason to stop that case. Recheck dependency provenance before distributing an update.
