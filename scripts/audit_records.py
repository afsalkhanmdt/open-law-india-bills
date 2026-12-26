#!/usr/bin/env python3
"""Check bill record completeness and the availability of cited source URLs."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import pathlib
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
RECORDS = ROOT / "records"
OUT = ROOT / "monitoring" / "report.md"
MAX_BYTES = 30 * 1024 * 1024
TIMEOUT = 25
REQUIRED = ("jurisdiction", "slug", "title", "date", "pdf", "event", "status")
USER_AGENT = "OpenLawIndiaLifecycleMonitor/1.0 (+https://github.com/afsalkhanmdt/open-law-india-bills)"


def fetch(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/pdf,text/html,*/*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as response:
        chunks, size = [], 0
        while True:
            chunk = response.read(128 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > MAX_BYTES:
                raise ValueError("source exceeds 30 MB safety limit")
            chunks.append(chunk)
        data = b"".join(chunks)
        if not data:
            raise ValueError("empty response")
        return {
            "url": url,
            "http_status": response.status,
            "content_type": response.headers.get("Content-Type", ""),
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            "looks_like_pdf": data.startswith(b"%PDF"),
        }


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc)
    files = sorted(RECORDS.glob("*.json"))
    issues, rows, sources = [], [], []
    seen = set()
    for path in files:
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            issues.append((path.name, "Invalid JSON: " + str(exc)))
            continue
        for field in ("date", "statusDate"):
            value = record.get(field)
            if value:
                try:
                    dt.date.fromisoformat(value)
                except (TypeError, ValueError):
                    issues.append((path.name, "Invalid " + field + " date"))
        for index, item in enumerate(record.get("history", [])):
            if isinstance(item, dict) and item.get("date"):
                try:
                    dt.date.fromisoformat(item["date"])
                except (TypeError, ValueError):
                    issues.append((path.name, f"Invalid history date at entry {index + 1}"))
        missing = [key for key in REQUIRED if not record.get(key)]
        for key in missing:
            issues.append((path.name, "Missing required field " + key))
        if record.get("slug") and record["slug"] != path.stem:
            issues.append((path.name, "slug does not match filename"))
        if not record.get("history"):
            issues.append((path.name, "No lifecycle history"))
        deadline = record.get("consultationDeadline")
        if deadline:
            try:
                end = dt.date.fromisoformat(deadline)
                if end < now.date() and "consultation" in str(record.get("status", "")).lower():
                    issues.append((path.name, "Consultation deadline has passed; review status manually"))
            except ValueError:
                issues.append((path.name, "Invalid consultationDeadline date"))
        urls = []
        for field in ("pdf",):
            if isinstance(record.get(field), str) and record[field].startswith("https://"):
                urls.append(record[field])
        for item in record.get("history", []):
            u = item.get("source") if isinstance(item, dict) else None
            if isinstance(u, str) and u.startswith("https://"):
                urls.append(u)
        for url in dict.fromkeys(urls):
            if url in seen:
                continue
            seen.add(url)
            try:
                item = fetch(url)
                if url.lower().split("?", 1)[0].endswith(".pdf") and not item["looks_like_pdf"]:
                    item["warning"] = "URL ends in .pdf but response did not start with a PDF signature"
                sources.append(item)
                if item.get("warning"):
                    issues.append((path.name, item["warning"]))
            except Exception as exc:
                sources.append({"url": url, "error": type(exc).__name__ + ": " + str(exc), "checked_at": now.isoformat()})
                issues.append((path.name, "Source unavailable: " + url))
        rows.append((path.name, record.get("title", "(untitled)"), record.get("status", "unknown"), len(urls)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Automated bill archive check",
        "",
        "Run at " + now.isoformat(),
        "",
        "This report checks record shape, date fields, and cited URL availability. It does not infer passage, assent, commencement, or legal effect. Review every proposed lifecycle change against primary evidence.",
        "",
        f"Records checked: {len(files)} · unique source URLs checked: {len(sources)} · review flags: {len(issues)}",
        "",
        "## Records",
        "",
        "| File | Bill | Recorded status | Cited URLs |",
        "| --- | --- | --- | ---: |",
    ]
    for filename, title, status, count in rows:
        lines.append(f"| {filename} | {title.replace('|', '/')} | {status.replace('|', '/')} | {count} |")
    lines += ["", "## Source checks", ""]
    for source in sources:
        if source.get("error"):
            lines.append("- **Unavailable** " + source["url"] + " — " + source["error"])
        else:
            lines.append("- **Reachable** " + source["url"] + f" — HTTP {source['http_status']}, {source['bytes']} bytes, SHA-256 {source['sha256']}")
    lines += ["", "## Review flags", ""]
    lines += [f"- **{name}** — {message}" for name, message in issues] or ["- None."]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
