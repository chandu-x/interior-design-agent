# Interior Design Agent — APM Build Challenge

An agentic AI that turns a customer's **living-room** brief into a budget-fit
design plan using only real catalog products, then proves it works with an eval
harness.

## Live Demo

🚀 **[Try the Live Demo](https://interior-design-agent-7rct.onrender.com)**

**Note**: The live demo uses Mock mode by default for reliability on free tier hosting. AI mode works but may take 30-60 seconds per request. For best experience, use mock mode or run locally with real AI.

## What it does

Given a room brief (room, size, budget, style, must-haves), the agent:
1. searches the real SQLite catalog (never invents products),
2. tracks spend with a budget tool and re-plans instead of overspending,
3. checks that pieces physically fit the room with walking space,
4. returns a design rationale + an itemised Bill of Quantities (BOQ), and
5. **declines honestly** when a request is out of scope, impossible, or forbidden.

Scope: **Living Room, done deep.** Other room types are declined honestly and
routed to a human designer.

## Run it in under 5 minutes

```bash
cd interior-design-agent
pip install -r requirements.txt        # only python-dotenv needed for mock mode

# Run the agent on a brief (mock mode works with NO API key):
python run.py BR-01
python run.py --list

# Run the full evaluation harness (writes EVAL_REPORT.md):
python -m eval.harness
```

### Using real Mistral (optional, recommended for the live demo)

```bash
cp .env.example .env
# edit .env: set MISTRAL_API_KEY=... and USE_MOCK=false
pip install mistralai
python -m eval.harness    # same harness, now against the real model
```

## Deploy to Render (One-Click)

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/YOUR_USERNAME/interior-design-agent)

**Steps:**
1. Click the Deploy button above
2. Create a free Render account
3. Add your `MISTRAL_API_KEY` in the environment variables
4. Deploy! Your app will be live at `https://your-app-name.onrender.com`

## The three tools (in `agent/tools.py`)

| Tool | What it does | Handles the mess |
|---|---|---|
| `catalog_search` | filter by category/style/room/price/stock | excludes NULL-price items when budgeting; skips out-of-stock by default |
| `budget_calculator` | sum picks vs budget, report remaining | never counts NULL-price items as free; flags missing/OOS |
| `layout_fit_check` | footprint vs usable floor heuristic | ignores flat items (rugs); flags NULL dimensions |

## The eval harness (in `eval/`)

- `golden_set.py` — 19 cases: 14 DB briefs + 5 synthetic adversarial/free-text.
- `scorers.py` — deterministic scorers (outcome, decline reason, items real,
  within budget, fits room, tool-use) + one **LLM-as-judge** for style/explanation.
- `harness.py` — runs everything, checks the **ship gate**, writes an honest report.

See `DECISION_LOG.md` for scope, trade-offs, and what would break in production.
