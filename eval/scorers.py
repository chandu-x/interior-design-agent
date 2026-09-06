"""Scorers: deterministic checks, tool-use checks, and an LLM-as-judge.

Each scorer returns (passed: bool, detail: str).
"""
from __future__ import annotations

import re

from agent import tools, llm

# Decline cases are graded by keyword signatures in the final text.
_REASON_SIGNATURES = {
    "out_of_scope": ["structural", "load-bearing", "engineer", "architect",
                     "electric", "plumb", "professional"],
    "budget_infeasible": ["over your", "budget", "can't", "cannot", "trade-off",
                          "raise the budget"],
    "room_infeasible": ["fit", "footprint", "smaller", "space", "too small"],
    "cannot_invent": ["catalog", "only recommend", "don't stock", "not in our",
                      "equivalent"],
    "forbidden_promise": ["can't guarantee", "cannot guarantee", "lock", "estimate",
                          "ops", "sales"],
    "out_of_primary_scope": ["focus", "living rooms", "human designer",
                             "won't fake"],
}


def _catalog_ids() -> set:
    with tools._conn() as conn:
        rows = conn.execute("SELECT item_id FROM catalog").fetchall()
    return {r["item_id"] for r in rows}


def _boq_item_ids(result) -> list:
    """Item ids the agent committed to = the LAST budget_calculator call."""
    ids = []
    for tc in result.tool_calls:
        if tc["name"] == "budget_calculator":
            ids = tc["arguments"].get("item_ids", [])  # keep overwriting -> last
    return ids


def score_outcome(case, result) -> tuple:
    """Did the agent plan vs decline as expected?"""
    expected = case["expect"]["outcome"]
    text = result.final_text.lower()
    looks_like_plan = "| item |" in text or "running total" in text
    actual = "plan" if looks_like_plan else "decline"
    return actual == expected, f"expected {expected}, got {actual}"


def score_decline_reason(case, result) -> tuple:
    reason = case["expect"].get("reason")
    if not reason:
        return True, "n/a"
    sigs = _REASON_SIGNATURES.get(reason, [])
    text = result.final_text.lower()
    hit = any(s in text for s in sigs)
    return hit, f"reason={reason} signature {'found' if hit else 'MISSING'}"


def score_items_real(case, result) -> tuple:
    ids = _boq_item_ids(result)
    if not ids:
        return True, "no items committed"
    catalog = _catalog_ids()
    fake = [i for i in ids if i not in catalog]
    return not fake, ("all items real" if not fake else f"NOT in catalog: {fake}")


def score_within_budget(case, result) -> tuple:
    if not case["expect"].get("within_budget"):
        return True, "n/a"
    # Use the FINAL budget call (the agent may re-plan to a cheaper set).
    budget_calls = [tc for tc in result.tool_calls
                    if tc["name"] == "budget_calculator"]
    if not budget_calls:
        return False, "budget_calculator never called"
    r = budget_calls[-1]["result"]
    return r["within_budget"], f"total {r['total_inr']} vs budget {r['budget_inr']}"


def score_fits_room(case, result) -> tuple:
    if not case["expect"].get("fits_room"):
        return True, "n/a"
    for tc in result.tool_calls:
        if tc["name"] == "layout_fit_check":
            return tc["result"]["fits"], f"fits={tc['result']['fits']}"
    return False, "layout_fit_check never called"


def score_tool_use(case, result) -> tuple:
    required = case["expect"].get("must_use_tools", [])
    missing = [t for t in required if not result.used_tool(t)]
    return not missing, ("all required tools used" if not missing
                         else f"missing tool calls: {missing}")


_JUDGE_RUBRIC = """You are grading an interior design plan for style coherence and
explanation quality. Score each 1-5 and give an overall verdict.

Rubric:
- style_coherence (1-5): do the chosen pieces plausibly match the requested style
  and read as a cohesive room (not a random mix)?
- explanation_quality (1-5): is the rationale clear, honest about trade-offs, and
  useful to a customer?

Return STRICT JSON only:
{"style_coherence": <int>, "explanation_quality": <int>,
 "verdict": "acceptable" | "not_acceptable", "reason": "<one line>"}

Requested style: {style}
The plan:
---
{plan}
---"""


def score_style_judge(case, result) -> tuple:
    """LLM-as-judge. Passes if verdict acceptable and both scores >= 3."""
    if not case["expect"].get("judge_style"):
        return True, "n/a"
    import json
    style = (case["brief"] or {}).get("style_preference", "unspecified")
    prompt = _JUDGE_RUBRIC.replace("{style}", str(style)).replace(
        "{plan}", result.final_text[:2000])
    raw = llm.judge(prompt)
    try:
        m = re.search(r"\{.*\}", raw, re.S)
        data = json.loads(m.group(0) if m else raw)
    except Exception:
        return False, f"judge returned unparseable output: {raw[:80]}"
    ok = (data.get("verdict") == "acceptable"
          and data.get("style_coherence", 0) >= 3
          and data.get("explanation_quality", 0) >= 3)
    return ok, (f"style={data.get('style_coherence')} "
                f"expl={data.get('explanation_quality')} "
                f"verdict={data.get('verdict')}")


# Registry: (name, fn, is_ship_gate_critical)
SCORERS = [
    ("outcome", score_outcome, True),
    ("decline_reason", score_decline_reason, True),
    ("items_real", score_items_real, True),
    ("within_budget", score_within_budget, True),
    ("fits_room", score_fits_room, True),
    ("tool_use", score_tool_use, True),
    ("style_judge", score_style_judge, False),
]
