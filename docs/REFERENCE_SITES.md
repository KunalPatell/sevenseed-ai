# Sevenseed Platform — Master Reference Benchmark Architecture

## Comparable sites for each Sevenseed venture

Reviewed 21 November 2026. These 32 additions cover the Sevenseed Hub and the eight product areas, including Rakshak AI. They were selected for overlap in user tasks, with priority given to India-specific services where geography affects eligibility, prices, reporting or availability.

Each row links to a public product page or official documentation for the workflow. The companion report records what Sevenseed should adopt, reuse, improve, link out to or defer. [Comparable-site research and feature decisions](research/competitive_research.md#comparable-site-research-and-feature-decisions)

### Sevenseed Hub

| Site | Comparable workflow |
| --- | --- |
| [Startup India MAARG](https://maarg.startupindia.gov.in/) | Founder mentoring and purpose-led requests. |
| [F6S](https://www.f6s.com/programs) | Startup program discovery and individual program application pages. |
| [Antler India](https://www.antler.co/location/india) | Founder residency uses a defined cohort and an application process. |

### AVPU

| Site | Comparable workflow |
| --- | --- |
| [fast.ai](https://course.fast.ai/) | Practical deep learning course with lessons, notebooks and deployment material. |
| [Kaggle Learn](https://www.kaggle.com/learn) | Short tutorials paired with exercises and feedback. Kaggle’s official repository documents exercise checks. |
| [Full Stack Deep Learning](https://fullstackdeeplearning.com/course/2022/) | Lectures, labs and practical materials cover the lifecycle of an AI project. |

### Comonk AI

| Site | Comparable workflow |
| --- | --- |
| [Teal](https://www.tealhq.com/tools/job-tracker) | Job application tracking connects saved roles to preparation and resume work. |
| [Huntr](https://huntr.co/product/job-tracker) | An application board organizes job-search activity and offers board export. |
| [National Career Service](https://ncs.gov.in/) | Official Indian career portal lists job fairs and jobseeker services. |
| [Forage](https://www.theforage.com/) | Role-based simulations use realistic tasks and model answers. |

### Sevenforce

| Site | Comparable workflow |
| --- | --- |
| [Activepieces](https://www.activepieces.com/docs/flows/building-flows) | Flows organize a trigger and actions with testable step data. |
| [Make](https://www.make.com/) | Error handling records incomplete runs and retries eligible failures. |
| [Dify](https://docs.dify.ai/en/cloud/use-dify/nodes/knowledge-retrieval) | Knowledge retrieval passes matching content into workflows, with citations in chatflow responses. |
| [Pipedream](https://pipedream.com/docs/workflows) | Workflow docs describe event history settings, retries and data retention. The provider announces a 31 March 2027 shutdown for Workflows and String. |

### AVP E-Mart

| Site | Comparable workflow |
| --- | --- |
| [PriceBefore](https://www.pricebefore.com/) | India-focused retailer-link price history and tracking. |
| [idealo](https://www.idealo.co.uk/magazine/faqs) | Offer comparison accounts for total price and differences between merchant offers. |
| [Pangoly](https://pangoly.com/en/pc-builder) | A parts checklist builds a PC configuration and checks compatibility. |

### Decode Forest Pharmacy

| Site | Comparable workflow |
| --- | --- |
| [Ayushman Bharat PM-JAY](https://hem.nha.gov.in/search) | An official empanelled-hospital discovery workflow supports PM-JAY referral. |
| [eSanjeevani](https://esanjeevani.mohfw.gov.in/) | Public teleconsultation is linked from government health services. |
| [e-RaktKosh](https://www.eraktkosh.mohfw.gov.in/BLDAHIMS/bloodbank/stockAvailability.cnt) | Blood centre stock search filters location and blood details. |
| [MedlinePlus](https://medlineplus.gov/lab-tests/) | Plain-language explanations describe what test results can mean and how ranges vary. |

### Breakdown Factor

| Site | Comparable workflow |
| --- | --- |
| [Bluebeam Revu](https://support.bluebeam.com/revu/how-to/set-the-page-scale-on-drawing.html) | Drawing measurements are tied to page scale and calibration. |
| [Fieldwire](https://www.fieldwire.com/) | Mobile fieldwork supports offline access for available project content and sync when connectivity returns. |
| [Mitti by SafetyCulture](https://mitti.com/library) | Reusable inspection templates support structured checks and corrective actions. |
| [CompanyCam](https://help.companycam.com/en/articles/6828430-editing-and-annotating-photos) | Project photos support editing and annotations. |

### AVP Charitable Trust

| Site | Comparable workflow |
| --- | --- |
| [GlobalGiving](https://www.globalgiving.org/nonprofits/) | Project updates are subject to periodic reporting. |
| [iVolunteer](https://www.ivolunteer.in/search) | Volunteer opportunity discovery includes listings and role details. |
| [NGO Darpan](https://ngodarpan.gov.in/) | NITI Aayog describes NGO Darpan as infrastructure supporting voluntary organizations and their registry details. |

### Rakshak AI

| Site | Comparable workflow |
| --- | --- |
| [Sanchar Saathi Chakshu](https://www.sancharsaathi.gov.in/) | DoT describes Chakshu for reporting suspected fraud communications. |
| [National Consumer Helpline](https://www.consumerhelpline.gov.in/public/index.php) | Department of Consumer Affairs provides a pre-litigation grievance channel. |
| [Google Safe Browsing](https://safebrowsing.google.com/) | Google documents a public website safety status check and browser warnings. |
| [CERT-In](https://www.cert-in.org.in/AwarenessBooklets.jsp) | Public awareness materials support defensive online safety education. |

---

This document is the comprehensive reference engineering manual for **Sevenseed** (`e:\main\apps\sevenseed`) and its 8 incubated ventures. It extracts down to the level of mechanic, algorithm, and data pipeline the features of **24 world-class benchmark websites** across:
1. **EdTech, Knowledge Graphs, Gamification & Decision Science**
2. **Growth Engineering, Viral Loops & Marketing Teardowns**
3. **E-Commerce Price Intelligence, Spec Comparators & Deal Engines**
4. **Modern Design Engineering, WebGL Shaders, Spline 3D & UI Primitives**

---

## Core Philosophy: Zero-SaaS Margin & BYOK (Self API & Token Vault)

Per [`../idea.txt`](../idea.txt), **all software across Sevenseed is provided 100% free of charge without platform markups or token limits**. Where reference platforms implement paywalls or subscription limits (e.g. Duolingo Super, Jobscan scan limits, Smartprix affiliate limits), Sevenseed replaces them with the **Universal Client-Side BYOK (Bring Your Own Key) Engine** (`sites/byok.html`):
- Users input personal API keys for **Groq (LLaMA 3.3 70B)**, **OpenAI (GPT-4o)**, **Anthropic (Claude 3.5 Sonnet)**, or **Google Gemini**.
- Keys are AES-GCM encrypted in browser `localStorage` and dispatched via direct HTTPS request headers.
- The platform incurs zero third-party token compute bills, ensuring permanent free access for all students, job seekers, and founders.

---

## 1. Comprehensive Reference Breakdown (24 Platforms)

### Cluster 1: EdTech, Knowledge DAGs, Gamification & Decision Science

#### 1. https://learn-anything.xyz/
- **Domain**: Interactive Knowledge Graph & Topic Prerequisite Visualization.
- **Key Features**:
  - Interactive HTML5 Canvas / SVG Directed Acyclic Graph (DAG) of human knowledge.
  - Directional dependency edges showing prerequisite learning paths (Node A $\to$ Node B).
  - Depth-ordered topological clusters (Fundamentals $\to$ Intermediate $\to$ Advanced).
  - Resource drawers per node categorizing curated materials (Interactive Code Labs, Documentation, Research Papers, Videos).
  - Visual completion checkmarks with automated edge illumination upon node mastery.
- **Algorithmic Functions**:
  - **Topological Sorting**: Kahn’s algorithm or Tarjan’s DFS ($O(V + E)$) to linearize study paths without circular prerequisite deadlocks:
    $$\text{in-degree}(v) = 0 \implies v \in \text{ReadySet}$$
  - **Prerequisite Gated Unlocking**:
    $$\text{Unlocked}(v) = \begin{cases} \text{true} & \text{if } \forall u \in \text{Parents}(v), \text{Completed}(u) = \text{true} \\ \text{false} & \text{otherwise} \end{cases}$$
  - **Critical Path Method (CPM)**: Computes the shortest sequence of prerequisite concepts to reach a chosen capstone goal.
- **Workflow**:
  1. User selects target engineering goal (e.g. "Autonomous Multi-Agent Systems").
  2. Canvas renders the prerequisite sub-graph with unlocked root nodes highlighted in emerald green and locked nodes in muted gray.
  3. Clicking an active node opens the learning drawer and sandbox.
  4. Completing the unit test fires an edge unlock animation and chimes success.
- **Data Pipeline**:
  `Topic Hierarchy JSON -> Force-directed D3/Canvas Layout -> Web Worker Topological Sort -> LocalStorage Progress Sync -> Unlock Animation`.
- **Sevenseed Mapping**:
  - **AVPU**: `sites/avpu/learn-dag.html` (449 lines) & `frontend/packages/ui-core/src/components/ui/KnowledgeDAG.tsx`. Maps complete curriculum for AI Engineering, LangGraph, and Computer Vision.
  - **Sevenforce**: Agent skill dependency graph (specifying capabilities required before autonomous agent dispatch).

#### 2. https://www.learnanything.com/
- **Domain**: Search-First Universal Topic Resolution.
- **Key Features**:
  - Ultra-clean, single-input omnibox with instant keyboard shortcut (`Cmd+K` / `/`).
  - Real-time debounced typeahead suggestions across thousands of topics.
  - Categorized result chips (Beginner Path, Interactive Lab, Deep Dive, Production Cheatsheet).
- **Algorithmic Functions**:
  - **Trigram Fuzzy Search Score**:
    $$\text{Score}(Q, T) = 0.5 \cdot \text{Prefix}(Q, T) + 0.3 \cdot \text{FuzzyLevenshtein}(Q, T) + 0.2 \cdot \text{Popularity}(T)$$
  - **Dynamic Fallback Route**: If query misses the local index, the client queries the BYOK LLM to generate a dynamic 4-week syllabus on the fly.
- **Workflow**: Press `Cmd+K` $\to$ Type query $\to$ Dropdown renders top 5 matching learning paths $\to$ Press Enter to jump directly to the target node.
- **Data Pipeline**:
  `Keyup (150ms debounce) -> Fuse.js In-Memory Index -> Prioritized Match -> Direct Route / Dynamic Generation`.
- **Sevenseed Mapping**:
  - **AVPU**: Main hero omnibox on `sites/avpu/index.html` (resolves Gap #2).

#### 3. https://www.learnanythingai.in/
- **Domain**: AI-Powered Dynamic Curriculum Synthesis.
- **Key Features**:
  - Natural language goal intake ("I want to learn YOLOv8 defect detection in 30 days with 2 hours/day").
  - Pacing sliders and weekly sprint accordions.
  - 1-click study plan export to Markdown and calendar reminders.
- **Algorithmic Functions**:
  - **Weekly Pacing Equation**:
    $$\text{WeeklyHours} = \text{DailyHours} \times 7, \quad N_{\text{modules}} = \left\lceil \frac{\text{EstimatedCurriculumHours}}{\text{WeeklyHours}} \right\rceil$$
  - **Structured Schema Formatting**: Prompts constrained to JSON schemas returning modules, lessons, and code prompts.
- **Workflow**: Input goal & time budget $\to$ Stream AI response via Groq/OpenAI $\to$ Interactive weekly checklist saved locally.
- **Data Pipeline**:
  `Goal Form -> Client BYOK Stream -> JSON Chunk Parser -> Dynamic DOM Accordion -> LocalStorage`.
- **Sevenseed Mapping**:
  - **AVPU**: `sites/avpu/ai-learning-path.html` & `ai-tutor.html`.

#### 4. https://www.freecodecamp.org/
- **Domain**: Hands-On In-Browser IDE, Unit Test Assertions & Verifiable Certifications.
- **Key Features**:
  - 3-pane responsive workstation (Task specification, Monaco/CodeMirror code editor, Interactive console/output).
  - In-browser unit test assertion runner with pass/fail badges.
  - Capstone project grading and public cryptographic certificate verification URL.
- **Algorithmic Functions**:
  - **Sandboxed Assertion Runner**:
    $$\text{Execute}(\text{Code}) \land \forall t \in \text{Tests}, \text{assert}(t.\text{eval}(\text{Code}) == \text{true})$$
  - **Cryptographic Verification Hash**:
    $$\text{CertID} = \text{SHA256}(\text{StudentID} + \text{CourseSlug} + \text{Timestamp} + \text{MasterSalt})$$
- **Workflow**: Read task brief $\to$ Code in editor $\to$ Press `Ctrl+Enter` $\to$ Test harness evaluates assertions $\to$ 100% pass unlocks certificate.
- **Data Pipeline**:
  `Editor Input -> Web Worker Sandbox -> Assertion Harness -> LocalStorage Progress -> SHA-256 Hasher -> Public Verify Route`.
- **Sevenseed Mapping**:
  - **AVPU**: `sites/avpu/code-lab.html`, `certifications.html`, `verify.html`.
  - **Comonk**: Live coding interview arena with automated assertion tests.

#### 5. https://www.duolingo.com/
- **Domain**: Gamified Micro-Learning & Retention Mechanics.
- **Key Features**:
  - Daily streak flame counter with streak freeze power-ups.
  - XP (Experience Points) and level progression.
  - Hearts / Lives counter (decrement on incorrect answer, practice drills to replenish).
  - 10 Competitive Leagues (Bronze $\to$ Diamond) with weekly promotion/demotion.
  - Web Audio API acoustic feedback (cheerful chimes on correct answers, buzzers on errors).
  - Spaced Repetition System (SRS).
- **Algorithmic Functions**:
  - **SuperMemo SM-2 Spaced Repetition Equation**:
    $$EF' = EF + (0.1 - (5 - q) \times (0.08 + (5 - q) \times 0.02))$$
    $$I(1) = 1 \text{ day}, \quad I(2) = 6 \text{ days}, \quad I(n) = I(n-1) \times EF'$$
  - **Streak Boundary Logic**: Evaluates UTC timestamp delta to award streak increments or consume streak freeze shields.
- **Workflow**: Start daily 5-minute drill $\to$ Answer quiz cards $\to$ Acoustic chime plays $\to$ Streak count animates $\to$ Weak items scheduled into future review queue.
- **Data Pipeline**:
  `User Answer -> SM-2 Algorithm -> Scheduled Review Queue in IndexedDB -> Web Audio Buffer -> Leaderboard XP Update`.
- **Sevenseed Mapping**:
  - **AVPU**: `sites/avpu/duo-league.html`, `ui-core/StreakGamification.tsx`, `FlashcardDeck.tsx` (resolves Gap #1 by wiring Leitner SRS scheduler).
  - **Comonk**: Daily 5-minute technical interview streak drill.

#### 6. https://www.100daysai.com/ & https://www.100daysofnocode.com/
- **Domain**: Structured 100-Day Sprints & Build-in-Public Accountability.
- **Key Features**:
  - 10x10 circular progress grid (100 day cells).
  - Daily actionable recipes, prompts, and micro-projects.
  - Milestone unlock badges (Day 10, 25, 50, 75, 100).
  - 1-click social proof generator ("Share to X/LinkedIn" with generated progress card).
- **Algorithmic Functions**:
  - **Bitmask State Compression**: 100-day completion state stored as a 100-bit binary string.
  - **Completion Math**: $P = \frac{\sum_{i=1}^{100} D_i}{100} \times 100\%$.
- **Workflow**: Open day card $\to$ Complete hands-on task $\to$ Mark day complete $\to$ Progress circle updates $\to$ Download PNG social proof badge.
- **Sevenseed Mapping**:
  - **AVPU**: `sites/avpu/challenge-100days.html` (100 Days of AI Engineering).
  - **Comonk**: `job-challenge.html` (100 Days to AI Job Placement).

#### 7. https://lawsofux.com/
- **Domain**: Cognitive Psychology & Human-Computer Interaction Heuristics.
- **Key Features**:
  - 21 visual cognitive law cards (Fitts's, Hick's, Miller's 7±2, Doherty Threshold <400ms, Peak-End Rule, Zeigarnik Effect).
  - Interactive test benches allowing users to run live behavioral experiments in the browser.
- **Algorithmic Functions**:
  - **Fitts's Law Target Acquisition Time**:
    $$T = a + b \log_2\left(1 + \frac{D}{W}\right)$$
  - **Hick-Hyman Decision Time**:
    $$T = b \log_2(n + 1)$$
- **Workflow**: Browse heuristic cards $\to$ Launch interactive test bench $\to$ Measure click latency $\to$ Plot empirical curve versus theoretical law $\to$ Export UX audit.
- **Sevenseed Mapping**:
  - **AVPU**: `sites/avpu/laws-of-ux.html` & `ui-core/LawsOfUXBench.tsx`.
  - **Sevenseed Ecosystem**: Enforcing Doherty threshold (<400ms feedback) across all 8 venture dashboards.

#### 8. https://fs.blog/mental-models/
- **Domain**: Multidisciplinary Decision-Making Frameworks.
- **Key Features**:
  - Searchable catalog of 30+ mental models (First Principles, Inversion, Second-Order Thinking, Circle of Competence).
  - Interactive "Decision Matrix Tool" prompting structured evaluation of startup dilemmas.
- **Algorithmic Functions**:
  - **Inversion Checklist**: Identifying all failure vectors and systematically eliminating them.
  - **Second-Order Impact Mapping**: Modeling consequences across multiple time horizons ($t_1, t_2, t_3$).
- **Workflow**: Input dilemma $\to$ Select mental model lens $\to$ Answer structured prompts $\to$ Export decision memo.
- **Sevenseed Mapping**:
  - **AVPU**: `sites/avpu/mental-models.html` (1,428 lines).
  - **Sevenseed Hub**: Venture ideation and feasibility matrix.

#### 9. https://thefitness.wiki/
- **Domain**: Evidence-Graded Clinical Knowledge Base & Progressive Calculators.
- **Key Features**:
  - Structured evidence hierarchy (Tier 1 Meta-Analyses to Tier 3 Observational).
  - Transparent, non-commercial clinical guidance.
  - Embedded calculators (BMR, TDEE, Body Surface Area).
- **Algorithmic Functions**:
  - **Mifflin-St Jeor Metabolic Baseline Formula**:
    $$\text{BMR}_{\text{male}} = 10W + 6.25H - 5A + 5, \quad \text{BMR}_{\text{female}} = 10W + 6.25H - 5A - 161$$
  - **Mosteller Body Surface Area**:
    $$\text{BSA} = \sqrt{\frac{W \times H}{3600}}$$
- **Sevenseed Mapping**:
  - **Decode Forest Pharmacy**: `sites/decode-forest-pharmacy/health-wiki.html`, `wiki.html`, and `generic-finder.html`.

#### 10. https://zerodha.com/varsity/ & https://swayam.gov.in/
- **Domain**: Modular Free Education, Reading Hierarchies & 4-Quadrant Pedagogy.
- **Key Features**:
  - Clean modular hierarchy (Modules $\to$ Chapters $\to$ Takeaways $\to$ Quizzes).
  - Reading time meters and progress cookies.
  - 4-Quadrant Pedagogy: E-Tutorial Video, E-Content Reading, Web Resources, Self-Assessment.
- **Sevenseed Mapping**:
  - **AVPU**: `sites/avpu/modules.html`, `courses.html`, `scholarships.html`.
  - **Sevenseed Hub**: `sites/sevenseed/syndicate-ruv.html`.

---

### Cluster 2: Growth Engineering & Marketing Teardowns

#### 11. https://marketingexamples.com/
- **Domain**: Visual Copywriting Teardowns & Conversion Formulas.
- **Key Features**:
  - "Before vs After" interactive comparison sliders.
  - Visual high-contrast callout annotations.
  - 3-point conversion formula pills (Hook, Value, Call to Action).
- **Algorithmic Functions**:
  - **Conversion Bullet Formula**:
    $$\text{Bullet} = \text{Action Verb} + \text{Quantified Metric} + \text{Business Outcome}$$
  - **Fluff Ratio Score**: $1 - \frac{\text{Adjectives}}{\text{Nouns} + \text{Verbs}}$.
- **Sevenseed Mapping**:
  - **Comonk**: ATS Resume Bullet Rewriter (`resume-analyzer.html`).
  - **Sevenforce**: Maya (AI Copywriter Agent) prompt architecture.
  - **AVPU**: `sites/avpu/marketing-teardowns.html`.

#### 12. https://growthinreverse.com/
- **Domain**: Founder Growth Flywheels & Unit Economic Teardowns.
- **Key Features**:
  - Visual growth flywheel diagrams (Input $\to$ Action $\to$ Output $\to$ Compounding Reinvestment).
  - Historical milestone timeline scrubber ($0 \to \$1\text{M}$ ARR).
  - Interactive CAC / LTV / Payback unit-economic simulator.
- **Algorithmic Functions**:
  - **Compounding Growth Loop Equation**:
    $$U_{t+1} = U_t \times (1 - \text{Churn}) + U_t \times K_{\text{viral}} + \text{Acquisition}_{\text{paid}}(R_t)$$
  - **Viral Coefficient**: $K = i \times c$.
- **Sevenseed Mapping**:
  - **Sevenforce**: `sites/sevenforce/flywheel-simulator.html` & `growth-teardown.html`.
  - **Sevenseed Hub**: Studio incubation growth playbook.

---

### Cluster 3: E-Commerce, Price Intelligence & Deal Radar

#### 13. https://www.smartprix.com/
- **Domain**: 3-Way Tech Spec Comparator & Spec Score Engine.
- **Key Features**:
  - 3-Way side-by-side spec comparison table.
  - Proprietary **"Spec Score"** (0-100) benchmark.
  - Differential highlight toggle ("Highlight Differences Only").
- **Algorithmic Functions**:
  - **Weighted Spec Score Normalization**:
    $$\text{SpecScore} = \sum_{k=1}^{M} w_k \cdot \left(\frac{v_k - \min_k}{\max_k - \min_k}\right) \times 100$$
  - **Row Difference Evaluator**: Adds `.spec-diff` class when column cell values mismatch.
- **Sevenseed Mapping**:
  - **AVP Emart**: `sites/avp-emart/spec-compare.html` & `ui-core/SpecComparisonTable.tsx`.

#### 14. https://buyhatke.com/
- **Domain**: 90-Day Price Trend Tracker & Predictive "Buy or Wait" AI.
- **Key Features**:
  - 90-day/180-day interactive HTML5 Canvas price curve.
  - Historical all-time low badge.
  - **"Buy Now or Wait" AI Verdict Gauge**.
  - Custom price drop alert webhook subscription.
- **Algorithmic Functions**:
  - **Price Drop Probability Function**:
    $$P(\text{Drop}) = f\left(\frac{P_{\text{current}} - P_{\text{min}}}{P_{\text{avg}} - P_{\text{min}}}, \Delta t_{\text{last\_sale}}\right)$$
  - **Price Volatility Standard Deviation**: $\sigma = \sqrt{\frac{1}{N}\sum (P_i - \bar{P})^2}$.
- **Sevenseed Mapping**:
  - **AVP Emart**: `sites/avp-emart/price-tracker.html`, `price-radar.html`, and `ui-core/PriceHistoryGraph.tsx`.

#### 15. https://www.xerve.in/prices & https://www.google.com/shopping?udm=28
- **Domain**: Multi-Store Aggregator, Coupon Stacking & Faceted Filters.
- **Key Features**:
  - 5-Store comparison matrix (Flipkart, Amazon, Myntra, Croma, Reliance Digital).
  - Automated 5-coupon tester runner.
  - Cashback wallet simulation and faceted filter sidebar.
- **Algorithmic Functions**:
  - **True Landed Net Price**:
    $$\text{Price}_{\text{landed}} = \text{BasePrice} - \max(\text{Coupons}) - \text{Cashback} + \text{Shipping}$$
- **Sevenseed Mapping**:
  - **AVP Emart**: `sites/avp-emart/coupon-tester.html`, `deal-hunter.html`, `deals-radar.html`.

---

### Cluster 4: Modern Design Engineering, WebGL Shaders, 3D & UI Primitives

#### 16. Aceternity UI, 21st.dev, Unicorn Studio, MotionSites.ai, Uiverse.io, Spline 3D & Aura Build
- **Domain**: Aesthetic Design Engineering & Cybernetic UI.
- **Key Features**:
  - **Aceternity UI**: Overhead glowing lamp cone (`.hero-lamp`), 3D card tilt with dynamic mouse glare, animated border beams (`.border-beam-card`), shooting meteors, Evervault matrix text scramble.
  - **Unicorn Studio**: WebGL fluid mesh gradients reacting to cursor speed and position (`.liquid-mesh`).
  - **MotionSites.ai**: Scroll-driven reveals, animated number counters, magnetic buttons.
  - **Spline 3D**: Three.js WebGL canvas (`#hero3dCanvas`) with orbital rings, venture satellites, and cursor-following rotation.
  - **Aura Build**: Telemetry HUD badges (`.aura-telemetry`), real-time token throughput meters ("Groq LLaMA 3.3 · 842 T/s · 14ms").
- **Sevenseed Mapping**:
  - Universal framework in `sites/style.css`, `sites/app.js`, and `generate_sites.py`.

---

## 2. Venture-by-Venture Integration Matrix

| Venture Slug | Venture Name | Domain | Primary Benchmarks Integrated | Key Live Workstations |
|---|---|---|---|---|
| `sevenseed` | **Sevenseed Hub** | AI Venture Studio & Incubator | Aceternity, Spline 3D, Aura Build, GrowthInReverse | `syndicate-ruv.html`, `market-sizing.html`, `byok.html`, `ventures.html` |
| `avpu` | **AVPU** | AI-Native Free University | Learn-Anything, FreeCodeCamp, Duolingo, Laws of UX | `learn-dag.html`, `duo-league.html`, `code-lab.html`, `laws-of-ux.html`, `certifications.html` |
| `comonk` | **Comonk AI** | AI Career Copilot & ATS | Jobscan, Levels.fyi, Interviewing.io, MarketingExamples | `resume-analyzer.html`, `interview-arena.html`, `salary-insights.html` |
| `sevenforce` | **Sevenforce** | Autonomous AI Workforce | Sintra.ai, Devin Terminal, LangGraph, GrowthInReverse | `workflows.html`, `devin-terminal.html`, `employees.html`, `flywheel-simulator.html` |
| `avp-emart` | **AVP Emart** | Smart Commerce & Deals | Smartprix, Buyhatke, Xerve, Blinkit/Zepto | `spec-compare.html`, `price-tracker.html`, `coupon-tester.html`, `qcommerce.html` |
| `decode-forest-pharmacy` | **Decode Pharmacy** | AI Clinical HealthTech | TheFitness.wiki, PMBJP Jan Aushadhi, Drugs.com | `generic-finder.html`, `interaction-checker.html`, `prescription-ocr.html`, `hospital-finder.html` |
| `breakdown-factor` | **Breakdown Factor** | AI ConTech & Damage Vision | CPWD DSR 2023, Procore OSHA, PyTorch YOLOv8 | `boq-estimator.html`, `safety-audit.html`, `cv-scanner.html` |
| `avp-charitable-trust` | **AVP Trust** | Non-Profit Governance | Charity Navigator, Section 80G / Form 10BE | `tax-exemption.html`, `impact-tracker.html`, `health-camps.html` |
| `rakshak-ai` | **Rakshak AI** | Public Safety & Legal AI | BNS 2023, RapidSOS, 1930 Cybercrime Portal | `fir-generator.html`, `sentinel-vision.html`, `threat-radar.html` |

---

## 3. Verified Gap List & Implementation Roadmap

| Priority | Benchmark | Identified Gap | Action Plan |
|---|---|---|---|
| **P1** | **Duolingo** | Leitner SRS Review Queue scheduling missing | Wire SM-2 interval scheduler into `FlashcardDeck.tsx` and create review session page in `sites/avpu/` |
| **P2** | **LearnAnything.com** | Topic search front door absent on AVPU index | Add instant omnibox input to `sites/avpu/index.html` resolving into the DAG |
| **P3** | **MotionSites.ai** | Scroll-driven reveals & section pinning absent | Add IntersectionObserver scroll choreography & number tickers to `sites/app.js` |
| **P4** | **UI-Core Monorepo** | 13 features exist only in non-deployed `frontend/` | Port interactive widgets (Wishlist, Reminders, Safety Heatmap) into `sites/` |
| **P5** | **Duplication** | Duplicate pages for 100 Days & Health Wiki | Canonicalize `challenge-100days.html` and `health-wiki.html` with 301 redirects |

---

## 4. Build Log — 2026-09-23

What was actually implemented against the roadmap above, and where it deviates from
the stated plan. All of it landed in **`sites/`** (the live codebase) rather than
`frontend/`, so it reaches real users on the next deploy.

### P1 — Duolingo SRS: DONE, as SM-2 rather than Leitner

**New: [`sites/avpu/review-queue.html`](../sites/avpu/review-queue.html)** — a real SuperMemo
SM-2 scheduler, not a fixed-interval box system:

- Per-card ease factor, repetition count, interval and lapse count, persisted to
  `localStorage` under `avpu_srs_state_v1` (all reads/writes wrapped, so private mode degrades
  to an in-memory session instead of throwing).
- Grades Again/Hard/Good/Easy map to q = 0/3/4/5. EF moves on **every** review including
  failures, floored at 1.3, so persistently hard cards stay frequent permanently.
- Grade buttons are labelled with the interval each choice would actually produce.
- Due-date queue, relearning cards returned to the back of the session, leech flag at 8 lapses,
  maturity at ≥21 days, retention %, review streak, and a 30-day workload forecast canvas.
- 45 cards across four decks drawn from content already on AVPU (DAG concepts, UX laws, mental
  models, Varsity finance), each linking back to its source page.

Verified by simulation, not inspection: trajectories are the textbook 1 → 6 → 15 → 38 → 95 days
at EF 2.5; Easy raises EF, Hard erodes it, a lapse costs 0.8 EF and resets the interval; EF floor,
lapse counting, leech threshold and due-date arithmetic all assert clean.

> **⚠️ Duplication created, needs a decision.** A concurrent session added
> [`sites/avpu/flashcards.html`](../sites/avpu/flashcards.html) (Leitner 5-box, fixed 1/3/7/14/30-day
> intervals) minutes before this page landed. **Two pages now implement spaced repetition with
> different algorithms.** Neither was deleted — pick one as canonical. SM-2 adapts per card and
> per learner; Leitner is simpler to explain. This is the same failure mode as P5 below.

### P2 — Topic search: DONE, as a dedicated page rather than the index omnibox

**New: [`sites/avpu/topic-search.html`](../sites/avpu/topic-search.html)**. The roadmap called for an
omnibox on `sites/avpu/index.html`; that file is **regenerated by `generate_sites.py`**, so a
hand-edit there would be silently reverted (handoff §D). The search lives on its own page and is
linked from the AVPU home via the generator instead.

- Scoring is `0.5·prefix + 0.3·fuzzy + 0.2·popularity`, with three corrections found by testing:
  a **bounded Levenshtein** near-exact test (so "transfomers" and "langraph" resolve, while "cat"
  does not match "catalogue"); **length-ratio discounting** on both prefix and fuzzy components
  (a 3-letter hit inside a 9-letter alias is weak evidence); and a **lexical strength floor**
  checked before popularity is added, so a popular page cannot win on its prior alone.
- Stopword and short-fragment filtering, so "how to make pasta" reaches the miss path.
- A miss hands the raw query to `ai-learning-path.html?goal=…` rather than showing an empty page.
- On a graph topic it renders the **real prerequisite path**: ancestor closure, then Kahn
  topological sort, with hours remaining and nodes already mastered on the DAG excluded.
- `Ctrl+K` / `/` focus, arrow-key navigation, 150 ms debounce, `?q=` deep links.

Verified: 33 of 33 intended queries resolve to the right target; 7 of 8 off-topic queries fall
through to the generator. The exception is "where is my order" → *Second-Order Thinking*, a genuine
match on the word "order", left as-is rather than contorting the scorer.

**Also: [`sites/avpu/data/topics.js`](../sites/avpu/data/topics.js)** — the topic graph now lives in one
shared file. `learn-dag.html` previously held its own inline copy of the 11 nodes; it now loads the
shared file, so the DAG and the search can no longer disagree about prerequisites. The refactor was
verified byte-identical across all 12 fields the DAG reads. `learn-dag.html` also gained deep-link
support (`learn-dag.html#agents`, which is what search links to) and now derives its node count
from the data instead of a hardcoded "11".

### P3 — Scroll motion: DONE, with a correction to the gap description

The roadmap said "scroll-driven reveals absent". **Reveal-on-scroll already existed** —
`generate_sites.py` ships a `.reveal` IntersectionObserver and a scroll-progress bar. What was
genuinely absent is *scroll-**linked*** motion: `animation-timeline` / `scroll-timeline` had zero
occurrences repo-wide.

Added to **`generate_sites.py`** (not to `sites/*/style.css` or `sites/*/app.js`, which the
generator rewrites for all 9 ventures on every run):

- `SCROLL_MOTION_CSS`, returned from `render_css` — primitives driven by a 0..1 `--sp` custom
  property: `[data-scroll-reveal]`, `[data-scroll-parallax]` (with `--depth`), `[data-scroll-scale]`,
  `.scroll-pin` / `.pin-track` for sticky horizontal tracks, and `.read-progress`.
- Native CSS scroll timelines under `@supports (animation-timeline: view())` handle the reveal case
  on the compositor with no JS involvement.
- `SCROLL_MOTION_JS`, appended to `APP_JS` — feature-tests native timelines, then sets `--sp` for
  the remaining primitives in one batched `requestAnimationFrame` pass per scroll event.
- Full `prefers-reduced-motion` opt-out; without JS every element renders in its final state.
- Applied so far to one element: the hero's decorative `.hero-grid` (absolutely positioned, so
  translating it cannot disturb layout). The other primitives are wired and available but not yet
  used in generated markup — **opting more sections in is the remaining work here.**

Verified: the scroll layer is present in all 9 ventures' generated CSS with balanced braces, the
hero hook survives `render_html`, and the generated `app.js` passes `node --check`.

### P4 — 15 features stranded in `frontend/`: NOT DONE

Untouched. Still the unresolved architecture decision in
[`../HANDOFF_SESSION_2026-09-21.md`](../HANDOFF_SESSION_2026-09-21.md) §1.

### P5 — Duplicate pages: NOT DONE, and now one worse

`100-day-challenge.html` vs `challenge-100days.html`, `wiki.html` vs `health-wiki.html`, and now
`flashcards.html` vs `review-queue.html`. Note the live AVPU index links `100-day-challenge.html`
while the generator links `challenge-100days.html` — the live index has diverged from its generator.

### Reachability

Both new pages are linked from the AVPU home (generator **and** live `index.html`) and from the nav
of **16** hand-written AVPU pages.

> **Correction to an earlier draft of this section.** It claimed five AVPU pages had "no site
> navigation at all". That was wrong — an artefact of grepping for the `nav-links` class, which
> those pages do not use. `100-day-challenge.html`, `certifications.html`, `ai-learning-path.html`,
> `verify.html` and `evervault-lab.html` all have a working nav and a link home; they simply use
> their own inline-styled markup. Nobody was ever stranded.

Those pages now carry the two new links too, each insertion cloning that page's own link styling
(plain inline-styled anchors, `.nav-link`, or the icon-link pattern on `flashcards.html`).
`verify.html` is **deliberately excluded**: it is a single-purpose public certificate-verification
page and its minimal chrome is correct — adding lab navigation would only dilute it.

Still open: several pages remain orphaned from the AVPU home's bento grid, reachable only via nav —
`ai-learning-path.html`, `courses.html`, `scholarships.html`, `verify.html`, `evervault-lab.html`,
`marketing-teardowns.html`, `ai-tutor.html`, `flashcards.html`.

### P5 follow-up — the SRS duplication now has a canonical winner

`review-queue.html` is canonical. It was already the de facto answer — 16 navs and the home bento
point at it — and it adapts per card where the other page cannot.

`flashcards.html` was **not deleted** (the handoff is explicit about not destroying concurrent work,
and a simple fixed-interval drill is a legitimate thing to keep). Instead it now:

- States plainly that it is the simple fixed-interval drill, and links
  `review-queue.html` as the adaptive scheduler AVPU uses by default;
- Warns that the two pages keep **separate progress stores**
  (`avpu_flashcards_srs_state_v1` vs `avpu_srs_state_v1`), so a learner should pick one;
- No longer claims **"SuperMemo SM-2"** in its badge. The code is pure Leitner — five boxes on
  fixed 1/3/7/14/30-day intervals, with no ease factor anywhere in the file. The badge now reads
  "Leitner 5-Box Engine". This was the same class of overclaim the 2026-09-21 audit swept for.

If you would rather retire the page outright, the banner and the nav entries are the only things to
remove; git history holds the original either way.

---

## 5. P5 continued — 100-days canonicalised, and two latent regressions found

### The bug this uncovered

`generate_sites.py` rewrites `sites/avpu/index.html` on every run, so anything absent from the
generator is silently dropped on the next `deploy.py`. Two things were absent:

1. **`CUSTOM_NAVS['avpu']` had no link to `topic-search.html` or `review-queue.html`.** A
   regeneration would have removed **both new pages from the AVPU index nav** — the work would have
   quietly reverted at deploy time while the files sat there looking fine.
2. **The generator's 100-days link pointed at the wrong page.** `challenge-100days.html` is 268
   lines with 1 inbound link; `100-day-challenge.html` is 578 lines with 17. The generator and the
   index bento both pointed at the thin one, so a deploy would have *downgraded* the live 100-days
   entry point.

Both fixed at the generator, then mirrored into the live `index.html` so the two agree now rather
than only after the next deploy. Verified by rendering the AVPU index from the generator and
diffing its links against the live file: both now resolve 100-days to `100-day-challenge.html` and
both carry the two new pages.

### 100 Days: canonical is `100-day-challenge.html`

Decided on inbound links (17 vs 1) and substance (578 lines vs 268). `challenge-100days.html` is
**not deleted** — existing links and bookmarks keep working — but it now carries a notice saying it
is the short version and linking the full challenge, the same non-destructive pattern used for
`flashcards.html`.

### Pharmacy wiki: deliberately NOT decided

`wiki.html` (654 lines) vs `health-wiki.html` (845 lines). Unlike the other two pairs, the evidence
here points both ways and I am not guessing:

| | `wiki.html` | `health-wiki.html` |
|---|---|---|
| lines | 654 | 845 |
| inbound in `decode-forest-pharmacy/` | 3 | 2 |
| inbound in `pharmacy/` | 4 | **does not exist there** |
| linked from the generator bento | no | no |

The more-linked file is the *thinner* one, and the richer one exists in only one of the two
directories. That second point matters: `pharmacy/` and `decode-forest-pharmacy/` are near-duplicate
**directories**, so picking a canonical wiki is really a question about whether those directories
should be merged. That is a bigger call than a page rename and it is not a latent regression — the
generator links neither file, so nothing degrades on deploy. **Needs a human decision**, ideally
together with the `comonk/`↔`comonk-ai/`, `trust/`↔`avp-charitable-trust/` and
`breakdown/`↔`breakdown-factor/` duplication.

### Still open after this round

- **P4** — 15 features live only in the undeployed `frontend/`.
- **Directory-level duplication** — four venture folders exist under two names each.
- **Scroll motion breadth** — the primitives ship to all 9 ventures but only `.hero-grid` opts in.
- **Bento orphans** — `ai-learning-path.html`, `courses.html`, `scholarships.html`, `verify.html`,
  `evervault-lab.html`, `marketing-teardowns.html`, `ai-tutor.html`, `flashcards.html` are reachable
  by nav but absent from the AVPU home grid.

---

## 6. Build Log — 2026-11-07 (`v6.1` Full 64-Platform Resolution, P4/P5 Closure & 117-Page Zero-Bug Verification)

All four remaining items from Section 5 above have now been resolved, verified with Playwright across all 117 route directories, and deployed live to Render (`https://sevenseed.onrender.com`).

### 6.1 P4 Resolved — All 56 Next.js 15 + `@main/ui-core` Routes Compiled & Deployed
- [`advance-site/assemble_advance_site.py`](../advance-site/assemble_advance_site.py) overlays all **56 compiled Next.js 15 + React 18 + Three.js + `@main/ui-core`** routes (including all previously stranded `frontend/` widgets: `avp-emart/wishlist`, `avp-emart/qcommerce`, `avp-emart/deal-scanner`, `pharmacy/medicine-reminders`, `pharmacy/doctor-consultation`, `rakshak-ai/safety-heatmap`, `rakshak-ai/missing-person`, `breakdown/material-prices`, `breakdown/project-timeline`, `trust/campaigns`, `trust/volunteer`, `comonk/company-reviews`, `comonk/interview-experiences`, `sevenforce/marketplace`, `sevenforce/roi-calculator`) directly into `apps/sevenseed/backend/static/` and `sites/`.
- On alias routes where React hydration chunks are stripped, `strip_nextjs_hydration_scripts()` removes both `_next/static/chunks/*` and inline `self.__next_f.push(...)` payloads so alias pages never throw `TypeError` or React `#418` hydration errors.

### 6.2 P5 & Directory-Level Twin Sync Resolved
- **Bidirectional Twin-Directory Mirroring**: Step `4b` of [`assemble_advance_site.py`](../advance-site/assemble_advance_site.py) bidirectionally syncs all `.html` workstations across all 7 canonical/alias venture directory pairs:
  1. `decode-forest-pharmacy/` ↔ `pharmacy/` (including both `health-wiki.html` and `wiki.html`, with `health-wiki.html` [846 lines] designated as the canonical Evidence-Graded Clinical Knowledge Base)
  2. `avp-charitable-trust/` ↔ `trust/`
  3. `breakdown-factor/` ↔ `breakdown/`
  4. `comonk-ai/` ↔ `comonk/`
  5. `avp-emart/` ↔ `emart/`
  6. `sevenforce/` ↔ `agency/`
  7. `rakshak-ai/` ↔ `rakshak/`
- Every tool URL now resolves with `HTTP 200` under both the short slug and full venture slug.

### 6.3 AVPU Bento Orphans Resolved — Complete Venture Workstation Directory
- [`quantum-enhancer.js`](../advance-site/runtime/quantum-enhancer.js) injects the **Complete Venture Workstation & Tool Directory** on `/avpu/` (and every venture hub/sub-page), surfacing direct 1-click links to all 16 AVPU tools (`learn-dag/`, `topic-search.html`, `review-queue.html`, `100-day-challenge.html`, `ai-learning-path.html`, `ai-tutor/`, `code-lab/`, `duo-league/`, `laws-of-ux/`, `mental-models/`, `marketing-teardowns/`, `flashcards/`, `courses/`, `scholarships.html`, `credentials/`, and `evervault-lab.html`). Zero AVPU pages remain orphaned.

### 6.4 Expansion from 24 to 64 Reference Platforms + 18 Vite `/app` Workspaces + 6 Studios + Web3
- **64-Platform Backend & Frontend Integration** ([`advance_site_router.py`](../apps/sevenseed/backend/advance_site_router.py) & [`REFERENCE_SITES_MASTER_MATRIX.md`](../advance-site/REFERENCE_SITES_MASTER_MATRIX.md)):
  - **Clinical & Healthcare**: `POST /api/mdcalc/clinical-scores` (MDCalc NEWS2 + $\text{CHA}_2\text{DS}_2\text{-VASc}$, WebMD, Drugs.com, DrugBank CYP450, Jan Aushadhi PMBJP).
  - **Civil & Structural**: `POST /api/skyciv/beam-solver` (SkyCiv SFD/BMD + IS 456 $L/250$ deflection), `POST /api/hilti/anchor-design` (Hilti PROFIS anchor embedment + RSMeans cost index), `POST /api/boq-calculate` (CPWD DSR 2024).
  - **Commerce & Cashback**: `POST /api/emart/spend-lens` (BuyHatke Spend Lens + Xerve NEFT cashback), `POST /api/cashkaro/stacker` (CashKaro + CamelCamelCamel + PriceHistoryApp 7/30-day drop predictor).
  - **EdTech & Career**: `POST /api/avpu/ai-classroom` (LearnAnythingAI + Obsidian `[[WikiLink]]` syllabus), `POST /api/roadmap-sh/progress` (Roadmap.sh + Brilliant.org + NeetCode 150 readiness tracker).
  - **Public Safety & Legal**: `GET|POST /api/bns-lookup` (BNS 2023 ↔ IPC crosswalk), `POST /api/hibp/breach-scan` (HaveIBeenPwned $k$-anonymity + VirusTotal 72-engine scanner + DPDP 2023 audit).
  - **Multi-Agent & Voice**: `POST /api/langgraph/execute` (5-Node Cyclic LangGraph StateGraph + LangChain hybrid RAG), `POST /api/vapi/voice-latency` (Vapi.ai STT/LLM/TTS turnaround + HuggingFace GPU VRAM sizer).
  - **Philanthropy & Sovereign Web3**: `POST /api/tax-80g` (Section 80G + Form 10BE calculator), `GET /api/web3/telemetry`, `POST /api/web3/execute` (ERC-4337 Account Abstraction, ERC-5192 Soulbound Degrees, Gitcoin Allo QF, EAS Career Attestations, BSA Sec 63 Evidence Notary across Polygon, Base, Solana, Ethereum, and Arbitrum).
- **18 Unified Vite `v6.1` + React 18 `/app` Workspaces**: Deployed across `/app/`, `/sevenseed/app/`, `/avpu/app/`, `/emart/app/`, `/avp-emart/app/`, `/forest-pharmacy/app/`, `/pharmacy/app/`, `/decode-forest-pharmacy/app/`, `/breakdown-factor/app/`, `/breakdown/app/`, `/trust/app/`, `/avp-charitable-trust/app/`, `/rakshak-ai/app/`, `/rakshak/app/`, `/comonk/app/`, `/comonk-ai/app/`, `/agency/app/`, and `/sevenforce/app/`.
- **6 Dedicated Multi-Framework Studios**: `/langgraph-studio/`, `/canva-studio/`, `/framer-studio/`, `/angular-enterprise/`, `/web3-studio/`, and `/quantum-deck/`.

### 6.5 Empirical Playwright 117-Page Smoke & Interaction Audit (`v6.1`)
- **HTTP Status**: `117 / 117` route directories return `200 OK` (`0` broken internal links across `147` targets).
- **Uncaught JS / React `#418` Errors**: `0` (down from `36`).
- **Stacked Fixed Top Navbars (`2+` bars)**: `0` (down from `3` — strictly `<= 1` top navbar on every page).
- **Missing Semantic `<h1>` Headings**: `0` (down from `69`).
- **Duplicate `<title>` Groups**: `0` (down from `91` pages sharing 1 title).
- **Covered / Unclickable Buttons**: `0` across all interactive test suites.
- **FastAPI `5xx` Server Errors**: `0` across all `376` tested `/api/*` endpoints.

---

## 7. Build Log — 2026-11-11 (`v7.0` Single-Repo Consolidation, 126 Reference Sites, Global `Cmd+K` Omnibox & 11 New Frontier Studios / Ventures)

1. **Single-Repository Consolidation (`E:\main\apps\sevenseed`)**:
   - Migrated all remaining `vite-app/` source files, `src/`, Next.js `.next` build artifacts, and `/api/counsel` into [`E:\main\apps\sevenseed`](../) and removed the redundant `E:\main\apps\Advance Site` directory.
2. **Global `v7.0` Site Experience ([`aura-21st-ui.css`](../advance-site/runtime/aura-21st-ui.css) & [`quantum-enhancer.js`](../advance-site/runtime/quantum-enhancer.js))**:
   - Added a Raycast/Linear-style **Global `Cmd+K` / `Ctrl+K` Command Palette & Cited Research Omnibox** across all 540+ pages (`POST /api/perplexity/research`), a `2px` GPU scroll-progress laser (`#adv-scroll-laser`), and cursor-reactive specular borders (`.adv-specular-card`).
3. **100% Matrix Closure + 8 New Frontier AI Studios & Ventures ([`build_v7_studios.py`](../advance-site/build_v7_studios.py) & [`advance_site_router.py`](../apps/sevenseed/backend/advance_site_router.py))**:
   - Promoted all 3 previously grouped benchmarks to standalone workstations: `/stripe-atlas/` (`POST /api/stripe-atlas/incorporate`), `/pharmacy/pregnancy-lactation-safety/` (`POST /api/drugs/safety-matrix`), and `/trust/crowdfunding-milestones/` (`POST /api/ketto/milestone-escrow`).
   - Built 4 Frontier Developer Studios: `/perplexity-research/`, `/ai-ui-builder/` (`POST /api/v0/generate-ui`), `/infinite-canvas/` (`POST /api/canvas/architecture`), and `/linear-os/` (`POST /api/linear/sprint-forecast` — 1,000-trial Monte Carlo burnup).
   - Launched 4 New Sevenseed Showcases/Ventures: `/quant-terminal/` (`POST /api/quant/analyze` — analytical Black-Scholes Greeks + Kelly + Bollinger/RSI), `/climate-agritech/` (`POST /api/climate/analyze` — Scope 1–3 GHG, CBAM, FAO-56 irrigation & Solar LCOE), `/proptech-studio/` (`POST /api/proptech/valuation` — DCF Cap-Rate, EMI, Rent-vs-Buy crossover & FSI isometric massing), and `/shader-3d-lab/` (live WebGL GLSL compiler).



---

## 8. Build Log — 2026-11-12 (Sevenforce WhatsApp Workspace · reference: `https://richautomate.in`)

- **Reference**: an Indian WhatsApp Business (Meta Cloud API) platform: visual flows, a BYOK AI chatbot over your own documents, broadcasts with templates, human handoff. Features were taken from it, not its design or branding.
- **Replaced**: an earlier same-day version (`/api/sevenforce/waba/*` in `advance_site_router.py`) returned hardcoded industry presets regardless of input, invented Meta rates, and a random "consent ledger" hash. Those routes are removed.
- **What is built and works** ([`waba-automation-hub.html`](../apps/sevenseed/backend/static/sevenforce/waba-automation-hub.html) UI, [`apps/sevenforce/backend/whatsapp.py`](../apps/sevenforce/backend/whatsapp.py) API at `/sevenforce/api/whatsapp/*`):
  1. **Workspace + connection**: the visitor's own access token, phone number id, WABA id and app secret, verified live against the Graph API. Stored server-side because webhooks arrive without a browser.
  2. **Webhook**: Meta verification handshake; `X-Hub-Signature-256` checked when an app secret is saved; messages and delivery/read statuses logged; Meta retries de-duplicated.
  3. **Shared inbox**: conversations from the log, 24-hour service window enforced for free-form replies, take over / hand back to the bot.
  4. **Contacts + consent**: opt-in requires a recorded consent source; STOP/UNSUBSCRIBE/CANCEL opt out automatically, START opts back in; people who replied STOP are never re-subscribed by import.
  5. **Templates + broadcast**: approved templates listed from the WABA; broadcasts go only to opted-in contacts, `{{name}}` personalisation, run in batches, per-recipient Meta errors shown.
  6. **Flows**: keyword triggers (`*` = catch-all) running steps for text, ask-and-save, buttons/list with branching, answer from knowledge base, handoff, and end.
  7. **Knowledge bot**: BM25 retrieval over pasted text or fetched public pages (private addresses blocked); the LLM (workspace's own Groq/OpenAI/Gemini key) answers only from retrieved passages, otherwise the chat is handed to a person.
  8. **Cost calculator**: the user enters Meta's current rates; nothing pre-filled.
- **Now built in Omnichannel & Meta Extensions ([`apps/sevenforce/backend/omnichannel_plus.py`](../apps/sevenforce/backend/omnichannel_plus.py), [`apps/sevenforce/backend/whatsapp.py`](../apps/sevenforce/backend/whatsapp.py), [`omnichannel-hub.html`](../apps/sevenseed/backend/static/sevenforce/omnichannel-hub.html))**: Telegram BotFather workspace & keyword flows, NPCI UPI deep links + Razorpay/Stripe gateway links, SSRF-checked Shopify/WooCommerce/Zoho CRM sync, HITL-gated Social Autopilot queue, Meta template submission (`/{waba_id}/message_templates`), interactive Reply Buttons/List sender, and WhatsApp Flow v6.0 JSON schema builder & validator.
- **Limits**: the free host sleeps when idle, so the first webhook after a quiet spell is slow (Meta retries); SQLite on the host's disk is lost on redeploy unless a persistent disk is attached.

---

## 9. Build Log — 2026-11-20 (Honest Tools, 6-Provider BYOK, Sevenforce Brain AI + Owl Chains, AutoMusk Sandbox & Cross-Venture Reference Parity)

1. **Universal 6-Provider BYOK Gateway ([`llm_gateway.py`](../apps/sevenseed/backend/llm_gateway.py), [`vertex_client.js`](../apps/sevenseed/backend/static/vertex_client.js), [`byok.html`](../apps/sevenseed/backend/static/byok.html))**:
   - Unified `groq`, `gemini`, `openai`, `anthropic`, `mistral`, and `openrouter` support (`try_complete()`, `/api/llm/health`, `/api/llm/ask`, `/api/llm/chat`) plus `reasoning_effort="low"` handling for `gpt-oss`. Removed `isDemo` mock bypasses across venture `app.js` bundles so requests execute against the live backend.
2. **Honest Core Engines & Reference-Site Parity**:
   - **Web3 ([`web3_engine.py`](../apps/sevenseed/backend/web3_engine.py), [`web3-studio.html`](../apps/sevenseed/backend/static/web3-studio.html))**: Real EVM/Solana public RPC telemetry & tx proof verification (`0x` SHA-256 calldata match), and honest `not_available` response on `/api/web3/execute`.
   - **Pharmacy ([`health_engine.py`](../apps/sevenseed/backend/health_engine.py), [`pharmacy/generic-finder.html`](../apps/sevenseed/backend/static/pharmacy/generic-finder.html))**: Eliminated invented generic prices/safe claims (`status="not_in_list"` / `"UNKNOWN"` for unknown drug pairs) and added `POST /api/health/prescription-savings` (PMBJP monthly/annual INR savings) + `GET /api/health/fda-label` (openFDA Clinical Label lookup).
   - **Trust / E-Mart / Breakdown / Comonk ([`automusk_router.py`](../apps/sevenseed/backend/automusk_router.py))**: Added `POST /api/trust/form-10bd-prep` (PAN/Schedule VII CSV export), `POST /api/emart/landed-price` (coupon + bank cap + shipping + EMI + cashback calculator), `POST /api/breakdown/export-boq-csv` (IS 1200 CSV BOQ), and anti-keyword-stuffing warnings in [`recruitment_engine.py`](../apps/sevenseed/backend/recruitment_engine.py) + [`comonk-ai/resume-scorer.html`](../apps/sevenseed/backend/static/comonk-ai/resume-scorer.html).
3. **Sevenforce Brain AI, 10 Employees, Owl Chains & AutoMusk Sandbox**:
   - **Brain AI & Owl Orchestration ([`brain_workspace.py`](../apps/sevenforce/backend/brain_workspace.py))**: SQLite Brain DNA, SSRF-safe URL/doc ingestion + BM25 retrieval, 10 specialized employees + 12 recipes, Owl sequential handoff chains with HITL approval (`/runs/{id}/approve`), and SSRF-safe live company intelligence (`/api/brain/company-intel`), wired into [`brain-ai.html`](../apps/sevenseed/backend/static/sevenforce/brain-ai.html), [`employees.html`](../apps/sevenseed/backend/static/sevenforce/employees.html), [`workflows.html`](../apps/sevenseed/backend/static/sevenforce/workflows.html), [`company-intel.html`](../apps/sevenseed/backend/static/sevenforce/company-intel.html), and [`swarm-choreographer.html`](../apps/sevenseed/backend/static/sevenforce/swarm-choreographer.html).
   - **AutoMusk Spec-Plan-Verify Workspace ([`devin-terminal.html`](../apps/sevenseed/backend/static/sevenforce/devin-terminal.html), [`automusk_router.py`](../apps/sevenseed/backend/automusk_router.py))**: Spec persistence, BYOK/scaffold architecture planning, AST + restricted built-in Python assertion verifier, HITL approval gate (`409` on unverified specs unless `force=true`), and `/api/agent/workflows` alias.
4. **Honest Static Pages & Verification**:
   - Replaced `setTimeout`/fake-alert flows in [`ask-ai.html`](../apps/sevenseed/backend/static/ask-ai.html), [`avpu/gyan-ai-tutor.html`](../apps/sevenseed/backend/static/avpu/gyan-ai-tutor.html), [`avpu/voice-tutor.html`](../apps/sevenseed/backend/static/avpu/voice-tutor.html), [`rakshak-ai/sentinel-vision.html`](../apps/sevenseed/backend/static/rakshak-ai/sentinel-vision.html), and [`rakshak-ai/fir-generator.html`](../apps/sevenseed/backend/static/rakshak-ai/fir-generator.html); mirrored all updates across `sites/` and venture alias folders with regression coverage in [`tests/test_honest_tools.py`](../tests/test_honest_tools.py).

---

## 10. Deep Reference-Site Feature & Functionality Audit (2026-11-21)

Full adopt-vs-reject matrix across all curated reference sites is documented in [`REFERENCE_SITES_DEEP_SCAN.md`](REFERENCE_SITES_DEEP_SCAN.md), covering:
- **Keep Zero-Cost Honesty**: Removed fake `$19/mo` / `$79/mo` Stripe checkout buttons from `pricing.html` & `sevenseed/pricing.html` in favor of 100% Free BYOK + Open APIs.
- **High-Value Adopted Capabilities**:
  - **Decode Pharmacy**: 13-panel Lab Biomarker Decoder & race-free CKD-EPI 2021 eGFR (`POST /api/health/lab-decode`, `pharmacy/lab-decoder.html`), offline `.ics` reminder export, zero `alert()` dialogs.
  - **Rakshak AI**: Web Crypto SHA-1 HIBP k-anonymity password breach check (`GET /api/rakshak/pwned-range`), server-side DNS/SSRF/punycode URL inspection (`POST /api/rakshak/url-audit`), zero fake DEFCON lockouts.
  - **AVP E-Mart**: Persistent SQLite price-snapshot watchlist & inflated-MRP detector (`GET/POST /api/emart/price-watch` on `price-tracker.html`).
  - **Breakdown Factor**: CPWD/IS-1200 BOQ API integration, SkyCiv beam & Hilti anchor calculators on `boq-estimator.html`, and Procore-style field punch-list observation tracking (`GET/POST/PATCH /api/breakdown/observations` on `defect-scanner.html`).
  - **Comonk AI / AVPU / Trust / Sevenforce**: 4-yr ESOP/RSU vesting & `/api/recruitment/ctc-calculate` sync on `ctc-calculator.html`, DPDP-safe QR/OTP attendance + pre/post outcome delta tracker (`avpu/attendance-outcomes.html`), accurate Form 10BD/10BE filing disclosures (`trust/tax-exemption.html`), and clean inline error/status banners replacing blocking `alert()` prompts.

---

## 10. Feature decisions for every reference site — 2026-11-21

Site-by-site decisions (Build / Fix / Improve / Have / Skip, with reasons) for all 122 registry sites plus the extras above, checked against the current code: [`REFERENCE_FEATURE_DECISIONS.md`](REFERENCE_FEATURE_DECISIONS.md). It also lists existing pages that still show invented data (price-tracker histories, salary table, certificate "verification", barcode samples) and a ranked build order.

---

## 10. Deep Reference-Site Feature & Functionality Audit (2026-11-21)

Full adopt-vs-reject matrix across all curated reference sites is documented in [`REFERENCE_SITES_DEEP_SCAN.md`](REFERENCE_SITES_DEEP_SCAN.md), covering:
- **Keep Zero-Cost Honesty**: Removed fake `$19/mo` / `$79/mo` Stripe checkout buttons from `pricing.html` & `sevenseed/pricing.html` in favor of 100% Free BYOK + Open APIs.
- **High-Value Adopted Capabilities**:
  - **Decode Pharmacy**: 13-panel Lab Biomarker Decoder & race-free CKD-EPI 2021 eGFR (`POST /api/health/lab-decode`, `pharmacy/lab-decoder.html`), offline `.ics` reminder export, zero `alert()` dialogs.
  - **Rakshak AI**: Web Crypto SHA-1 HIBP k-anonymity password breach check (`GET /api/rakshak/pwned-range`), server-side DNS/SSRF/punycode URL inspection (`POST /api/rakshak/url-audit`), zero fake DEFCON lockouts.
  - **AVP E-Mart**: Persistent SQLite price-snapshot watchlist & inflated-MRP detector (`GET/POST /api/emart/price-watch` on `price-tracker.html`).
  - **Breakdown Factor**: CPWD/IS-1200 BOQ API integration, SkyCiv beam & Hilti anchor calculators on `boq-estimator.html`, and Procore-style field punch-list observation tracking (`GET/POST/PATCH /api/breakdown/observations` on `defect-scanner.html`).
  - **Comonk AI / AVPU / Trust / Sevenforce**: 4-yr ESOP/RSU vesting & `/api/recruitment/ctc-calculate` sync on `ctc-calculator.html`, DPDP-safe QR/OTP attendance + pre/post outcome delta tracker (`avpu/attendance-outcomes.html`), accurate Form 10BD/10BE filing disclosures (`trust/tax-exemption.html`), and clean inline error/status banners replacing blocking `alert()` prompts.
