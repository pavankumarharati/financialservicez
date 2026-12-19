from fastapi.testclient import TestClient

from api.main import app
from api.routes import quiz as quiz_routes
from api.agents import compliance_agent

client = TestClient(app)

ANSWERS = dict(life_stage="has_kids", income_band="75k_150k", life_insurance="employer_only",
               coverage_amount="1_to_5x", mortgage_debt="mortgage_only", retirement="forgotten_401k",
               estate_planning="no_not_priority", email="test@example.com", state="CA")


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_quiz_submit_end_to_end_offline(monkeypatch):
    async def fake_user(email, profile):
        return "user-1"

    async def fake_save_score(user_id, data):
        return "score-1"

    async def fake_log_audit(data):
        return "audit-1"

    monkeypatch.setattr(quiz_routes, "get_or_create_user", fake_user)
    monkeypatch.setattr(quiz_routes, "save_score", fake_save_score)
    monkeypatch.setattr(compliance_agent, "log_audit", fake_log_audit)

    r = client.post("/quiz/submit", json=ANSWERS)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["score"] == 165                       # need-based: cover meets ~23% of a 13x need
    assert body["needs"]["need_multiple"] == 13.0
    assert {r["product_type"] for r in body["recommendations_preview"]} <= {"term_life", "401k_rollover", "will_trust"}
    assert body["user_id"] == "user-1" and body["score_id"] == "score-1"
    recs = body["recommendations_preview"]
    assert 1 <= len(recs) <= 3
    assert all(rec.get("disclaimer") for rec in recs)
    assert "commission" not in r.text


def test_quiz_rejects_bad_email():
    r = client.post("/quiz/submit", json={**ANSWERS, "email": "not-an-email"})
    assert r.status_code == 422


def test_plaid_webhook_rejects_unsigned():
    r = client.post("/webhooks/plaid", json={"item_id": "x"})
    assert r.status_code == 401


def test_document_webhook_requires_secret():
    r = client.post("/webhooks/document-upload", json={})
    assert r.status_code == 401


def test_chat_off_without_llm_key():
    r = client.post("/service/chat", json={"user_id": "u", "thread_id": "t", "message": "hi"})
    assert r.status_code == 503
