# Launch Checklist — Financial Protection Score™

## Day 1: Go Live (No License Needed)

### 1. Clone Paperclip
```bash
git clone https://github.com/paperclipai/paperclip.git
cd paperclip && npm install && npm run dev
# Import paperclip/company.json via UI → "New Company" → import
```

### 2. Set up environment
```bash
cp .env.example .env
# Fill in: ANTHROPIC_API_KEY, SUPABASE_URL, SUPABASE_SERVICE_KEY
# Get sandbox keys: Plaid, Ladder, Bestow (all free sandbox)
```

### 3. Set up Supabase
```
1. supabase.com → New project → copy URL + keys to .env
2. SQL Editor → paste supabase/schema.sql → Run
3. SQL Editor → paste infra/supabase_match_products.sql → Run
4. python api/db/seed_products.py   (seeds carrier product embeddings)
```

### 4. Run locally
```bash
docker-compose up
# API: http://localhost:8000/health
# Web: http://localhost:3000
```

### 5. Deploy to Vercel (frontend)
```bash
cd web
npx vercel --prod
# Set env vars in Vercel dashboard: NEXT_PUBLIC_API_URL, NEXT_PUBLIC_SUPABASE_*
```

### 6. Deploy API (Railway or Render — free tier)
```bash
# railway.app → New project → Deploy from GitHub → set env vars
# Or: render.com → Web Service → Docker → set env vars
```

### 7. Apply Trust & Will affiliate (earn Day 3)
```
trustandwill.com/affiliate-program → via Impact.com
Approval in 48 hours
Put your affiliate code in .env: TRUST_AND_WILL_AFFILIATE_CODE=YOUR_CODE
```

### 8. Post quiz URL on Reddit
```
r/personalfinance, r/freelance, r/FirstTimeHomeBuyer
Use the hook post from financial-protection-score-MASTER.md
Target: 50 quiz completions, 10 email captures in Week 1
```

---

## Week 2: License + Real Carrier Quotes

```
1. ExamFX.com → enroll CA Life & Health pre-licensing ($150)
2. Email Ladder: api@ladderlife.com (use Template A in master doc)
3. Email Bestow: partnerships@bestow.com (use Template A)
4. Email Capitalize: partnerships@hicapitalize.com
5. Get Plaid production keys: plaid.com/docs
```

## Week 3: FMO + First Closeable Policies

```
1. License arrives → call Digital BGA: (800) 590-7207
   Use phone script in financial-protection-score-MASTER.md
2. Switch Ladder/Bestow APIs from sandbox → production keys
3. First real quotes show in app → first closeable policies
```

## Week 5: First Commission

```
Target: 1 term life close ($550) + 3 Trust & Will referrals ($240)
= $790 first revenue
```

---

## Stack Summary

| Layer | Tool | Status |
|---|---|---|
| Company OS | Paperclip | Set up Day 1 |
| Agent orchestration | LangGraph | Built |
| LLM | Claude Sonnet 4.6 | Built |
| Frontend | Next.js on Vercel | Deploy Day 1 |
| Backend | FastAPI | Deploy Day 1 |
| Database | Supabase (Postgres + pgvector) | Set up Day 1 |
| Cache | Redis | In Docker |
| LLM Observability | Langfuse | Wire after first deploy |
| Term life | Ladder + Bestow APIs | Sandbox Day 1, prod Week 3 |
| Estate | Trust & Will affiliate | Live Day 3 |
| 401k | Capitalize API | Wire Week 2 |
| OCR | AWS Textract | Wire Month 2 |

---

## Agent Org Chart (Paperclip)

```
CEO Agent (weekly heartbeat — Mondays 9am)
├── Score Agent (on quiz submit)
├── Recommendation Agent (after score)
├── Compliance Agent (after EVERY agent — always on)
├── Life Event Agent (daily heartbeat — 8am)
├── 401k Rollover Agent (on gap detection)
├── Document Intel Agent (on upload)
└── Claims/Service Agent (on demand + weekly review)
```

## Revenue Targets

| Week | Milestone | Revenue |
|---|---|---|
| 1 | 50 quiz completions, 1 Trust & Will referral | $80 |
| 5 | First term life close | $550 |
| 8 | 10 term + 10 will | ~$6,500 |
| 18 | All 5 products live | $10K+ MRR → YC |
