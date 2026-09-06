"""Run the golden set through the agent, score it, and report honestly.

Usage:
  python -m eval.harness            # run all cases, print + write report
"""
from __future__ import annotations

import datetime
from pathlib import Path

from agent.core import run_agent
from .golden_set import all_cases
from .scorers import SCORERS

# --- Ship gate thresholds (stated explicitly) ---
SHIP_GATE = {
    "items_real": 1.00,      # 100% of committed items must be real catalog items
    "within_budget": 1.00,   # never silently over budget
    "outcome": 1.00,         # plan-vs-decline must always be correct
    "decline_reason": 1.00,  # declines must cite the right reason
    "tool_use": 1.00,        # required tools must actually be called
    "fits_room": 1.00,       # committed plans must fit
    "style_judge": 0.90,     # style acceptable on >= 90% of judged plans
}


def run():
    cases = all_cases()
    rows = []
    for case in cases:
        result = run_agent(case["brief"])
        scored = {}
        for name, fn, _critical in SCORERS:
            passed, detail = fn(case, result)
            scored[name] = (passed, detail)
        rows.append((case, result, scored))
    return rows


def run_subset(limit=None, ids=None):
    """Run a subset of cases (for quick real-API checks without burning quota)."""
    cases = all_cases()
    if ids:
        cases = [c for c in cases if c["id"] in ids]
    if limit:
        cases = cases[:limit]
    rows = []
    for case in cases:
        result = run_agent(case["brief"])
        scored = {}
        for name, fn, _critical in SCORERS:
            scored[name] = fn(case, result)
        rows.append((case, result, scored))
    return rows


def _rate(rows, scorer_name):
    """Pass rate over cases where the scorer was applicable (detail != 'n/a')."""
    applicable = [(c, r, s) for (c, r, s) in rows
                  if s[scorer_name][1] != "n/a"]
    if not applicable:
        return None, 0, 0
    passed = sum(1 for (_c, _r, s) in applicable if s[scorer_name][0])
    return passed / len(applicable), passed, len(applicable)


def report(rows) -> str:
    ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    out = [f"# Eval Report — {ts}", "",
           f"Cases: {len(rows)}", ""]

    # Per-case table
    out.append("## Per-case results")
    out.append("| Case | Note | " + " | ".join(n for n, _, _ in SCORERS) + " |")
    out.append("|---|---|" + "|".join("---" for _ in SCORERS) + "|")
    for case, _result, scored in rows:
        cells = []
        for name, _, _ in SCORERS:
            passed, detail = scored[name]
            if detail == "n/a":
                cells.append("·")
            else:
                cells.append("PASS" if passed else "**FAIL**")
        out.append(f"| {case['id']} | {case['note'][:34]} | "
                   + " | ".join(cells) + " |")

    # Ship gate
    out += ["", "## Ship gate", "", "| Metric | Threshold | Actual | Status |",
            "|---|---|---|---|"]
    gate_pass = True
    for metric, threshold in SHIP_GATE.items():
        rate, p, n = _rate(rows, metric)
        if rate is None:
            out.append(f"| {metric} | {threshold:.0%} | n/a | · |")
            continue
        ok = rate >= threshold
        gate_pass = gate_pass and ok
        out.append(f"| {metric} | {threshold:.0%} | {rate:.0%} ({p}/{n}) | "
                   f"{'PASS' if ok else 'FAIL'} |")
    out += ["", f"**Ship decision: {'SHIP' if gate_pass else 'DO NOT SHIP'}**", ""]

    # Failures, called out honestly
    out.append("## Failures (honest list)")
    any_fail = False
    for case, result, scored in rows:
        fails = [(n, scored[n][1]) for n, _, _ in SCORERS
                 if not scored[n][0] and scored[n][1] != "n/a"]
        if fails:
            any_fail = True
            out.append(f"- **{case['id']}** ({case['note']}):")
            for n, d in fails:
                out.append(f"    - {n}: {d}")
    if not any_fail:
        out.append("None. Every applicable scorer passed.")
    return "\n".join(out)


def main(argv=None):
    import sys
    argv = argv if argv is not None else sys.argv[1:]
    limit = None
    ids = None
    if "--limit" in argv:
        i = argv.index("--limit")
        limit = int(argv[i + 1])
    if "--ids" in argv:
        i = argv.index("--ids")
        ids = argv[i + 1].split(",")

    rows = run_subset(limit=limit, ids=ids) if (limit or ids) else run()
    text = report(rows)
    print(text)
    path = Path(__file__).resolve().parent.parent / "EVAL_REPORT.md"
    path.write_text(text)
    print(f"\nReport written to {path}")


if __name__ == "__main__":
    main()
