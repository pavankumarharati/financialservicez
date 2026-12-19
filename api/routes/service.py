from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from api.agents.service_agent import run_service_agent
from api.settings import llm_available

router = APIRouter(prefix="/service", tags=["service"])


class ChatRequest(BaseModel):
    user_id: str
    thread_id: str
    message: str


@router.post("/chat")
async def chat(body: ChatRequest):
    if not llm_available():
        raise HTTPException(status_code=503, detail="AI chat is off: set ANTHROPIC_API_KEY to turn it on.")
    response = await run_service_agent(
        user_id=body.user_id,
        thread_id=body.thread_id,
        user_message=body.message,
    )
    return {"response": response}
