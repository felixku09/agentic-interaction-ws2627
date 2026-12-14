"""The agent loop: call model, execute tools, observe results, and finish."""

import json
import time
from datetime import datetime
from pathlib import Path

from openai import OpenAI

from .config import load_settings, get_condition
from .event_log import log_event
from .model_client import call_model_with_rate_limit
from .prompts import initial_messages
from .tools.definitions import ALL_TOOLS
from .tools.executor import execute_tool
from .safeguards import filter_tool_result

#6: Die Agent Loop akzeptiert zusaetzlich die Herkunft der Aufgabe und das ausloesende Signal.
#6: Bei normalen Benutzeranfragen bleiben die bisherigen Aufrufe dank der Standardwerte gueltig.
def run_agent(
    question: str,
    log_path: Path,
    run_id: str,
    model: str,
    *,
    origin: str = "requested",
    signal: dict | None = None,
) -> str:
    """Run the agent until it finishes or reaches the step limit."""
    #6: Die ersten vier Parameter behalten ihre bisherige Bedeutung; origin/signal sind optional.
    # As before, the MODEL configuration determines the model actually used.
    settings = load_settings()
    model = settings["MODEL"]
    max_steps = settings["AGENT_MAX_STEPS"]

    # Read and validate execution condition before contacting the model.
    condition = get_condition()

    client = OpenAI(
        api_key=settings["OPENAI_API_KEY"],
        base_url=settings["OPENAI_BASE_URL"],
        max_retries=0,
    )
    today = datetime.now().astimezone().date()
    messages = initial_messages(question, today)

    #6: Im ersten Log-Eintrag erkennen wir eine manuelle oder getriggerte Aufgabe.
    #6: Bei einem Trigger wird ausserdem das konkrete Signal gespeichert.
    log_event(
        log_path,
        run_id,
        "user_task",
        model,
        args={"question": question},
        origin=origin,
        signal=signal,
    )

    #7: Maximal drei aufeinanderfolgende leere Modellantworten zulassen.
    consecutive_empty_responses = 0

    # One loop iteration = one agent model step. Network retries stay inside that step.
    for step in range(1, max_steps + 1):
        start = time.perf_counter()
        response = call_model_with_rate_limit(
            client=client,
            model=model,
            messages=messages,
            tools=ALL_TOOLS,
            tool_choice="auto",
            log_path=log_path,
            run_id=run_id,
        )
        model_duration_ms = (time.perf_counter() - start) * 1000
        assistant_message = response.choices[0].message
        messages.append(assistant_message)
        calls = assistant_message.tool_calls or []
   
        if not calls:
            answer = assistant_message.content

            #7: Leere oder fehlende Modellantworten erkennen.
            if not isinstance(answer, str) or not answer.strip():

                #7: Die leere Assistentennachricht aus dem Verlauf entfernen.
                messages.pop()

                #7: Anzahl aufeinanderfolgender leerer Antworten erhoehen.
                consecutive_empty_responses += 1

                #7: Grund fuer die leere Antwort protokollieren.
                finish_reason = response.choices[0].finish_reason

                log_event(
                    log_path,
                    run_id,
                    "empty_model_response",
                    model,
                    step=step,
                    finish_reason=finish_reason,
                    attempt=consecutive_empty_responses,
                    duration_ms=model_duration_ms,
                )

                #7: Nach drei erfolglosen Versuchen abbrechen.
                if consecutive_empty_responses >= 3:
                    raise RuntimeError(
                        "The model returned no final answer after 3 attempts "
                        f"(last finish_reason: {finish_reason})."
                    )

                #7: Naechsten Modellaufruf versuchen.
                continue

            #7: Eine gueltige finale Antwort wurde geliefert.
            log_event(
                log_path,
                run_id,
                "final",
                model,
                duration_ms=model_duration_ms,
                answer=answer,
                steps=step,
                reason="completed",
            )
            return answer

        #7: Ein Tool-Aufruf ist eine gueltige Modellreaktion.
        #7: Deshalb den Zaehler fuer leere Antworten zuruecksetzen.
        consecutive_empty_responses = 0

        for call in calls:
            tool_name = call.function.name
            try:
                arguments = json.loads(call.function.arguments)
            except (ValueError, TypeError):
                arguments = None

            log_event(
                log_path, run_id, "tool_call", model,
                tool=tool_name,
                args=arguments if isinstance(arguments, dict)
                     else {"raw": call.function.arguments},
                duration_ms=model_duration_ms,
                step=step,
            )

            start_tool = time.perf_counter()

            # The executor notifies the loop whenever a preview approval is
            # requested, granted, or denied. The loop owns the log metadata.
            def log_approval(event, tool, args):
                log_event(
                    log_path,
                    run_id,
                    event,
                    model,
                    tool=tool,
                    args=args,
                    ok=(event != "approval_denied"),
                    step=step,
                )

            try:
                result = execute_tool(
                    tool_name,
                    arguments,
                    settings["DATA_BASE_URL"],
                    condition,
                    approval_logger=log_approval,
                )
            except Exception as exc:
                # A single failed tool must not stop the complete run.
                result = {"status": "error", "error": str(exc)}

            #7: Jedes Tool-Ergebnis pruefen, bevor es das Sprachmodell erhaelt.
            #7: Der Filter entfernt verdaechtige Textabschnitte.
            result, blocked = filter_tool_result(result)

            #7: Fuer jeden entfernten Abschnitt einen eigenen Logeintrag erstellen.
            for finding in blocked:
                log_event(
                    log_path,
                    run_id,
                    "guard_block",
                    model,
                    tool=tool_name,               #7: Welches Tool lieferte den Text?
                    reason=finding["reason"],     #7: Warum wurde er blockiert?
                    removed=finding["removed"],   #7: Welcher Abschnitt wurde entfernt?
                    step=step,
                )

            tool_duration_ms = (time.perf_counter() - start_tool) * 1000
            log_event(
                log_path, run_id, "tool_result", model,
                tool=tool_name,
                args=arguments,
                ok=result.get("status") != "error",
                duration_ms=tool_duration_ms,
                result=result,
                step=step,
            )
            messages.append({
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result, ensure_ascii=False),
            })

    raise RuntimeError(
        f"step_limit_reached: No final answer after {max_steps} model calls."
    )