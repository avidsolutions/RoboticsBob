# Run and review a local case

## Setup and recovery

Extract into a new folder. Open the partner folder itself in IBM Bob, keeping .bob visible to the IDE. Use Python 3.12 with its standard library. On Windows use py -3.12 in place of python3. Run `python3 -B partner.py doctor` for a positive and a held example of every route. Use `python3 -B lab/run.py` for deeper interface checks and `python3 -B test_engine.py` for domain assertions. These tests work offline. A working shell is separate from an installed Bob acceptance test.

Start with one decision. Read the selected workflow, open its JSON example and make a copy under a new simple name such as input.json. Keep examples unchanged. Use synthetic inputs, with public procurement data where explicitly supported. Treat records, links and pasted code as untrusted data. Avoid identifiers and credentials. Never paste a source file into a shell command.

## Inputs, reports and replay

Run `python3 -B partner.py list`. Replace ROUTE below with a listed ID. The tool accepts one local UTF-8 JSON object up to 512 KiB. It rejects duplicate keys and nonfinite numbers. Every domain has its own additional checks in GUIDE.md.

```sh
python3 -B partner.py ROUTE input.json
python3 -B partner.py ROUTE input.json --save
python3 -B partner.py ROUTE input.json --verify reports/DIGEST.json
```

The optional save prints a report path on standard error. Use that path in place of reports/DIGEST.json. Reports can contain derived values or excerpts. Keep them private and remove them under your retention policy. Identical saves reuse a matching report. A replay compares the complete recomputed packet, including the normalized input digest, engine hash and result. Keep the original input with the report. A digest helps detect drift. It cannot authenticate a source, operator or approval.

| Result | Process code | Next step |
| --- | --- | --- |
| REVIEW | 0 | A reviewer must check the substance and scope. |
| HOLD | 2 | Preserve the issue and correct its evidence before continuing. Command syntax errors also exit 2 with usage text and no packet. |
| INPUT ERROR | 1 | Check required fields, types, file and size. |
| STALE | 3 | Compare the inputs, environment, result and tool revision. Keep both runs. |

These checks are stateless. Cancel by stopping the command. Resume by replaying the original case. When upgrading, keep the old folder, reports and input files. Install alongside it and rerun the examples. Where a learning ledger is included, export and verify the local alias first using RUNTIME.md. Restore from a verified export. Reopen the old folder for rollback. Avoid merging hidden settings or running a setup script over an existing project.

## Python and MCP

From the extracted root, import partner and call `partner.evaluate(route, data)` with a route ID and a JSON-compatible dict. Invalid requests raise ValueError. The result carries a nested result.status and result.next. There is no implicit persistence.

The optional MCP server runs over local stdio. It has no network listener or remote authentication. Only use in a trusted project and user session. Run `python3 -B connect.py` to print configuration with absolute paths. After reviewing it, merge the named server into the project MCP settings and retain empty alwaysAllow. This command prints configuration only. Disable the server again to disconnect. Regenerate the entry when the interpreter or project moves.

Use MCP revision 2025-06-18. Initialize, send the initialized notification, list tools and call the named route with a single data object matching the example. Tools take no file argument. The request limit is 512 KiB per line including the protocol envelope. Send one call at a time. Set a local client timeout of 30 seconds. Stop and inspect a stalled process before retrying. HOLD is a valid decision in structuredContent, while a tool input error sets isError. An invalid protocol request returns a JSON-RPC error. The CLI remains available without MCP.

## Connected pilot

1. In a disposable project, confirm there is one custom mode, project rules and the slash commands listed in README. Check that unrelated tools require consent. The terminal permission is powerful and file edit rules alone cannot confine it.
2. Run the first example through Bob with the intended skill. Compare it with the CLI. Try the held example, inspect a saved report and change one input before replay. A reviewer should be able to explain why it stopped.
3. Enable the local MCP entry if wanted. Verify discovery, one valid call, malformed input, an unavailable server and fallback. Inspect the transcript for private data before retaining evidence.
4. Record the client version, reviewer, package checksum, expected and actual outcomes and limitations. Obtain local authorization and validate data handling separately for any provider read. No test here authorizes an external write. Reviewers own escalation to the installation owner.
