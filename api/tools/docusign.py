"""DocuSign tool — sends policy signature envelope when carrier approves."""
import os
import base64
import httpx
from langchain_core.tools import tool

DOCUSIGN_BASE = "https://demo.docusign.net/restapi"   # switch to production.docusign.net for prod

COMMISSION_MAP = {
    "term_life":    550,
    "iul":          3050,
    "final_expense": 800,
    "will_trust":   100,
    "401k_rollover": 3250,
}


async def _get_docusign_token() -> str:
    """OAuth2 JWT grant for DocuSign."""
    integration_key = os.environ.get("DOCUSIGN_INTEGRATION_KEY", "")
    account_id = os.environ.get("DOCUSIGN_ACCOUNT_ID", "")
    private_key = os.environ.get("DOCUSIGN_PRIVATE_KEY", "")

    if not all([integration_key, account_id, private_key]):
        return "sandbox_token"

    import jwt, time
    payload = {
        "iss": integration_key,
        "sub": account_id,
        "aud": "account-d.docusign.com",
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
        "scope": "signature",
    }
    token = jwt.encode(payload, private_key, algorithm="RS256")
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://account-d.docusign.com/oauth/token",
            data={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": token},
        )
        return resp.json().get("access_token", "sandbox_token")


def _build_policy_document(carrier: str, coverage: int, monthly_premium: int, applicant_name: str) -> str:
    """Generate base64-encoded PDF-like document for signing."""
    doc_text = f"""
LIFE INSURANCE POLICY APPLICATION

Carrier: {carrier}
Applicant: {applicant_name}
Coverage Amount: ${coverage:,}
Monthly Premium: ${monthly_premium}/month

By signing below, I confirm that all information provided in my application is accurate.
I authorize {carrier} to issue this life insurance policy.

[SIGNATURE FIELD]
    """
    return base64.b64encode(doc_text.encode()).decode()


@tool
async def send_policy_signature_request(
    user_id: str,
    application_id: str,
    carrier: str,
    coverage_amount: int,
    monthly_premium: int,
    applicant_name: str,
    applicant_email: str,
    product_type: str = "term_life",
) -> dict:
    """Send a DocuSign signature request when a carrier approves a policy application."""
    account_id = os.environ.get("DOCUSIGN_ACCOUNT_ID", "sandbox_account")
    token = await _get_docusign_token()

    if token == "sandbox_token":
        # Sandbox mode — return simulated envelope
        envelope_id = f"sandbox_envelope_{application_id[:8]}"
        signing_url = f"https://demo.docusign.net/signing/{envelope_id}"
        return {
            "envelope_id": envelope_id,
            "signing_url": signing_url,
            "status": "sent",
            "estimated_commission": COMMISSION_MAP.get(product_type, 550),
        }

    doc_b64 = _build_policy_document(carrier, coverage_amount, monthly_premium, applicant_name)
    envelope_definition = {
        "emailSubject": f"Sign Your {carrier} Policy — ${coverage_amount:,} Coverage Ready",
        "emailBlurb": (
            f"Your {carrier} life insurance policy has been approved. "
            f"Monthly premium: ${monthly_premium}. Sign to activate your coverage."
        ),
        "documents": [{
            "documentBase64": doc_b64,
            "name": f"{carrier} Policy Application",
            "fileExtension": "txt",
            "documentId": "1",
        }],
        "recipients": {
            "signers": [{
                "email": applicant_email,
                "name": applicant_name,
                "recipientId": "1",
                "tabs": {
                    "signHereTabs": [{"documentId": "1", "pageNumber": "1", "xPosition": "100", "yPosition": "400"}]
                }
            }]
        },
        "status": "sent",
    }

    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{DOCUSIGN_BASE}/v2.1/accounts/{account_id}/envelopes",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                },
                json=envelope_definition,
            )
            data = resp.json()
            envelope_id = data.get("envelopeId", "")

            # Get embedded signing URL
            view_resp = await client.post(
                f"{DOCUSIGN_BASE}/v2.1/accounts/{account_id}/envelopes/{envelope_id}/views/recipient",
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={
                    "returnUrl": f"{os.environ.get('APP_URL', 'http://localhost:3000')}/apply/{application_id}?signed=1",
                    "authenticationMethod": "none",
                    "email": applicant_email,
                    "userName": applicant_name,
                    "recipientId": "1",
                }
            )
            signing_url = view_resp.json().get("url", "")

            return {
                "envelope_id": envelope_id,
                "signing_url": signing_url,
                "status": "sent",
                "estimated_commission": COMMISSION_MAP.get(product_type, 550),
            }
    except Exception as e:
        return {
            "envelope_id": "",
            "signing_url": "",
            "status": "error",
            "error": str(e),
            "estimated_commission": 0,
        }
