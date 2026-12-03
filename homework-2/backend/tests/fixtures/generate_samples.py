"""Regenerate the sample ticket files: python tests/fixtures/generate_samples.py

Deterministic (seeded) so the fixtures stay stable across runs.
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).parent

TEMPLATES = [
    ("account_access", "Can't access my account", "I can't access my account after the password reset. The login page says invalid credentials."),
    ("account_access", "2FA code not arriving", "The 2FA verification code never arrives by SMS, so I am locked out of the dashboard."),
    ("account_access", "Password reset link expired", "The password reset link in the email expires immediately when I click it."),
    ("technical_issue", "App crashes on startup", "The mobile app crashes on startup with an error since the last update. Production down for our team, critical."),
    ("technical_issue", "Sync timeout", "Data sync keeps failing with a timeout error after 30 seconds. This is blocking our work."),
    ("technical_issue", "Dashboard very slow", "The reports page is slow and sometimes shows a 502 error when loading."),
    ("billing_question", "Double charged this month", "I was double charged for my subscription this month. Please issue a refund asap."),
    ("billing_question", "Need invoice with VAT", "Could you send an invoice with our VAT number for the last payment?"),
    ("billing_question", "Question about pricing plan", "What is the price difference between the team plan and the business plan?"),
    ("feature_request", "Dark mode please", "Feature request: it would be nice to have dark mode in the web app. Just a suggestion."),
    ("feature_request", "Slack integration", "Please add integration with Slack so we get notified about new replies."),
    ("feature_request", "Export to Excel", "It would help a lot if you could add support for exporting reports to Excel."),
    ("bug_report", "Bug: date filter ignores timezone", "Steps to reproduce: 1. open reports 2. set date filter. Expected result: local time. Actual result: UTC."),
    ("bug_report", "Regression in CSV export", "Regression since v2.3. Steps to reproduce: export any report. Expected behavior: commas escaped. Minor issue."),
    ("bug_report", "Cosmetic glitch in header", "Small cosmetic glitch: logo overlaps menu. To reproduce, resize the window below 800px."),
    ("other", "General question", "Hello, I just wanted to say thank you for the help last week with our onboarding."),
    ("other", "Partnership inquiry", "We would like to discuss a partnership opportunity with your company team."),
]
FIRST = ["Alice", "Bob", "Chen", "Dana", "Eli", "Fatima", "George", "Hana", "Ivan", "Julia", "Kenji", "Lena"]
LAST = ["Smith", "Kowalski", "Nguyen", "Garcia", "Okafor", "Müller", "Rossi", "Ivanova", "Tanaka", "Brown"]
SOURCES = ["web_form", "email", "api", "chat", "phone"]
DEVICES = ["desktop", "mobile", "tablet"]
BROWSERS = ["Chrome 131", "Firefox 133", "Safari 18", "Edge 131"]
STATUSES = ["new", "new", "new", "in_progress", "waiting_customer", "resolved", "closed"]
AGENTS = [None, None, "agent.kim", "agent.lopez", "agent.patel"]


def make(n: int, seed: int, prefix: str) -> list[dict]:
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        _, subject, desc = TEMPLATES[i % len(TEMPLATES)]
        first, last = rnd.choice(FIRST), rnd.choice(LAST)
        out.append({
            "customer_id": f"{prefix}-{1000 + i}",
            "customer_email": f"{first.lower()}.{last.lower().replace('ü', 'u')}{i}@example.com",
            "customer_name": f"{first} {last}",
            "subject": subject,
            "description": desc,
            "status": rnd.choice(STATUSES),
            "assigned_to": rnd.choice(AGENTS),
            "tags": rnd.sample(["vip", "mobile", "web", "eu", "trial", "enterprise"], k=rnd.randint(0, 2)),
            "metadata": {"source": rnd.choice(SOURCES), "browser": rnd.choice(BROWSERS),
                         "device_type": rnd.choice(DEVICES)},
        })
    return out


CSV_COLS = ["customer_id", "customer_email", "customer_name", "subject", "description", "status",
            "assigned_to", "tags", "metadata_source", "metadata_browser", "metadata_device_type"]


def to_csv_row(t: dict) -> dict:
    return {**{k: t[k] or "" for k in CSV_COLS[:7]}, "tags": ";".join(t["tags"]),
            **{f"metadata_{k}": v for k, v in t["metadata"].items()}}


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLS)
        w.writeheader()
        w.writerows(rows)


def to_xml(tickets: list[dict]) -> str:
    parts = ['<?xml version="1.0" encoding="UTF-8"?>', "<tickets>"]
    for t in tickets:
        parts.append("  <ticket>")
        for k in CSV_COLS[:7]:
            if t[k]:
                parts.append(f"    <{k}>{escape(t[k])}</{k}>")
        parts.append("    <tags>" + "".join(f"<tag>{escape(x)}</tag>" for x in t["tags"]) + "</tags>")
        parts.append("    <metadata>" + "".join(f"<{k}>{escape(v)}</{k}>" for k, v in t["metadata"].items()) + "</metadata>")
        parts.append("  </ticket>")
    parts.append("</tickets>")
    return "\n".join(parts) + "\n"


def main() -> None:
    write_csv(HERE / "sample_tickets.csv", [to_csv_row(t) for t in make(50, 1, "CSV")])
    (HERE / "sample_tickets.json").write_text(json.dumps(make(20, 2, "JSON"), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (HERE / "sample_tickets.xml").write_text(to_xml(make(30, 3, "XML")), encoding="utf-8")

    # ---- invalid files: 3 good rows + 3 bad rows each, plus unreadable files
    good = make(3, 4, "MIX")
    bad = [dict(good[0], customer_email="not-an-email"),
           dict(good[1], subject="", description="short"),
           dict(good[2], customer_id="BAD-3", status="pending")]
    mixed = good + bad
    write_csv(HERE / "invalid_tickets.csv", [to_csv_row(t) for t in mixed])
    (HERE / "invalid_tickets.json").write_text(json.dumps(mixed, indent=2) + "\n", encoding="utf-8")
    (HERE / "invalid_tickets.xml").write_text(to_xml(mixed), encoding="utf-8")
    (HERE / "malformed.json").write_text('[{"customer_id": "X", "subject": "unterminated"\n', encoding="utf-8")
    (HERE / "malformed.xml").write_text("<tickets><ticket><subject>Oops</ticket></tickets>\n", encoding="utf-8")
    (HERE / "malformed.csv").write_text('customer_id,subject\n"C-1,"unclosed quote\n', encoding="utf-8")
    (HERE / "xxe_attack.xml").write_text(
        '<?xml version="1.0"?>\n<!DOCTYPE t [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>\n'
        "<tickets><ticket><subject>&xxe;</subject></ticket></tickets>\n", encoding="utf-8")


if __name__ == "__main__":
    main()
