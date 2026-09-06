"""CLI: run the interior design agent on a brief.

Usage:
  python run.py BR-01          # run a brief from the database
  python run.py --list         # list available briefs
"""
import sys

from agent.core import run_agent
from agent import tools


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    if argv[0] == "--list":
        for b in tools.all_briefs():
            print(f"{b['brief_id']}  {b['room_type']:<12} "
                  f"Rs{b['budget_inr']:<7} {b['style_preference']}")
        return

    brief_id = argv[0]
    brief = tools.get_brief(brief_id)
    if not brief:
        print(f"No brief {brief_id}. Use --list to see options.")
        return

    print(f"\n=== Running agent on {brief_id} ===\n")
    result = run_agent(brief)

    print("--- Tool calls ---")
    for tc in result.tool_calls:
        print(f"  {tc['name']}({tc['arguments']})")
    print("\n--- Agent output ---\n")
    print(result.final_text)


if __name__ == "__main__":
    main(sys.argv[1:])
