# Robotics evidence · worked review

**Review owner** · Robotics engineer

**Scope** · Synthetic or recorded local evidence

Which tray has the most recent supported sighting?

## Evidence and method

- [modules/RoboticsBob/robotics.py](../modules/RoboticsBob/robotics.py)

Order observations by time, retain the occluded interval and distinguish a last-known location from a current observation.

## Finding

The last sighting before occlusion is on tray A. The later observation supports tray B. Neither observation explains the intervening movement.

## Handoff

Ask for a new observation if the scene changes. Physical trials require a separate supervised setup.

Reproduce the [lab](../LAB.md) before relying on the result. Record the input revision and any differences in a [fresh review](../templates/review.md). External acceptance remains open.
