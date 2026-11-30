
"""Approval dialog for irreversible actions."""

import os
import sys


def request_approval(tool_name: str, arguments: dict) -> bool:
    """Show an action preview and request user approval."""

    # 1. Display the planned action
    print("\n--- Planned action ---", file=sys.stderr)
    print(f"Tool: {tool_name}", file=sys.stderr)

    for name, value in arguments.items():
        print(f"{name}: {value}", file=sys.stderr)

    # 2. Automatically approve if configured
    if os.getenv("AUTO_APPROVE") == "1":
        print("Automatically approved.", file=sys.stderr)
        return True

    # 3. Ask the user
    print("Approve this action? [yes/no]: ",
          end="", flush=True, file=sys.stderr)

    try:
        answer = input().strip().lower()
    except EOFError:
        answer = ""

    # 4. Only explicit confirmation counts
    return answer in ("yes", "y", "ja", "j")
