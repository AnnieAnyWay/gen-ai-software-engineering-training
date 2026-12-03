import pytest

from app.classifier import classify


@pytest.mark.parametrize("subject,description,category", [
    ("Login problem", "I forgot my password and 2FA codes do not arrive.", "account_access"),
    ("App crashes", "The app crashes with an error every time I open it.", "technical_issue"),
    ("Refund", "I was charged twice, please refund the payment on my invoice.", "billing_question"),
    ("Idea", "Feature request: it would be nice to have dark mode.", "feature_request"),
    ("Hello", "Just saying thanks for the great onboarding session.", "other"),
])
def test_categories(subject, description, category):
    assert classify(subject, description).category.value == category


def test_bug_report_requires_reproduction_steps():
    with_steps = classify("Bug in export", "Steps to reproduce: 1. open report. Expected result: CSV.")
    without = classify("Bug in export", "There is a bug in the export screen somewhere.")
    assert with_steps.category.value == "bug_report"
    assert without.category.value == "technical_issue"
    assert "no reproduction steps" in without.reasoning


@pytest.mark.parametrize("text,priority", [
    ("I can't access anything, production down!", "urgent"),
    ("Possible security issue with sessions", "urgent"),
    ("This is blocking our release, need help asap", "high"),
    ("Minor cosmetic issue on the footer", "low"),
    ("Question about how reports work", "medium"),
])
def test_priority_rules(text, priority):
    assert classify("Ticket", text).priority.value == priority


def test_urgent_beats_lower_priorities():
    assert classify("Critical", "minor typo but critical outage").priority.value == "urgent"


def test_normalizes_curly_apostrophe_and_cant():
    assert classify("Help", "I can’t access my dashboard").priority.value == "urgent"
    assert classify("Help", "I cant access my dashboard").priority.value == "urgent"


def test_confidence_reasoning_and_keywords():
    strong = classify("Password reset", "Password reset link and 2FA login are broken for my account locked out.")
    weak = classify("Hi", "Nothing in particular to report here today.")
    assert 0 <= weak.confidence < strong.confidence <= 1
    assert "password" in strong.keywords_found
    assert "medium" in weak.reasoning and weak.keywords_found == []


def test_mixed_signals_lower_category_confidence():
    pure = classify("Invoice", "Invoice and payment refund for billing.")
    mixed = classify("Invoice", "Invoice payment error and the app crashes.")
    assert mixed.category_confidence < pure.category_confidence


def test_word_boundaries():
    # "api" must not match inside "capital", "plan" not inside "explanation"
    assert classify("Capital", "Long explanation of something unrelated here.").category.value == "other"


def test_create_with_auto_classify_respects_explicit_values(client):
    from tests.conftest import valid_payload
    auto = client.post("/tickets", params={"auto_classify": True}, json=valid_payload()).json()
    assert auto["category"] == "account_access" and auto["manual_override"] is False
    explicit = client.post("/tickets", params={"auto_classify": True},
                           json=valid_payload(category="other", priority="low")).json()
    assert explicit["category"] == "other" and explicit["manual_override"] is True
    assert explicit["classification"]["category"] == "account_access"


def test_manual_override_kept_unless_forced(client, make_ticket):
    t = make_ticket()
    client.put(f"/tickets/{t['id']}", json={"category": "billing_question"})
    kept = client.post(f"/tickets/{t['id']}/auto-classify").json()
    assert kept["applied"] is False and kept["ticket"]["category"] == "billing_question"
    forced = client.post(f"/tickets/{t['id']}/auto-classify", params={"force": True}).json()
    assert forced["applied"] is True and forced["ticket"]["category"] == "account_access"
    triggers = [e["trigger"] for e in client.get(f"/tickets/{t['id']}/classification-history").json()]
    assert triggers == ["manual_override", "auto_classify", "auto_classify"]
