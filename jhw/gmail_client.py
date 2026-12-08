"""Read-only Gmail access.

Uses the `gmail.readonly` scope: the app can search and read message headers
and snippets. It cannot send, delete or change anything in your mailbox.
Nothing leaves your machine: results are written to local files only.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Iterator

from .classify import Email

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]

# Searches that together find applications, rejections and offers.
QUERIES = [
    'from:jobs-noreply@linkedin.com subject:"your application was sent"',
    'from:jobs-noreply@linkedin.com subject:"your application to"',
    "in:sent (subject:application OR subject:applying OR subject:CV OR subject:resume "
    "OR subject:internship OR subject:learnership OR subject:graduate)",
    '-in:sent ("thank you for applying" OR "thanks for applying" OR "application received" '
    'OR "received your application" OR "thank you for your application" OR "Indeed Application")',
    "-in:sent (unfortunately OR regret OR unsuccessful OR \"other candidates\" OR \"no longer available\") application",
    '-in:sent ("offer letter" OR "pleased to offer" OR "offer of employment" OR "employment contract" '
    'OR "engagement letter" OR "you have been selected")',
]


def connect(credentials_path: str = "credentials.json", token_path: str = "token.json"):
    """Open a Gmail API client, running the browser sign-in the first time."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if os.path.exists(token_path):
        creds = Credentials.from_authorized_user_file(token_path, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(credentials_path):
                raise SystemExit(
                    f"Missing {credentials_path}. See README: 'Get Gmail credentials'."
                )
            flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(token_path, "w") as fh:
            fh.write(creds.to_json())
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _ids(service, query: str) -> Iterator[str]:
    token = None
    while True:
        resp = service.users().messages().list(userId="me", q=query, pageToken=token, maxResults=500).execute()
        for m in resp.get("messages", []):
            yield m["id"]
        token = resp.get("nextPageToken")
        if not token:
            return


def fetch(service, after: str, before: str) -> list[Email]:
    """All candidate emails between two dates (YYYY/MM/DD, `before` exclusive)."""
    window = f" after:{after} before:{before}"
    ids: dict[str, None] = {}
    for q in QUERIES:
        for i in _ids(service, q + window):
            ids.setdefault(i)

    out: list[Email] = []
    for n, mid in enumerate(ids, 1):
        msg = service.users().messages().get(
            userId="me", id=mid, format="metadata", metadataHeaders=["Subject", "From", "To", "Date"]
        ).execute()
        h = {x["name"].lower(): x["value"] for x in msg.get("payload", {}).get("headers", [])}
        try:
            date = parsedate_to_datetime(h.get("date", ""))
        except (TypeError, ValueError):
            date = datetime.fromtimestamp(int(msg["internalDate"]) / 1000, timezone.utc)
        out.append(Email(
            id=mid, date=date, sender=h.get("from", ""), to=h.get("to", ""),
            subject=h.get("subject", ""), snippet=msg.get("snippet", ""),
            sent_by_me="SENT" in msg.get("labelIds", []),
        ))
        if n % 100 == 0:
            print(f"  read {n}/{len(ids)} emails")
    return out
