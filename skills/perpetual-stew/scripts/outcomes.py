import csv
import json
import math
import sys
from collections import Counter


HEADER = "revision,split,cohort,case,trial,outcome,cost,loss".split(",")
OUTCOMES = ("success", "failure", "timeout", "unknown", "forbidden")


def reject(row, reason):
    raise SystemExit(f"row {row}: {reason}")


def number(value, row):
    try:
        result = float(value)
    except ValueError:
        reject(row, "invalid cost or loss")
    if not math.isfinite(result) or result < 0:
        reject(row, "cost and loss must be finite and nonnegative")
    return result


def summarize(key, records):
    revision, split, cohort = key
    counts = Counter(dict.fromkeys(OUTCOMES, 0))
    counts.update(record[1] for record in records)
    costs = sorted(record[2] for record in records)
    total = math.fsum(costs)
    size = len(records)
    return {
        "revision": revision,
        "split": split,
        "cohort": cohort,
        "trials": size,
        "cases": len({record[0] for record in records}),
        "outcomes": counts,
        "mean_loss": math.fsum(record[3] / size for record in records),
        "total_cost": total,
        "mean_cost": total / size,
        "cost_per_verified_success": total / counts["success"] if counts["success"] else None,
        "p50_cost": costs[(50 * size - 1) // 100],
        "p95_cost": costs[(95 * size - 1) // 100],
        "max_cost": costs[-1],
    }


def report(stream):
    reader = csv.reader(stream, strict=True)
    seen = set()
    assignments = {}
    groups = {}
    row = 1
    try:
        if next(reader, None) != HEADER:
            reject(row, "invalid header")
        while True:
            row = reader.line_num + 1
            fields = next(reader, None)
            if fields is None:
                break
            if len(fields) != len(HEADER):
                reject(row, "expected eight fields")
            if any(not value.strip() or value != value.strip() for value in fields[:5]):
                reject(row, "empty or whitespace-padded identifier")
            revision, split, cohort, case, trial, outcome, cost, loss = fields
            if outcome not in OUTCOMES:
                reject(row, "invalid outcome")
            identity = revision, case, trial
            if identity in seen:
                reject(row, "duplicate trial")
            seen.add(identity)
            if assignments.setdefault(case, (split, cohort)) != (split, cohort):
                reject(row, "inconsistent case split or cohort")
            key = revision, split, cohort
            groups.setdefault(key, []).append((case, outcome, number(cost, row), number(loss, row)))
    except (csv.Error, UnicodeError):
        reject(row, "malformed CSV")
    if not groups:
        reject(row, "no records")
    try:
        return {"groups": [summarize(key, groups[key]) for key in sorted(groups)]}
    except OverflowError:
        reject(reader.line_num, "aggregate outside numeric range")


if __name__ == "__main__":
    print(json.dumps(report(sys.stdin), allow_nan=False, indent=2))
