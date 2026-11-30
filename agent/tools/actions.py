
import json
import re
from datetime import datetime
from pathlib import Path


# Repository root: two levels above agent/tools/
ROOT = Path(__file__).resolve().parents[2]

CALENDAR_FILE = ROOT / "var" / "calendar.jsonl"


def create_appointment(
    date: str,
    start: str,
    end: str,
    title: str,
    end_date: str | None = None,
) -> dict:
    """Create an appointment in the local calendar file."""

    # 1. Validate date
    if not isinstance(date, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}", date
    ):
        return {
            "status": "error",
            "error": "Date must use YYYY-MM-DD."
        }

    try:
        start_day = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        return {
            "status": "error",
            "error": "Invalid date."
        }

    end_day = start_day
    if end_date is not None:
        if not isinstance(end_date, str) or not re.fullmatch(
            r"\d{4}-\d{2}-\d{2}", end_date
        ):
            return {
                "status": "error",
                "error": "End date must use YYYY-MM-DD."
            }
        try:
            end_day = datetime.strptime(end_date, "%Y-%m-%d").date()
        except ValueError:
            return {
                "status": "error",
                "error": "Invalid end date."
            }

    # 2. Validate start and end times
    for value in (start, end):
        if not isinstance(value, str) or not re.fullmatch(
            r"\d{2}:\d{2}", value
        ):
            return {
                "status": "error",
                "error": "Times must use HH:MM."
            }

    try:
        start_time = datetime.strptime(start, "%H:%M").time()
        end_time = datetime.strptime(end, "%H:%M").time()
    except ValueError:
        return {
            "status": "error",
            "error": "Invalid time."
        }

    if datetime.combine(end_day, end_time) <= datetime.combine(start_day, start_time):
        return {
            "status": "error",
            "error": (
                "The appointment must end after it starts. "
                "Provide end_date for an appointment that ends on a later day."
            )
        }

    # 3. Validate title
    if not isinstance(title, str) or not title.strip():
        return {
            "status": "error",
            "error": "Appointment title is required."
        }

    # 4. Prepare appointment
    appointment = {
        "date": date,
        "start": start,
        "end": end,
        "title": title.strip()
    }
    if end_day != start_day:
        appointment["end_date"] = end_day.isoformat()

    # 5. Create folder and append appointment
    try:
        CALENDAR_FILE.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with CALENDAR_FILE.open(
            "a", encoding="utf-8"
        ) as file:
            file.write(
                json.dumps(appointment, ensure_ascii=False)
                + "\n"
            )

    except OSError as exc:
        return {
            "status": "error",
            "error": f"Could not save appointment: {exc}"
        }

    # 6. Return result
    return {
        "status": "created",
        "appointment": appointment
    }
