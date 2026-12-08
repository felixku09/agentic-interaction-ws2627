<!-- #6: Titel aktualisiert, da das Repository jetzt auch Uebung 6 enthaelt. -->
# Agentic Interaction WS 2026/27 — Exercises 1–6

A small Python calendar agent demonstrating **model → tool → model** using an OpenAI-compatible endpoint and a public mock calendar API.

## Requirements

- Python 3.11 or newer (Python 3.13/3.14 recommended)
- An OpenAI-compatible API key (e.g. Groq)

## Setup (Windows)

From the **repository root**:

```cmd
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create a local `.env` file and set `OPENAI_API_KEY` to your own key. The file is excluded from Git. Environment variables from the system have priority over `.env`.

## Run

From the repository root, run the same appointment request in both modes in PowerShell.

```powershell
$env:AUTO_APPROVE = "0"
$env:CONDITION = "preview"
.\.venv\Scripts\python.exe -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."

$env:CONDITION = "direct"
.\.venv\Scripts\python.exe -m agent "Block one hour of buffer for me on 29 Oct 2026 at 17:00."
```

In `preview`, the agent shows the planned action and waits for `yes` before writing to `var/calendar.jsonl`. Answer `no` or press Enter without typing to decline. In `direct`, the agent writes the appointment immediately and reports the result afterward. The plan, confirmation prompt, and action report go to standard error. Use `AUTO_APPROVE=1` to skip the prompt in `preview`.

You can also set `CONDITION=preview` or `CONDITION=direct` in `.env`. The agent requires one of these values for every run, including read-only requests such as `Was steht am 29.10.2026 im Kalender?`.

Each execution writes one JSONL log under `logs/`, with fields `ts`, `run_id`, `event`, `condition`, `tool`, `args`, `ok`, `model`, `duration_ms`. Events include `user_task`, `tool_call`, `tool_result`, `final`, and `error` when a run fails. In `preview`, each confirmation is recorded as `approval_request` followed by `approval_granted` or `approval_denied`. Logs are excluded from Git.

### Approval dialog and Amershi's guidelines

The dialog falls short of G3, “Time services based on context,” because it interrupts the user for every planned write, even when the user has just provided all the details and explicitly asked to create the appointment. It also falls short of G9, “Support efficient correction,” because correcting a proposed date or time requires declining the action and submitting a revised request. ([Amershi et al., 2019, Table 1](https://www.microsoft.com/en-us/research/wp-content/uploads/2019/01/Guidelines-for-Human-AI-Interaction-camera-ready.pdf#page=3))

<!-- #6: Neuer README-Abschnitt fuer den Kontext-Trigger aus Uebung 6. -->
## Exercise 6 – The Context Trigger

Besides ordinary user requests, the agent supports **one proactive run** started without a user task:

```powershell
.\.venv\Scripts\python.exe -m agent --trigger
```

On every trigger run, Python loads `context.json` from `{DATA_BASE_URL}/context.json`. The context contains a simulated `now` timestamp, `quiet_hours`, `home`, and `signals`. **Python**, rather than the language model, decides whether the agent may proceed: during quiet hours or when `signals` is empty, the process prints the reason to **stdout**, performs no action, and exits. Otherwise it converts the first signal into a task for the existing agent loop. The trigger starts only one run; it is not a permanent service or scheduler.

`CONDITION` is still required: `preview` asks for approval before irreversible tools, whereas `direct` executes them without prior approval and reports afterward. Changing `CONDITION` does not change the agent's prompt, model, or tool list. The optional environment variable `NOW` replaces `now` from `context.json` (format `YYYY-MM-DDTHH:MM`).

### Inside quiet hours (no action)

The sample context has quiet hours from **22:00 to 07:00**. In the repository root, run:

```powershell
$env:CONDITION = "direct"
$env:NOW = "2026-10-29T23:10"
.\.venv\Scripts\python.exe -m agent --trigger
```

Expected output:

```text
Trigger skipped: Current time is within quiet hours.
```

No model call or tool execution takes place.

### Outside quiet hours (process a signal)

```powershell
$env:CONDITION = "preview"
$env:AUTO_APPROVE = "0"
$env:NOW = "2026-10-29T07:20"
.\.venv\Scripts\python.exe -m agent --trigger
```

At **07:20**, the agent may process the `travel_time` signal. It can consult calendar and transit mock data. When no feasible solution is available, it should explain that and **not** create an appointment. If an irreversible action is proposed in `preview`, answer `no` to decline the first test run. Approval follows the existing Exercise 5 policy.

### Test without a signal (local mock data)

The published mock data cannot be edited. Use a local copy of the `agentic-interaction-data` repository as described in its README under **“Ohne Netz”**. Start an HTTP server from the root of that data repository (in a separate terminal):

```powershell
python -m http.server 8000
```

In the local copy of `v1/context.json`, temporarily replace the signal list with:

```json
"signals": []
```

In your **agent** terminal, change the data URL for this test:

```powershell
$env:DATA_BASE_URL = "http://localhost:8000/v1"
$env:CONDITION = "direct"
$env:NOW = "2026-10-29T07:20"
.\.venv\Scripts\python.exe -m agent --trigger
```

Expected output:

```text
Trigger skipped: No context signal available.
```

After the test, restore the original `context.json` and remove temporary PowerShell overrides:

```powershell
Remove-Item Env:\DATA_BASE_URL -ErrorAction SilentlyContinue
Remove-Item Env:\NOW -ErrorAction SilentlyContinue
Remove-Item Env:\AUTO_APPROVE -ErrorAction SilentlyContinue
Remove-Item Env:\CONDITION -ErrorAction SilentlyContinue
```

If `NOW` is also defined in `.env`, remove or comment it out there to use the simulated context time again.

### Trigger logging and compatibility

Logs under `logs/` distinguish `origin="requested"` from `origin="trigger"` on the `user_task` event. Trigger runs additionally record `trigger_ready` or `trigger_skip`; `trigger_ready` includes the triggering signal and derived task. Each record retains the `condition` field from Exercise 5. Final answers and skip reasons go to **stdout**; plans, approval prompts, and execution reports go to **stderr**.

The original command `python -m agent "..."` and the tools from Exercises 1, 4 and 5 remain available.

## Design

1. Give the model a description of `get_calendar(date)` as a tool.
2. Execute the returned tool call locally with an HTTP request to `{DATA_BASE_URL}/calendar/{YYYY-MM-DD}.json`.
3. Give the tool's JSON data back to the model, which composes the final answer.

`404` responses are treated as *no available data* rather than as a fatal error. Other failed requests are surfaced clearly to the model.

## Security

**Do not commit `.env` or any API key.**
