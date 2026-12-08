from datetime import datetime, timezone

from jhw.classify import Email, classify, dedupe, company_key
from jhw.stats import compute


def mail(subject, sender="Acme <jobs@acme.co.za>", snippet="", to="", sent=False, day=10):
    return Email("id-" + subject[:20] + str(day), datetime(2026, 3, day, tzinfo=timezone.utc), sender, to, subject, snippet, sent)


def test_linkedin_application():
    ev = classify(mail("Itumeleng, your application was sent to Northwind", sender="LinkedIn <jobs-noreply@linkedin.com>"))
    assert ev.kind == "application" and ev.channel == "LinkedIn" and ev.company == "Northwind"


def test_sent_application_and_replies_ignored():
    ev = classify(mail("Application: Junior Data Analyst", to="hr@fabrikam.co.za", sent=True))
    assert ev.kind == "application" and ev.channel == "Email" and ev.company == "fabrikam"
    assert classify(mail("Re: Application: Junior Data Analyst", to="hr@fabrikam.co.za", sent=True)) is None
    assert classify(mail("Lunch on Friday?", to="friend@gmail.com", sent=True)) is None


def test_receipt_rejection_offer():
    assert classify(mail("Thank you for applying to Acme")).kind == "application"
    assert classify(mail("Your application", snippet="Unfortunately we will not be moving forward")).kind == "rejection"
    assert classify(mail("Junior Analyst role offer", snippet="We are pleased to offer you the role")).kind == "offer"


def test_noise_ignored():
    assert classify(mail("Acme is hiring a Data Analyst", sender="LinkedIn <jobalerts-noreply@linkedin.com>")) is None


def test_linkedin_status_rejection_kept():
    ev = classify(mail("Your application to Data Analyst at Wipro", sender="LinkedIn <jobs-noreply@linkedin.com>",
                       snippet="Unfortunately, Wipro has decided not to move forward"))
    assert ev.kind == "rejection" and ev.company == "Wipro"


def test_dedupe_careers_site_after_linkedin():
    a = classify(mail("Itumeleng, your application was sent to Deloitte SA", sender="LinkedIn <jobs-noreply@linkedin.com>"))
    b = classify(mail("Thank you for applying to Deloitte", sender="Deloitte <notification@smartrecruiters.com>", day=11))
    out = dedupe([a, b])
    assert len(out) == 1 and out[0].channel == "LinkedIn"


def test_rejection_matches_application_by_domain():
    app = classify(mail("Application: Data Analyst", to="hr@fabrikam.co.za", sent=True))
    rej = classify(mail("Your application", sender="Fabrikam HR <hr@fabrikam.co.za>", snippet="Unfortunately not this time"))
    assert app.company == rej.company == "fabrikam"
    ats = classify(mail("Thank you for applying to Northwind", sender="Northwind <notification@smartrecruiters.com>"))
    assert ats.company == "Northwind"
    rows = [app.as_row(), rej.as_row()]
    assert compute(rows, 2026)["years"]["2026"]["implied"] == 0


def test_company_key():
    assert company_key("Deloitte SA") == company_key("deloitte")
    assert company_key("Jalia Technologies (Pty) Ltd") == "jaliatechnologies"


def test_compute_implied_and_rates():
    rows = [
        {"date": "2026-03-01", "kind": "application", "channel": "LinkedIn", "company": "A"},
        {"date": "2026-03-02", "kind": "application", "channel": "Email", "company": "B"},
        {"date": "2026-04-01", "kind": "rejection", "channel": "-", "company": "A"},
        {"date": "2026-04-02", "kind": "rejection", "channel": "-", "company": "C"},  # no application seen: implied
        {"date": "2026-05-01", "kind": "offer", "channel": "-", "company": "B"},
    ]
    y = compute(rows, 2026)["years"]["2026"]
    assert y["applications"] == 3 and y["implied"] == 1
    assert y["rejections"] == 2 and y["offers"] == 1 and y["no_reply"] == 0
    assert y["monthly"]["Mar"] == 2
