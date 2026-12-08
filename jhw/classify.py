"""Turn raw email metadata into job-search events.

Each email becomes at most one event:
  application  - you applied (LinkedIn confirmation, an email you sent, or a careers-site receipt)
  rejection    - a company said no, or told you the role closed
  offer        - an offer, contract or engagement letter

Rules are plain regular expressions so they are easy to read and tweak.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from datetime import datetime

LINKEDIN_SENT = re.compile(r"your application was sent to (?P<company>.+)$", re.I)

APPLY_SUBJECT = re.compile(
    r"\b(application|applying|apply|cv|resume|résumé|vacancy|position|internship|learnership|graduate programme|graduate program)\b",
    re.I,
)
REPLY_PREFIX = re.compile(r"^\s*(re|fw|fwd|aw)\s*:", re.I)

RECEIPT = re.compile(
    r"(thank(s| you) for (applying|your application|your interest)|application (has been |was )?received|"
    r"received your application|application (submitted|confirmation)|indeed application:|acknowledg(e)?ment of application|"
    r"your application (for|to) .+ (is in|has been received))",
    re.I,
)

REJECTION = re.compile(
    r"(unfortunately|regret to inform|not been successful|unsuccessful|not to (move|proceed) forward|"
    r"not (be )?moving forward|move forward with other|other candidates|will not be progressing|"
    r"not been selected|position has been filled|no longer available|closed or cancelled|"
    r"decided to pursue other|not (be )?proceeding with your application)",
    re.I,
)

OFFER = re.compile(
    r"(pleased to offer|offer of employment|offer letter|letter of offer|employment contract|"
    r"engagement letter|you have been selected for|role offer|job offer|welcome to the team)",
    re.I,
)

# Mail that mentions jobs but isn't about your own applications.
NOISE_SENDERS = re.compile(
    r"(jobalerts-noreply|newsletters-noreply|updates-noreply|messages-noreply|jobs-listings|"
    r"match\.indeed|jobalerts\.|glassdoor|quora|noreply@medium)",
    re.I,
)
NOISE_SUBJECT = re.compile(r"(is hiring|you may be a fit|jobs? (alert|for you)|webinar|newsletter|hackathon)", re.I)

SHARED_SENDERS = re.compile(
    r"@([\w.-]*\.)?(smartrecruiters|workablemail|workable|myworkday|successfactors|breezy-mail|greenhouse-mail|"
    r"greenhouse|lever|icims|teamtailor-mail|bamboohr|jobvite|applytojob|simplify\.hr|placementpartner|"
    r"manatal|comeet-notifications|ceipalmail|pnet|indeed|gmail|yahoo|hotmail|outlook)\.",
    re.I,
)

COMPANY_SUFFIX =re.compile(r"\b(pty|ltd|limited|inc|llc|plc|sa|south africa|group|\(pty\))\b", re.I)


@dataclass
class Email:
    id: str
    date: datetime
    sender: str          # "Name <addr@domain>"
    to: str
    subject: str
    snippet: str
    sent_by_me: bool


@dataclass
class Event:
    id: str
    date: str            # ISO date
    kind: str            # application | rejection | offer
    channel: str         # LinkedIn | Email | Careers site | Indeed | -
    company: str
    subject: str

    def as_row(self) -> dict:
        return asdict(self)


def _domain(addr: str) -> str:
    m = re.search(r"@([\w.-]+)", addr or "")
    if not m:
        return ""
    parts = m.group(1).lower().split(".")
    if len(parts) < 2:
        return parts[0]
    # "recruit.example.co.za" -> "example"; "careers.example.com" -> "example"
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in {"co", "com", "org", "ac", "gov", "net"}:
        return parts[-3]
    return parts[-2]


def _display_name(addr: str) -> str:
    m = re.match(r'\s*"?([^"<]+?)"?\s*<', addr or "")
    return m.group(1).strip() if m else ""


def company_key(name: str) -> str:
    """Normalise a company name so 'Deloitte SA' and 'deloitte' match."""
    name = COMPANY_SUFFIX.sub(" ", (name or "").lower())
    return re.sub(r"[^a-z0-9]", "", name)


def classify(e: Email) -> Event | None:
    text = f"{e.subject} {e.snippet}"
    day = e.date.date().isoformat()

    if e.sent_by_me:
        if REPLY_PREFIX.search(e.subject) or not APPLY_SUBJECT.search(e.subject):
            return None
        company = _domain(e.to) or "unknown"
        return Event(e.id, day, "application", "Email", company, e.subject)

    m = LINKEDIN_SENT.search(e.subject)
    if m and "linkedin.com" in e.sender.lower():
        return Event(e.id, day, "application", "LinkedIn", m.group("company").strip(), e.subject)

    if NOISE_SENDERS.search(e.sender) or NOISE_SUBJECT.search(e.subject):
        # LinkedIn's "Your application to X at Y" status mails are the exception: they carry rejections.
        if not ("linkedin.com" in e.sender.lower() and e.subject.lower().startswith("your application to")):
            return None

    # A company's own domain names it best ("hr@fabrikam.co.za" -> "fabrikam");
    # recruiting systems and webmail send for many companies, so use the sender's name there.
    dom = _domain(e.sender)
    company = _display_name(e.sender) or dom if (not dom or SHARED_SENDERS.search(e.sender)) else dom
    m2 = re.search(r" at (.+)$", e.subject)
    if "linkedin.com" in e.sender.lower() and m2:
        company = m2.group(1).strip()

    if OFFER.search(text):
        return Event(e.id, day, "offer", "-", company, e.subject)
    if REJECTION.search(text):
        return Event(e.id, day, "rejection", "-", company, e.subject)
    if RECEIPT.search(text):
        channel = "Indeed" if "indeed" in e.sender.lower() else "Careers site"
        return Event(e.id, day, "application", channel, company, e.subject)
    return None


def dedupe(events: list[Event]) -> list[Event]:
    """Drop repeat events.

    - The same email ID is counted once.
    - A careers-site receipt within 2 days of a LinkedIn or emailed application
      to the same company is the same application, so it is dropped.
    - Repeat emails to the same recipient with the same subject are one application.
    """
    seen_ids, out = set(), []
    apps = [ev for ev in events if ev.kind == "application" and ev.channel in {"LinkedIn", "Email"}]
    seen_subjects = set()
    for ev in sorted(events, key=lambda x: x.date):
        if ev.id in seen_ids:
            continue
        seen_ids.add(ev.id)
        if ev.kind == "application" and ev.channel in {"Careers site", "Indeed"}:
            key = company_key(ev.company)
            d = datetime.fromisoformat(ev.date)
            if key and any(
                company_key(a.company) == key and abs((datetime.fromisoformat(a.date) - d).days) <= 2 for a in apps
            ):
                continue
        if ev.kind == "application" and ev.channel == "Email":
            k = (company_key(ev.company), re.sub(r"\W+", "", ev.subject.lower()))
            if k in seen_subjects:
                continue
            seen_subjects.add(k)
        out.append(ev)
    return out
