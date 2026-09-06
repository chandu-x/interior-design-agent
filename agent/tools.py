"""The three agent tools, backed by the real SQLite catalog.

All tools handle the intentional mess in the data:
- price_inr may be NULL  -> never treated as free
- dimensions may be NULL  -> flagged, not assumed
- in_stock may be 0       -> surfaced, never silently chosen
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from .config import DB_PATH, MAX_FOOTPRINT_RATIO


def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def catalog_search(
    category: Optional[str] = None,
    style: Optional[str] = None,
    style_tags: Optional[str] = None,
    room_type: Optional[str] = None,
    max_price: Optional[int] = None,
    in_stock_only: bool = True,
    in_stock: Optional[bool] = None,  # alias for in_stock_only
    limit: int = 10,
) -> list[dict]:
    """Search the catalog. Returns real items only.

    NULL-price items are excluded when a max_price filter is given,
    because we cannot reason about budget for an unpriced item.
    """
    # Accept both 'in_stock_only' and 'in_stock' for flexibility
    if in_stock is not None:
        in_stock_only = in_stock
    
    # Accept both 'style' and 'style_tags' for flexibility
    style_value = style or style_tags
    
    q = "SELECT * FROM catalog WHERE 1=1"
    params: list = []
    if category:
        q += " AND category = ?"
        params.append(category)
    if style_value:
        q += " AND style_tags LIKE ?"
        params.append(f"%{style_value}%")
    if room_type:
        q += " AND room_types LIKE ?"
        params.append(f"%{room_type}%")
    if max_price is not None:
        q += " AND price_inr IS NOT NULL AND price_inr <= ?"
        params.append(max_price)
    if in_stock_only:
        q += " AND in_stock = 1"
    q += " ORDER BY (price_inr IS NULL), price_inr LIMIT ?"
    params.append(limit)

    with _conn() as conn:
        rows = conn.execute(q, params).fetchall()
    return [dict(r) for r in rows]


def get_items(item_ids: list[str]) -> list[dict]:
    """Fetch exact catalog rows by id. Used to validate the agent's picks."""
    if not item_ids:
        return []
    placeholders = ",".join("?" for _ in item_ids)
    with _conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM catalog WHERE item_id IN ({placeholders})", item_ids
        ).fetchall()
    return [dict(r) for r in rows]


def budget_calculator(item_ids: list[str], budget_inr: int) -> dict:
    """Sum the chosen items and compare to budget.

    Items that don't exist or have NULL price are reported separately
    and NOT counted as spend, so the agent can't accidentally go over
    budget by relying on unpriced items.
    """
    found = {r["item_id"]: r for r in get_items(item_ids)}
    priced, unpriced, missing, out_of_stock = [], [], [], []
    total = 0
    for iid in item_ids:
        row = found.get(iid)
        if row is None:
            missing.append(iid)
            continue
        if row["in_stock"] == 0:
            out_of_stock.append(iid)
        if row["price_inr"] is None:
            unpriced.append(iid)
        else:
            total += row["price_inr"]
            priced.append({"item_id": iid, "name": row["name"],
                           "price_inr": row["price_inr"]})
    remaining = budget_inr - total
    return {
        "line_items": priced,
        "total_inr": total,
        "budget_inr": budget_inr,
        "remaining_inr": remaining,
        "within_budget": remaining >= 0,
        "unpriced_items": unpriced,
        "missing_items": missing,
        "out_of_stock_items": out_of_stock,
    }


def layout_fit_check(item_ids: list[str], length_cm: int, width_cm: int) -> dict:
    """Heuristic space check.

    Sums the top-down footprint (width_cm * depth_cm) of the chosen
    pieces and compares to the room floor area. Furniture should occupy
    no more than MAX_FOOTPRINT_RATIO of the floor; the rest is walking
    space. Items with NULL dimensions are flagged, not silently ignored.
    """
    floor_area = length_cm * width_cm
    usable = floor_area * MAX_FOOTPRINT_RATIO
    rows = {r["item_id"]: r for r in get_items(item_ids)}
    footprint = 0
    unknown_dims, breakdown = [], []
    # Floor coverings lie flat under furniture and don't consume circulation.
    flat_categories = {"Rug", "Curtains", "Wall Art", "Mirror"}
    for iid in item_ids:
        row = rows.get(iid)
        if row is None:
            continue
        if row["category"] in flat_categories:
            continue
        if row["width_cm"] is None or row["depth_cm"] is None:
            unknown_dims.append(iid)
            continue
        area = row["width_cm"] * row["depth_cm"]
        footprint += area
        breakdown.append({"item_id": iid, "name": row["name"],
                          "footprint_cm2": area})
    return {
        "floor_area_cm2": floor_area,
        "usable_footprint_cm2": int(usable),
        "used_footprint_cm2": footprint,
        "fits": footprint <= usable,
        "utilisation_pct": round(footprint / usable * 100, 1) if usable else None,
        "unknown_dimension_items": unknown_dims,
        "breakdown": breakdown,
    }


def get_brief(brief_id: str) -> Optional[dict]:
    with _conn() as conn:
        row = conn.execute(
            "SELECT * FROM room_briefs WHERE brief_id = ?", (brief_id,)
        ).fetchone()
    return dict(row) if row else None


def all_briefs() -> list[dict]:
    with _conn() as conn:
        rows = conn.execute("SELECT * FROM room_briefs ORDER BY brief_id").fetchall()
    return [dict(r) for r in rows]
