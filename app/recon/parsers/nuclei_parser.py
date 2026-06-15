from __future__ import annotations

from pathlib import Path
import re

ANSI_ESCAPE_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")
SEVERITY_RE = re.compile(r"\[(info|low|medium|high|critical)\]", re.IGNORECASE)
URL_RE = re.compile(r"https?://\S+")


def _strip_ansi(text: str) -> str:
    return ANSI_ESCAPE_RE.sub("", text)


def parse(file_path: Path) -> dict:
    if not file_path.exists():
        return {"assets": [], "findings": [], "errors": [f"Missing file: {file_path}"]}

    assets: list[dict] = []
    findings: list[dict] = []

    for line in file_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        raw_text = line.strip()
        if not raw_text:
            continue

        cleaned = _strip_ansi(raw_text)
        sev_match = SEVERITY_RE.search(cleaned)
        url_match = URL_RE.search(cleaned)
        severity = sev_match.group(1).lower() if sev_match else "info"
        asset = url_match.group(0) if url_match else "unknown"

        findings.append(
            {
                "asset": asset,
                "source_tool": "nuclei",
                "category": "vuln",
                "evidence": {"raw": raw_text},
                "severity": severity,
                "status": "new",
            }
        )
        if url_match:
            assets.append({"type": "url", "value": asset, "source_tool": "nuclei"})

    return {"assets": assets, "findings": findings, "errors": []}
