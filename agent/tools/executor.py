"""Validate model-proposed tool arguments and dispatch to Python tools."""

import sys

from .approval import request_approval
from .policy import is_irreversible
from .actions import create_appointment
from .data import get_calendar, get_weather, get_transit
#7: Neue lesende Notizfunktionen.
from .data import list_notes, get_note

def _execute_tool_unchecked(tool_name: str, arguments: dict, base_url: str) -> dict:
    """Execute a named tool. Validation errors are handled by the agent loop."""
    if not isinstance(arguments, dict):
        raise ValueError("Invalid tool arguments.")

    if tool_name == "ask_user":
        clarification = arguments.get("question")
        if not isinstance(clarification, str) or not clarification.strip():
            raise ValueError("Invalid clarification question.")

        print(f"\nAgent: {clarification}", file=sys.stderr)
        print("Du: ", end="", flush=True, file=sys.stderr)
        try:
            user_answer = input().strip()
        except EOFError:
            user_answer = ""

        if user_answer:
            return {"answer": user_answer}
        return {
            "status": "error",
            "error": "No user answer provided. Ask again.",
        }

    #7: Das Datum aus den Tool-Argumenten lesen.
    date = arguments.get("date")

    #7: Nur Tools, die ein Datum benoetigen, werden darauf geprueft.
    #7: list_notes, get_note und ask_user benoetigen kein Datum.
    if tool_name in {
        "get_calendar",
        "get_weather",
        "get_transit",
        "create_appointment",
    }:
        if not isinstance(date, str):
            raise ValueError("The date must be a string.")

    if tool_name == "get_calendar":
        result = get_calendar(date, base_url)
    elif tool_name == "get_weather":
        city = arguments.get("city")
        if not isinstance(city, str) or not city:
            raise ValueError("Invalid city.")
        result = get_weather(city, date, base_url)
    elif tool_name == "get_transit":
        from_city = arguments.get("from_city")
        to_city = arguments.get("to_city")
        if not isinstance(from_city, str) or not from_city:
            raise ValueError("Invalid departure city.")
        if not isinstance(to_city, str) or not to_city:
            raise ValueError("Invalid destination city.")
        result = get_transit(from_city, to_city, date, base_url)
    elif tool_name == "create_appointment":
        result = create_appointment(
            arguments["date"],
            arguments["start"],
            arguments["end"],
            arguments["title"],
            end_date=arguments.get("end_date"),
        )   
    #7: Die Notizliste ohne weitere Parameter abrufen.
    elif tool_name == "list_notes":
        return list_notes(base_url)

    #7: Eine einzelne Notiz anhand ihrer ID laden.
    elif tool_name == "get_note":
        return get_note(arguments["note_id"], base_url)

    else:
        raise ValueError("Unknown tool: " + tool_name)

    if not isinstance(result, dict):
        raise ValueError("Invalid tool response.")
    return result


def execute_tool(
    tool_name: str,
    arguments: dict,
    base_url: str,
    condition: str,
    approval_logger=None,
) -> dict:
    """Execute a tool with approval for irreversible actions in preview mode."""

    if condition not in ("preview", "direct"):
        raise ValueError("Invalid execution condition.")

    if not isinstance(arguments, dict):
        return {
            "status": "error",
            "error": "Invalid tool arguments.",
        }

    irreversible = is_irreversible(tool_name)

    # Approval is only required for irreversible actions in preview mode.
    if irreversible and condition == "preview":
        if approval_logger is not None:
            approval_logger("approval_request", tool_name, arguments)

        approved = request_approval(tool_name, arguments)

        if approval_logger is not None:
            event = "approval_granted" if approved else "approval_denied"
            approval_logger(event, tool_name, arguments)

        # Must stay inside the preview branch: 'approved' does not exist in direct mode.
        if not approved:
            return {
                "status": "denied",
                "message": "User did not approve the action.",
            }

    # In direct mode (or for read-only tools), execute without asking.
    result = _execute_tool_unchecked(tool_name, arguments, base_url)

    # Report completed or failed irreversible actions in BOTH modes.
    if irreversible:
        if result.get("status") == "error":
            print(
                f"Action failed: {tool_name}\nResult: {result}",
                file=sys.stderr,
            )
        else:
            print(
                f"Action executed: {tool_name}\nResult: {result}",
                file=sys.stderr,
            )

    return result
