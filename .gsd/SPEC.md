# SPEC.md — Project Specification

> **Status**: `FINALIZED`
>
> Finalized 2026-11-21 from `idea.txt`, `2nd.md`, `docs/REFERENCE_SITES.md`, `docs/research/competitive_research.md`, and `docs/DEPLOY_TOPOLOGY_AND_WIP.md`.

## Vision
Sevenseed is an AI venture studio that runs and grows a portfolio of 8 free-to-use ventures (Sevenseed hub, Comonk, Sevenforce, AVPU, Decode Forest Pharmacy, Breakdown Factor, AVP Charitable Trust, AVP Emart; Rakshak AI is a 9th app in the repo). Every product has to be genuinely useful, with real logic behind it, not a landing page. Users never pay: they bring their own API keys and tokens (BYOK), so the studio carries no token bills.

## Goals
1. **Real logic over demos** — each tool does real work (real calculation, retrieval or API call) and says plainly what it does not do.
2. **BYOK everywhere** — every AI feature accepts the user's own Groq, OpenAI, Gemini or Anthropic key and token, stored client-side or per-workspace.
3. **Feature parity with the reference sites** — take features and functionality (not design or branding) from the 24+ benchmark sites in `docs/REFERENCE_SITES.md`, plus Sintra.ai, AutomationOwl and AutoMusk named in `idea.txt`, and the local project folders listed in `idea.txt`.
4. **Production safety** — a secure, tested, reproducible deploy on Render.

## Non-Goals (Out of Scope)
- Paywalls, subscriptions or platform token markups.
- Copying reference sites' visual design, copy or branding.
- Claiming features that are not built (the "Not built" lists stay honest).
- Fake or hardcoded outputs presented as AI or real data.

## Constraints
- Render free tier; SQLite on ephemeral disk is lost on redeploy, so durable data needs an external store or a disk.
- Deploy by pushing `HEAD:master` to the `ai` remote (not `main`).
- Live sites are Next.js static exports served by FastAPI. `generate_sites.py` and `assemble_advance_site.py` regenerate pages, so hand-edits to generated files get reverted.
- Secrets stay out of git; ALLOWED_ORIGINS must be set for any non-same-origin frontend.

## Success Criteria
- [ ] Every reference site in the matrix is mapped to a working feature or an explicit "not applicable" with a reason.
- [ ] Each Sevenforce "AI employee" shares one business-context memory (Sintra "Brain AI" pattern) and runs on the user's own key.
- [ ] No tool returns canned output when real input is given; verified by tests.
- [ ] Sevenseed backend and security test suites pass in CI before every deploy.
- [ ] Live smoke check (health plus key routes) passes after each deploy.

## Technical Requirements

| Requirement | Priority | Notes |
|-------------|----------|-------|
| BYOK key and token section in every AI feature | Must-have | Universal engine at `sites/byok.html`; extend per app |
| Shared business-context memory for Sevenforce agents | Must-have | From Sintra Brain AI; BM25 retrieval already exists in `apps/sevenforce/backend/whatsapp.py` |
| Durable storage for user and workspace data | Must-have | SQLite is wiped on redeploy |
| Items still marked "Not built" (Telegram, payment links, Shopify/Woo/Zoho sync) | Should-have | From `REFERENCE_SITES.md` §8 |
| Lead-gen and outreach sequences; social scheduler; product-photo generation | Should-have | From AutomationOwl; BYOK image model needed |
| Plan and spec workspace with human-in-the-loop stages | Nice-to-have | From AutoMusk; confirm the reference first (see open questions) |

## Open Questions
- **automusk.ai** — search results conflict (an autonomous coding workspace, or a game-studio agency). Which one did you mean?
- Auth for the hub (needed to close the open `/api/history/*` routes).
- Which local folders (`E:\Project`, `E:\SAAS-Social-Media-main`, `E:\github backup`) are still available to mine?

