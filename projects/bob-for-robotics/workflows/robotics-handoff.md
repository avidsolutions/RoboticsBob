# What remains for the robotics engineer to decide?

**Reviewer** · Robotics engineer

## Evidence

- [modules/RoboticsBob/robotics.py](../modules/RoboticsBob/robotics.py)

## Steps

1. Load `.bob/skills/robotics-compare/SKILL.md`. Order observations by time, retain the occluded interval and distinguish a last-known location from a current observation. Create a table with source, expected result, observation and difference. Reproduce each calculation.
2. Load `.bob/skills/robotics-exception/SKILL.md`. Check which conclusion would change if a source were missing or superseded. Distinguish a contradicted record from an unverified one. Ask for a new observation if the scene changes. Physical trials require a separate supervised setup.
3. Load `.bob/skills/robotics-handoff/SKILL.md`. Write a review for the robotics engineer using templates/review.md. Separate confirmed facts, assumptions and the next check. Ask for a new observation if the scene changes. Physical trials require a separate supervised setup.

## Deliverable

A decision record with an owner and unresolved evidence. Use the [review template](../templates/review.md). Reply in chat in Analyst mode. In Reviewer mode, use a new file under `reports/` only if asked. Never overwrite a prior review. A missing source, stale revision or unresolved contradiction leaves the decision open.
