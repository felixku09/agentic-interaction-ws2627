
"""Policy for irreversible agent actions."""

# Tools that modify state and require approval in preview mode.
IRREVERSIBLE_TOOLS = frozenset({
    "create_appointment",
})


def is_irreversible(tool_name: str) -> bool:
    """Check whether a tool performs an irreversible action."""
    return tool_name in IRREVERSIBLE_TOOLS
