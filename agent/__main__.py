"""CLI entry point: run with `python -m agent "your question"` or `python -m agent --trigger`."""

import os
import sys
import time
import uuid

from .agent_loop import run_agent
from .config import ROOT, load_environment, load_settings, get_condition
from .context import load_context, get_current_time
from .event_log import log_event
from .trigger import evaluate_trigger, build_trigger_task


def main() -> int:
    # A separate log for every invocation, including failed ones.
    log_dir = ROOT / "logs"
    log_dir.mkdir(exist_ok=True)
    run_id = uuid.uuid4().hex
    log_path = log_dir / f"{run_id}.jsonl"
    started = time.perf_counter()
    load_environment()
    model = os.getenv("MODEL", "")

    #6: Bereits vor dem try-Block die Aufrufart bestimmen, damit auch Fehler zugeordnet werden.
    origin = "trigger" if len(sys.argv) > 1 and sys.argv[1] == "--trigger" else "requested"
    trigger_signal = None  #6: Bei Fehlern vor der Signalerkennung bleibt das Signal unbekannt.

    try:
        if len(sys.argv) < 2:
            raise ValueError(
                'Specify a question, e.g. python -m agent "Was steht am 29.10.2026 im Kalender?"'
            )

        #6: --trigger startet einen einmaligen Durchlauf ohne Benutzerfrage.
        if sys.argv[1] == "--trigger":
            #6: Der Trigger akzeptiert keine weiteren Kommandozeilenargumente.
            if len(sys.argv) != 2:
                raise ValueError("Usage: python -m agent --trigger")

            #6: Konfiguration laden und CONDITION wie in Uebung 5 validieren.
            settings = load_settings()
            get_condition()  #6: Fehlende oder ungueltige Werte fuehren zu einem Fehler.

            #6: Kontext fuer jeden Trigger-Aufruf neu von DATA_BASE_URL abrufen.
            context = load_context(settings["DATA_BASE_URL"])

            #6: NOW hat Vorrang vor der simulierten Zeit in context.json.
            current_time = get_current_time(context)

            #6: Die Entscheidung ueber Ruhezeiten und Signale trifft Python, nicht das LLM.
            decision = evaluate_trigger(context, current_time)

            #6: Innerhalb der Ruhezeiten oder ohne Signal wird keine Agent Loop gestartet.
            if decision["status"] == "skip":
                log_event(
                    log_path,
                    run_id,
                    "trigger_skip",
                    settings["MODEL"],
                    origin="trigger",  #6: Den automatischen Ursprung dokumentieren.
                    signal=None,
                    reason=decision["reason"],
                    now=current_time.isoformat(),
                )
                print(f"Trigger skipped: {decision['reason']}")
                return 0

            #6: Ein ausfuehrbares Signal wurde erkannt und fuer das Fehler-Logging gemerkt.
            signal = decision["signal"]
            trigger_signal = signal

            #6: Aus dem Kontextsignal eine Aufgabe fuer die bestehende Agent Loop erzeugen.
            task = build_trigger_task(signal, context, current_time)

            #6: Trigger-Herkunft, ausloesendes Signal und erzeugte Aufgabe protokollieren.
            log_event(
                log_path,
                run_id,
                "trigger_ready",
                settings["MODEL"],
                origin="trigger",
                signal=signal,
                now=current_time.isoformat(),
                task=task,
            )

            #6: Die bestehende Agent Loop benutzen, statt einen zweiten Agenten zu bauen.
            #6: origin und signal werden fuer den user_task-Logeintrag uebergeben.
            answer = run_agent(
                task,
                log_path,
                run_id,
                settings["MODEL"],
                origin="trigger",
                signal=signal,
                           )

            #6: Finale Antwort eines Trigger-Durchlaufs geht auf stdout.
            print(answer)
            return 0

        #6: Ohne --trigger bleibt die Verarbeitung normaler Benutzeranfragen erhalten.
        #6: run_agent verwendet dabei die Standardwerte origin="requested", signal=None.
        answer = run_agent(" ".join(sys.argv[1:]), log_path, run_id, model)
        print(answer)  # Final answer only on standard output.
        return 0

    except Exception as exc:
        log_event(
            log_path, run_id, "error", os.getenv("MODEL", ""),
            ok=False,
            duration_ms=(time.perf_counter() - started) * 1000,
            error_type=type(exc).__name__,
            error=str(exc),
            origin=origin,  #6: Auch bei Fehlern zwischen Trigger und Benutzeranfrage unterscheiden.
            signal=trigger_signal,  #6: Das ausloesende Signal nach Moeglichkeit mitloggen.
        )
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())