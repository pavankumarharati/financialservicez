# Financial Protection Score™

"Credit Karma for life insurance": a free 0–850 score that shows a person's
protection gaps (life insurance, mortgage and debt, retirement, estate
planning) and points them to the products that close each gap.

- `web/`: Next.js 15 app (quiz → score → recommendations → apply)
- `api/`: FastAPI + LangGraph agents (score, recommendation, compliance, apply,
  life events, documents, service chat) on the Claude API
- `supabase/`, `infra/`: self-hosted Supabase (Postgres + pgvector, auth,
  PostgREST, Kong) via `docker-compose.yml`

See `financial-protection-score-MASTER.md` for the business blueprint and
`LAUNCH.md` for the go-live checklist.

## Run it locally

Needs Docker, Node 20+ and Python 3.12+.

```bash
# 1. Settings: generates local Supabase secrets; other keys stay placeholders
python3 infra/make_local_env.py

# 2. Database, auth, REST gateway, Redis
docker compose up -d db auth rest kong redis

# 3. API (http://localhost:8000/health)
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn api.main:app --env-file .env --port 8000

# 4. Web (http://localhost:3000)
cd web && npm ci && npm run dev
```

Or run everything in containers: `docker compose up`.

### Offline mode

With the placeholder keys from `.env.example` the app still works end to end:

- The score is computed by fixed rules (no AI needed).
- The gap summary and recommendations use built-in text instead of Claude.
- Carrier and 401(k) results are labelled `is_estimate: true`; no calls go
  to Ladder or Capitalize.
- Service chat returns 503 until `ANTHROPIC_API_KEY` is set.

Fill in real keys in `.env` to turn each integration on.

## Tests

```bash
.venv/bin/python -m pytest api/tests
```

Tests run fully offline (no AI, carrier or database calls).

## Settings you still need to fill in

| Setting | Used for |
|---|---|
| `ANTHROPIC_API_KEY` | AI gap summary, ranking, compliance review, chat |
| `PLAID_CLIENT_ID`, `PLAID_SECRET`, `PLAID_WEBHOOK_SECRET` | Bank linking, life-event detection |
| `LADDER_API_KEY`, `BESTOW_API_KEY` | Term life quotes |
| `CAPITALIZE_API_KEY` | Old 401(k) search |
| `TRUST_AND_WILL_AFFILIATE_CODE` | Will & trust referral links |
| `DOCUSIGN_INTEGRATION_KEY`, `DOCUSIGN_ACCOUNT_ID`, `DOCUSIGN_PRIVATE_KEY` | E-signatures |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_BUCKET` | Document upload + OCR |
| `OPENAI_API_KEY` | Product embeddings (`api/db/seed_products.py`) |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | Agent tracing (optional) |

For informational and educational purposes only. Not financial, insurance,
or legal advice.
