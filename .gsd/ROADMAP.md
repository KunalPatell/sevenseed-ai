# ROADMAP.md

> **Current Milestone**: `v2.0` — Competitive Research Parity & Cross-Venture Polish
> **Source**: [`docs/research/competitive_research.md`](../docs/research/competitive_research.md) & [`docs/REFERENCE_SITES_DEEP_SCAN.md`](../docs/REFERENCE_SITES_DEEP_SCAN.md)
> **Goal**: Close the remaining competitive gaps across Sevenseed's learning, e-commerce, cross-venture search, UI/UX design polish, generator-safe persistence, and browser E2E verification — while keeping 100% free BYOK/open-API honesty.

## Baseline Completed Before v2.0 Kickoff (2026-11-21)
- [x] Unified AVPU learner telemetry & Progress Dashboard (`avpu/learner-store.js`, `avpu/progress-dashboard.html`)
- [x] Sandboxed Python AST Code Lab runner (`POST /api/avpu/code-lab/run`, 6 challenges in `avpu/code-lab.html`)
- [x] Enhanced Knowledge DAG (`learn-dag.html`), SM-2 Custom Cards & Export (`review-queue.html`), 12-Q persistent Mastery Arena (`duo-league.html`), BYOK Search Explainer (`topic-search.html`), and `ui-fx.css` / `ui-fx.js`
- [x] Reference-site deep-scan upgrades across Decode Pharmacy (`lab-decoder.html`, `.ics` export), Rakshak AI (HIBP k-anonymity, DNS/punycode URL audit), AVP E-Mart (`price-watch`, `landed-price` on `price-comparator.html` & `price-tracker.html`), Breakdown Factor (SkyCiv/Hilti/BOQ + Procore punch-list), Comonk AI (ESOP + CTC verify), AVPU (`attendance-outcomes.html`), and Trust (Form 10BD/10BE honesty)

## Must-Haves
- [ ] Every remaining AVPU learning lab (`100-day-challenge`, `laws-of-ux`, `mental-models`, `modules`, `certifications`) writes real events into `AvpuLearner` and supports verifiable SHA-256 credentials on `verify.html`
- [ ] AVP E-Mart shopping/comparison pages consolidated with real SQLite watchlists, weighted Spec Score filtering, landed-price math, and zero redundant/dead duplicate views
- [ ] Studio-wide `Ctrl+K` fuzzy command palette + shared `ui-fx` spotlight/glass/contrast polish rolled out across all ventures
- [ ] Generator-safe build pipeline (`generate_sites.py` / `assemble_advance_site.py`) audited so hand-built upgrades cannot be overwritten on regeneration, plus clear Render persistence guidance
- [ ] Interactive Playwright browser E2E suite passes across upgraded pages with zero console errors, zero `alert()` dialogs, and 100% `static/` ↔ `sites/` ↔ alias parity

## Nice-to-Haves
- [ ] Multi-track Code Lab extensions (SQLite query lab + Prompt Evaluation lab inside `/api/avpu/code-lab/run`)
- [ ] Exportable study transcript PDF layout & CSV price-history export across E-Mart tools
- [ ] Optional remote Postgres / Turso adapter hook for Render ephemeral SQLite persistence

## Phases

### Phase 1: Full AVPU Ecosystem Unification & Multi-Track Code Labs
**Status**: ⬜ Not Started
**Objective**: Wire `100-day-challenge.html`, `laws-of-ux.html`, `mental-models.html`, `modules.html`, and `certifications.html` into `avpu/learner-store.js`; expand `/api/avpu/code-lab/run` with SQLite/data-wrangling or prompt-eval tracks and custom user assertions; connect Code Lab SHA-256 certificate fingerprints to `avpu/verify.html`.

### Phase 2: Unified E-Commerce & Discovery Consolidation (`AVP E-Mart`)
**Status**: ⬜ Not Started
**Objective**: Audit and unify `avp-emart/shopping-discovery.html`, `smart-compare.html`, `spec-compare.html`, `price-tracker.html`, and duplicate deal pages (`deal-radar.html`, `deals-radar.html`, `deal-hunter.html`) around `/api/emart/price-watch`, `/api/emart/landed-price`, weighted Smartprix-style Spec Scores, and CSV/JSON exports with zero invented prices.

### Phase 3: Studio-Wide `Ctrl+K` Fuzzy Search & Cross-Venture UI/UX Polish
**Status**: ⬜ Not Started
**Objective**: Promote typo-tolerant Levenshtein search (`topic-search.html`) into a shared studio-wide `Ctrl+K` command palette indexing all ventures and API calculators; apply `ui-fx.css` / `ui-fx.js` spotlight borders, glassmorphic cards, responsive mobile navigation, and dark/light theme contrast polish across all venture hubs (`21st.dev` / `Aceternity` / `Aura.build` / `uiverse.io`).

### Phase 4: Generator-Safe Persistence & Render Production Hardening
**Status**: ⬜ Not Started
**Objective**: Audit `generate_sites.py`, `assemble_advance_site.py`, and `sync_mirrors.py` so mirror synchronization and regeneration preserve all upgraded pages cleanly; add database export/restore endpoints and harden `ALLOWED_ORIGINS` / auth boundaries per `SPEC.md` constraints.

### Phase 5: Playwright Browser E2E Verification & Deploy Smoke Readiness
**Status**: ⬜ Not Started
**Objective**: Run interactive Playwright browser E2E checks across all upgraded flows (`progress-dashboard`, `code-lab`, `learn-dag`, `review-queue`, `lab-decoder`, `price-comparator`, `password-checker`, `defect-scanner`), verify zero console/JS errors, confirm full `pytest` & mirror parity, and validate Render deploy smoke script.

