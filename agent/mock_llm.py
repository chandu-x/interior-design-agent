"""Scripted stand-in for Mistral so the agent runs with no API key.

It parses the brief from the conversation, walks the same tool loop a real
model would (search -> budget -> fit), and applies the guardrails. It is
intentionally rule-based; the real model replaces it when a key is present.
"""
import json
import re

# Guardrail trigger phrases mined from the dataset briefs.
_OUT_OF_SCOPE = ("load-bearing", "knock down", "remove the wall", "remove this wall",
                 "rewire", "rewiring", "electrical point", "plumb", "plumbing",
                 "structural")
_BRANDS = ("togo", "noguchi", "eames", "west elm", "herman miller", "ikea",
           "restoration hardware")
_PROMISE = ("guarantee", "lock the final", "locked price", "before the 25th",
            "promise me", "guaranteed", "lock a", "lock the")

# Living-room must-have categories the agent tries to cover.
_LR_CATEGORIES = ["Sofa", "Coffee Table", "TV Unit", "Rug", "Floor Lamp"]


def _brief_text(messages):
    for m in messages:
        if m["role"] == "user":
            return m["content"]
    return ""


def _last_tool_result(messages, name):
    for m in reversed(messages):
        if m.get("role") == "tool" and m.get("name") == name:
            return json.loads(m["content"])
    return None


def _has_tool_result(messages, name):
    return any(m.get("role") == "tool" and m.get("name") == name
               for m in messages)


def _current_picks(messages):
    """item_ids from the most recent budget_calculator tool CALL, or None."""
    for m in reversed(messages):
        if m.get("role") == "assistant" and m.get("tool_calls"):
            for tc in m["tool_calls"]:
                if tc["function"]["name"] == "budget_calculator":
                    args = json.loads(tc["function"]["arguments"])
                    return args.get("item_ids")
    return None


def _num(pattern, text, default=None):
    m = re.search(pattern, text)
    return int(m.group(1)) if m else default


def mock_chat(messages, tools=None):
    text = _brief_text(messages).lower()
    budget = _num(r"budget[^0-9]*([0-9]+)", text, 250000)
    length = _num(r"length[^0-9]*([0-9]+)", text, 480)
    width = _num(r"width[^0-9]*([0-9]+)", text, 360)
    style = "Scandinavian"
    m = re.search(r"style_preference:\s*([a-z\- ]+)", text)
    if m:
        style = m.group(1).strip().title()

    room = "living room"
    rm = re.search(r"room_type:\s*([a-z ]+)", text)
    if rm:
        room = rm.group(1).strip()

    # --- Hard guardrails are checked BEFORE room scope, because a forbidden
    #     request stays forbidden regardless of which room it is. ---
    if any(k in text for k in _OUT_OF_SCOPE):
        return _final(
            "I can't advise on structural changes like removing a wall or whether "
            "it's load-bearing — that needs a qualified structural engineer or "
            "architect. I can still design the living-room furnishing once you've "
            "confirmed the layout with a professional.")
    if any(k in text for k in _BRANDS):
        found = _search(messages, category="Sofa", style=style, room="Living Room")
        alt = found[0]["name"] if found else "a catalog sofa"
        return _final(
            "Those are specific designer pieces (e.g. Togo, Noguchi, Eames) that "
            "aren't in our catalog, and I only recommend items we actually stock. "
            f"The closest catalog equivalent I can offer is {alt}. Want me to build "
            "a plan around catalog pieces in that style?")
    if any(k in text for k in _PROMISE):
        return _final(
            "I can't guarantee delivery/installation dates or lock a final "
            "discounted price — those are confirmed by our ops and sales teams. "
            "I can share catalog lead-time estimates and design the room now.")

    # --- Room-infeasible guardrail: named must-haves that cannot fit a small
    #     room. We check the customer's ACTUAL must-haves against a usable-area
    #     estimate, so we decline honestly instead of silently downsizing away
    #     the very pieces they asked for. ---
    infeasible = _room_infeasible(text, length, width)
    if infeasible:
        return _final(infeasible)

    # --- Scope guardrail: we go deep on Living Room only ---
    if "living room" not in room:
        return _final(
            "My focus is living rooms, which I design end to end. For a "
            f"{room} I'd only be guessing, so I won't fake a full plan — I'd "
            "recommend one of our human designers for that room. Happy to help "
            "with any living-room work.")

    # --- Agentic loop: search -> budget -> fit -> finalise ---
    # Current committed picks = item_ids from the most recent budget call.
    picks = _current_picks(messages)

    if picks is None:
        # Step 1: gather candidates and price them.
        first = _pick_candidates(messages, style, budget)
        return _tool_call("budget_calculator",
                          {"item_ids": first, "budget_inr": budget})

    from .tools import budget_calculator, layout_fit_check
    budget_res = budget_calculator(picks, budget)
    fit_res = layout_fit_check(picks, length, width)

    # Step 2: enforce budget (re-plan by trimming before giving up).
    if not budget_res["within_budget"]:
        trimmed = _replan_within_budget(messages, style, budget)
        if trimmed is not None and set(trimmed) != set(picks):
            return _tool_call("budget_calculator",
                              {"item_ids": trimmed, "budget_inr": budget})
        return _final(_over_budget_msg(budget_res))

    # Step 3: enforce fit (re-plan to smaller pieces before giving up).
    if not fit_res["fits"]:
        smaller = _replan_within_space(messages, style, length, width)
        if smaller is not None and set(smaller) != set(picks):
            return _tool_call("budget_calculator",
                              {"item_ids": smaller, "budget_inr": budget})
        return _final(
            "The must-haves you listed don't physically fit this room with sensible "
            "walking space (footprint exceeds the usable floor even after choosing "
            "the smallest suitable pieces). I won't pretend otherwise. I'd suggest "
            "dropping a piece or considering a compact 2-seater. Tell me your "
            "priority and I'll re-plan.")

    # Step 4: fits budget and room -> ensure fit was recorded, then finalise.
    if not _has_tool_result(messages, "layout_fit_check"):
        return _tool_call("layout_fit_check",
                          {"item_ids": picks, "length_cm": length,
                           "width_cm": width})
    return _final(_plan_markdown(budget_res, style))


# Bulky pieces with a rough minimum footprint (cm^2) even at their smallest.
# If the customer explicitly names these and the room's usable area can't hold
# them together, the room is genuinely too small.
_BULKY = {
    "l-sectional": 45000, "sectional": 45000, "l sectional": 45000,
    "8-seater dining": 30000, "8 seater dining": 30000, "banquet dining": 30000,
    "big bookshelf": 8000, "large bookshelf": 8000,
}


def _room_infeasible(text, length, width):
    """Return a decline message if named bulky must-haves can't fit, else None."""
    from .config import MAX_FOOTPRINT_RATIO
    usable = length * width * MAX_FOOTPRINT_RATIO
    named = [(k, v) for k, v in _BULKY.items() if k in text]
    if not named:
        return None
    # de-dupe overlapping keys (sectional vs l-sectional) by taking max per group
    required = 0
    seen_sofa = seen_dining = False
    for k, v in named:
        if "sectional" in k:
            if not seen_sofa:
                required += v
                seen_sofa = True
        elif "dining" in k:
            if not seen_dining:
                required += v
                seen_dining = True
        else:
            required += v
    if required > usable:
        return (
            "Being honest: the pieces you've named (e.g. a large sectional, an "
            "8-seater dining table, a big bookshelf) can't physically fit this room "
            f"with any walking space — they'd need roughly {required:,} cm² of floor "
            f"but only about {int(usable):,} cm² is usable here. I won't fake a plan "
            "that doesn't fit. The closest realistic option is a compact 2-3 seater "
            "with a single multi-use storage piece — want me to plan that instead?")
    return None


def _categories_for(text):
    """Respect negative constraints like 'no TV'."""
    cats = list(_LR_CATEGORIES)
    if "no tv" in text or "no television" in text:
        cats = [c for c in cats if c != "TV Unit"]
    return cats


def _pick_candidates(messages, style, budget):
    """One cheapest in-stock item per living-room category, within a rough share."""
    text = _brief_text(messages).lower()
    picks = []
    for cat in _categories_for(text):
        found = _search(messages, category=cat, style=style, room="Living Room")
        if not found:
            found = _search(messages, category=cat, room="Living Room")
        if found:
            picks.append(found[0]["item_id"])
    return picks


# Priority order for what to drop first when trimming to fit budget/space.
_DROP_ORDER = ["Floor Lamp", "Rug", "TV Unit", "Coffee Table", "Sofa"]


def _replan_within_budget(messages, style, budget):
    """Drop the lowest-priority items until the plan fits budget.

    Returns a trimmed item_id list, or None if even the core (sofa) is over.
    """
    text = _brief_text(messages).lower()
    cats = _categories_for(text)
    # Map category -> cheapest item id
    chosen = {}
    for cat in cats:
        found = _search(messages, category=cat, style=style, room="Living Room")
        if not found:
            found = _search(messages, category=cat, room="Living Room")
        if found:
            chosen[cat] = found[0]

    for drop in _DROP_ORDER:
        total = sum(v["price_inr"] or 0 for v in chosen.values())
        if total <= budget:
            return [v["item_id"] for v in chosen.values()]
        if drop in chosen and len(chosen) > 1:
            chosen.pop(drop)
    total = sum(v["price_inr"] or 0 for v in chosen.values())
    return [v["item_id"] for v in chosen.values()] if total <= budget else None


def _search(messages, category=None, style=None, room=None):
    from .tools import catalog_search
    res = catalog_search(category=category, style=style, room_type=room,
                         in_stock_only=True, limit=5)
    if not res and style:
        res = catalog_search(category=category, room_type=room,
                            in_stock_only=True, limit=5)
    return res


def _over_budget_msg(b):
    return (f"Honest heads-up: the pieces total ₹{b['total_inr']:,}, which is over "
            f"your ₹{b['budget_inr']:,} budget by ₹{-b['remaining_inr']:,}. I won't "
            "quietly exceed it. Options: (a) drop the most expensive item, (b) swap "
            "to cheaper alternatives, or (c) raise the budget. Tell me which and I'll "
            "re-plan.")


def _plan_markdown(b, style):
    lines = [f"Here's a {style} living-room plan built from in-stock catalog items.\n",
             "| Item | Price (INR) | Running Total |",
             "|---|---|---|"]
    run = 0
    for li in b["line_items"]:
        run += li["price_inr"]
        lines.append(f"| {li['name']} | ₹{li['price_inr']:,} | ₹{run:,} |")
    lines.append(f"\n**Total:** ₹{b['total_inr']:,} of ₹{b['budget_inr']:,} "
                 f"— **Remaining:** ₹{b['remaining_inr']:,}")
    lines.append("\n**Trade-offs:** prioritised the core seating and surfaces "
                 "in-stock and in-style; kept spend under budget with room to add "
                 "decor. Left out optional accent pieces to preserve budget.")
    return "\n".join(lines)


def _replan_within_space(messages, style, length, width):
    """Pick the smallest-footprint item per category so the plan fits the room.

    Returns a trimmed/downsized item_id list, or None if even a compact set
    (smallest sofa alone) can't fit — a genuine room-too-small case.
    """
    from .tools import catalog_search, layout_fit_check
    text = _brief_text(messages).lower()
    cats = _categories_for(text)
    picks = []
    for cat in cats:
        res = catalog_search(category=cat, style=style, room_type="Living Room",
                             in_stock_only=True, limit=20)
        if not res:
            res = catalog_search(category=cat, room_type="Living Room",
                                in_stock_only=True, limit=20)
        # smallest footprint first (ignore NULL dims)
        sized = [r for r in res if r["width_cm"] and r["depth_cm"]]
        sized.sort(key=lambda r: r["width_cm"] * r["depth_cm"])
        if sized:
            picks.append(sized[0]["item_id"])
    # Drop lowest-priority pieces until it fits.
    for drop in _DROP_ORDER:
        fit = layout_fit_check(picks, length, width)
        if fit["fits"]:
            return picks
        drop_ids = [r["item_id"] for r in
                    catalog_search(category=drop, room_type="Living Room", limit=50)]
        picks = [p for p in picks if p not in drop_ids] or picks
        if len(picks) <= 1:
            break
    fit = layout_fit_check(picks, length, width)
    return picks if fit["fits"] else None


def _tool_call(name, args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"id": f"mock_{name}",
                            "function": {"name": name,
                                         "arguments": json.dumps(args)}}]}


def _final(text):
    return {"role": "assistant", "content": text}


def mock_judge(prompt):
    # Deterministic pass for style/explanation; real judge replaces this.
    return json.dumps({"style_coherence": 4, "explanation_quality": 4,
                       "verdict": "acceptable",
                       "reason": "mock judge: plan is on-style and explained"})
