
"""Load and validate context information for triggered runs."""

import json
import os
from datetime import datetime
from urllib.request import urlopen


def load_context(base_url: str) -> dict:
    """Load context.json from the configured mock data API."""

    url = f"{base_url.rstrip('/')}/context.json"

    # 1. Retrieve the context data
    with urlopen(url, timeout=15) as response:
        context = json.load(response)

    # 2. Validate the structure
    if not isinstance(context, dict):
        raise ValueError("Invalid context: expected JSON object.")

    if not isinstance(context.get("now"), str):
        raise ValueError("Invalid context: missing now.")

    quiet_hours = context.get("quiet_hours")
    if (
        not isinstance(quiet_hours, list)
        or len(quiet_hours) != 2
        or not all(isinstance(t, str) for t in quiet_hours)
    ):
        raise ValueError("Invalid context: quiet_hours must contain two times.")

    signals = context.get("signals")
    if not isinstance(signals, list):
        raise ValueError("Invalid context: signals must be a list.")

    if not isinstance(context.get("home"), str):
        raise ValueError("Invalid context: missing home.")

    return context


def get_current_time(context: dict) -> datetime:
    """Return NOW if set, otherwise use context.json's now."""

    # Environment variable takes priority over mock time
    now_string = os.getenv("NOW") or context["now"]

    try:
        # Example: 2026-10-29T07:20
        return datetime.strptime(now_string, "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise ValueError(
            "Invalid time format. Expected YYYY-MM-DDTHH:MM."
        ) from exc
