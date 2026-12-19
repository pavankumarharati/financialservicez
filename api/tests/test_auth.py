import pytest
from fastapi.testclient import TestClient

import api.auth as auth
import api.db.client as db_client
from api.main import app
from api.agents import compliance_agent
from api.tests.fake_supabase import FakeSupabase

client = TestClient(app)

ANSWERS = dict(life_stage="has_kids", income_band="75k_150k", life_insurance="employer_only",
               coverage_amount="1_to_5x", mortgage_debt="mortgage_only", retirement="on_track",
               estate_planning="no_not_priority", email="pat@example.com", state="CA",
               age_band="30_44", dependents=2)

TOKENS = {
    "good": auth.AuthUser(id="auth-pat", email="pat@example.com", email_confirmed=True),
    "unconfirmed": auth.AuthUser(id="auth-eve", email="pat@example.com", email_confirmed=False),
    "other": auth.AuthUser(id="auth-sam", email="sam@example.com", email_confirmed=True),
}


@pytest.fixture
def fake_db(monkeypatch):
    fake = FakeSupabase()
    monkeypatch.setattr(db_client, "get_supabase", lambda: fake)
    monkeypatch.setattr(auth, "get_supabase", lambda: fake)
    import api.routes.me as me
    monkeypatch.setattr(me, "get_supabase", lambda: fake)
    monkeypatch.setattr(auth, "_verify", lambda token: TOKENS.get(token))

    async def fake_log_audit(data):
        return "audit-1"
    monkeypatch.setattr(compliance_agent, "log_audit", fake_log_audit)
    return fake


def bearer(t):
    return {"Authorization": f"Bearer {t}"}


def test_history_requires_sign_in(fake_db):
    assert client.get("/me/scores").status_code == 401
    assert client.get("/me/scores", headers=bearer("nope")).status_code == 401


def test_anonymous_quiz_then_sign_in_shows_history(fake_db):
    # Two quizzes taken before signing up, with the same email.
    for retirement in ("nothing", "on_track"):
        r = client.post("/quiz/submit", json={**ANSWERS, "retirement": retirement})
        assert r.status_code == 200, r.text

    r = client.get("/me/scores", headers=bearer("good"))
    assert r.status_code == 200
    scores = r.json()["scores"]
    assert len(scores) == 2
    assert scores[0]["score"] < scores[1]["score"]
    assert all(s["label"] for s in scores)


def test_unconfirmed_email_cannot_claim_scores(fake_db):
    client.post("/quiz/submit", json=ANSWERS)
    r = client.get("/me/scores", headers=bearer("unconfirmed"))
    assert r.status_code == 200
    assert r.json()["scores"] == []


def test_signed_in_quiz_saves_to_own_account(fake_db):
    r = client.post("/quiz/submit", json={**ANSWERS, "email": "typo@example.com"},
                    headers=bearer("other"))
    assert r.status_code == 200
    assert len(client.get("/me/scores", headers=bearer("other")).json()["scores"]) == 1
    # Not visible to anyone else.
    assert client.get("/me/scores", headers=bearer("good")).json()["scores"] == []
