# Agentic Interaction WS 2026/27 — Exercise 1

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

## Design

1. Give the model a description of `get_calendar(date)` as a tool.
2. Execute the returned tool call locally with an HTTP request to `{DATA_BASE_URL}/calendar/{YYYY-MM-DD}.json`.
3. Give the tool's JSON data back to the model, which composes the final answer.

`404` responses are treated as *no available data* rather than as a fatal error. Other failed requests are surfaced clearly to the model.

## Security

**Do not commit `.env` or any API key.**
