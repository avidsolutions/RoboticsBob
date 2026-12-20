# Robotics evidence lab

Which tray has the most recent supported sighting?

## Run from the extracted project root

Use Python 3.12. Keep all project folders together. The supplied examples use local records.

```sh
python3 -B lab/run.py
```

Look for the following results. A successful exercise can still be a business hold.

- `"observation": "occluded"`
- `"current": "unknown"`
- `"current": "B"`

## Inspect the evidence

- [modules/RoboticsBob/robotics.py](modules/RoboticsBob/robotics.py)

Order observations by time, retain the occluded interval and distinguish a last-known location from a current observation.

Run `python3 -B lab/run.py --show` for the full native response. Each case runs in a temporary copy. The lab checks the synthetic inputs, the exit code and the expected result. Where a worked JSON packet exists, the complete result must match it.

List cases with `python3 -B lab/run.py --list`. Run every listed case with `python3 -B lab/run.py --all`, or select one with `--case RoboticsBob`. Use `python3 -B -m unittest discover -s lab -v` for regression and failure checks. To try different data, use a separate copy of the [native module](modules/RoboticsBob/README.md) and its documented command. Keep the reference run unchanged.

## Resolve a mismatch

Keep the draft on hold. Check the interpreter and any listed prerequisites, restore a clean extraction, and compare the exact file revision with [the worked review](examples/worked-review.md). For the business case, follow this recovery step.

Ask for a new observation if the scene changes. Physical trials require a separate supervised setup.
