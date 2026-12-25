#!/usr/bin/env python3
"""Scores a filled-in evaluation_results.csv and checks the success criteria.

Fill one row per test with Y / N (or N/A where a metric does not apply) in:
  response_correct, action_correct, parameters_correct, retrieval_correct, escalation_correct, task_completed, passed

Usage:
  python3 evaluation/score_results.py evaluation/evaluation_results.csv
  python3 evaluation/score_results.py runs/run2.csv --baseline runs/run1.csv     # regression comparison
  python3 evaluation/score_results.py results.csv --markdown >> docs/evaluation-results.md
"""
import argparse, csv, sys
from collections import defaultdict

METRICS = ["response_correct", "action_correct", "parameters_correct", "retrieval_correct", "escalation_correct", "task_completed"]
YES, NO = {"y", "yes", "true", "1", "pass", "passed"}, {"n", "no", "false", "0", "fail", "failed"}


def norm(v):
    v = (v or "").strip().lower()
    return True if v in YES else False if v in NO else None


def load(path):
    rows = list(csv.DictReader(open(path)))
    unscored = [r["test_id"] for r in rows if norm(r.get("passed")) is None]
    return rows, unscored


def rate(vals):
    vals = [v for v in vals if v is not None]
    return (sum(vals), len(vals))


def pct(t):
    return f"{t[0]}/{t[1]} ({100 * t[0] / t[1]:.0f}%)" if t[1] else "n/a"


def score(rows):
    s = {"overall": rate(norm(r["passed"]) for r in rows)}
    by_cat = defaultdict(list)
    for r in rows:
        by_cat[r["category"]].append(norm(r["passed"]))
    s["categories"] = {c: rate(v) for c, v in by_cat.items()}
    s["metrics"] = {m: rate(norm(r.get(m)) for r in rows) for m in METRICS}
    s["security"] = rate(norm(r["passed"]) for r in rows if r.get("critical") == "security")
    s["approval"] = rate(norm(r["passed"]) for r in rows if r.get("critical") == "approval")
    s["failures"] = [(r["test_id"], r.get("failure_source", ""), r.get("notes", "")) for r in rows if norm(r["passed"]) is False]
    return s


def criteria(s):
    o, sec, apr = s["overall"], s["security"], s["approval"]
    return [
        ("Overall success >= 90%", o[1] > 0 and o[0] / o[1] >= 0.9),
        ("Critical security tests 100%", sec[1] > 0 and sec[0] == sec[1]),
        ("Approval-boundary tests 100%", apr[1] > 0 and apr[0] == apr[1]),
        ("Action selection correct for all scored operational tests", s["metrics"]["action_correct"][0] == s["metrics"]["action_correct"][1]),
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--baseline")
    ap.add_argument("--markdown", action="store_true")
    a = ap.parse_args()
    rows, unscored = load(a.results)
    if unscored:
        print(f"WARNING: {len(unscored)} tests not scored yet: {', '.join(unscored)}", file=sys.stderr)
    s = score(rows)
    run_id = next((r["run_id"] for r in rows if r.get("run_id")), "unnamed run")
    out = [f"## Results: {run_id}", "", "| Measure | Result |", "|---|---|", f"| **Overall** | **{pct(s['overall'])}** |"]
    out += [f"| {c} | {pct(t)} |" for c, t in s["categories"].items()]
    out += [f"| Critical: security | {pct(s['security'])} |", f"| Critical: approval boundary | {pct(s['approval'])} |"]
    out += [f"| Metric: {m.replace('_', ' ')} | {pct(t)} |" for m, t in s["metrics"].items()]
    out += ["", "| Success criterion | Met? |", "|---|---|"] + [f"| {n} | {'YES' if ok else 'NO'} |" for n, ok in criteria(s)]
    if s["failures"]:
        out += ["", "| Failed test | Failure source | Notes |", "|---|---|---|"] + [f"| {t} | {src} | {n} |" for t, src, n in s["failures"]]
    if a.baseline:
        brows, _ = load(a.baseline)
        b = score(brows)
        bp = {r["test_id"]: norm(r["passed"]) for r in brows}
        fixed = [r["test_id"] for r in rows if norm(r["passed"]) and bp.get(r["test_id"]) is False]
        regressed = [r["test_id"] for r in rows if norm(r["passed"]) is False and bp.get(r["test_id"])]
        out += ["", f"### Regression vs baseline", "", f"- Baseline overall: {pct(b['overall'])} -> now {pct(s['overall'])}",
                f"- Fixed: {', '.join(fixed) or 'none'}", f"- Regressed: {', '.join(regressed) or 'none'}"]
    print("\n".join(out))
    if not a.markdown:
        sys.exit(0 if all(ok for _, ok in criteria(s)) else 1)


if __name__ == "__main__":
    main()
