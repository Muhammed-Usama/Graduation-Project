from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Iterable
from urllib.parse import urlparse

from app.recon.parsers import (
    amass_parser,
    ffuf_parser,
    gobuster_parser,
    masscan_parser,
    nmap_parser,
    nuclei_parser,
    subfinder_parser,
)


ANSI_ESCAPE_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")
CVE_RE = re.compile(r"\bCVE-\d{4}-\d{4,7}\b", re.IGNORECASE)
URL_RE = re.compile(r"https?://[^\s\]\[\)\(\"']+", re.IGNORECASE)
VULNERABILITY_HINT_RE = re.compile(r"\bvuln(?:erability)?\b|\bcve-\d{4}-\d{4,7}\b", re.IGNORECASE)

SEVERITY_ORDER = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
SEVERITY_ALIASES = {
    "crit": "critical",
    "severe": "critical",
    "sev1": "critical",
    "sev2": "high",
    "sev3": "medium",
    "sev4": "low",
    "informational": "info",
    "information": "info",
}

DEFAULT_REMEDIATION = {
    "critical": "Patch immediately, restrict external exposure, and validate exploitation risk.",
    "high": "Prioritize remediation in the current patch cycle and verify compensating controls.",
    "medium": "Schedule remediation and hardening, then confirm with a targeted re-scan.",
    "low": "Document and harden configuration during routine maintenance.",
    "info": "Review finding context and confirm whether additional hardening is needed.",
}

VULN_RULES = [
    {
        "cves": {"CVE-2020-2551"},
        "keywords": ["weblogic", "deserialization"],
        "title": "CVE-2020-2551 (Oracle WebLogic Server Deserialization Vulnerability)",
        "description": "Critical deserialization vulnerability affecting Oracle WebLogic Server.",
        "remediation": "Apply Oracle WebLogic patches and restrict console access.",
    },
    {
        "cves": {"CVE-2022-21371"},
        "keywords": ["weblogic"],
        "title": "CVE-2022-21371 (Oracle WebLogic Server Vulnerability)",
        "description": "High severity vulnerability affecting Oracle WebLogic Server.",
        "remediation": "Apply Oracle WebLogic patches and restrict sensitive paths.",
    },
    {
        "cves": {"CVE-2023-22047"},
        "keywords": ["wsrp-url", "xxe", "external entity", "weblogic"],
        "title": "CVE-2023-22047 (Oracle WebLogic Server XXE Vulnerability)",
        "description": "High severity XML external entity vulnerability in Oracle WebLogic Server.",
        "remediation": "Patch WebLogic and disable external entity resolution where possible.",
    },
    {
        "cves": {"CVE-2014-3566"},
        "keywords": ["poodle", "ssl"],
        "title": "SSL POODLE information leak (CVE-2014-3566)",
        "description": "SSLv3 POODLE padding oracle vulnerability allowing plaintext recovery.",
        "remediation": "Disable SSLv3 and enforce TLS 1.2+ with strong ciphers.",
    },
    {
        "cves": {"CVE-2011-3192"},
        "keywords": ["byterange", "http-vuln-cve2011-3192"],
        "title": "Apache byterange filter DoS (CVE-2011-3192)",
        "description": "Apache is vulnerable to DoS via overlapping byte-range requests.",
        "remediation": "Upgrade Apache and add rate limiting/WAF for byte-range abuse.",
    },
    {
        "cves": {"CVE-2010-0738"},
        "keywords": ["jmx-console", "http-vuln-cve2010-0738"],
        "title": "JMX-console authentication not required (CVE-2010-0738)",
        "description": "JMX console exposed without authentication on the target.",
        "remediation": "Require authentication and restrict JMX console access.",
    },
    {
        "cves": set(),
        "keywords": ["behat-config", "behat.yml.dist", "behat"],
        "title": "behat-config (Exposed Behat Configuration File)",
        "description": "Behat configuration file is publicly accessible.",
        "remediation": "Remove or restrict behat.yml.dist in production.",
    },
    {
        "cves": set(),
        "keywords": ["firewall-bypass", "ftp helper", "firewall vulnerable"],
        "title": "Firewall Bypass through FTP helper (IPv4)",
        "description": "FTP helper can bypass firewall rules and expose services.",
        "remediation": "Disable FTP helper or tighten firewall rules for FTP traffic.",
    },
    {
        "cves": set(),
        "keywords": ["script execution failed", "nmap script execution failed", "error: script execution failed"],
        "title": "Nmap script execution failed",
        "description": "Nmap script execution failed; results are inconclusive.",
        "remediation": "Re-run scans with debug output and verify findings manually.",
    },
]

SENSITIVE_PORTS = {21, 22, 23, 25, 110, 143, 3389, 445, 1433, 3306, 5432, 6379, 27017}

SEVERITY_IMPACT = {
    "critical": {"confidentiality": "High", "integrity": "High", "availability": "High"},
    "high": {"confidentiality": "High", "integrity": "Medium", "availability": "Medium"},
    "medium": {"confidentiality": "Medium", "integrity": "Low", "availability": "Low"},
    "low": {"confidentiality": "Low", "integrity": "Low", "availability": "Low"},
    "info": {"confidentiality": "Unknown", "integrity": "Unknown", "availability": "Unknown"},
}


def _strip_ansi(value: object) -> str:
    text = str(value) if value is not None else ""
    return ANSI_ESCAPE_RE.sub("", text)


def _safe_str(value: object) -> str:
    return str(value).strip() if value is not None else ""


def _normalize_severity(value: object) -> str:
    text = _safe_str(value).lower()
    if not text:
        return "info"
    if text in SEVERITY_ORDER:
        return text
    if text in SEVERITY_ALIASES:
        return SEVERITY_ALIASES[text]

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


def _severity_rank(severity: str) -> int:
    return SEVERITY_ORDER.get(_normalize_severity(severity), 0)


def _host_for_display(value: object) -> str:
    text = _safe_str(value)
    if not text:
        return "unknown"

    if text.startswith(("http://", "https://")):
        parsed = urlparse(text)
        if parsed.hostname:
            return parsed.hostname

    if text.count(":") == 1 and "/" not in text:
        host, port = text.split(":", 1)
        if port.isdigit():
            return host

    return text


def _normalize_host_key(value: str) -> str:
    host = _host_for_display(value)
    host = host.strip().lower().rstrip(".")
    return host or "unknown"


def _normalize_url_key(value: str) -> str:
    text = _safe_str(value)
    if not text:
        return ""
    if text.startswith(("http://", "https://")):
        parsed = urlparse(text)
        if parsed.scheme and parsed.netloc:
            netloc = parsed.netloc.lower()
            path = parsed.path.rstrip("/")
            return f"{parsed.scheme.lower()}://{netloc}{path}"
    return text.rstrip("/")


def _extract_port(evidence: dict, host: str) -> int | None:
    if isinstance(evidence, dict):
        port = _as_int(evidence.get("port"))
        if port is not None:
            return port

    if host.startswith(("http://", "https://")):
        parsed = urlparse(host)
        if parsed.port:
            return parsed.port

    if host.count(":") == 1 and "/" not in host:
        _, port = host.split(":", 1)
        return _as_int(port)

    return None


def _append_port(host: str, port: int | None) -> str:
    if port is None:
        return host
    if host.startswith(("http://", "https://")):
        return host
    if host.endswith(f":{port}"):
        return host
    if host.count(":") == 1 and host.rsplit(":", 1)[1].isdigit():
        return host
    return f"{host}:{port}"


def _merge_list(primary: object, secondary: object) -> list[str]:
    merged: list[str] = []
    for source in (primary, secondary):
        if isinstance(source, list):
            items = source
        elif isinstance(source, str) and source.strip():
            items = [source]
        else:
            items = []

        for item in items:
            text = _safe_str(item)
            if text and text not in merged:
                merged.append(text)
    return merged


def _prefer_text(primary: str, secondary: str) -> str:
    primary_text = _safe_str(primary)
    secondary_text = _safe_str(secondary)
    if not primary_text:
        return secondary_text
    if not secondary_text:
        return primary_text
    if primary_text.startswith("Potential ") and len(secondary_text) > len(primary_text):
        return secondary_text
    if len(secondary_text) > len(primary_text) + 30:
        return secondary_text
    return primary_text


def _merge_vulnerability_entries(existing: dict, incoming: dict) -> dict:
    existing_sev = _normalize_severity(existing.get("severity"))
    incoming_sev = _normalize_severity(incoming.get("severity"))

    if _severity_rank(incoming_sev) > _severity_rank(existing_sev):
        primary, secondary = incoming, existing
        winner_sev = incoming_sev
    else:
        primary, secondary = existing, incoming
        winner_sev = existing_sev

    merged = dict(primary)
    merged["severity"] = winner_sev.capitalize()
    merged["impact"] = SEVERITY_IMPACT.get(winner_sev, SEVERITY_IMPACT["info"])

    merged["affected_hosts"] = _merge_list(primary.get("affected_hosts"), secondary.get("affected_hosts"))
    merged["cve"] = _merge_list(primary.get("cve"), secondary.get("cve"))
    merged["mitre_link"] = _merge_list(primary.get("mitre_link"), secondary.get("mitre_link"))
    merged["references"] = _merge_list(primary.get("references"), secondary.get("references"))

    merged["description"] = _prefer_text(primary.get("description", ""), secondary.get("description", ""))
    merged["evidence"] = _prefer_text(primary.get("evidence", ""), secondary.get("evidence", ""))
    merged["raw"] = _prefer_text(primary.get("raw", ""), secondary.get("raw", ""))

    primary_remediation = _safe_str(primary.get("remediation"))
    secondary_remediation = _safe_str(secondary.get("remediation"))
    default_remediation = DEFAULT_REMEDIATION.get(winner_sev, "")
    if primary_remediation == default_remediation and secondary_remediation:
        merged["remediation"] = secondary_remediation

    if _safe_str(primary.get("tool", "unknown")).lower() == "unknown":
        merged["tool"] = secondary.get("tool", primary.get("tool"))
    if _safe_str(primary.get("source_tool", "unknown")).lower() == "unknown":
        merged["source_tool"] = secondary.get("source_tool", primary.get("source_tool"))

    if _safe_str(primary.get("asset", "unknown")).lower() == "unknown":
        merged["asset"] = secondary.get("asset", primary.get("asset"))

    return merged


def _vuln_dedupe_key(entry: dict, evidence: dict) -> tuple[str, str, int]:
    cves = entry.get("cve") if isinstance(entry.get("cve"), list) else []
    title = _safe_str(entry.get("title")).lower() or "security finding"
    host_value = "unknown"
    if isinstance(entry.get("affected_hosts"), list) and entry.get("affected_hosts"):
        host_value = _safe_str(entry.get("affected_hosts")[0])
    host_key = _normalize_host_key(host_value)
    port = _extract_port(evidence, host_value) or 0
    key_base = cves[0].lower() if cves else title
    return key_base, host_key, port


def _vuln_sort_key(entry: dict) -> tuple[int, int, str]:
    cves = entry.get("cve") if isinstance(entry.get("cve"), list) else []
    affected = entry.get("affected_hosts") if isinstance(entry.get("affected_hosts"), list) else []
    title = _safe_str(entry.get("title")).lower()
    return (-len(cves), -len(affected), title)


def _sort_vulnerability_entries(entries: list[dict]) -> list[dict]:
    return sorted(entries, key=_vuln_sort_key)


def _is_ip(value: str) -> bool:
    parts = value.split(".")
    if len(parts) != 4:
        return False
    return all(part.isdigit() and 0 <= int(part) <= 255 for part in parts)


def _shorten(value: str, max_len: int = 220) -> str:
    text = value.strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def _format_report_name(domain: str, scan_start: str | None) -> str:
    stamp = None
    if scan_start:
        try:
            parsed = datetime.fromisoformat(str(scan_start).replace("Z", "+00:00"))
            stamp = parsed.strftime("%Y%m%d_%H%M%S")
        except ValueError:
            stamp = None

    if not stamp:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    safe_domain = (domain or "unknown").strip() or "unknown"
    return f"recon_{safe_domain}_{stamp}"


def _as_int(value: object) -> int | None:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def _extract_cves(text: str) -> list[str]:
    return sorted({match.upper() for match in CVE_RE.findall(text)})


def _extract_urls(text: str) -> list[str]:
    return sorted({match for match in URL_RE.findall(text)})


def _title_is_generic(title: str) -> bool:
    text = title.strip().lower()
    if not text or text == "security finding":
        return True
    return text.startswith("cve-")


def _should_use_rule_description(raw_text: str, description: str) -> bool:
    if description.startswith("Potential "):
        return True
    return len(raw_text) <= 160


def _match_vuln_rule(
    title: str,
    raw_text: str,
    template: str,
    vulnerability_key: str,
    cves: list[str],
) -> dict:
    text = " ".join([title, raw_text, template, vulnerability_key]).lower()
    cve_set = {cve.upper() for cve in cves}

    for rule in VULN_RULES:
        rule_cves = rule.get("cves") or set()
        if rule_cves and any(cve in rule_cves for cve in cve_set):
            return rule

        keywords = rule.get("keywords") or []
        if keywords and any(keyword in text for keyword in keywords):
            return rule

    return {}


def _cve_fallback(cves: list[str], affected_host: str) -> dict:
    if not cves:
        return {}
    cve = cves[0]
    return {
        "title": f"{cve} vulnerability",
        "description": f"Security vulnerability {cve} detected on {affected_host}.",
        "remediation": f"Apply vendor patches for {cve} and restrict exposure.",
    }


def _normalize_host(asset: str, evidence: dict) -> str:
    for key in ("url", "host", "domain", "ip"):
        value = _safe_str(evidence.get(key))
        if value:
            return value
    asset_value = _safe_str(asset)
    return asset_value or "unknown"


def _finding_is_vulnerability(finding: dict) -> bool:
    category = str(finding.get("category", "")).lower()
    if category == "vuln":
        return True

    evidence = finding.get("evidence", {}) if isinstance(finding.get("evidence"), dict) else {}
    combined_text = " ".join(
        [
            str(finding.get("asset", "")),
            str(evidence.get("title", "")),
            str(evidence.get("template", "")),
            str(evidence.get("raw", "")),
            str(evidence.get("vulnerability", "")),
        ]
    )
    return bool(VULNERABILITY_HINT_RE.search(_strip_ansi(combined_text)))


def _build_vulnerability_entry(finding: dict, *, severity_override: str | None = None) -> dict:
    evidence = finding.get("evidence", {}) if isinstance(finding.get("evidence"), dict) else {}
    severity = _normalize_severity(severity_override or finding.get("severity"))
    severity_title = severity.capitalize() if severity in SEVERITY_ORDER else "Info"

    raw_text = _strip_ansi(str(evidence.get("raw", ""))).strip()
    template = _strip_ansi(str(evidence.get("template", ""))).strip()
    explicit_title = _strip_ansi(str(evidence.get("title", ""))).strip()
    vulnerability_key = _strip_ansi(str(evidence.get("vulnerability", ""))).strip()

    title = explicit_title or template or vulnerability_key
    if not title and raw_text:
        title = raw_text.splitlines()[0]
    if not title:
        title = "Security finding"
    title = _shorten(title, 180)

    asset = str(finding.get("asset", "unknown"))
    affected_host = _normalize_host(asset, evidence)
    port = _extract_port(evidence, affected_host)
    affected_host = _append_port(affected_host, port)
    cves = _extract_cves(" ".join([title, raw_text, affected_host]))
    references = _extract_urls(raw_text)
    evidence_refs = evidence.get("references") if isinstance(evidence.get("references"), list) else []
    for item in evidence_refs:
        if isinstance(item, str) and item.strip():
            references.append(item.strip())
    references = sorted({item for item in references if item})
    mitre_links = [f"https://cve.mitre.org/cgi-bin/cvename.cgi?name={cve}" for cve in cves]

    description = _shorten(
        raw_text or f"Potential {severity_title.lower()} severity security finding discovered on {affected_host}.",
        420,
    )
    service_hint = _safe_str(evidence.get("service") or evidence.get("product"))
    if service_hint and service_hint.lower() not in description.lower():
        description = _shorten(f"{description} Service: {service_hint}.", 420)

    remediation = DEFAULT_REMEDIATION.get(severity, "Review and remediate according to internal security policy.")

    rule = _match_vuln_rule(title, raw_text, template, vulnerability_key, cves)
    if not rule and cves:
        rule = _cve_fallback(cves, affected_host)
    if rule:
        rule_title = rule.get("title")
        if rule_title and _title_is_generic(title):
            title = rule_title
        rule_description = rule.get("description")
        if rule_description and _should_use_rule_description(raw_text, description):
            description = rule_description
        rule_remediation = rule.get("remediation")
        if rule_remediation:
            remediation = rule_remediation

    finding_id = str(finding.get("finding_id", "")).strip()
    identifier = cves[0] if cves else (finding_id[:24] if finding_id else title.lower().replace(" ", "-")[:24])

    return {
        "id": identifier,
        "title": title,
        "description": description,
        "severity": severity_title,
        "cvss": None,
        "cve": cves,
        "mitre_link": mitre_links,
        "cwe": None,
        "affected_hosts": [affected_host],
        "evidence": raw_text or _strip_ansi(json.dumps(evidence, ensure_ascii=False)),
        "tool": str(finding.get("source_tool", "unknown")),
        "first_seen": finding.get("timestamp"),
        "impact": SEVERITY_IMPACT.get(severity, SEVERITY_IMPACT["info"]),
        "remediation": remediation,
        "references": references,
        "raw": json.dumps(evidence, ensure_ascii=False),
        "source_tool": str(finding.get("source_tool", "unknown")),
        "asset": asset,
        "status": str(finding.get("status", "new")),
    }


def _build_subdomains(findings: list[dict], assets: list[dict]) -> list[dict]:
    domains = set()
    for finding in findings:
        if str(finding.get("category", "")).lower() == "subdomain" and finding.get("asset"):
            value = _safe_str(finding["asset"]).lower().rstrip(".")
            if value:
                domains.add(value)

    for asset in assets:
        if str(asset.get("type", "")).lower() == "domain" and asset.get("value"):
            value = _safe_str(asset["value"]).lower().rstrip(".")
            if value:
                domains.add(value)

    return [
        {
            "domain": domain,
            "resolved_ip": None,
            "cname": None,
            "tags": [],
            "technologies": [],
        }
        for domain in sorted(domains)
    ]


def _build_ports(findings: list[dict]) -> list[dict]:
    seen = set()
    ports: list[dict] = []
    for finding in findings:
        category = str(finding.get("category", "")).lower()
        if category not in {"service", "port"}:
            continue

        evidence = finding.get("evidence", {}) if isinstance(finding.get("evidence"), dict) else {}
        port = _as_int(evidence.get("port"))
        if port is None:
            continue

        host = _host_for_display(finding.get("asset", "unknown"))
        protocol = str(evidence.get("protocol", "tcp")).lower()
        host_key = _normalize_host_key(host)
        key = (host_key, port, protocol)
        if key in seen:
            continue
        seen.add(key)

        ports.append(
            {
                "host": host,
                "ip": host if _is_ip(host) else None,
                "port": port,
                "protocol": protocol,
                "service": _safe_str(evidence.get("service") or evidence.get("product") or "unknown"),
                "product": evidence.get("product"),
                "version": evidence.get("version"),
                "state": str(evidence.get("state", "open")),
                "banner": evidence.get("banner"),
            }
        )

    ports.sort(key=lambda item: (_normalize_host_key(item["host"]), item["port"], item["protocol"]))
    return ports


def _format_vuln_action(entry: dict) -> str:
    severity = _safe_str(entry.get("severity", "")).capitalize() or "High"
    title = _safe_str(entry.get("title", "Security finding"))
    host = "unknown"
    if isinstance(entry.get("affected_hosts"), list) and entry.get("affected_hosts"):
        host = _safe_str(entry.get("affected_hosts")[0]) or "unknown"
    cves = entry.get("cve") if isinstance(entry.get("cve"), list) else []
    cve_tag = f" ({cves[0]})" if cves else ""
    action = "Patch" if severity.lower() in {"critical", "high"} else "Address"
    return f"{severity}: {action} {title}{cve_tag} on {host}."


def _dedupe_recommendations(items: list[str], limit: int = 5) -> list[str]:
    deduped: list[str] = []
    seen = set()
    for item in items:
        text = _safe_str(item)
        if not text:
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(text)
        if len(deduped) >= limit:
            break
    return deduped


def _build_immediate_recommendations(vuln_entries: list[dict], ai_report: dict) -> list[str]:
    prioritized = [item for item in vuln_entries if _normalize_severity(item.get("severity")) in {"critical", "high"}]
    recommendations = [_format_vuln_action(item) for item in prioritized]
    recommendations = _dedupe_recommendations(recommendations, limit=5)
    if recommendations:
        return recommendations
    return ["Review and remediate high-risk findings first."]


def _build_recommendations(
    vuln_entries: list[dict],
    ports: list[dict],
    unique_urls: list[str],
    ai_report: dict,
) -> dict:
    immediate = _build_immediate_recommendations(vuln_entries, ai_report)

    short_term: list[str] = []
    medium_vulns = [item for item in vuln_entries if _normalize_severity(item.get("severity")) == "medium"]
    for item in medium_vulns[:3]:
        short_term.append(_format_vuln_action(item))

    sensitive_ports = sorted({item.get("port") for item in ports if item.get("port") in SENSITIVE_PORTS})
    if sensitive_ports:
        port_list = ", ".join(str(port) for port in sensitive_ports)
        short_term.append(f"Restrict exposure to sensitive services on ports: {port_list}.")

    if unique_urls:
        short_term.append(
            f"Review {len(unique_urls)} discovered URLs for authentication and access control gaps."
        )

    short_term = _dedupe_recommendations(short_term, limit=5)
    if not short_term:
        short_term = ["Validate medium- and low-severity findings and tighten exposure controls."]

    medium_term: list[str] = []
    if vuln_entries:
        medium_term.append("Track remediation status and re-scan to confirm fixes.")
    else:
        medium_term.append("Maintain a recurring scan schedule to detect new exposure.")
    medium_term.append("Automate asset inventory and alert on newly exposed services.")
    medium_term = _dedupe_recommendations(medium_term, limit=5)

    return {
        "immediate": immediate,
        "short_term": short_term,
        "medium_term": medium_term,
    }


def available_tool_map(payload: dict) -> dict[str, str]:
    tools = {}
    for item in payload.get("tools", []):
        if item.get("available"):
            tools[str(item.get("name"))] = str(item.get("path", ""))
    return tools


def filter_plan(steps: list, only_tools: Iterable[str], max_steps: int) -> list:
    only_tools_set = {item for item in only_tools if item}
    filtered = [
        step
        for step in steps
        if not only_tools_set or step.tool in only_tools_set or step.tool == "nuclei"
    ]
    if max_steps > 0 and len(filtered) > max_steps:
        nuclei_index = next((idx for idx, step in enumerate(filtered) if step.tool == "nuclei"), None)
        if nuclei_index is None:
            filtered = filtered[:max_steps]
        else:
            truncated = filtered[:max_steps]
            if any(step.tool == "nuclei" for step in truncated):
                filtered = truncated
            else:
                prioritized: list = []
                pre_nuclei = [
                    step
                    for step in filtered[:nuclei_index]
                    if step.tool in {"subfinder", "amass"}
                ]
                for step in pre_nuclei:
                    if len(prioritized) >= max_steps - 1:
                        break
                    prioritized.append(step)
                prioritized.append(filtered[nuclei_index])
                for step in filtered:
                    if step in prioritized:
                        continue
                    prioritized.append(step)
                    if len(prioritized) >= max_steps:
                        break
                filtered = prioritized[:max_steps]

    for idx, step in enumerate(filtered, start=1):
        step.step = idx
    return filtered


def resolve_orchestration(
    requested_mode: str,
    requested_max_parallel: int,
    decision_phases: dict | None,
) -> tuple[str, int]:
    phase = decision_phases.get("execution_orchestration", {}) if isinstance(decision_phases, dict) else {}
    ai_mode = str(phase.get("mode", "")).strip().lower()

    try:
        ai_max_parallel = int(str(phase.get("max_parallel", "2")).strip())
    except ValueError:
        ai_max_parallel = 2

    if requested_mode in {"sequential", "parallel"}:
        mode = requested_mode
    elif ai_mode in {"sequential", "parallel"}:
        mode = ai_mode
    else:
        mode = "sequential"

    max_parallel = requested_max_parallel if requested_max_parallel > 0 else ai_max_parallel
    max_parallel = max(1, min(8, max_parallel))
    if mode == "sequential":
        max_parallel = 1

    return mode, max_parallel


def parse_outputs(run_root: Path) -> list[dict]:
    parser_map = [
        (run_root / "data" / "raw" / "subfinder.txt", subfinder_parser.parse),
        (run_root / "data" / "raw" / "amass.txt", amass_parser.parse),
        (run_root / "data" / "raw" / "masscan.txt", masscan_parser.parse),
        (run_root / "data" / "raw" / "nmap.xml", nmap_parser.parse),
        (run_root / "data" / "raw" / "nuclei.txt", nuclei_parser.parse),
        (run_root / "data" / "raw" / "ffuf.json", ffuf_parser.parse),
        (run_root / "data" / "raw" / "gobuster.txt", gobuster_parser.parse),
    ]

    parsed: list[dict] = []
    for file_path, parser in parser_map:
        if file_path.exists():
            parsed.append(parser(file_path))
    return parsed


def _line_count(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip())


def build_nuclei_status(run_root: Path, plan: list, results: list, execute: bool) -> dict:
    nuclei_in_plan = any(step.tool == "nuclei" for step in plan)
    nuclei_result = next((res for res in results if "nuclei " in res.command), None) if execute else None
    findings_path = run_root / "data" / "raw" / "nuclei.txt"
    existing_findings_count = _line_count(findings_path)
    findings_count = existing_findings_count if (nuclei_in_plan or nuclei_result is not None) else 0

    status = {
        "planned": nuclei_in_plan,
        "executed": execute and nuclei_result is not None,
        "findings_file": "data/raw/nuclei.txt",
        "findings_count": findings_count,
        "stale_previous_findings_count": existing_findings_count if findings_count == 0 else 0,
        "state": "not_planned",
        "message": "Nuclei was not part of this run plan.",
        "return_code": None,
        "summary": "",
        "errors": None,
    }

    if nuclei_in_plan and not execute:
        status["state"] = "planned_not_executed"
        status["message"] = "Nuclei step was planned but not executed (dry run mode)."

    if execute and nuclei_result is not None:
        status["return_code"] = nuclei_result.return_code
        status["summary"] = nuclei_result.output_summary
        status["errors"] = nuclei_result.errors

        if nuclei_result.return_code != 0:
            status["state"] = "failed"
            status["message"] = "Nuclei execution failed. Check errors for details."
        elif findings_count == 0:
            status["state"] = "completed_no_matches"
            status["message"] = "Nuclei completed successfully with zero matches. Empty findings file is expected."
        else:
            status["state"] = "completed_with_matches"
            status["message"] = "Nuclei completed successfully and wrote findings."

    return status


def build_final_report_payload(full_data: dict, ai_report: dict) -> dict:
    findings = full_data.get("findings", []) if isinstance(full_data.get("findings"), list) else []
    target = full_data.get("target", {}) if isinstance(full_data.get("target"), dict) else {}
    metadata = full_data.get("scan_metadata", {}) if isinstance(full_data.get("scan_metadata"), dict) else {}
    assets = full_data.get("assets", []) if isinstance(full_data.get("assets"), list) else []

    severity_lists = {
        "critical": [],
        "high": [],
        "medium": [],
        "low": [],
    }

    subdomains = _build_subdomains(findings, assets)
    unique_urls = {
        _normalize_url_key(item.get("value", ""))
        for item in assets
        if str(item.get("type", "")).lower() == "url" and item.get("value")
    }
    unique_urls.update(
        {
            _normalize_url_key(item.get("asset", ""))
            for item in findings
            if item.get("category") in {"path", "url"} and item.get("asset")
        }
    )
    unique_urls = sorted({item for item in unique_urls if item})

    ports = _build_ports(findings)
    vulnerability_findings = [finding for finding in findings if _finding_is_vulnerability(finding)]
    deduped_entries: dict[tuple[str, str, int], dict] = {}

    for finding in vulnerability_findings:
        severity = _normalize_severity(finding.get("severity"))
        entry = _build_vulnerability_entry(finding, severity_override=severity)
        evidence = finding.get("evidence", {}) if isinstance(finding.get("evidence"), dict) else {}
        key = _vuln_dedupe_key(entry, evidence)
        if key in deduped_entries:
            deduped_entries[key] = _merge_vulnerability_entries(deduped_entries[key], entry)
        else:
            deduped_entries[key] = entry

    for entry in deduped_entries.values():
        severity = _normalize_severity(entry.get("severity"))
        if severity in severity_lists:
            severity_lists[severity].append(entry)

    for key in severity_lists:
        severity_lists[key] = _sort_vulnerability_entries(severity_lists[key])

    vuln_severity_counts = {key: len(value) for key, value in severity_lists.items()}
    findings_total = sum(vuln_severity_counts.values())

    all_vuln_entries = [
        *severity_lists["critical"],
        *severity_lists["high"],
        *severity_lists["medium"],
        *severity_lists["low"],
    ]
    recommendations = _build_recommendations(all_vuln_entries, ports, unique_urls, ai_report)

    live_hosts = len({_normalize_host_key(item["host"]) for item in ports})
    open_ports = len(ports)

    domain = str(target.get("value", ""))
    scan_start = metadata.get("scan_start") or metadata.get("generated_at")
    scan_end = metadata.get("scan_end") or scan_start
    report_name = metadata.get("report_name") or _format_report_name(domain, scan_start)

    return {
        "metadata": {
            "report_name": report_name,
            "domain": domain,
            "scan_start": scan_start,
            "scan_end": scan_end,
        },
        "summary": {
            "counts": {
                "total_subdomains": len(subdomains),
                "live_hosts": live_hosts,
                "open_ports": open_ports,
                "unique_urls": len(unique_urls),
                "vulnerabilities_total": findings_total,
                "vulnerabilities_by_severity": {
                    "critical": vuln_severity_counts.get("critical", 0),
                    "high": vuln_severity_counts.get("high", 0),
                    "medium": vuln_severity_counts.get("medium", 0),
                    "low": vuln_severity_counts.get("low", 0),
                },
            }
        },
        "critical_severity_vulnerabilities": severity_lists["critical"],
        "high_severity_vulnerabilities": severity_lists["high"],
        "medium_severity_vulnerabilities": severity_lists["medium"],
        "low_severity_vulnerabilities": severity_lists["low"],
        "subdomains": subdomains,
        "ports": ports,
        "recommendations": recommendations,
    }
