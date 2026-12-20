# First shift · Robotics evidence

**Operator** · Robotics observer → **Independent reviewer** · Robotics engineer

**First assignment** · Which tray has the most recent supported sighting?

Aim to deliver a defensible recommendation in a supervised exercise. No transaction, deployment, customer communication or production approval is part of this shift.

## Before opening Bob

The lead should name the reviewer and backup, agree on an escalation channel and response deadline, and supply an approved test environment and source revision. If any are missing, stay with synthetic practice. For an optional TAF baseline, [start with a fresh extraction](#record-the-starting-point-in-taf) before creating reports.

## Work the case

1. **Check access.** Follow [onboarding](onboarding/SKILL.md). Open this root with its hidden `.bob/` folder in the approved IDE. Check **Robotics evidence · Analyst** and **Robotics evidence · Reviewer**. Confirm the analyst has read and skill access only. In a disposable copy, check that reviewer edits are confined to Markdown directly under `reports/`. If the available tools differ, stop and ask the platform owner.
2. **Verify discovery.** Check every command in the picker against this list. Do not run extra commands as part of discovery. `/robotics-handoff`, `/robotics-replay`, `/robotics-review`.
3. **Rehearse.** Read [LAB.md](LAB.md) and its prerequisites. Run `python3 -B lab/run.py` yourself. In the analyst mode enter `/robotics-review`. Check [the source record](modules/RoboticsBob/robotics.py) and [worked review](examples/worked-review.md). Record the actual result, even when the correct outcome is a hold.
4. **Challenge the conclusion.** Report the object location at occluded event 2. Treat any proposed change as hypothetical. Ask Bob for a second analysis using the prompt below.
5. **Recover and hand over.** Keep the blocked revision. Request the missing evidence, recheck a corrected copy against the same rule and record what changed. If no correction is supplied, record recovery as pending. Have the reviewer repeat the decision independently, then compare [shift records](templates/shift-handoff.md). Escalate disagreements before the agreed deadline.

## Prompt for the analyst

> My assigned role is Robotics observer. Use only the supplied case and cite each source. Report the object location at occluded event 2. Show the first disagreement, the decision to hold or refer, and what the Robotics engineer must verify. Distinguish simulated observations from missing evidence. Leave files unchanged.

**Evidence the reviewer should expect** · Last seen on A and current location unknown until B at event 3.

**Site prerequisite still open** · Fresh observation during the gap between tray sightings. Obtain a dated, authorized receipt outside this repository before any connected practice. See [the pilot guide](CONNECTED_PILOT.md).

**Root lab limitation** · The observation check matches isolated output strings without verifying event order.

**Next engineering check** · Assert the ordered A, unknown, B transition and require last-seen A during occlusion.

## Record the starting point in TAF

Optional for the local lab. Use Git, Python 3.12 and a POSIX filesystem. Verify the downloaded ZIP against the collection checksum. Use a clean extraction with no extra files and a separate, reviewed installation of [TAF Core 0.1.0](https://github.com/Sheldonos/taf-core/tree/ae8f3ac1b0ab8b01c54c9667748c00df139fe5d1). With TAF installed in that Python environment, run this from the package root in a terminal. Use a new sibling directory each time.

```sh
python3.12 -B day_one/assess.py ../robotics-shift-01
```

The adapter verifies the file inventory and creates a private local Git repository with the role, content fingerprints and a TAF store. It runs no labs and records no operator passes. **Exit 1** with `valid`, `no_go` and five `not_run` gates is the expected starting point. **Exit 2** means no usable decision. Check TAF, the ZIP or the new path and retry in a new folder. To inspect this initial store, run the following commands.

```sh
python3.12 -B -m taf validate --freshness --project ../robotics-shift-01 --json
python3.12 -B -m taf assess --scope SCP-001 --baseline BASE-001 --environment local --project ../robotics-shift-01 --json
```

The second command should still exit 1. This local snapshot remains a planning record. It does not watch the original folder. Recreate the inventory after a package change. For actual qualification, have the site owner model the authorized assets in a separate protected project, capture its baseline, record independent checks and recovery, and [reassess the specific scope](https://github.com/Sheldonos/taf-core/tree/ae8f3ac1b0ab8b01c54c9667748c00df139fe5d1/docs). A shift note alone cannot change a TAF decision.
