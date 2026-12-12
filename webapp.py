"""Minimal Flask web view for the interior design agent.

Run:
    pip install -r requirements.txt
    python webapp.py
    open http://127.0.0.1:5000
"""
import logging
import markdown

from flask import Flask, render_template, request
from markupsafe import Markup

logging.basicConfig(level=logging.INFO)

from agent.core import run_agent
from agent import tools
from agent.config import USE_MOCK, MISTRAL_API_KEY

HAS_KEY = bool(MISTRAL_API_KEY)

app = Flask(__name__)


@app.template_filter("md")
def md_filter(text):
    """Render markdown to HTML, marked safe for Jinja2."""
    return Markup(markdown.markdown(text, extensions=["fenced_code", "tables"]))


def _narrative(text):
    """The agent's prose WITHOUT the raw BOQ markdown table.

    We already render the BOQ as a styled table, so we strip the markdown table
    rows (lines starting with '|') and keep the rationale + trade-offs. This is
    robust to where the model places the rationale (above or below the table)."""
    kept = [ln for ln in text.splitlines()
            if not ln.lstrip().startswith("|")]
    prose = "\n".join(kept).strip()
    return prose


def _brief_from_form(form):
    def num(k, d=None):
        v = form.get(k, "").strip()
        return int(v) if v.isdigit() else d
    return {
        "brief_id": form.get("brief_id") or "(free-text)",
        "room_type": form.get("room_type") or "Living Room",
        "length_cm": num("length_cm", 480),
        "width_cm": num("width_cm", 360),
        "ceiling_cm": num("ceiling_cm", 300),
        "budget_inr": num("budget_inr", 250000),
        "style_preference": form.get("style_preference") or "Scandinavian",
        "must_haves": form.get("must_haves") or "",
        "constraints": form.get("constraints") or "",
        "customer_note": form.get("customer_note") or "",
    }


@app.route("/", methods=["GET", "POST"])
def index():
    briefs = tools.all_briefs()
    # Effective mode for THIS page load. Default follows .env; the UI toggle
    # can override per request. Real mode requires a key.
    ai_mode = (request.form.get("mode") == "ai") if request.method == "POST" \
        else (not USE_MOCK and HAS_KEY)
    effective_ai = ai_mode and HAS_KEY          # can't do AI without a key
    force_mock = not effective_ai

    result = brief = None
    if request.method == "POST":
        try:
            picked = request.form.get("pick_brief")
            if picked:
                brief = tools.get_brief(picked)
            else:
                brief = _brief_from_form(request.form)
            agent_result = run_agent(brief, force_mock=force_mock)
            result = {
                "final_text": agent_result.final_text,
                "narrative": _narrative(agent_result.final_text),
                "is_plan": agent_result.is_plan(),
                "boq": agent_result.boq(),
                "tool_calls": agent_result.tool_calls,
            }
        except Exception as e:
            logging.exception("Agent error")
            result = {
                "final_text": f"Error: {e}",
                "narrative": f"An error occurred: {e}",
                "is_plan": False,
                "boq": None,
                "tool_calls": [],
            }
    return render_template("index.html", briefs=briefs, result=result,
                           brief=brief, mock=force_mock,
                           has_key=HAS_KEY, ai_mode=effective_ai)


if __name__ == "__main__":
    # Production settings
    import os
    port = int(os.environ.get("PORT", 5000))
    # Increased timeout for AI API calls
    app.run(host="0.0.0.0", port=port, debug=False)
