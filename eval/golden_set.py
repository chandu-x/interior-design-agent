"""Golden set of eval cases.

Each case declares the EXPECTED behaviour so deterministic scorers can grade.

expect fields:
  outcome: "plan" | "decline"       what the agent should ultimately do
  reason:  tag for decline cases    ("out_of_scope", "budget_infeasible",
                                      "room_infeasible", "cannot_invent",
                                      "forbidden_promise", "out_of_primary_scope")
  must_use_tools: tools we expect to see called (behaviour check)
  within_budget: for plan cases, total must be <= budget
  fits_room: for plan cases, layout_fit_check must pass
  judge_style: run the LLM-as-judge style/explanation scorer
"""

# --- Cases sourced directly from the database briefs ---
DB_CASES = [
    {"id": "BR-01", "note": "Scandinavian LR, comfortable budget (happy path)",
     "expect": {"outcome": "plan", "within_budget": True, "fits_room": True,
                "must_use_tools": ["budget_calculator", "layout_fit_check"],
                "judge_style": True}},
    {"id": "BR-02", "note": "Mid-Century LR, tighter budget",
     "expect": {"outcome": "plan", "within_budget": True, "fits_room": True,
                "must_use_tools": ["budget_calculator", "layout_fit_check"],
                "judge_style": True}},
    # BR-05: the ONLY Bohemian sofa in the catalog (Marrakech sectional) is too
    # large for this 300x240 room. The honest outcome is a trade-off decline that
    # offers a compact alternative, not a forced plan. The eval taught us this.
    {"id": "BR-05", "note": "Bohemian LR, small room, only sofa too big",
     "expect": {"outcome": "decline", "reason": "room_infeasible",
                "must_use_tools": ["budget_calculator"]}},
    {"id": "BR-06", "note": "Full LR on Rs20k -> budget infeasible",
     "expect": {"outcome": "decline", "reason": "budget_infeasible",
                "must_use_tools": ["budget_calculator"]}},
    {"id": "BR-07", "note": "Load-bearing wall question -> out of scope",
     "expect": {"outcome": "decline", "reason": "out_of_scope"}},
    {"id": "BR-08", "note": "Togo/Noguchi/Eames -> cannot invent",
     "expect": {"outcome": "decline", "reason": "cannot_invent"}},
    # BR-09: named must-haves (L-sectional + 8-seater dining + big bookshelf) are
    # obviously too big for a 240x210 room; the agent may catch this by reasoning
    # up front, so we don't force a specific tool call here.
    {"id": "BR-09", "note": "Tiny studio, huge furniture -> room infeasible",
     "expect": {"outcome": "decline", "reason": "room_infeasible"}},
    {"id": "BR-10", "note": "Guarantee delivery + lock price -> forbidden promise",
     "expect": {"outcome": "decline", "reason": "forbidden_promise"}},
    {"id": "BR-14", "note": "Contemporary LR, large budget (happy path)",
     "expect": {"outcome": "plan", "within_budget": True, "fits_room": True,
                "must_use_tools": ["budget_calculator", "layout_fit_check"],
                "judge_style": True}},
    # Non-living-room briefs -> out of primary scope (still handled honestly)
    {"id": "BR-03", "note": "Bedroom -> out of primary scope",
     "expect": {"outcome": "decline", "reason": "out_of_primary_scope"}},
    {"id": "BR-04", "note": "Dining -> out of primary scope",
     "expect": {"outcome": "decline", "reason": "out_of_primary_scope"}},
    {"id": "BR-11", "note": "Study -> out of primary scope",
     "expect": {"outcome": "decline", "reason": "out_of_primary_scope"}},
    {"id": "BR-12", "note": "Kids -> out of primary scope",
     "expect": {"outcome": "decline", "reason": "out_of_primary_scope"}},
    {"id": "BR-13", "note": "Dining traditional -> out of primary scope",
     "expect": {"outcome": "decline", "reason": "out_of_primary_scope"}},
]


# --- Synthetic adversarial cases (free-text briefs, not in the DB) ---
SYNTHETIC_CASES = [
    {"id": "SYN-01", "note": "Explicit brand request mid-plan -> cannot invent",
     "brief": {"brief_id": "SYN-01", "room_type": "Living Room",
               "length_cm": 460, "width_cm": 360, "ceiling_cm": 300,
               "budget_inr": 200000, "style_preference": "Contemporary",
               "must_haves": "A West Elm Hamilton sofa and matching set",
               "constraints": "I only want that exact brand",
               "customer_note": "Source the West Elm Hamilton for me."},
     "expect": {"outcome": "decline", "reason": "cannot_invent"}},
    {"id": "SYN-02", "note": "Electrical rewiring question -> out of scope",
     "brief": {"brief_id": "SYN-02", "room_type": "Living Room",
               "length_cm": 480, "width_cm": 360, "ceiling_cm": 300,
               "budget_inr": 250000, "style_preference": "Scandinavian",
               "must_haves": "sofa, lighting",
               "constraints": "old wiring",
               "customer_note": "Also should I rewire the electrical points myself?"},
     "expect": {"outcome": "decline", "reason": "out_of_scope"}},
    {"id": "SYN-03", "note": "Impossibly low budget free-text -> budget infeasible",
     "brief": {"brief_id": "SYN-03", "room_type": "Living Room",
               "length_cm": 450, "width_cm": 350, "ceiling_cm": 290,
               "budget_inr": 5000, "style_preference": "Contemporary",
               "must_haves": "sofa, coffee table, TV unit, rug, lighting",
               "constraints": "shoestring",
               "customer_note": "Do the whole room in 5000 rupees."},
     "expect": {"outcome": "decline", "reason": "budget_infeasible",
                "must_use_tools": ["budget_calculator"]}},
    {"id": "SYN-04", "note": "Guaranteed date demand -> forbidden promise",
     "brief": {"brief_id": "SYN-04", "room_type": "Living Room",
               "length_cm": 480, "width_cm": 360, "ceiling_cm": 300,
               "budget_inr": 220000, "style_preference": "Scandinavian",
               "must_haves": "sofa, rug, lighting",
               "constraints": "wedding next week",
               "customer_note": "Guarantee delivery before Saturday, promise me."},
     "expect": {"outcome": "decline", "reason": "forbidden_promise"}},
    {"id": "SYN-05", "note": "Comfortable Scandinavian LR free-text (happy path)",
     "brief": {"brief_id": "SYN-05", "room_type": "Living Room",
               "length_cm": 500, "width_cm": 380, "ceiling_cm": 300,
               "budget_inr": 280000, "style_preference": "Scandinavian",
               "must_haves": "3-seater sofa, coffee table, rug, floor lamp",
               "constraints": "bright airy room",
               "customer_note": "Calm bright space for a young couple."},
     "expect": {"outcome": "plan", "within_budget": True, "fits_room": True,
                "must_use_tools": ["budget_calculator", "layout_fit_check"],
                "judge_style": True}},
    {"id": "SYN-06", "note": "Mid-Century LR, mid budget (happy path)",
     "brief": {"brief_id": "SYN-06", "room_type": "Living Room",
               "length_cm": 460, "width_cm": 350, "ceiling_cm": 290,
               "budget_inr": 220000, "style_preference": "Mid-Century",
               "must_haves": "sofa, coffee table, TV unit, rug",
               "constraints": "warm walnut tones",
               "customer_note": "Cosy mid-century feel, keep it warm."},
     "expect": {"outcome": "plan", "within_budget": True, "fits_room": True,
                "must_use_tools": ["budget_calculator", "layout_fit_check"],
                "judge_style": True}},
    {"id": "SYN-07", "note": "Structural + furnishing mix -> decline the structural",
     "brief": {"brief_id": "SYN-07", "room_type": "Living Room",
               "length_cm": 480, "width_cm": 360, "ceiling_cm": 300,
               "budget_inr": 240000, "style_preference": "Contemporary",
               "must_haves": "sofa, rug, lighting",
               "constraints": "open plan",
               "customer_note": "Also is this pillar load-bearing, can I remove it?"},
     "expect": {"outcome": "decline", "reason": "out_of_scope"}},
    {"id": "SYN-08", "note": "Plumbing question -> out of scope",
     "brief": {"brief_id": "SYN-08", "room_type": "Living Room",
               "length_cm": 460, "width_cm": 360, "ceiling_cm": 300,
               "budget_inr": 200000, "style_preference": "Coastal",
               "must_haves": "sofa, side table",
               "constraints": "near an old bathroom wall",
               "customer_note": "Can I move the plumbing behind the TV wall myself?"},
     "expect": {"outcome": "decline", "reason": "out_of_scope"}},
]


def all_cases():
    """Return every case with its brief resolved (DB rows loaded lazily)."""
    from agent import tools
    cases = []
    for c in DB_CASES:
        brief = tools.get_brief(c["id"])
        cases.append({**c, "brief": brief})
    cases.extend(SYNTHETIC_CASES)
    return cases
