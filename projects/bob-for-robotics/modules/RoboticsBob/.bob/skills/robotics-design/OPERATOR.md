> Operator reference for the native setup workflow. The RoboticsBob mode is limited to offline review and simulation. This guide cannot authorize external actions or device control.

# Design setup and use

1. Identify visual concept, dimensioned part, or PCB. Ask for units, revision and which surfaces mate. Choose local CAD for controlled dimensions and a mesh generator for appearance studies.
2. Run `python3 robotics.py show ID` from the workspace for the chosen interface. Verify the linked provider reference against the installed release and use its documented upstream client or the direct probe. Inspect the access requirement and perform this interface's first check.
3. Keep parametric source and retain a STEP interchange artifact when appropriate. Inspect bounds, solids and hole spacing after import. Record export settings, version and hash. A generated surface needs redesign and independent dimensional checks before mechanical use.
4. Return the check, expected and observed output, source revision, remaining uncertainty and smallest corrective action. Use the evidence journal instructions in [OPERATIONS](../../../OPERATIONS.md).

### Tripo3D to engineering CAD

Read the [v3 generation contract](https://developers.tripo3d.ai/en/docs/generation-text-to-model/standard), [pricing](https://developers.tripo3d.ai/en/docs/billing) and [task lifecycle](https://developers.tripo3d.ai/en/docs/task-lifecycle). For an account check run `python3 providers.py tripo-balance`. For a user-authorized generation, choose the model from the current provider list, confirm the prompt or permitted image and credit budget, and send one provider request with the documented body. For text this is `POST /v3/generation/text-to-model` with `prompt` and `model`. Store the returned task ID immediately. Use `python3 providers.py tripo-task TASK_UUID` for an existing job. Respect rate limits and the task expiry. Reconcile uncertain submissions in account usage before any resubmission. Retrieve the authorized result via the upstream client, record a hash and format locally, and omit signed URLs from receipts. Import into Blender to inspect scale and topology. Reconstruct mounting surfaces in CAD using measured dimensions, then run the STEP round-trip. Keep the visual and mechanical revisions linked.

### Local and cloud CAD

Run `python3 providers.py cad-roundtrip` in a CadQuery environment. Expect one solid and 20 × 10 × 3 mm. For Onshape, grant read access to the selected document and run `python3 providers.py onshape-document DOCUMENT_ID`. Use Glassworks to select the version or microversion, Part Studio and export format. Reimport the exported result to verify dimensions. An identity read alone does not qualify an export.

For Tripo v3 generated assets, record the returned files_expire_at in the local journal and refresh an expired download URL by querying the same authorized task while its files remain available. Use the credit balance and its optional USD amount with their stated units. Preserve the machine pin during public-source review.

### Portable shape checks

For a local Blender check run `blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python examples/blender_glb_check.py` from RoboticsBob. The fixture uses a fresh process and temporary file. Record the installed Blender version and scene units. For Fusion, use the selected component, create STEP options and call execute on the owner's approved host. Record the Boolean result and reopen the artifact before attributing compatibility to the host.

### KiCad PCB inspection

For a 9.x or 10.x lab, open a synthetic board with a known count of straight track segments in PCB Editor and enable its IPC API. Launch the check through that editor's existing plugin environment with the lab's compatible kicad-python interpreter. For a two-segment fixture run `python3 examples/kicad_track_check.py --expected 2`. The script compares the observed count and prints the result. If the editor is busy or restarts, reselect the fixture and reacquire its plugin session. Keep the instance token and socket local. Record the actual KiCad and binding versions and receipt in the private journal. The 9/10 GUI IPC check and a CLI plotting operation qualify different capabilities. The developer guide assigns headless IPC and IPC exports to 11.

[Release 10.0.8](https://www.kicad.org/blog/2026/10/KiCad-10.0.8-Release/) · [IPC version matrix](https://dev-docs.kicad.org/en/apis-and-binding/ipc-api/for-addon-developers/) · [Python client](https://docs.kicad.org/kicad-python-0.7.1/kicad.html)
