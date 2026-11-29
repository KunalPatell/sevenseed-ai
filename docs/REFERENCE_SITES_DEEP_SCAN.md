# Deep Scan Audit: All Reference Sites & Helpful Feature Decisions

> **Audit Date:** 2026-11-21
> **Scope:** Cross-examined all reference platforms in [`REFERENCE_SITES.md`](REFERENCE_SITES.md), [`REFERENCE_SITES_MASTER_MATRIX.md`](../advance-site/REFERENCE_SITES_MASTER_MATRIX.md), [`FEATURE_RESEARCH_2026-07.md`](FEATURE_RESEARCH_2026-07.md), [`idea.txt`](../idea.txt), live web documentation, and all **255 canonical HTML files + backend routers** inside `E:\main\apps\sevenseed`.

---

## Executive Method: How Features Were Selected vs Rejected

Every reference platform was evaluated through three non-negotiable filters aligned with [`idea.txt`](../idea.txt):
1. **Does it solve a real user pain point without paywalls or SaaS seat fees?** (100% free via deterministic math, public open APIs, or user-supplied BYOK keys).
2. **Is the data/output honest and verifiable?** Reject invented hospital bed statuses, invented medicine prices, fake police dispatch alerts, fake $19/$79 SaaS checkout buttons, and artificial "70% off" scrape theater.
3. **Is it genuinely useful to Indians & builders today?** Prefer high-leverage domain calculators, compliance artifacts (Form 10BD, IS 1200 CSV, BNS 2023 / BSA Sec 63), privacy-first security tooling (HIBP k-anonymity), and BYOK AI workflows over thin visual clones.

---

## Cluster-by-Cluster Deep Scan Decisions

### 1. Sevenforce & AI Agent Orchestrators (`sintra.ai`, `automationowl.com`, `automusk.ai`, `devin.ai`, `langchain/langgraph`, `richautomate.in`, `n8n.io`, `crewai.com`, `vapi.ai`)
| Reference Idea | Decision | Why / Target Implementation |
|---|---|---|
| **Brain AI shared workspace memory + specialized agent personas** (`sintra.ai`) | **ADOPTED & DEEPENED** |Eliminates re-explaining company DNA per prompt; uses SQLite BM25 retrieval + 10 specialized employees (`brain-ai.html`, `employees.html`). |
| **Multi-employee handoff chains + HITL approval gates before external sends** (`automationowl.com`) | **ADOPTED & DEEPENED** | Prevents cascading agent mistakes before posting/sending (`POST /sevenforce/api/brain/chain`, `/runs/{id}/approve`, `workflows.html`, `swarm-choreographer.html`). |
| **Spec → Plan → Restricted Code Sandbox → HITL Sign-off** (`automusk.ai`, `devin.ai`) | **ADOPTED** | `devin-terminal.html` + `/api/automusk/specs*` execute real Python assertions inside an AST-checked restricted sandbox rather than faking Docker/PR output. |
| **WhatsApp Flows JSON + Templates + Interactive + Telegram + UPI/Payment Links + Store Sync** (`richautomate.in`) | **ADOPTED** | Built in `omnichannel_plus.py`, `whatsapp.py`, `omnichannel-hub.html`, and `waba-automation-hub.html`. |
| **Credit rations (250 credits/mo) & Fake $19/$79 Stripe checkout buttons** (`sintra.ai`, stale `pricing.html`) | **REJECTED / REMOVED** | Replaced `$19/mo` and `$79/mo` SaaS alerts in `pricing.html` & `sevenseed/pricing.html` with **100% Free Forever ($0) BYOK** positioning. |

### 2. Decode Forest Pharmacy (`1mg.com`, `medscape.com`, `janaushadhi.gov.in`, `drugbank.com`, `pharmeasy.in`, `mdcalc.com`, `drugs.com`, `open.fda.gov`)
| Reference Idea | Decision | Why / Target Implementation |
|---|---|---|
| **Pathology Lab Report Biomarker Decoder + CKD-EPI eGFR** (`1mg.com`, `medscape.com`) | **ADOPT NOW** | Patients holding blood test reports need plain-English interpretation of `HbA1c`, `TSH`, `LDL/HDL/TG`, `Hemoglobin`, `Creatinine -> eGFR`, `Vit D/B12`, `ALT`, `Uric Acid` (`POST /api/health/lab-decode`, `pharmacy/lab-decoder.html`). |
| **Per-Prescription Monthly/Annual INR Generic Savings + Sugam Link** (`janaushadhi.gov.in`) | **ADOPTED** | Concrete rupee savings (`POST /api/health/prescription-savings`) are far more actionable than abstract `%` labels. |
| **Real openFDA Clinical Label Lookup & LactMed RID PK Calculator** (`open.fda.gov`, `drugs.com`) | **ADOPTED** | Grounded pharmacology endpoints (`GET /api/health/fda-label`, `POST /api/drugs/safety-matrix`). |
| **Calendar `.ics` Export + Family Accountability Check-in** (`pharmeasy.in`, `medisafe`) | **ADOPT NOW** | Generates downloadable `.ics` recurring dose schedules + WhatsApp family reminder message in `medicine-reminders.html` without backend push-notification accounts. |
| **Fake "24/7 ICU Beds Available" / Invented Generic Prices / `alert()` popups** | **REJECTED / REMOVED** | Replaced unknown interactions with `UNKNOWN` / `not_in_list`; removed leftover `"24/7 ICU beds"` copy in `operations-intelligence.html`; removed hardcoded `STUDIO_GEMINI_KEY` fallback alerts. |

### 3. Rakshak AI (`haveibeenpwned.com`, `virustotal.com`, `indiacode.nic.in`, `ecourts.gov.in`, `cybercrime.gov.in`, `citizen.com`)
| Reference Idea | Decision | Why / Target Implementation |
|---|---|---|
| **k-Anonymity Password Breach Check (5-char SHA-1 prefix)** (`haveibeenpwned.com`) | **ADOPT NOW** | `GET /api/rakshak/pwned-range?prefix=` checks live HIBP Pwned Passwords API without EVER transmitting plain passwords or full hashes (`password-checker.html`). |
| **Real URL DNS Resolution + IDN Punycode (`xn--`) + Lookalike Audit** (`virustotal.com`) | **ADOPT NOW** | `POST /api/rakshak/url-audit` pairs live server DNS/SSRF validation with client phishing heuristics (`url-risk-scanner.html`). |
| **BNS 2023 ↔ IPC Crosswalk + BNSS 173 e-FIR + BSA Sec 63 Certificate** (`indiacode.nic.in`, `ecourts.gov.in`) | **ADOPTED & WIRED** | Wired `fir-generator.html` to `/api/fir/generate`, `/api/bns-lookup`, and `/api/bns-sections/lookup`. |
| **Fake `DEFCON 1 Lockdown` & `Gandhinagar Police Control Room Dispatch` alerts** | **REJECTED / REMOVED** | Replaced fake emergency theater in `sentinel-vision.html` and `threat-radar.html` with honest 112 / 1930 guidance and SOC containment toggles. |

### 4. AVP E-Mart (`buyhatke.com`, `pricehistoryapp.com`, `smartprix.com`, `xerve.in`, `camelcamelcamel.com`, `cashkaro.com`)
| Reference Idea | Decision | Why / Target Implementation |
|---|---|---|
| **User-Logged Price Watchlist & Pre-Sale MRP Spike ("Fake Discount") Detector** (`buyhatke.com`, `pricehistoryapp.com`) | **ADOPT NOW** | Since Amazon PA-API is deprecated / Flipkart affiliate is gated, users log real observed prices into SQLite (`/api/emart/price-watch`), compute volatility $\sigma$, detect MRP inflation spikes vs observed average, and fire genuine target alerts (`price-tracker.html`). |
| **True Landed Price (Coupon + Bank Cap/Min-Order + EMI Interest + Cashback)** (`xerve.in`) | **ADOPTED** | `POST /api/emart/landed-price` + `coupon-tester.html` compute what a shopper actually pays. |
| **Weighted 0–100 Spec Score + Highlight Differences Only** (`smartprix.com`) | **KEPT** | `spec-compare.html` highlights spec diffs cleanly across candidate devices. |
| **Fake "Redirecting to verified listing..." alerts & fake cashback IMPS UTR transfers** | **REJECTED / REMOVED** | Eliminated blocking fake redirect alerts across `deal-radar.html`, `price-tracker.html`, `price-radar.html`, `qcommerce.html`, and `barcode-scanner.html`. |

### 5. Breakdown Factor (`skyciv.com`, `rsmeans.com`, `cpwd.gov.in`, `hilti.com`, `procore.com`, `openspace.ai`)
| Reference Idea | Decision | Why / Target Implementation |
|---|---|---|
| **Unified CPWD DSR 4-Part BOQ + SkyCiv Beam FEA + Hilti Anchor Design** (`rsmeans.com`, `skyciv.com`, `hilti.com`) | **ADOPT NOW** | Wire `boq-estimator.html` cleanly to `/api/boq-calculate`, `/api/skyciv/beam-solver`, and `/api/hilti/anchor-design` (removing fake AI-fallback `alert()`). |
| **Procore Field Observation & Defect Punch-List Tracker + IS 1200 CSV Export** (`procore.com`) | **ADOPT NOW** | `/api/breakdown/observations` + `/api/breakdown/export-boq-csv` connect detected cracks/spalling directly to trackable remediation punch-list items & Excel-ready CSV (`defect-scanner.html`). |
| **Opaque uncheckable BOQs without confidence/clause citations** | **REJECTED** | Surface confidence %, IS 456 clause references, and editable rates transparently. |

### 6. AVPU, Comonk & AVP Charitable Trust
| Venture | High-Value Adopted Features | Rejected / Cleaned Up |
|---|---|---|
| **AVPU** (`learn-anything.xyz`, `duolingo.com`, `ankiweb.net`, `freecodecamp.org`, `roadmap.sh`) | Kahn topological DAG, SuperMemo SM-2 SRS (`review-queue.html`), **DPDP-Safe QR/OTP Attendance & Pre/Post Outcome Delta Tracker** (`gpa-planner.html` / `attendance-outcomes.html`), BYOK Gyan/Voice tutors. | Webcam biometrics as mandatory attendance; blocking `alert()` loops on courses/certifications/challenges. |
| **Comonk** (`jobscan.co`, `levels.fyi`, `tryexponent.com`, `neetcode.io`, `pramp.com`) | **Anti-Keyword-Stuffing audit** + JD skill counts (`resume-scorer.html`), **FY 2025-26 New vs Old Regime + 4-Yr ESOP Offer Comparator** wired to `/api/recruitment/ctc-calculate` (`ctc-calculator.html`), non-blocking BYOK STAR mock interview feedback. | `"More keywords = higher ATS score"` stuffing myths; blocking `alert(q)` dialogs in interview tools. |
| **AVP Trust** (`giveindia.org`, `charitynavigator.org`, `ketto.org`, `candid.org`) | **PAN → Form 10BD CSV Prep → Schedule VII Mapping → Form 10BE notice flow** (`tax-exemption.html`), Ketto milestone escrow (`/api/ketto/milestone-escrow`), transparent ledger links. | Inaccurate copy implying an informal donation receipt alone is sufficient without Form 10BD/10BE filing. |

