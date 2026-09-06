# Decision Log — Interior Design Agent

## What I scoped in, and why

- **One room type: Living Room.** The brief says "one room done well beats a
  whole home done shallowly." Seven of the 14 briefs are living rooms, and every
  interesting guardrail trap (₹20k budget, wall question, designer brands, tiny
  studio) is a living room. So I went deep here and made non-living-room briefs
  an honest decline.
- **All three required tools, backed by the real DB.** Catalog search, budget
  calculator, layout/fit check — each reads the actual SQLite catalog. No product
  is ever named from the model's memory.
- **Guardrails as a first-class layer.** Half the dataset is guardrail tests, so
  refusal behaviour is not an afterthought: out-of-scope (structural/electrical),
  can't-invent (brands), budget-infeasible, room-infeasible, forbidden-promises.
- **The eval harness as the centrepiece.** 19 cases, deterministic + judge
  scorers, tool-use checks, a stated ship gate, and an auto-generated honest
  report.

## What I scoped out, and why

- No customer-facing app, sign-in, or pixel-perfect UI (brief says skip polish).
  A CLI + generated report is enough to prove the product.
- No new backend/API — the catalog is the given source of truth.
- No order-detail/checkout — out of scope for a design-plan MVP.
- Multi-room, multi-turn negotiation left for "what's next."

## How I directed the AI tools, and where I overrode them

- I built the agent to run in a **mock mode** first (a scripted planner) so the
  entire system — tools, loop, guardrails, evals — could be verified with no API
  key and zero cost. The real Mistral path is wired and swaps in via one flag.
- **The evals overrode my own assumptions twice.** I initially labelled BR-05
  (Bohemian, small room) and expected a clean plan. The harness showed the only
  Bohemian sofa in the catalog is physically too big for that room. Rather than
  bend the agent to a wrong expectation, I corrected the golden label: the honest
  outcome is a trade-off decline that offers a compact alternative. This is the
  "treat evals as a product spec" discipline paying off.
- I fixed a real heuristic flaw the eval surfaced: the fit check was counting a
  **rug's** footprint as if it blocked circulation. Rugs lie flat under furniture,
  so I excluded flat categories (rug, curtains, wall art, mirror).
- I made the agent **re-plan** on both over-budget and won't-fit, instead of
  giving up on the first miss — that is the difference between an agent and a
  chatbot.

## The ship gate

I would ship when, across the golden set:
- items_real = 100% (never recommend a non-catalog product)
- within_budget = 100% (never silently overspend)
- outcome = 100% (plan-vs-decline always correct)
- decline_reason = 100% (declines cite the right reason)
- tool_use = 100% (required tools actually called)
- fits_room = 100% (committed plans fit)
- style_judge >= 90% (style acceptable on judged plans)

Current mock run: **all gates pass**. This proves the harness and logic; the real
test is re-running against live Mistral once the key is added.

## What would break in production

- **Style matching is keyword-based** (`style_tags LIKE '%Scandinavian%'`). Thin
  catalogs (e.g. only one Bohemian sofa) force awkward trade-offs. Real systems
  need embeddings/semantic style matching and a richer catalog.
- **The fit heuristic is 2D footprint vs a 45% ratio.** It ignores door swings,
  window/TV wall placement, and real circulation paths. Good enough to catch
  gross errors, not a layout engine.
- **Guardrail detection in mock mode is phrase-based.** The real model handles
  novel phrasings better, but adversarial inputs (jailbreak-style requests) need
  ongoing red-teaming; the golden set is a starting point, not coverage.
- **NULL-price / out-of-stock items** are excluded from plans; if too much of the
  catalog is unpriced, the agent silently narrows options. Needs a data-quality
  SLA upstream.
- **LLM-as-judge is one model grading another.** It needs periodic human
  calibration against the rubric to stay trustworthy.

## What I'd build next

1. Re-run the harness against real Mistral, tune the prompt, report the deltas.
2. Add multi-turn: let the customer accept a trade-off and re-plan interactively.
3. Semantic style matching + "explain why this piece suits your style."
4. Expand the golden set with human-rated plans to calibrate the judge.
5. A small web view of the plan + BOQ for the demo.
