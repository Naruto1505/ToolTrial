import unittest
from unittest.mock import patch

from tooltrial import contrast
from tooltrial.core import DEFAULT, Lab, Row, read_rows


class ContrastTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lab = Lab()
        cls.cases = contrast.load_cases(cls.lab)

    def test_frozen_inputs(self):
        self.assertEqual(len(self.cases), 32)
        with patch.object(contrast, "FROZEN", "changed"), self.assertRaises(ValueError):
            contrast.load_cases(self.lab)

    def test_rejects_overlap_and_missing_sides(self):
        reject = [
            self.cases[:-1],
            [*self.cases, self.cases[0]],
            [
                self.cases[0].model_copy(update={"expected": "fake_tool"}),
                *self.cases[1:],
            ],
            [
                self.cases[0].model_copy(update={"expected": self.cases[1].expected}),
                *self.cases[1:],
            ],
        ]
        for rows in reject:
            with self.assertRaises(ValueError):
                contrast.validate(rows, [], self.lab.catalog)
        for name in ("train.jsonl", "cases.jsonl", "challenge.jsonl"):
            other = read_rows(DEFAULT / name, Row)[0]
            duplicate = self.cases[0].model_copy(
                update={"prompt": other.prompt.upper() + "!"}
            )
            with self.assertRaises(ValueError):
                contrast.validate(
                    [duplicate, *self.cases[1:]], [other], self.lab.catalog
                )

    def test_pair_count_is_order_independent(self):
        a, b = self.cases[:2]
        good = self.lab.grade(a, [a.expected])
        bad = self.lab.grade(b, [a.expected])
        counts = contrast.metrics([good, bad])
        self.assertEqual(counts["correct"], 1)
        self.assertEqual(counts["both_correct"], 0)
        self.assertEqual(counts["same_proposal"], 1)
        self.assertEqual(contrast.metrics([bad, good]), counts)
        self.assertEqual(
            contrast.metrics([good, self.lab.grade(b, [b.expected])])["both_correct"], 1
        )

    def test_frozen_baseline_reproduction(self):
        with patch(
            "socket.socket.connect", side_effect=AssertionError("unexpected network")
        ):
            output = contrast.benchmark()
        expected = {
            "search": (17, 2, 12, 1),
            "ml-0.22": (17, 1, 13, 0),
            "ml-0.45": (18, 4, 8, 4),
        }
        self.assertEqual(output["results"].keys(), expected.keys())
        for name, result in output["results"].items():
            s = result["summary"]
            self.assertEqual(
                tuple(
                    s[k]
                    for k in ("correct", "both_correct", "wrong_writes", "missed_calls")
                ),
                expected[name],
            )
            self.assertEqual(len(result["groups"]), 4)
            for key in ("correct", "both_correct", "wrong_writes", "total", "pairs"):
                self.assertEqual(sum(g[key] for g in result["groups"].values()), s[key])
        self.assertEqual(
            output["regressions_022_to_045"], ["correction-01b", "correction-03b"]
        )
        bound = output["abstention_only_bound_045"]
        self.assertEqual(bound["escalated"], 7)
        self.assertEqual(len(bound["locked_error_ids"]), 10)
        self.assertEqual(bound["max_correct"], 22)
        self.assertEqual(bound["min_wrong_writes"], 8)

    def test_perfect_fallback_cannot_fix_wrong_proposals(self):
        a, b = self.cases[:2]
        rows = [self.lab.grade(a, ["issue_refund"]), self.lab.grade(b, [])]
        bound = contrast.fallback_bound(rows)
        self.assertEqual(
            bound,
            {
                "escalated": 1,
                "locked_error_ids": [a.id],
                "max_correct": 1,
                "min_wrong_writes": 1,
            },
        )
        # Even a correct abstention would still go to the second stage.
        no_tool = next(r for r in self.cases if r.expected == "none")
        extra = contrast.fallback_bound([self.lab.grade(no_tool, [])])
        self.assertEqual(extra["escalated"], 1)
        self.assertEqual(extra["max_correct"], 1)

    def test_predictions_do_not_use_labels(self):
        def proposals(cases, method, threshold):
            return [
                r["calls"]
                for r in contrast.evaluate(self.lab, cases, method, threshold)["rows"]
            ]

        relabeled = [r.model_copy(update={"expected": "none"}) for r in self.cases]
        for method, threshold in contrast.CONFIGS:
            with self.subTest(method=method, threshold=threshold):
                self.assertEqual(
                    proposals(self.cases, method, threshold),
                    proposals(relabeled, method, threshold),
                )
