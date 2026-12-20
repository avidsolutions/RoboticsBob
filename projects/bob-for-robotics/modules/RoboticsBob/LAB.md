# RoboticsBob

**Your personal robotics partner** · ROS developers, integration engineers and simulation leads · Original diagnostic workflows · 2.0.1 baseline

[Search the offline guide](static/index.html) · [Field guide](GUIDE.md) · [Practice prompts](PROMPTS.md) · [Research](RESEARCH.md) · [Setup and replay](OPERATING.md)

## First five minutes

Extract to a new folder and open this folder in IBM Bob. Keep the hidden .bob directory. Select **RoboticsBob** and enter `/roboticsbob-start`, then `/roboticsbob-match`. Or ask the question below.

> My simulated scan subscriber is silent. Does this publisher meet its QoS requests?

From the extracted folder with Python 3.12, try the same case locally.

```sh
python3 -B partner.py match examples/match.json
```

Check the reported evidence against the input. REVIEW means a local finding is ready for a human to check. HOLD means the issue needs attention. Try [another input](examples/match-hold.json) in a separate run.

## Choose a workflow

| Bob command | Who uses it | Decision | Examples |
| --- | --- | --- | --- |
| [`/roboticsbob-match`](workflows/match.md) | ROS 2 integration engineer | Diagnose why a simulated lidar topic has a silent subscriber | [Try it](examples/match.json) · [Second case](examples/match-hold.json) |
| [`/roboticsbob-inspect`](workflows/inspect.md) | Perception engineer | Measure usable lidar returns before interpreting a recorded scan | [Try it](examples/inspect.json) · [Second case](examples/inspect-hold.json) |
| [`/roboticsbob-trace`](workflows/trace.md) | Navigation developer | Find a missing frame link or timing gap at the instant of a sensor reading | [Try it](examples/trace.json) · [Second case](examples/trace-hold.json) |
| [`/roboticsbob-reconcile`](workflows/reconcile.md) | Simulation lead | Check whether a lidar handoff describes one capture | [Try it](examples/reconcile.json) · [Second case](examples/reconcile-hold.json) |
| [`/roboticsbob-compare`](workflows/compare.md) | Robotics lab instructor | Check a recorded arm posture against a pinned model | [Try it](examples/compare.json) · [Second case](examples/compare-hold.json) |

Use the RoboticsBob task resolver and integration catalog alongside ROS 2 message and joint-limit checks. For a new goal consult the robotics-task skill and the local robotics.py task resolver. Keep native guidance offline. For this lab, use only simulation exports and the checks in GUIDE.md.

## Test and iterate

Run `python3 -B evaluate.py` for three evidence checks per workflow. Use [the iteration guide](ASSURANCE.md) to record a failure and rerun it. Before a supervised pilot, complete [paired model trials](TRIALS.md), [regulatory screening](COMPLIANCE.md), [sector review](DOMAIN.md) and [independent review](REVIEW.md). The download has no human approval.

## Review and resume

Use `/roboticsbob-handoff` for a second look. [Worked review](examples/worked-review.md) · [Blank handoff](templates/handoff.md) · [Test instructions](OPERATING.md) · [Release inventory](manifest/package.json)

Use de-identified simulation exports. Preserve the clock, capture, frame, units and model revision. Never send device commands, change firmware, start a controller or infer physical safety from an offline check. This independent project has no IBM endorsement or production authorization.
