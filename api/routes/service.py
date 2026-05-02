from fastapi import APIRouter
from pydantic import BaseModel
from api.agents.service_agent import run_service_agent

router = APIRouter(prefix="/service", tags=["service"])


class ChatRequest(BaseModel):
    user_id: str
    thread_id: str
    message: str


@router.post("/chat")
async def chat(body: ChatRequest):
    response = await run_service_agent(
        user_id=body.user_id,
        thread_id=body.thread_id,
        user_message=body.message,
    )
    return {"response": response}
