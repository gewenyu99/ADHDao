import json
from pathlib import Path
import subprocess
import sys
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "perpetual-stew" / "scripts" / "outcomes.py"
HEADER = "revision,split,cohort,case,trial,outcome,cost,loss"


def run_report(*rows):
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        input="\n".join([HEADER, *rows]),
        capture_output=True,
        text=True,
        timeout=10,
    )


class ReportTests(unittest.TestCase):
    def test_all_trials_contribute_to_cost_and_loss(self):
        result = run_report(
            "r1,dev,a,p1,1,success,2,0",
            "r1,dev,a,p1,2,timeout,4,1",
            "r1,dev,a,p2,1,unknown,3,1",
            "r1,dev,a,p3,1,forbidden,8,6",
            "r1,dev,a,p4,1,failure,1,2",
            "r2,dev,a,p1,1,failure,3,1",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        first, second = json.loads(result.stdout)["groups"]
        self.assertEqual((first["cases"], first["trials"]), (4, 5))
        self.assertEqual((first["total_cost"], first["cost_per_verified_success"]), (18, 18))
        self.assertEqual((first["mean_loss"], first["mean_cost"]), (2, 3.6))
        self.assertEqual((first["p50_cost"], first["p95_cost"]), (3, 8))
        self.assertEqual(first["outcomes"]["forbidden"], 1)
        self.assertIsNone(second["cost_per_verified_success"])

    def test_one_expensive_trial_changes_mean_and_max_before_p95(self):
        rows = [f"r1,dev,a,p{i},1,success,1,0" for i in range(19)]
        result = run_report(*rows, "r1,dev,a,p19,1,success,101,0")
        group, = json.loads(result.stdout)["groups"]
        self.assertEqual((group["mean_cost"], group["p95_cost"], group["max_cost"]), (6, 1, 101))

    def test_reject_ambiguous_or_incomplete_data(self):
        row = "r1,dev,a,privatecase,1,success,1,0"
        for bad in (
            row,
            "r2,other,a,privatecase,2,success,1,0",
            "r2,dev,b,privatecase,2,success,1,0",
            "r1,dev,a,p2,1,success,nan,0",
            "r1,dev,a,p2,1,timeout,4,-1",
            "r1,dev,a,p2,1,success,,0",
            "r1,dev,a,p2,1,skipped,2,1",
            "r1,dev,a,p2,1,success,2,0,extra",
        ):
            with self.subTest(row=bad):
                result = run_report(row, bad)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("privatecase", result.stderr)


if __name__ == "__main__":
    unittest.main()
