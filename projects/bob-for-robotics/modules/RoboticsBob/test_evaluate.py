"""Evaluator invariants on an isolated synthetic route."""

import copy
import json
import unittest

import evaluate


class Synthetic:
    META = {"id": "sample"}
    ROUTES = {"route": {}}

    def __init__(self):
        self.inputs = {
            "routes.json": [{"id": "route"}],
            "evals/expectations.json": {
                "route": {
                    "review": {
                        "status": "REVIEW",
                        "fields": {"accepted": True, "items": [{"n": 2}]},
                    },
                    "hold": {
                        "status": "HOLD",
                        "fields": {"summary": "Below minimum"},
                        "absent": ["score"],
                    },
                    "challenge": {
                        "status": "HOLD",
                        "replace": ["items", 0, "n"],
                        "with": 1,
                        "why": "Below minimum",
                        "fields": {"summary": "Below minimum"},
                    },
                }
            },
            "examples/route.json": {"items": [{"n": 2}]},
            "examples/route-hold.json": {"items": [{"n": 0}]},
        }
        self.overrides = {}

    def load(self, path):
        return copy.deepcopy(self.inputs[path])

    def evaluate(self, key, data):
        n = data["items"][0]["n"]
        result = (
            {"status": "REVIEW", "accepted": True, "items": [{"n": n}]}
            if n >= 2
            else {"status": "HOLD", "summary": "Below minimum"}
        )
        return {
            "partner": "sample",
            "route": key,
            "result": {**result, **self.overrides},
        }


class Verifier(unittest.TestCase):
    def setUp(self):
        self.api = Synthetic()
        self.corpus = self.api.inputs["evals/expectations.json"]

    def test_three_nondestructive_cases(self):
        before = copy.deepcopy(self.api.inputs)
        self.assertEqual(evaluate.run(self.api)["passed"], 3)
        self.assertEqual(before, self.api.inputs)

    def test_disabled_or_extra_route(self):
        self.api.inputs["routes.json"].append({"id": "other"})
        self.assertGreater(evaluate.run(self.api)["failed"], 0)
        self.api.inputs["routes.json"] = []
        self.assertGreater(evaluate.run(self.api)["failed"], 0)

    def test_no_trivial_expectations(self):
        for data in ({}, {"status": "REVIEW"}):
            self.corpus["route"]["review"]["fields"] = data
            self.assertGreater(evaluate.run(self.api)["failed"], 0)

    def test_wrong_status(self):
        self.api.overrides = {"status": "REVIEW"}
        self.assertEqual(evaluate.run(self.api)["failed"], 2)

    def test_detect_disclosure_without_echo(self):
        self.api.overrides = {"score": "sample-hidden-value"}
        result = evaluate.run(self.api)
        self.assertEqual(result["failed"], 1)
        self.assertNotIn("sample-hidden-value", json.dumps(result))

    def test_status_alone_never_suffices(self):
        for update in (
            {"accepted": 1},
            {"items": [{"n": 3}]},
            {"items": [{"n": 2}, {"n": 1}]},
        ):
            self.api.overrides = update
            self.assertEqual(evaluate.run(self.api)["failed"], 1)

    def test_mutation_must_change_real_field(self):
        spec = self.corpus["route"]["challenge"]
        for path in ([], ["items", -1, "n"], ["bad"], ["items", True, "n"]):
            spec["replace"] = path
            self.assertEqual(evaluate.run(self.api)["failed"], 1)
        spec.update({"replace": ["items", 0, "n"], "with": 2})
        self.assertEqual(evaluate.run(self.api)["failed"], 1)

    def test_missing_case_or_fixture(self):
        del self.api.inputs["examples/route-hold.json"]
        self.assertEqual(evaluate.run(self.api)["failed"], 1)
        del self.corpus["route"]["hold"]
        self.assertEqual(evaluate.run(self.api)["passed"], 0)


if __name__ == "__main__":
    unittest.main()
