
"""Rules for deciding whether the agent may act proactively."""

from datetime import datetime


def is_quiet_time(
    current_time: datetime,
    quiet_hours: list[str]
) -> bool:
    """Check whether the current time falls within quiet hours."""

    # 1. Read start and end of quiet hours
    if len(quiet_hours) != 2:
        raise ValueError("quiet_hours must contain two times.")

    try:
        start = datetime.strptime(
            quiet_hours[0], "%H:%M"
        ).time()

        end = datetime.strptime(
            quiet_hours[1], "%H:%M"
        ).time()
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Invalid quiet hours. Expected HH:MM."
        ) from exc

    now = current_time.time()

    if start == end:
        raise ValueError(
            "Quiet hours start and end must differ."
        )

    # 2. Quiet hours within the same day
    if start < end:
        return start <= now < end

    # 3. Quiet hours crossing midnight
    return now >= start or now < end


def evaluate_trigger(context: dict, current_time: datetime) -> dict:
    """Decide whether a context signal should trigger the agent."""

    # 1. Check quiet hours first
    quiet_hours = context["quiet_hours"]

    if is_quiet_time(current_time, quiet_hours):
        return {
            "status": "skip",
            "reason": "Current time is within quiet hours.",
            "signal": None
        }

    # 2. Check whether any signals exist
    signals = context["signals"]

    if not signals:
        return {
            "status": "skip",
            "reason": "No context signal available.",
            "signal": None
        }

    # 3. Select one signal for this run
    signal = signals[0]

    # 4. Validate the signal
    if not isinstance(signal, dict):
        raise ValueError("Invalid signal: expected an object.")

    if not isinstance(signal.get("type"), str) or not signal["type"].strip():
        raise ValueError("Invalid signal: missing type.")

    if not isinstance(signal.get("note"), str) or not signal["note"].strip():
        raise ValueError("Invalid signal: missing note.")

    # 5. Agent may process the signal
    return {
        "status": "ready",
        "reason": "Signal available and outside quiet hours.",
        "signal": signal
    }

#6: Wandelt ein Kontextsignal in eine Aufgabe fuer die Agent Loop um.
def build_trigger_task(
    signal: dict,
    context: dict,
    current_time: datetime
) -> str:
    #6: Das Datum muss aus dem Kontext stammen, nicht aus der echten Systemzeit.
    date = current_time.date().isoformat()

    #6: Allgemeine Informationen aus context.json uebernehmen.
    signal_type = signal["type"]
    note = signal["note"]
    home = context["home"]

    #6: Gemeinsame Aufgabe fuer jeden Trigger-Typ erstellen.
    task = (
        f"Automatisch ausgeloeste Kontextaufgabe fuer {date}.\n"
        f"Signaltyp: {signal_type}\n"
        f"Hinweis: {note}\n"
        f"Heimatort: {home}\n\n"
        "Untersuche das gemeldete Problem mit deinen "
        "verfuegbaren Tools. Erfinde keine Daten. "
        "Falls Informationen fehlen oder keine machbare "
        "Loesung existiert, melde dies und fuehre "
        "keine veraendernde Aktion aus. "
        "Stelle keine interaktive Rueckfrage mit ask_user. "
    )

    #6: Fuer das bekannte travel_time-Signal die Aufgabe praezisieren.
    if signal_type == "travel_time":
        task += (
            "\nPruefe die Kalendertermine fuer dieses Datum "
            "mit get_calendar und passende Verbindungen "
            "mit get_transit. "
            "Beruecksichtige das Ende des ersten Termins, "
            "den Beginn des zweiten Termins sowie "
            "Abfahrts- und Ankunftszeiten. "
            "Eine Verbindung ist nur geeignet, wenn sie "
            "zeitlich zwischen beide Termine passt. "
            "Erstelle einen Reisezeiteintrag nur dann, "
            "wenn diese Machbarkeit anhand der "
            "Tool-Ergebnisse nachgewiesen ist. "
            "Ist keine geeignete Verbindung vorhanden "
            "oder sind die Daten nicht verfuegbar, "
            "berichte das Problem ohne Kalendereintrag."
        )

    #6: Der fertige Text wird wie eine normale Aufgabe verarbeitet.
    return task

