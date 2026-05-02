# Financial Protection Score™ — CLAUDE.md

## Project Identity
**"Credit Karma for Life Insurance"**
- Free 0–850 score showing coverage gaps across Life Insurance, Mortgage Protection, Retirement, Estate Planning
- Monetize via carrier commissions (B2C, AI-as-advisor model)
- Target: YC RFS AI-Native Service Companies | $800B life insurance market

## Core Products (Revenue Priority)
1. Term Life Insurance — $300–800/policy commission (Phase 1)
2. Will & Trust — $80–180/referral, zero license (Phase 1, launch NOW)
3. Final Expense Insurance — $400–1,200/policy (Phase 2)
4. IUL — $1,100–5,000+/policy (Phase 2, highest commission)
5. 401(k) Rollover — $1,500–5,000/rollover (Phase 2, needs Series 65 or RIA)

## Score Algorithm
| Dimension | Max Points |
|---|---|
| Life insurance coverage | 250 |
| Mortgage & debt protection | 200 |
| Retirement readiness | 200 |
| Estate planning | 150 |
| Life stage risk adjustment | 50 |
| **Total** | **850** |

## 7 AI Agents (Build Order)
- Phase 1: Protection Score Agent, Recommendation Agent, Compliance Agent
- Phase 2: Life Event Detection, 401k Rollover, Document Intelligence, Claims & Service

## Key APIs / Partners
- Plaid — bank linking, life event detection
- Ladder / Bestow / Ethos — term life APIs
- Capitalize — 401k discovery
- Apex Fintech AscendOS — IRA execution
- Trust & Will — will/estate affiliate (no license needed)
- Senior Market Sales — final expense multi-carrier API
- iPipeline / Firelight — 30+ carrier quoting

## Tech Stack (Current Blueprint)
- Frontend: Vercel
- Auth + DB: Supabase
- AI: Claude API (Sonnet)
- Payments: Stripe
- OCR: AWS Textract
- E-sig: DocuSign

## Licensing Status
- Need: CA Life & Health Producer License (ExamFX.com, ~2-4 weeks)
- Need: Series 65 OR RIA partner for 401k product
- Can start NOW: Trust & Will affiliate, quiz/score engine, educational content only

## Compliance Non-Negotiables
- Every AI output: "For informational purposes only"
- All recommendations logged with timestamp + rationale
- No specific product recs until carrier-appointed
- IUL = "life insurance with cash value linked to index" — NEVER "investment"
- Suitability docs required per IUL sale

## YC Target
- $5K–10K MRR with real closed policies
- 10 term life closes + 10 will referrals = Week 6–8 after licensing
- Apply at Week 17–18 with $10K+ MRR

## File Index
- `financial-protection-score-MASTER.md` — master blueprint (source of truth)
- `financial-protection-partner-guide.docx` — partner contacts and scripts
