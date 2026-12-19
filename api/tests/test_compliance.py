import asyncio

from api.agents import compliance_agent
from api.agents.compliance_agent import inject_disclaimer


def test_disclaimers_and_commission_stripped():
    state = {"raw_output": {"recommendations": [
        {"product_type": "iul", "quote": {"monthly_premium": 50, "potential_commission": 3000}},
        {"product_type": "will_trust", "quote": {"commission_range": "$80-$180", "url": "x"}},
    ]}}
    out = inject_disclaimer(state)["compliant_output"]
    iul, will = out["recommendations"]
    assert "informational" in out["disclaimer"].lower()
    assert iul["disclaimer"] != will["disclaimer"]          # IUL gets the extra disclosure
    assert "potential_commission" not in iul["quote"]
    assert "commission_range" not in will["quote"]
    assert will["quote"]["url"] == "x"


def test_compliance_agent_writes_audit_log(monkeypatch):
    logged = {}

    async def fake_log_audit(data):
        logged.update(data)
        return "audit-1"

    monkeypatch.setattr(compliance_agent, "log_audit", fake_log_audit)
    result = asyncio.run(compliance_agent.run_compliance_agent(
        agent_name="test", user_id="u1", raw_output={"recommendations": []},
    ))
    assert result["audit_id"] == "audit-1"
    assert logged["disclaimer_injected"] is True
    assert logged["agent_name"] == "test"
