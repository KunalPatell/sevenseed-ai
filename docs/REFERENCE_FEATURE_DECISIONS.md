# Reference Sites: Feature Decisions

**Date:** 2026-11-21 · **Scope:** every site in the `/api/reference-sites/registry` (122 entries across 14 groups) plus the extras in [`REFERENCE_SITES.md`](REFERENCE_SITES.md) (thefitness.wiki, Zerodha Varsity, SWAYAM, Sintra, RapidSOS). Each one is judged against what our pages actually do today.

## How decisions were made

Each reference site was checked for what it really offers users. Live fetches covered the less-known ones; well-known products were assessed from public knowledge. Each feature was then judged on four rules:

1. **Real and useful for our visitors.** It works on the visitor's own input, a free public data source, or a real outbound link. No invented prices, salaries, reviews, ratings or "live" data (founder rule).
2. **Feasible for us.** It runs on the free Render host with BYOK AI keys and needs no paid data licence, business partnership or regulated licence.
3. **Not already done well.** If we already have it and it works, the decision is **Have**.
4. **No other companies' names** on our pages. Functional outbound links (store searches, government services) are fine.

Decisions: **Build** (new feature) · **Fix** (existing page breaks rule 1, so repair it first) · **Improve** (existing page, worth upgrading) · **Have** (done, works) · **Skip** (fails a rule; reason given).

**Relation to `REFERENCE_SITES_DEEP_SCAN.md`:** a parallel scan (same day, by another agent) covers about 45 of these sites in 6 clusters and is building some of the same fixes. This document covers every registry site one by one. Its statuses were checked against the code at 10:43 on 2026-11-21. Where that scan added backend endpoints whose pages are not wired yet, this document says **Finish wiring** rather than planning the work twice.

Unverified: `myokb.in` (domain does not resolve), `100daysai.com` (DNS failure). `desidime.com`, `learnanything.com` and `richautomate.in` blocked automated fetches, so they were assessed from search results and public knowledge.

---

## 1. Fix first: existing pages that break the no-fake-data rule

These were found while auditing pages against the references. They come before any new feature, because each one currently shows invented data as real.

| Page | Problem found | Fix |
|---|---|---|
| `avp-emart/price-tracker.html` | Draws 90-day "price history" from hardcoded arrays for named products and calls it genuine history. The backend `/api/emart/price-watch` (user-logged prices, added 2026-11-21) exists, but the page doesn't use it yet. | **Finish wiring:** remove the invented histories and use `price-watch`. Let the visitor log the prices they see (date, store, price) and set a target price. Compute "is this sale real?" only from their own log. Keep outbound store-search links. |
| `comonk/salary-insights.html` | `SALARY_DB` holds made-up P10/P50/P90 salaries per role and city, with "company" multipliers. | Remove the table. Keep the in-hand/CTC breakdown (real maths on the visitor's offer) and an offer-vs-offer comparison. Add crowd data later only from real, consented submissions. |
| `avpu/verify.html` + `avpu/certifications.html` | "Official cryptographic verification" shows a "SHA-256 Ledger Hash" with no cryptography behind it, and certificate IDs come from `Math.random`. | Either sign certificates server-side (HMAC over name + track + date + score, with a `/verify/{id}` lookup) or drop every "verified/official" claim. Signing is cheap, so **Build** it. |
| `avp-emart/barcode-scanner.html` | Sample buttons map made-up barcodes to named products (an iPhone, Sony headphones…). | Use the browser's real `BarcodeDetector`/camera and look the code up in Open Food Facts (free, open data, groceries and some OTC products). Say "not found" honestly. Remove the brand-named samples. |
| `rakshak-ai/password-checker.html` | Strength meter only. `GET /api/rakshak/pwned-range` (k-anonymity) exists in `automusk_router.py`, but the page never calls it. | **Finish wiring:** hash in the browser and send only the 5-character prefix. |
| Pages named after companies: `stripe-atlas`, `linear-os`, `perplexity-research`, `canva-studio`, `framer-studio`; titles such as "Y Combinator … SAFE Calculator" (`market-sizing`), "Buyhatke & Keepa-Grade…" (`price-tracker`) | Breaks the no-company-names rule. | Rename to what they do (e.g. *Incorporation Planner*, *Sprint Forecaster*, *Research Assistant*) and redirect the old URLs. |

---

## 2. Decisions by site

### Sevenseed Hub (startup studio)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| ycombinator.com | Startup School library, public post-money SAFE documents, co-founder matching | **Improve** | `market-sizing` already has a SAFE dilution model. Add multiple SAFEs/notes converting in a priced round, and drop the brand name from the title. Co-founder matching needs a user base: **Skip** for now. |
| carta.com, pulley.com | Cap tables, ESOP pools, round and exit scenario modelling | **Build** | A **Cap Table & Round Modeller** on the visitor's own numbers (founders, ESOP pool, SAFEs, priced round, exit waterfall) is high value for founders. It's pure maths, stored in localStorage, with a CSV export. |
| angellist.com | Syndicates, rolling funds, startup jobs | **Skip** | Investing flows are regulated. `syndicate-ruv` stays as a calculator only. |
| crunchbase.com, pitchbook.com | Proprietary company and funding databases | **Skip** | No licensed data. We'd only be inventing numbers. An outbound link to the MCA company master-data search (India, public) is fine. |
| producthunt.com | Launch board, upvotes, maker comments | **Skip** | Needs a community. Revisit when ventures have real users. |
| stripe.com/atlas, clerky.com | US incorporation, 83(b) filing, standard legal docs | **Improve** | Re-aim the page at our actual users: an **India incorporation planner** (SPICe+ steps, DIN/DSC, Startup India DPIIT recognition, 80-IAC eligibility checklist, deadline reminders), with links to the official MCA and Startup India portals. Keep the 83(b) deadline calculator as a secondary tab. Rename the page. |
| openrouter.ai | One API key for many models | **Have** | The 6-provider BYOK gateway (`llm_gateway.py`) already supports OpenRouter. |

### AVPU (free university)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| learnanythingai.in *(verified)* | YouTube tutorial → course with modules, timestamps, auto quizzes, graded coding tasks, SM-2 review queue, mastery per concept, coach inside the player | **Build** | **Video → Course.** The visitor pastes a YouTube link plus the transcript (YouTube has no official transcript API for others' videos, so auto-fetch would be unreliable). BYOK AI builds the modules, timestamps and quizzes, and the cards feed our existing `review-queue` (SM-2). This is the strongest learning feature on the list. |
| learn-anything.xyz, learnanything.com | Topic graph / "I want to learn X" search | **Have** | `learn-dag` and `topic-search` cover it. |
| obsidian.md | Linked notes (`[[wiki links]]`, backlinks) | **Build** (small) | Personal notes with `[[links]]` and backlinks attached to lessons, stored in localStorage, with Markdown export. |
| freecodecamp.org, exercism.org | In-browser exercises graded by tests | **Improve** | `code-lab` has test cases. Add a Python runner (Pyodide) and more exercises, and show which test failed and why. |
| duolingo.com | Streaks, XP, leagues, spaced repetition | **Have** (personal) | `duo-league` and `review-queue` work. Leagues against other people would need real users, so don't simulate opponents. |
| khanacademy.org | Mastery levels per skill | **Improve** | Show a mastery level per concept from quiz and review history (data we already store). |
| ankiweb.net | Shareable decks, CSV/`.apkg` import | **Build** (small) | CSV import/export for `flashcards`, so learners can bring their Anki decks and take them away. Cheap, with obvious value. |
| roadmap.sh | Role roadmaps with progress check-offs | **Have / Improve** | `ai-learning-path` plus the `/api/roadmap-sh/progress` endpoint exist. Confirm the progress is the learner's own (no random values: the page has 9 `Math.random` calls, so audit it) and rename the endpoint. |
| brilliant.org | Interactive problem-solving lessons | **Skip** | Large content effort. Not the best use of time now. |
| 100daysofnocode.com (now 100school.com), 100daysai.com | Daily challenge with accountability | **Have** | `100-day-challenge` (canonical). |
| lawsofux.com, fs.blog/mental-models, marketingexamples.com, growthinreverse.com *(verified: weekly newsletter)*, thefitness.wiki *(verified: wiki and guided tour)* | Curated content and explainers | **Have** | Content pages exist. No product features to copy. GrowthInReverse is a newsletter, so nothing to build. |
| Zerodha Varsity, SWAYAM | Free structured courses (finance; government MOOCs) | **Improve** | Link `courses` to real SWAYAM/NPTEL course pages for credit-bearing options. |

### AVP Emart (shopping)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| pricehistoryapp.com *(verified)*, buyhatke.com, camelcamelcamel.com | Real price-history charts from repeated store scraping, target-price alerts, "is this sale real" audits | **Fix** (see §1) | We have no scraped history, and scraping Amazon/Flipkart breaks their terms. Build the honest version: a personal price log with target alerts and a fake-sale check based on the visitor's own observations. Link out to store searches. |
| xerve.in *(verified)*, cashkaro.com | Cashback, referral earnings, coupons | **Skip** (cashback) / **Have** (coupons) | Cashback needs affiliate-network partnerships. `coupon-tester` and the landed-price calculator cover the maths. |
| smartprix.com | Spec-by-spec comparison with filters | **Improve** | Let visitors paste or enter the specs they're comparing (or import them from a product page they choose) instead of a built-in spec table we can't keep accurate. Verify that `spec-compare`'s built-in data isn't invented. |
| google.com/shopping | Cross-store search | **Have** | Outbound store searches exist. |
| blinkit.com, zepto.com | Quick-commerce delivery | **Skip** (live) | No public APIs. Keep "search this item on …" links only. |
| desidime.com | Community deal posts with votes | **Skip** | Needs a real community. Fake votes are not allowed. |
| myokb.in | (domain does not resolve) | **Skip** | Unverifiable. |
| *(barcode lookup)* | — | **Fix** (see §1) | Open Food Facts lookup. |

### Decode Forest Pharmacy (health)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| janaushadhi.gov.in | Generic medicine list and prices, Kendra locator | **Have / Improve** | `generic-finder` + `/api/health/prescription-savings` use the PMBJP list. Add an outbound link to the official Kendra locator next to results. |
| 1mg.com, pharmeasy.in | Medicine search, substitutes, ordering, lab tests | **Skip** (ordering) | Selling medicines needs a pharmacy licence. Substitutes are covered by `generic-finder`. |
| drugs.com, medscape.com, drugbank.com | Interaction checkers backed by licensed databases | **Improve** | `interaction-checker` correctly says UNKNOWN when it lacks data. Add the openFDA label text (the "Drug interactions" section) for both drugs, with the source cited, and keep "ask your pharmacist" as the action. Don't invent severities. |
| ncbi LactMed | Breastfeeding safety monographs | **Improve** | `pregnancy-lactation-safety` computes relative infant dose. Show the actual LactMed summary (NLM public data) with a citation link, so a calculated number isn't the only answer. |
| open.fda.gov | Drug labels, recalls, adverse events | **Have / Improve** | `/api/health/fda-label` exists. Add a recall check for a named drug. |
| mdcalc.com | Clinical scores | **Have** | `clinical-protocols` + `/api/mdcalc/clinical-scores` (rename the endpoint). |
| webmd.com | Symptom checker, health A–Z | **Improve (carefully)** | `symptom-checker` should stay triage-only: red-flag symptoms → call 108 / see a doctor, with no diagnosis lists. Health A–Z is covered by `health-wiki`. |
| 1mg.com (lab tests) | Lab report explanations | **Have (new)** | `POST /api/health/lab-decode` (biomarker ranges, CKD-EPI 2021 eGFR) was added 2026-11-21. The page `pharmacy/lab-decoder.html` doesn't exist yet. Build it, and cite the source for each reference range. |
| pharmeasy.in / medisafe (reminders) | Dose reminders | **Improve** | `.ics` calendar export for `medicine-reminders` (being added by the parallel scan) gives real phone reminders with no push accounts. |
| clinicaltrials.gov | Trial registry and API | **Skip** (for now) | Low value for our visitors versus the effort. India's registry (CTRI) has no public API. |

### Breakdown Factor (construction)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| autodesk.com/takeoff | Quantity takeoff: measure lengths, areas and counts on drawings | **Build** | A **Plan Takeoff** tool: upload a PDF/image plan, calibrate the scale from one known dimension, then measure lines, areas and counts. Totals flow into `boq-estimator`. All in the browser (pdf.js + canvas). High value, no data licence needed. |
| procore.com, openspace.ai *(verified)* | Punch lists, RFIs, daily logs, photo progress per location | **Finish wiring + Improve** | `/api/breakdown/observations` (create, list, resolve) exists. Turn it into a full **Site Punch List** on `defect-scanner`/`site-visit-report`: photo, location, owner, due date, status, works offline, PDF/CSV export. 360° capture and drones: **Skip** (hardware). |
| skyciv.com | Beam and frame analysis | **Have** | `/api/skyciv/beam-solver` (rename the endpoint). |
| hilti.com | Anchor design | **Have** | `/api/hilti/anchor-design` (rename the endpoint). |
| rsmeans.com, cpwd.gov.in DSR | Unit cost databases | **Improve** | RSMeans is licensed, so **Skip** it. For the CPWD DSR, show the item code and edition beside every rate and let users override any rate. |
| happho.com *(verified)* | House construction cost calculator by city, floor-plan library | **Improve** | A whole-house cost estimate from `rcc-estimator` + `boq-estimator`, with user-editable city rates (no invented city prices). |

### AVP Charitable Trust (non-profit)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| charitynavigator.org, candid.org, givewell.org | Charity ratings from public financials (programme-expense ratio, reserves, transparency) | **Build** | A **Charity Health Check**: enter a charity's figures from its audited accounts or Form 10B and get standard ratios explained, with no star ratings we can't stand behind. The Trust can publish its own figures this way too. |
| giveindia.org, ketto.org, milaap.org, gofundme.com | Fundraising pages with online payment and 80G receipts | **Skip** (for now) | Needs a payment gateway account and KYC for the trust. Revisit once the Trust has Razorpay set up. `crowdfunding-milestones` stays as a planner. |
| gitcoin.co | Quadratic funding rounds | **Skip** | Niche for our donors. |
| *(80G / Form 10BD)* | — | **Have** | `donation-80g-calculator`, `/api/trust/form-10bd-prep`. |

### Rakshak AI (safety and legal)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| haveibeenpwned.com | Breach lookup; Pwned Passwords k-anonymity API (free, no key) | **Fix** (see §1) | Wire `password-checker` to the existing endpoint. Email breach lookup needs a paid key: offer it as BYOK, otherwise link out. |
| virustotal.com | URL/file reputation (API key) | **Finish wiring + Improve** | `POST /api/rakshak/url-audit` (real DNS, punycode and lookalike checks) exists but `url-risk-scanner` doesn't call it yet. Add an optional BYOK VirusTotal key for reputation. Without one, label the result "heuristic checks". |
| cybercrime.gov.in, 1930 | Official cyber-fraud reporting | **Have** | Outbound links and `cyber-complaint` exist. |
| indiacode.nic.in, indiankanoon.org | Official bare acts; case-law search | **Improve** | `legal-rights` and the BNS lookup should link each section to its India Code page. |
| ecourts.gov.in | Case status (captcha-protected) | **Improve** | Outbound link with step-by-step help. No scraping. |
| missingkids.org | Missing-children reporting | **Improve** | `missing-person` should send people to the official TrackTheMissingChild / police 112 channels, not keep its own database. |
| citizen.com | Live local incident alerts | **Skip** | No real incident feed. Simulated alerts would be dangerous. |

### Comonk AI (careers)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| levels.fyi, ambitionbox.com, teamblind.com | Crowd-sourced salaries and reviews | **Fix** (see §1) | We have no crowd data. Remove the invented salary table. Offer comparison and the in-hand calculator are real. |
| jobscan.co | Resume vs job description keyword match | **Have** | `resume-matcher` and `resume-scorer`, with anti-keyword-stuffing warnings. |
| tryexponent.com, pramp.com, interviewing.io | Mock interviews with rubrics, peer practice | **Have / Improve** | `interview-arena` uses BYOK AI. Peer matching needs users: **Skip**. Make the AI rubric scores show the exact criteria. |
| neetcode.io | Curated coding problems by pattern, with progress | **Build** (small) | A pattern-based practice tracker: our own curated list of problem patterns, with links out to the problems and progress kept locally. Useful for placement prep. |

### Sevenforce (AI workforce)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| automationowl.com, automusk.ai *(named in the parallel scan, not in the registry)* | Agent handoff chains with approval; spec → plan → verify coding | **Have** | Owl chains with HITL approval; `devin-terminal` sandbox. |
| sintra.ai *(verified)* | 12 named AI helpers, "Brain AI" memory, 1,000+ integrations, paid plans | **Have** | `brain-ai`, `employees` and Owl chains cover it on BYOK, with no subscription. |
| n8n.io, zapier.com | Triggers (schedule, webhook, email) → multi-step automations | **Build** | **Triggers for employees and flows:** run a saved recipe on a schedule or when a webhook arrives, using the existing `scheduler.py`, with a run history. Without triggers our employees only work while someone is clicking. |
| relevanceai.com *(verified)* | Agents with evals, approval gates, outcome dashboards | **Improve** | HITL approval exists. Add a per-run quality checklist and a simple runs dashboard (counts from real runs only). |
| crewai.com, langchain.com/langgraph | Multi-agent orchestration | **Have** | Owl chains, `workflows`, `swarm-choreographer`. |
| devin.ai | Autonomous coding agent | **Have** | `devin-terminal` (AutoMusk spec → plan → verify). Rename the page. |
| vapi.ai | Voice agents over phone | **Skip** | Telephony costs money per minute. Browser speech in-page is enough for demos. |
| huggingface.co | Open models and inference | **Have** | Used for concept art. Nothing more needed. |
| richautomate.in | WhatsApp Business automation | **Have** | Built 2026-11-12 (`whatsapp.py`, WhatsApp Workspace). |

### Frontier AI studios

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| perplexity.ai, exa.ai | Answers with cited web sources | **Improve** | `perplexity-research` needs a real search backend: BYOK search key (SerpAPI is already in the BYOK list), and cite only URLs actually fetched. Rename the page. |
| v0.dev, bolt.new, lovable.dev | Prompt → UI/app code | **Have** | `ai-ui-builder`. |
| excalidraw.com | Open-source whiteboard | **Have / Improve** | `infinite-canvas` references it. Embedding the MIT-licensed Excalidraw would beat a home-made canvas. |
| eraser.io | Diagram-as-code | **Build** (small) | Mermaid rendering in `architecture-studio`, so AI-generated architecture becomes an editable diagram. |
| linear.app | Issue tracking, cycles | **Have** (as forecaster) | `linear-os` is a sprint Monte Carlo forecaster on user input. Rename it. |
| raycast.com | Command palette | **Have** | Global Cmd+K. |

### Quant, climate, proptech showcases

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| tradingview.com | Charts with indicators | **Improve** | Open-source lightweight charts on a CSV the user uploads (no free licensed Indian market feed). |
| streak.tech | No-code strategy backtesting | **Build** (later) | A backtester on the user's CSV with simple rules. Medium value, and only after the main ventures. |
| openbb.co, koyfin.com | Data terminals | **Skip** | Licensed data. |
| electricitymaps.com, climatetrace.org | Grid carbon intensity; emissions inventory (free API tiers) | **Improve** | `climate-agritech`: optional BYOK Electricity Maps key for real grid intensity in Scope 2 maths. Otherwise the user enters their emission factor. |
| cropin.com | Farm-management SaaS | **Skip** | Enterprise product, no reusable feature for us. |
| fao.org (FAO-56) | Crop water requirement method | **Have** | Already implemented. |
| zillow.com, 99acres.com, airdna.co, matterport.com | Valuations and listings from proprietary data; 3D tours | **Skip** | No data. The calculators in `proptech-studio` (EMI, rent-vs-buy, cap rate) are the honest part, so keep them. |

### UI / 3D design references

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| 21st.dev, ui.aceternity.com, uiverse.io, aura.build, motionsites.ai *(verified: prompt library)*, unicorn.studio, spline.com, lusion.co, shadertoy.com | Component libraries, AI site prompts, WebGL effects | **Have** (patterns) / **Skip** (more effects) | Scroll reveals, tickers and 3D heroes are already in. More WebGL on tool pages slows phones and adds nothing to the tools. Spend effort on function instead. |
| canva.com, framer.com | Design and site builders | **Skip** | `canva-studio` and `framer-studio` should be renamed or retired, since they reproduce named products. |

---

## 3. Recommended build order

Ranked by value to visitors × effort, after the §1 fixes.

| # | Item | Venture | Size |
|---|---|---|---|
| 0 | §1 honesty fixes. Price tracker, password check and URL scanner only need wiring to endpoints that already exist. Salary table, certificate verify, barcode and company-named pages need real changes. | Several | M |
| 1 | Video → Course (transcript → modules, quizzes, SM-2 cards) | AVPU | M |
| 2 | Plan Takeoff (calibrated measuring on uploaded plans → BOQ) | Breakdown | M |
| 3 | Triggers for Sevenforce employees and flows (schedule + webhook, run history) | Sevenforce | M |
| 4 | Cap Table & Round Modeller (SAFEs, ESOP, priced round, exit waterfall) | Hub | M |
| 5 | Site Punch List on the existing `/api/breakdown/observations` (photos, offline, PDF/CSV) | Breakdown | S–M |
| 6 | Charity Health Check (ratios from filed accounts) | Trust | S |
| 7 | Flashcards CSV/Anki import-export | AVPU | S |
| 8 | Signed certificates + real `/verify` | AVPU | S |
| 9 | Real sources in pharmacy pages (openFDA interaction text, LactMed summary, recalls) | Pharmacy | S–M |
| 10 | India incorporation planner (re-aim of the US-incorporation page) | Hub | S |
| 11 | BYOK search for the research assistant; BYOK VirusTotal for the URL scanner | Studios, Rakshak | S |
| 12 | Coding-pattern tracker, Mermaid diagrams, Obsidian-style notes | Comonk, Studios, AVPU | S each |

**Deliberately not building:** anything that needs licensed data (company databases, salaries, valuations, market feeds), regulated activity (selling medicines, investing), payment partnerships (cashback, crowdfunding checkout), a community we don't have yet (deal votes, peer interviews, leagues against others, co-founder matching), or more decorative WebGL.
