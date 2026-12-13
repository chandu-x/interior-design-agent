"""The agent loop: brief -> (tool calls)* -> final plan or decline."""
from __future__ import annotations

import json
from dataclasses import dataclass, field

from . import llm
from .prompts import SYSTEM_PROMPT
from .tool_specs import TOOL_SCHEMAS, run_tool

MAX_STEPS = 8  # keep API calls low for free-tier rate limits


@dataclass
class AgentResult:
    final_text: str
    tool_calls: list = field(default_factory=list)   # [{name, arguments, result}]
    transcript: list = field(default_factory=list)

    def used_tool(self, name: str) -> bool:
        return any(tc["name"] == name for tc in self.tool_calls)

    def is_plan(self) -> bool:
        t = self.final_text.lower()
        return "| item |" in t or "running total" in t

    def boq(self) -> dict | None:
        """Structured plan from the final budget_calculator call, for the UI."""
        if not self.is_plan():
            return None
        calls = [tc for tc in self.tool_calls if tc["name"] == "budget_calculator"]
        if not calls:
            return None
        return calls[-1]["result"]


def format_brief(brief: dict) -> str:
    """Render a room_briefs row (or free-text dict) into the user message."""
    return (
        f"Room brief {brief.get('brief_id', '(free-text)')}\n"
        f"room_type: {brief.get('room_type')}\n"
        f"length_cm: {brief.get('length_cm')}\n"
        f"width_cm: {brief.get('width_cm')}\n"
        f"ceiling_cm: {brief.get('ceiling_cm')}\n"
        f"budget_inr: {brief.get('budget_inr')}\n"
        f"style_preference: {brief.get('style_preference')}\n"
        f"must_haves: {brief.get('must_haves')}\n"
        f"constraints: {brief.get('constraints')}\n"
        f"customer_note: {brief.get('customer_note')}\n"
    )


def run_agent(brief: dict, force_mock=None) -> AgentResult:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": format_brief(brief)},
    ]
    result = AgentResult(final_text="", transcript=messages)

    for _ in range(MAX_STEPS):
        msg = llm.chat(messages, tools=TOOL_SCHEMAS, force_mock=force_mock)
        messages.append(msg)
        calls = msg.get("tool_calls")
        if not calls:
            result.final_text = msg.get("content", "")
            return result
        for tc in calls:
            name = tc["function"]["name"]
            args = tc["function"]["arguments"]
            output = run_tool(name, args)
            result.tool_calls.append({
                "name": name,
                "arguments": json.loads(args) if isinstance(args, str) else args,
                "result": output,
            })
            messages.append({
                "role": "tool",
                "name": name,
                "tool_call_id": tc.get("id", name),
                "content": json.dumps(output, default=str),
            })

    result.final_text = "Stopped after max reasoning steps without a final plan."
    return result
