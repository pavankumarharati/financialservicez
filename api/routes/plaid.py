"""
Plaid Link token endpoint.
User links bank → Plaid monitors for life events → Life Event Agent fires.
"""
import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
import plaid
from plaid.api import plaid_api
from plaid.model.link_token_create_request import LinkTokenCreateRequest
from plaid.model.link_token_create_request_user import LinkTokenCreateRequestUser
from plaid.model.item_public_token_exchange_request import ItemPublicTokenExchangeRequest
from plaid.model.products import Products
from plaid.model.country_code import CountryCode

from api.db.client import get_supabase

router = APIRouter(prefix="/plaid", tags=["plaid"])

PLAID_ENV_MAP = {
    "sandbox": plaid.Environment.Sandbox,
    "development": plaid.Environment.Sandbox,   # v39 removed Development env
    "production": plaid.Environment.Production,
}


def get_plaid_client() -> plaid_api.PlaidApi:
    env_key = os.environ.get("PLAID_ENV", "sandbox")
    config = plaid.Configuration(
        host=PLAID_ENV_MAP.get(env_key, plaid.Environment.Sandbox),
        api_key={
            "clientId": os.environ["PLAID_CLIENT_ID"],
            "secret": os.environ["PLAID_SECRET"],
        }
    )
    api_client = plaid.ApiClient(config)
    return plaid_api.PlaidApi(api_client)


class LinkTokenRequest(BaseModel):
    user_id: str


class ExchangeTokenRequest(BaseModel):
    user_id: str
    public_token: str


@router.post("/link-token")
async def create_link_token(body: LinkTokenRequest):
    """Create a Plaid link_token for the frontend Plaid Link SDK."""
    try:
        client = get_plaid_client()
        webhook_url = os.environ.get("PLAID_WEBHOOK_URL", "")
        request = LinkTokenCreateRequest(
            user=LinkTokenCreateRequestUser(client_user_id=body.user_id),
            client_name="Financial Protection Score",
            products=[
                Products("transactions"),
                Products("liabilities"),
            ],
            country_codes=[CountryCode("US")],
            language="en",
            **({"webhook": webhook_url} if webhook_url else {}),
        )
        response = client.link_token_create(request)
        return {"link_token": response["link_token"]}
    except plaid.ApiException as e:
        raise HTTPException(status_code=400, detail=f"Plaid error: {e.body}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/exchange-token")
async def exchange_public_token(body: ExchangeTokenRequest):
    """Exchange Plaid public_token for access_token — stores in user record."""
    try:
        client = get_plaid_client()
        exchange = client.item_public_token_exchange(
            ItemPublicTokenExchangeRequest(public_token=body.public_token)
        )
        access_token = exchange["access_token"]
        item_id = exchange["item_id"]

        sb = get_supabase()
        sb.table("users").update({
            "plaid_access_token": access_token,
            "plaid_item_id": item_id,
        }).eq("id", body.user_id).execute()

        return {"status": "linked", "item_id": item_id}
    except plaid.ApiException as e:
        raise HTTPException(status_code=400, detail=f"Plaid error: {e.body}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
