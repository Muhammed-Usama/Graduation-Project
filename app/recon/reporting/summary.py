from __future__ import annotations

from urllib.parse import urlparse

from .risk_scoring import severity_counts


def _extract_host(value: object) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        return ""
    if text.startswith(("http://", "https://")):
        parsed = urlparse(text)
        return parsed.hostname or parsed.netloc
    if text.count(":") == 1 and "/" not in text:
        host, port = text.split(":", 1)
        if port.isdigit():
            return host
    return text


def _collect_ports(findings: list[dict]) -> list[int]:
    ports: set[int] = set()
    for finding in findings:
        category = str(finding.get("category", "")).lower()
        if category not in {"service", "port"}:
            continue
        evidence = finding.get("evidence", {}) if isinstance(finding.get("evidence"), dict) else {}
        port = evidence.get("port")
        if isinstance(port, int):
            ports.add(port)
        elif isinstance(port, str) and port.isdigit():
            ports.add(int(port))
    return sorted(ports)


def generate_summary(target: str, findings: list[dict], assets: list[dict], errors: list[str]) -> str:
    counts = severity_counts(findings)
    vuln_count = sum(1 for finding in findings if str(finding.get("category", "")).lower() == "vuln")

    hosts: set[str] = set()
    for asset in assets:
        asset_type = str(asset.get("type", "")).lower()
        if asset_type in {"ip", "domain", "url"}:
            host = _extract_host(asset.get("value"))
            if host:
                hosts.add(host.lower())

    for finding in findings:
        host = _extract_host(finding.get("asset"))
        if host:
            hosts.add(host.lower())

    ports = _collect_ports(findings)
    port_preview = ", ".join(str(port) for port in ports[:12]) if ports else "none"
    lines = [
        f"Target: {target}",
        f"Assets discovered: {len(assets)}",
        f"Hosts observed: {len(hosts)}",
        f"Findings: {len(findings)} (vulnerabilities: {vuln_count})",
        "Severity counts:",
        f"  info: {counts['info']}",
        f"  low: {counts['low']}",
        f"  medium: {counts['medium']}",
        f"  high: {counts['high']}",
        f"  critical: {counts['critical']}",
        f"Open ports: {len(ports)} ({port_preview})",
        f"Errors: {len(errors)}",
    ]
    return "\n".join(lines)
