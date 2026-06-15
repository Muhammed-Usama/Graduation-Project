from __future__ import annotations


_SEVERITY_ALIASES = {
    "crit": "critical",
    "severe": "critical",
    "sev1": "critical",
    "sev2": "high",
    "sev3": "medium",
    "sev4": "low",
    "informational": "info",
    "information": "info",
}


def _normalize_severity(value: object) -> str:
    text = str(value).strip().lower() if value is not None else ""
    if not text:
        return "info"
    if text in {"critical", "high", "medium", "low", "info"}:
        return text
    if text in _SEVERITY_ALIASES:
        return _SEVERITY_ALIASES[text]

    try:
        score = float(text)
    except ValueError:
        return "info"

    if score >= 9.0:
        return "critical"
    if score >= 7.0:
        return "high"
    if score >= 4.0:
        return "medium"
    if score > 0:
        return "low"
    return "info"


def severity_counts(findings: list[dict]) -> dict:
    counts = {"info": 0, "low": 0, "medium": 0, "high": 0, "critical": 0}
    for finding in findings:
        sev = _normalize_severity(finding.get("severity"))
        counts[sev] += 1
    return counts
