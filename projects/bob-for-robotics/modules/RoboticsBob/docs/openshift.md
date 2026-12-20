# Offline OpenShift Job template

The template describes a single simulated enterprise demo with its paired benchmark. Its image reference is an inert placeholder. The checks here only render local manifests and inspect their contents. No image was built or published, and no cluster admission, execution or isolation test was performed.

## Inspect locally

From the source root, with the project Python environment and the OpenShift CLI available, run the following read-only checks.

```sh
KUBECONFIG=/dev/null oc kustomize deploy/openshift
python -B -m unittest enterprise_tests.test_openshift
```

The expected objects are one ServiceAccount, one Job and one NetworkPolicy. The Job has a single attempt and a 30-minute deadline. It runs `python -B -m enterprise demo /results/flight --benchmark`. The application emits a consistency receipt and exceptions on standard output. A successful run still leaves production release on hold.

## Runtime assumptions

- The pod requests an arbitrary non-root UID with no UID fixed in the manifest. A numeric non-root image default supports local runtimes. The recipe makes installed modules and code readable to arbitrary users, and places home and cache files under `/tmp`.
- The manifest requests a read-only root filesystem, the default runtime seccomp profile, all Linux capabilities dropped and privilege escalation disabled. Two bounded temporary volumes provide `/tmp` and `/results`. No host mounts, device requests, service endpoints, API tokens or embedded credentials are supplied.
- The network policy selects this workload and declares no allowed ingress or egress. A site review must verify network policy enforcement, other applicable allow rules, admission policy, volume permissions, service account defaults and any admission-time injections.
- The image pull policy is `Never`. Site operators would need a reviewed image digest staged locally on every eligible node. The placeholder uses the reserved `.invalid` domain and an all-zero digest.
- Output is ephemeral. The template includes no durable archive or external transfer mechanism. Only the CLI receipt is emitted to the log. Use the local demo for reviewable evidence files.

## Image inputs and remaining checks

`deploy/Containerfile` expects the repository root as context and two site-selected local image references, `PYTHON_IMAGE` and `WHEELS_IMAGE`. The first must supply Linux CPython 3.12, venv, pip, SQLite and the native runtime libraries required by the chosen wheels. The second supplies `/wheelhouse` with a reviewed CPU-compatible Linux wheel set including all transitive dependencies. Pin both site inputs by digest. The recipe installs the project's pinned direct dependencies from local wheels only and runs `pip check`. The macOS lock is copied solely because the evidence manifest includes its digest. It cannot resolve Linux dependencies.

Before using the template in a controlled environment, independently verify the Linux wheel hashes, licenses and provenance, build with networking disabled, scan the resulting image, and confirm arbitrary-UID startup and complete demo readback on the target platform. The static tests cannot establish runtime compatibility, scheduling capacity, network isolation or hardware safety.
