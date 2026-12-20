# Can the supplied result be reproduced independently?

**Reviewer** · Robotics engineer

## Evidence

- [modules/RoboticsBob/robotics.py](../modules/RoboticsBob/robotics.py)

## Steps

1. Load `.bob/skills/robotics-scope/SKILL.md`. Identify the owner, revision, period and unit behind this question. Which tray has the most recent supported sighting? Cite a field for each fact and flag anything inferred.
2. Load `.bob/skills/robotics-replay/SKILL.md`. Compare the operator's local lab output with LAB.md and the worked record. Only accept the original fixture when its inputs agree. Apply this test independently. Order observations by time, retain the occluded interval and distinguish a last-known location from a current observation.
3. Load `.bob/skills/robotics-exception/SKILL.md`. Check which conclusion would change if a source were missing or superseded. Distinguish a contradicted record from an unverified one. Ask for a new observation if the scene changes. Physical trials require a separate supervised setup.

## Deliverable

A replay record with mismatches and the smallest corrective action. Use the [review template](../templates/review.md). Reply in chat in Analyst mode. In Reviewer mode, use a new file under `reports/` only if asked. Never overwrite a prior review. A missing source, stale revision or unresolved contradiction leaves the decision open.
