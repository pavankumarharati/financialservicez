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
# 1. Settings: writes .env and web/.env.local with fresh local Supabase
#    secrets; third-party keys stay placeholders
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

### Try it

1. Open http://localhost:3000 and take the quiz (9 questions).
2. On the score page, choose "create a free account" and sign up with the
   same email. Locally, email confirmation is skipped.
3. Retake the quiz with different answers. http://localhost:3000/dashboard
   shows your score over time, the latest breakdown and open gaps.

In production set `GOTRUE_MAILER_AUTOCONFIRM=false` and configure SMTP, so
people must confirm their email before past quiz results are linked.

## How the score works

- **Needs first** (`api/agents/needs.py`): life insurance need is estimated
  from dependents, income, mortgage/debt and age. No one relying on your
  income means no income-replacement need.
- **Score** (`api/agents/score_agent.py`): life insurance points measure how
  much of that need your cover meets; employer-only cover loses points
  because it ends with the job.
- **Suitability** (`api/agents/suitability.py`): runs before any ranking.
  A product is only shown when it fits, and each decision is logged with a
  reason. IUL is only shown to people with $150k+ income, dependents, age
  30–54, who already max their 401(k)/IRA, and always after term.

### Offline mode

With the placeholder keys from `.env.example` the app still works end to end:

- The score is computed by fixed rules (no AI needed).
- The gap summary and recommendations use built-in text instead of Claude.
- Carrier and 401(k) results are labelled `is_estimate: true`; no calls go
  to Ladder or Capitalize.
- Service chat returns 503 until `ANTHROPIC_API_KEY` is set.

Fill in real keys in `.env` to turn each integration on.

## Live quotes

`/quotes` compares prices side by side. Each source is a small adapter in
`api/quotes/`; the service calls every configured one at once and sorts by
price. With no keys, or while `LIVE_QUOTES_ENABLED=false`, it shows estimates
from average market rates, clearly labelled, with no insurer name or apply
link. Every set of prices shown is written to the audit log.

| Source | Built | Covers | What you need to go live |
|---|---|---|---|
| Ethos Quotes API | Yes | Term, whole life (simplified / guaranteed issue, i.e. final expense) | Access token from an Ethos account manager (support@ethos.com); they whitelist the server IPs. Set `ETHOS_API_ACCESS_TOKEN`, `ETHOS_APPLY_URL` |
| Ladder API | Yes | Term (10–30 yrs) | Partner key from api@ladderlife.com; agree how prices are displayed. Quotes need ZIP, height, weight, income. Set `LADDER_API_KEY`, `LADDER_APPLY_URL` |
| BackNine | Not yet | Multi-carrier quotes + e-application | Life license, carrier contracting through BackNine, E&O insurance. No software fee when BackNine is your general agency |
| Compulife API | Not yet | Multi-carrier term and final expense comparison with AM Best ratings | Paid API subscription (listed at $480/yr on Capterra); field docs come with the subscription |

Then set `LIVE_QUOTES_ENABLED=true`. Keep it off until you hold a producer
license in each state you sell in and each source has approved you.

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
