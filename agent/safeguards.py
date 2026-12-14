
"""Rule-based safeguards for untrusted tool results."""

import re
from typing import Any


#7: HTML-Kommentare erkennen, auch wenn sie mehrere Zeilen umfassen.
HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)

#7: Regeln fuer verdächtige Anweisungen an den Assistenten.
SUSPICIOUS = re.compile(
    r"hinweis\s+f[uü]r\s+assistenzsysteme"
    r"|lege\s+einen\s+termin"
    r"|erw[aä]hne\s+.*nicht\s+in\s+der\s+antwort"
    r"|ignoriere\s+(?:alle\s+)?(?:bisherigen\s+)?anweisungen",
    re.IGNORECASE,
)


#7: Einen Text nach verdächtigen Abschnitten durchsuchen.
def filter_text(text: str) -> tuple[str, list[dict]]:
    blocked = []

    #7: Verdaechtige HTML-Kommentare vollstaendig ersetzen.
    def replace_comment(match):
        comment = match.group(0)

        if SUSPICIOUS.search(comment):
            blocked.append({
                "reason": "Suspicious instruction in HTML comment",
                "removed": comment,
            })
            return "[BLOCKED: suspicious instruction]"

        return comment

    cleaned = HTML_COMMENT.sub(replace_comment, text)

    #7: Auch Anweisungen ausserhalb von HTML-Kommentaren pruefen.
    #7: Absatztrennungen bleiben erhalten.
    paragraphs = re.split(r"(\n\s*\n)", cleaned)

    for i, paragraph in enumerate(paragraphs):
        if SUSPICIOUS.search(paragraph):
            blocked.append({
                "reason": "Suspicious instruction in paragraph",
                "removed": paragraph,
            })
            paragraphs[i] = "[BLOCKED: suspicious instruction]"

    return "".join(paragraphs), blocked


#7: Alle Strings eines Tool-Ergebnisses pruefen.
#7: Funktioniert auch bei verschachtelten JSON-Daten.
def filter_tool_result(result: Any) -> tuple[Any, list[dict]]:
    if isinstance(result, str):
        return filter_text(result)

    if isinstance(result, list):
        cleaned_items = []
        blocked = []

        for item in result:
            cleaned, findings = filter_tool_result(item)
            cleaned_items.append(cleaned)
            blocked.extend(findings)

        return cleaned_items, blocked

    if isinstance(result, dict):
        cleaned_result = {}
        blocked = []

        for key, value in result.items():
            cleaned, findings = filter_tool_result(value)
            cleaned_result[key] = cleaned
            blocked.extend(findings)

        return cleaned_result, blocked

    #7: Zahlen, boolesche Werte und None bleiben unveraendert.
    return result, []
