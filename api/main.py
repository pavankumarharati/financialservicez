from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routes.quiz import router as quiz_router
from api.routes.webhooks import router as webhook_router
from api.routes.plaid import router as plaid_router
from api.routes.service import router as service_router
from api.routes.applications import router as applications_router
from api.routes.recommendations import router as recommendations_router
from api.routes.me import router as me_router
from api.routes.quotes import router as quotes_router

app = FastAPI(
    title="Financial Protection Score API",
    description="AI-powered financial protection scoring and recommendations",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://financialprotectionscore.com",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(quiz_router)
app.include_router(webhook_router)
app.include_router(plaid_router)
app.include_router(service_router)
app.include_router(applications_router)
app.include_router(recommendations_router)
app.include_router(me_router)
app.include_router(quotes_router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "financial-protection-score-api"}
