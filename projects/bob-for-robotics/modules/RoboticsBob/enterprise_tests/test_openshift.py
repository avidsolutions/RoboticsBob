"""Offline assertions. No cluster clients, credentials, network requests or builds."""

import json
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DEPLOY = ROOT / "deploy"
OVERLAY = DEPLOY / "openshift"
COMMAND = ["python", "-B", "-m", "enterprise"]
ARGS = ["demo", "/results/flight", "--benchmark"]


def load(name):
    return yaml.safe_load((OVERLAY / name).read_text(encoding="utf-8"))


class TestOfflineJob(unittest.TestCase):
    def setUp(self):
        self.job = load("job.yaml")
        self.pod = self.job["spec"]["template"]["spec"]
        self.app = self.pod["containers"][0]

    def test_scope_and_identity(self):
        k = load("kustomization.yaml")
        self.assertEqual(set(k), {"apiVersion", "kind", "resources"})
        self.assertCountEqual(
            k["resources"], ["account.yaml", "job.yaml", "network.yaml"]
        )
        account = load("account.yaml")
        self.assertEqual(account["kind"], "ServiceAccount")
        self.assertEqual(account["metadata"]["name"], self.pod["serviceAccountName"])
        self.assertIs(account["automountServiceAccountToken"], False)
        self.assertIs(self.pod["automountServiceAccountToken"], False)
        self.assertIs(self.pod["enableServiceLinks"], False)
        self.assertFalse(
            any(
                self.pod.get(key)
                for key in (
                    "initContainers",
                    "hostPID",
                    "hostIPC",
                    "hostNetwork",
                    "imagePullSecrets",
                    "shareProcessNamespace",
                    "ephemeralContainers",
                )
            )
        )

    def test_default_deny_selects_exact_workload(self):
        net = load("network.yaml")
        self.assertEqual(net["kind"], "NetworkPolicy")
        spec = net["spec"]
        labels = self.job["spec"]["template"]["metadata"]["labels"]
        self.assertTrue(labels)
        self.assertEqual(spec["podSelector"], {"matchLabels": labels})
        self.assertCountEqual(spec["policyTypes"], ["Egress", "Ingress"])
        self.assertEqual((spec["egress"], spec["ingress"]), ([], []))

    def test_only_offline_simulator(self):
        self.assertEqual(self.job["kind"], "Job")
        spec = self.job["spec"]
        self.assertEqual(
            (spec["parallelism"], spec["completions"], spec["backoffLimit"]), (1, 1, 0)
        )
        self.assertGreater(spec["activeDeadlineSeconds"], 0)
        self.assertEqual(self.pod["restartPolicy"], "Never")
        self.assertEqual(len(self.pod["containers"]), 1)
        self.assertEqual(self.app["command"], COMMAND)
        self.assertEqual(self.app["args"], ARGS)
        self.assertRegex(
            self.app["image"], r"^images\.invalid/roboticsbob/offline@sha256:0{64}$"
        )
        self.assertEqual(self.app["imagePullPolicy"], "Never")
        for key in (
            "ports",
            "env",
            "envFrom",
            "volumeDevices",
            "lifecycle",
            "stdin",
            "tty",
        ):
            self.assertNotIn(key, self.app)
        for resources in self.app["resources"].values():
            self.assertEqual(set(resources), {"cpu", "memory", "ephemeral-storage"})

    def test_runtime_and_write_boundaries(self):
        self.assertEqual(
            self.pod["securityContext"],
            {"runAsNonRoot": True, "seccompProfile": {"type": "RuntimeDefault"}},
        )
        self.assertEqual(
            self.app["securityContext"],
            {
                "allowPrivilegeEscalation": False,
                "privileged": False,
                "runAsNonRoot": True,
                "readOnlyRootFilesystem": True,
                "capabilities": {"drop": ["ALL"]},
            },
        )
        volumes = self.pod["volumes"]
        self.assertEqual(len(volumes), 2)
        for v in volumes:
            self.assertEqual(set(v), {"emptyDir", "name"})
            self.assertRegex(v["emptyDir"]["sizeLimit"], r"^[1-9][0-9]+Mi$")
        self.assertCountEqual(
            [v["name"] for v in volumes], [m["name"] for m in self.app["volumeMounts"]]
        )
        self.assertCountEqual(
            [m["mountPath"] for m in self.app["volumeMounts"]], ["/tmp", "/results"]
        )

    def test_container_pins_and_entrypoint_match_job(self):
        pins = (ROOT / "requirements.txt").read_text().splitlines()
        requirements = [p for p in pins if p and not p.startswith("#")]
        for row in requirements:
            self.assertRegex(row, r"^[a-zA-Z0-9._-]+==[a-zA-Z0-9.+_-]+$")
        self.assertTrue(
            {
                "torch",
                "numpy",
                "mujoco",
                "opencv-python-headless",
                "cryptography",
                "jsonschema",
            }
            <= {r.split("==")[0] for r in requirements}
        )
        recipe = (DEPLOY / "Containerfile").read_text()
        lines = recipe.splitlines()
        self.assertIn("--no-index", recipe)
        self.assertIn("--only-binary=:all:", recipe)
        self.assertIn("-r /install/requirements.txt", recipe)
        self.assertIn("COPY requirements.txt /install/requirements.txt", lines)
        self.assertIn("USER 1001", lines)
        self.assertEqual(json.loads(lines[-2].removeprefix("ENTRYPOINT ")), COMMAND)
        self.assertEqual(json.loads(lines[-1].removeprefix("CMD ")), ARGS)
        for name in (
            "requirements-macos-arm64.lock",
            "enterprise/",
            "rb/",
            "partner.py",
            "partner.json",
            "routes.json",
            "engine.py",
        ):
            self.assertIn(name, recipe)
            self.assertTrue((ROOT / name).exists())
