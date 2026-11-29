# Competitive Research & Feature Gap Analysis

## Full reference rescan and build priorities

**21 November 2026 · 178 references from the current inventory, plus two classroom benchmarks cited in earlier research.**

Start with four workflows built around user-owned information. **AVPU** turns a transcript into editable practice and review cards. **AVP E-Mart** compares dated quotes for the same product variant. **Breakdown Factor** turns calibrated drawing measurements into a traceable bill of quantities. **Sevenforce** lets a workspace test, approve and safely resume a workflow. Reuse **Comonk’s existing application board** as the entry point for resumes, interview practice and follow-ups. The issues below affect what users can trust in those flows today.

### Scan coverage and evidence

- The inventory was reconciled against the [reference document](../REFERENCE_SITES.md), its [linked master matrix](../../advance-site/REFERENCE_SITES_MASTER_MATRIX.md), and the [backend registry](../../apps/sevenseed/backend/advance_site_router.py#L745). The 178 references comprise 127 registry entries, 19 previously identified supplements and 32 comparable sites. This pass also adds Top Hat and Gradescope, both named in prior research.
- The automated public pass attempted **368 distinct URLs across 180 references**. At least one page or document was readable for **154**. Ten returned only usable title or description metadata, three returned only a page shell, and thirteen had no usable direct response. For restricted results, the decision tables retain first-party documentation or indexed material where it supports the feature. The tables give the latest direct fetch outcome alongside the evidence used. A readable page describes a product or workflow. Account-only steps, API quotas and service reliability require separate verification.
- `100daysai.com` and `myokb.in` still failed to resolve. Shadertoy’s relevant workflow remained blocked in this pass. The AutoMusk page returned agency metadata, with the claimed coding workflow still unverified. Keep these entries deferred. Pipedream’s documentation continues to announce a **31 March 2027** shutdown for Workflows and String, so its run-history pattern is useful as a reference only. [AutoMusk](https://automusk.ai/), [Pipedream announcement](https://pipedream.com/docs/workflows)
- Local verification used five Chromium checks against checked-in pages with offline API fixtures plus ten targeted application tests. The ten tests passed and ten other tests in that file were deselected. Provider accounts and production Sevenseed were outside the check. [Existing regression suite](../../tests/test_honest_tools.py)

### Fix first

| Area | What the check found | Release check |
| --- | --- | --- |
| AVPU credentials | Chromium displayed **Authentic Credential Verified** on the default verification page with no issuer lookup. The page produces a digest-like value locally. | Show an empty prompt for a bare verification URL. For a supplied ID, read a real issuer record and validate the proof, assessment, status and disclosure preference. Unknown, altered and revoked credentials must return distinct outcomes. [Verifier source](../../apps/sevenseed/backend/static/avpu/verify.html#L389), [Open Badges standard](https://www.1edtech.org/standards/open-badges) |
| E-Mart price confidence | Chromium displayed **GOOD TIME TO BUY** even when the watchlist API returned zero observations. The price engine already calculates checkout payable and conditional cashback separately. The watchlist groups rows by normalized product name in a shared table. | Remove the scripted verdict from the real shopping flow. Scope records to their owner and exact market, variant and merchant. An empty dataset produces an empty state. Show the last observed checkout price separately from any conditional reward. [Price tracker](../../apps/sevenseed/backend/static/avp-emart/price-tracker.html#L574), [Watchlist endpoint](../../apps/sevenseed/backend/automusk_router.py#L673), [Landed-price calculator](../../apps/sevenseed/backend/emart_engine.py#L384) |
| Decode Pharmacy referrals | Selecting Mumbai in Chromium changed the active filter while the sole directory request still targeted Ahmedabad. | Match the region in the request to the user’s selection or show a clearly scoped offline directory. Include last-confirmed date and official search. Unknown stock, coverage and treatment eligibility stay unknown until the responsible service confirms them. [Hospital finder](../../apps/sevenseed/backend/static/pharmacy/hospital-finder.html#L222), [National Health Authority hospital search guidance](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2278987&lang=1&reg=3) |
| Trust volunteer status | A synthetic volunteer application produced **Applied — Pending Review** in local storage with no volunteer API call. The page also uses a simulated aggregate. | A browser-only record is a draft. A confirmed submission needs a real receipt or a verified backend record. Public totals come from dated records and drafts can be deleted. [Volunteer state](../../apps/sevenseed/backend/static/trust/volunteer-portal.html#L468), [Volunteer count](../../apps/sevenseed/backend/static/trust/volunteer-portal.html#L653) |
| Rakshak reporting | The checked-in complaint page ties a two-hour window to freezing funds. Official material identifies separate channels for suspected telecom fraud, actual cyber fraud and consumer grievances. | Present the official next step and contact for the selected category. Remove implied deadlines or outcomes that the responsible authority does not support. Keep drafts separate from a submitted report. [Complaint page](../../apps/sevenseed/backend/static/rakshak-ai/cyber-complaint.html#L96), [DoT on Chakshu](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2223779&lang=2&reg=48), [Cybercrime portal](https://cybercrime.gov.in/Webform/Crime_NodalGrivanceList.aspx), [Consumer Helpline](https://consumerhelpline.gov.in/public/index.php/about) |
| Breakdown inference and field records | The CV engine can return its wall-crack preset when an upload cannot be decoded or an inference engine is unavailable. The observations route reads the shared table. | Require an explicit demo selection for preset output. For a failed upload, allow manual notes and correction without producing a model finding or inferred BOQ quantities. Scope project records before collecting real site material. [CV engine](../../apps/sevenseed/backend/cv_engine.py#L316), [Preset fallback](../../apps/sevenseed/backend/cv_engine.py#L539), [Observations routes](../../apps/sevenseed/backend/automusk_router.py#L749) |
| Comonk offers and Sevenforce workspaces | The salary view uses unsourced role/city percentiles. Brain AI has a shared public demo fallback as well as credentialed workspaces. | Compare user-entered offers and dated assumptions. Keep shared demo content read-only and require an isolated workspace for private documents, saved runs and connections. Use durable storage for background work. [Comonk salary view](../../apps/sevenseed/backend/static/comonk/salary-insights.html#L804), [Brain AI workspace resolution](../../apps/sevenforce/backend/brain_workspace.py#L183), [Render storage behavior](https://render.com/docs/free) |

### Product decisions by venture

| Priority | Venture | Adopt and reuse | Pilot outcome |
| --- | --- | --- | --- |
| P1 | AVPU | Let learners turn an authorized transcript into timestamped, editable lessons and quizzes. Reuse the review queue, Code Lab and learner events. Add one capstone with a runnable artifact and an explicit rubric. Keep grading tied to evidence from the attempt. | A learner imports a transcript, edits generated material, completes a lab and sees approved cards due in the existing queue. Reimporting the same source preserves progress and avoids duplicate cards. [LearnAnythingAI](https://www.learnanythingai.in/), [Full Stack Deep Learning](https://fullstackdeeplearning.com/course/2022/) |
| P1 | AVP E-Mart | Start from a product URL or a manual quote. Compare a maximum of three comparable variants using normalized specifications. Show date, store, coverage and assumptions. Reuse the landed-price calculator and owner-scoped observations. | A shopper compares a cheaper sticker price with a higher checkout total, sees the reason and can export the underlying quotes. With no observed history, the UI shows when the first observation is needed. [Smartprix](https://www.smartprix.com/mobiles/compare.php), [PriceBefore](https://www.pricebefore.com/help/how-to-check-price-history/) |
| P1 | Breakdown Factor | Add per-page calibration, lengths, areas and counts to the existing BOQ journey. Keep rate codes, editions and overrides attached. Add offline punch-list drafts after project scoping. | A two-page reference drawing reproduces the expected measurements. After reconnect, an accepted offline draft appears once and can be traced to its measurement, photo or inspector note. [Bluebeam page calibration](https://support.bluebeam.com/revu/how-to/set-the-page-scale-on-drawing.html), [Fieldwire offline](https://help.fieldwire.com/hc/en-us/articles/202631944-Q-A-Can-I-use-Fieldwire-while-offline) |
| P1 | Sevenforce | Add a fixture-run preview, checkpointed run history and evidence snippets to existing Brain AI and saved recipes. Pilot schedules or signed events after durable storage and explicit approval are in place. | A transient failure retries from the last safe checkpoint. An approved action runs once, a rejected action makes no external change, and an answer with insufficient retrieved evidence says so. [Activepieces](https://www.activepieces.com/docs/flows/building-flows), [Make retry rules](https://help.make.com/automatic-retry-of-incomplete-executions), [Dify citations](https://docs.dify.ai/en/cloud/use-dify/nodes/knowledge-retrieval) |
| P1 | Comonk AI | **Improve the existing tracker.** Chromium opened App Tracker from `/comonk/app/` and observed `/comonk-ai/api/applications/board`. Both child backend source copies define an authenticated, user-filtered board. Add navigation from the resume scorer, job URLs, resume versions, follow-up dates and user-controlled CSV portability to that board. | A candidate saves a role, links the actual resume used, records an interview and restores an export without duplicates. The guest screen has a clear path to manual or local use if offered. [Comonk dashboard](../../apps/sevenseed/backend/static/comonk/app/index.html), [Board handler](../../apps/comonk-ai/comonk_backend.py#L1166), [Huntr export](https://help.huntr.co/en/articles/11757717-download-export-your-board) |
| P1 | Decode Pharmacy and Rakshak AI | Reuse the lab decoder, official care and fraud links, and the existing password/URL check interfaces. Show the lab’s stated units and range with source and date. Route a visitor to the correct official service and expose the scope of any reputation result. | Fixtures distinguish no data, invalid units, provider error and a confirmed match. Users can reach these journeys without supplying sensitive material to AI. [MedlinePlus lab guidance](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/), [Google Safe Browsing](https://safebrowsing.google.com/) |
| P2 | Sevenseed Hub and AVP Trust | Start with a small curated founder opportunity list, a founder-owned cap-table scenario and an auditable Trust program update. Retain official filing and application handoffs. | An expired opportunity disappears from active listings. Founder math remains editable. An impact figure links to a dated record, with aggregate public disclosure and private donor or beneficiary details. [YC SAFE documents](https://www.ycombinator.com/safe#downloads), [F6S programs](https://www.f6s.com/programs), [GlobalGiving reporting](https://support.globalgiving.org/hc/en-us/articles/360026470391-When-are-my-project-reports-due) |
| P2 | Shared interface and optional studios | Reconcile the existing palettes around canonical routes and keyboard navigation. Keep optional BYOK research source-grounded and allow export. Use an isolated studio for 3D, user-uploaded market data and read-only transaction lookups. | Search results link to the correct served tool and restore keyboard focus. A research claim cites a real passage. Exported results disclose their data source and date. [Raycast manual](https://manual.raycast.com/), [WCAG 2.2](https://www.w3.org/TR/WCAG22/), [Exa Search](https://exa.ai/docs/reference/search) |

Features that require licensed catalogues, payment settlement, real-time hospital stock, telephony, public rankings, automated incident dispatch or wallet custody stay deferred. Core features should work on local data and user-supplied inputs. AI usage stays optional and BYOK, with provider costs disclosed. Keys should use each provider’s supported request path. [Render free tier](https://render.com/docs/free), [OpenAI key handling](https://help.openai.com/en/articles/5112595-best-practices-for-api-key)

### Additional classroom references

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| Top Hat | **Improve** | Attendance can be recorded with a session code. Latest direct fetch returned readable content. [Attendance product](https://tophat.com/features/attendance/), [Student attendance guide](https://support.tophat.com/article/Student-Secure-Attendance) | Keep AVPU’s local attendance mode for a workshop. Pilot an expiring code and teacher-controlled correction only when a real shared cohort and roles exist. | Duplicate check-ins do not change attendance totals; correction has a reviewer and date; local practice stays usable without accounts or biometrics. |
| Gradescope | **Pilot** | Rubric feedback identifies which criteria applied and provides a regrade workflow. Latest direct fetch returned a readable product page. [Rubric grading guide](https://guides.gradescope.com/hc/en-us/articles/22249389005709-Grading-submissions-with-rubrics), [Regrade guide](https://guides.gradescope.com/hc/en-us/articles/21854736042253-Submitting-a-Regrade-Request) | Add one instructor or self-reviewable capstone rubric with criterion evidence and a correction note. Connect any result to the assessment version that produced it. | A reviewer can explain, override and export a score with its source. A change preserves the original result and the review reason. |

The earlier [comparable-site decisions](#comparable-site-research-and-feature-decisions) and [registry decisions](#public-reference-scan-and-feature-decisions) below record each feature decision and its original source with this pass’s direct-fetch result. The priority tables above govern where the rounds overlap.

---

## Comparable-site research and feature decisions

**Reviewed 21 November 2026.** Added 32 comparable sites across all nine Sevenseed areas, bringing this report to 178 named references across both research rounds. The [expanded reference list](../REFERENCE_SITES.md#comparable-sites-for-each-sevenseed-venture) records each site and its relevant workflow.

The follow-up looked for services competing for the same user task, such as preparing a resume for a saved job, finding an official hospital referral, or measuring a drawing for an estimate. Each new site was checked through a public product page, a worked example or official documentation. **Official docs** in the table marks an alternative first-party source when the live service, app shell or main page offered limited inspectable evidence. No provider accounts, payments, submissions or authenticated workflows were exercised. The original 146-reference set also had a fresh public reachability pass. Its earlier evidence and product decisions remain available below.

### Changes to the priority order

| Priority | Sevenseed decision | Evidence and completion check |
| --- | --- | --- |
| P0 | **Make public-service handoffs accurate.** Update Decode Pharmacy’s hospital directory to follow the selected region and show source, date and eligibility scope. Update Rakshak’s complaint handoff to route suspected contact, actual cyber fraud and consumer disputes to the appropriate official service. | The hospital page requests Ahmedabad at startup and falls back to a bundled dataset. Rakshak’s complaint copy ties a two-hour window to freezing funds. Verify that city changes select the appropriate source, that unknown coverage is visible, and that complaint guidance gives the official next action without promising an outcome. [Hospital finder](../../apps/sevenseed/backend/static/pharmacy/hospital-finder.html#L222), [Complaint page](../../apps/sevenseed/backend/static/rakshak-ai/cyber-complaint.html#L96), [DoT Chakshu description](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2223779&lang=2&reg=48) |
| P0 | **Make Trust volunteer status truthful.** Replace simulated totals and clarify whether the user saved a local draft, left for an official application or received confirmation. | The portal saves an “Applied — Pending Review” status in browser storage and uses a simulated aggregate count. Verify that an unsubmitted draft stays labeled as a draft and that public counts can be traced to confirmed records. [Volunteer application behavior](../../apps/sevenseed/backend/static/trust/volunteer-portal.html#L480), [Simulated count](../../apps/sevenseed/backend/static/trust/volunteer-portal.html#L653), [iVolunteer listing](https://www.ivolunteer.in/search) |
| P1 | **Improve Comonk’s existing application board.** Save a job URL, pick a resume version, set an interview or follow-up action and export the board. Reuse the resume scorer and existing practice flows from each saved job. | A candidate can add a saved role, compare a resume, record an interview and export or restore the same board. Defer resume synchronization or bulk applications until there is a verified need and an explicit approval flow. [Comonk resume scorer](../../apps/sevenseed/backend/static/comonk/resume-scorer.html#L1189), [Teal tracker](https://www.tealhq.com/tools/job-tracker), [Huntr export](https://help.huntr.co/en/articles/11757717-download-export-your-board) |
| P1 | **Extend the previously ranked E-Mart, AVPU and Breakdown work.** Make E-Mart URL-first with dated, variant-specific quotes. Pair selected AVPU lessons with reproducible lab artifacts. Calibrate drawings before measurement and keep field drafts usable offline. | Verify the exact variant and quoted total, a lab artifact plus assessment evidence, and a two-page plan with known quantities. Confirm that reconnecting twice creates a single field record. [PriceBefore guide](https://www.pricebefore.com/help/how-to-check-price-history/), [AVPU Code Lab](../../apps/sevenseed/backend/static/avpu/code-lab.html#L508), [Bluebeam scale](https://support.bluebeam.com/revu/how-to/set-the-page-scale-on-drawing.html), [Fieldwire offline](https://help.fieldwire.com/hc/en-us/articles/202631944-Q-A-Can-I-use-Fieldwire-while-offline) |
| P1 | **Finish the Sevenforce run record before adding triggers.** Offer a sample test, persist the failed step and checkpoint, and attach retrieved document excerpts to Brain AI answers. Keep external actions behind workspace-scoped approval. | A fixture run shows its mapped inputs. A retry resumes the recorded checkpoint, and replaying an event does not duplicate an external write. Brain AI cites an actual excerpt or reports insufficient evidence. [Sevenforce workspace interface](../../apps/sevenseed/backend/static/sevenforce/brain-ai.html#L224), [Saved recipe trigger](../../apps/sevenforce/backend/brain_workspace.py#L677), [Make retry rules](https://help.make.com/automatic-retry-of-incomplete-executions), [Dify knowledge retrieval](https://docs.dify.ai/en/cloud/use-dify/nodes/knowledge-retrieval) |
| P2 | **Pilot curated founder opportunities and Trust reporting.** Start with a handful of sourced offers, a mentor brief and verified Trust program updates. | Entries have owners, dates and status and original sources. Close expired entries, keep applications on official services, and verify a Trust outcome can be traced to a dated record before publishing. [F6S programs](https://www.f6s.com/programs), [Startup India MAARG](https://maarg.startupindia.gov.in/), [GlobalGiving reporting](https://support.globalgiving.org/hc/en-us/articles/360026470391-When-are-my-project-reports-due) |

### New site decisions and acceptance checks

#### Sevenseed Hub

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| Startup India MAARG | **Link** | Founder mentoring and purpose-led requests. [Official docs](https://maarg.startupindia.gov.in/static/media/MAARGStartupUserGuide-April%2023.2b54bdae6b58ef6c5265.pdf) · **Latest fetch** Readable | Use founder stage, sector and challenge to prepare an exportable mentor brief. Keep matching on the official platform. | A founder can export the brief and reach MAARG. Sevenseed never shows a request as sent without a confirmation from the receiving service. |
| F6S | **Pilot** | Startup program discovery and individual program application pages. [Public source](https://www.f6s.com/programs) · **Latest fetch** No usable response | Add a small editorial list of India-relevant opportunities to the hub. Capture eligibility, source, application link, date and last check. | Closed calls disappear from the active view. A founder can distinguish an application deadline from a program start date. |
| Antler India | **Pilot** | Founder residency uses a defined cohort and an application process. [Public source](https://www.antler.co/blog/introducing-antlers-ai-residency) · **Latest fetch** Readable | Reuse the structure for a Sevenseed cohort readiness checklist. Collect problem, traction evidence, team and next milestone. | A founder gets a usable application packet with editable answers. Cohort and investment status reflect an actual program. |

#### AVPU

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| fast.ai | **Improve** | Practical deep learning course with lessons, notebooks and deployment material. [Public source](https://course.fast.ai/) · **Latest fetch** Readable | Attach one runnable artifact and an optional deeper reading to each selected AVPU AI lesson. | A learner can start with a worked example, reproduce the task and return to the same lesson from their progress history. |
| Kaggle Learn | **Improve** | Short tutorials paired with exercises and feedback. Kaggle’s official repository documents exercise checks. [Official docs](https://github.com/Kaggle/learntools) · **Latest fetch** Readable | Reuse the Code Lab runner for scaffolded exercises with hints and per-check feedback. Export the learner’s work as code. | Fixture results show which requirement passed, why a failure happened and what to try next. A retry preserves the learner’s edits. |
| Full Stack Deep Learning | **Build** | Lectures, labs and practical materials cover the lifecycle of an AI project. [Public source](https://fullstackdeeplearning.com/course/2022/) · **Latest fetch** Readable | Add a small AVPU capstone as a sequence of milestones with deliverables and a reproducibility checklist. Offer a user-controlled portfolio export. | An assessor can follow links from lesson to artifact and recorded rubric. Export works without publishing the learner’s identity or work. |

#### Comonk AI

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| Teal | **Improve** | Job application tracking connects saved roles to preparation and resume work. [Public source](https://www.tealhq.com/tools/job-tracker) · **Latest fetch** Readable | Extend Comonk’s existing application board so each saved job can link to a selected resume draft and interview practice. | A role moves from saved to applied and interview under its owner. Refresh preserves the status and linked artifact. |
| Huntr | **Improve** | An application board organizes job-search activity and offers board export. [Public source](https://help.huntr.co/en/articles/11757717-download-export-your-board) · **Latest fetch** Readable | Add next action, follow-up dates and portable CSV export to the same Comonk board. | An export can be re-imported without duplicating applications. Files and interview notes remain private by default. |
| National Career Service | **Link** | Official Indian career portal lists job fairs and jobseeker services. [Public source](https://ncs.gov.in/job-fair-list) · **Latest fetch** Readable | Add a source-dated link to the official job fair search from Comonk. Let a visitor add an event to their own next-action list. | The job fair entry opens the original service. Calendar items record source and time zone. The official portal handles registration. |
| Forage | **Pilot** | Role-based simulations use realistic tasks and model answers. [Public source](https://www.theforage.com/blog/basics/virtual-work-experience) · **Latest fetch** Readable | Create an original short work sample for one target role. Give the learner a brief, rubric, exemplars and an exportable solution. | A learner completes an end-to-end task and sees criterion-level feedback. Completion is labeled as practice. |

#### Sevenforce

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| Activepieces | **Improve** | Flows organize a trigger and actions with testable step data. [Public source](https://www.activepieces.com/docs/flows/building-flows) · **Latest fetch** Readable | Add test-with-sample mode and typed step inputs/outputs to the existing Sevenforce recipe editor. | Test mode displays the mapping, uses fixtures or read-only calls where selected, and stays separate from live execution. |
| Make | **Improve** | Error handling records incomplete runs and retries eligible failures. [Public source](https://help.make.com/automatic-retry-of-incomplete-executions) · **Latest fetch** Readable | Retain failed step details and resume from the last safe checkpoint. Make retry eligibility visible before the run is repeated. | A retry after a transient failure resumes recorded state. Previously completed writes stay idempotent and externally visible actions retain their approval gate. |
| Dify | **Improve** | Knowledge retrieval passes matching content into workflows, with citations in chatflow responses. [Public source](https://docs.dify.ai/en/cloud/use-dify/nodes/knowledge-retrieval) · **Latest fetch** Readable | Show Brain AI’s supporting excerpts, document update date and selected workspace. Let users inspect why a result was retrieved. | A response links to actual retrieved text and shows an explicit empty or low-evidence result. A workspace cannot read another workspace’s sources. |
| Pipedream | **Defer** | Workflow docs describe event history settings, retries and data retention. The provider announces a 31 March 2027 shutdown for Workflows and String. [Public source 1](https://pipedream.com/docs/workflows), [Public source 2](https://pipedream.com/docs/workflows/building-workflows/settings) · **Latest fetch** Readable | Use the redacted run-inspection pattern in Sevenforce. Keep runtime plans independent of the closing product. | A developer can see step outcomes and retention status without exposed credentials. Sevenforce runs work independently of Pipedream Workflows. |

#### AVP E-Mart

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| PriceBefore | **Improve** | India-focused retailer-link price history and tracking. [Public source](https://www.pricebefore.com/help/how-to-check-price-history/) · **Latest fetch** Readable | Add URL-first watchlist input to E-Mart’s observation tool. Let the user pick the exact product variant and enter the store and observed price. | A listed low price links to a dated observation. A URL with no observations shows a usable empty state. |
| idealo | **Improve** | Offer comparison accounts for total price and differences between merchant offers. [Public source](https://www.idealo.co.uk/magazine/faqs) · **Latest fetch** No usable response | Show shipping, fees and basic merchant terms alongside a user-entered item quote. Keep coupons, return terms and stock tied to source and observation date. | A shopper can explain why a lower sticker price ranks lower at checkout. Unconfirmed fees and merchant terms stay unknown. |
| Pangoly | **Pilot** | A parts checklist builds a PC configuration and checks compatibility. [Public source](https://pangoly.com/en/pc-builder) · **Latest fetch** No usable response | Add a narrow E-Mart PC-build comparison on user-entered socket, memory type and manufacturer specifications. | A fixture catches mismatched sockets and memory types. Insufficient data shows “compatibility unknown.” Local merchant quotes come from the user or an authorized source. |

#### Decode Forest Pharmacy

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| Ayushman Bharat PM-JAY | **Link** | An official empanelled-hospital discovery workflow supports PM-JAY referral. [Official docs 1](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2278987&lang=1&reg=3), [Official docs 2](https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2222495&lang=2&reg=48) · **Latest fetch** Readable | Add an official hospital search option to Decode Pharmacy. Explain that eligibility and covered treatment are confirmed through the official route. | Selecting a city changes the directory context. The page shows a clear referral when listing coverage is incomplete and never promises free treatment. |
| eSanjeevani | **Link** | Public teleconsultation is linked from government health services. [Official docs 1](https://www.vmmc-sjh.mohfw.gov.in/online-consultation), [Official docs 2](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2319427&lang=1&reg=3) · **Latest fetch** Readable | Add a non-emergency teleconsultation handoff. Use the official provider to confirm access and hours. | The user can reach the official service without sending symptoms or identity to Sevenseed. Emergency guidance stays separate and source-linked. |
| e-RaktKosh | **Link** | Blood centre stock search filters location and blood details. [Public source](https://www.eraktkosh.mohfw.gov.in/BLDAHIMS/bloodbank/stockAvailability.cnt) · **Latest fetch** Readable | Link from Decode Pharmacy and Trust camp pages. Publish verified camp dates and contacts for local organizers. | Availability remains with the official service and provider. The site shows the date checked for its own camp listings and hides expired events. |
| MedlinePlus | **Improve** | Plain-language explanations describe what test results can mean and how ranges vary. [Public source](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/) · **Latest fetch** Readable | Add plain-language “why this test is done” and “how to read this result” links to the lab decoder. Show the user-entered units and laboratory reference interval. | A lab-specific interval stays visible. Missing and mismatched units produce a clear prompt. Educational text is sourced and reviewed. |

#### Breakdown Factor

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| Bluebeam Revu | **Build** | Drawing measurements are tied to page scale and calibration. [Public source 1](https://support.bluebeam.com/revu/how-to/set-the-page-scale-on-drawing.html), [Public source 2](https://support.bluebeam.com/user-manual/menus/tools/takeoffs-measurements.html) · **Latest fetch** Readable | Calibrate by two points and a known dimension. Save scale and unit per drawing page before sending measured lengths or areas into the BOQ. | A fixture with multiple scaled pages produces expected dimensions. Editing a calibration updates dependent quantities and records the change. |
| Fieldwire | **Improve** | Mobile fieldwork supports offline access for available project content and sync when connectivity returns. [Public source](https://help.fieldwire.com/hc/en-us/articles/202631944-Q-A-Can-I-use-Fieldwire-while-offline) · **Latest fetch** Readable | Save field observations as offline drafts under an isolated project. Display pending, synced and conflict states. | Repeated reconnects create one observation. Stale edits surface a visible conflict. Only authorized project users can view or change records. |
| Mitti by SafetyCulture | **Pilot** | Reusable inspection templates support structured checks and corrective actions. [Public source 1](https://help.mitti.com/000009), [Public source 2](https://help.mitti.com/000082) · **Latest fetch** Readable | Create one original handover checklist for a trained inspector. Convert a flagged item into a draft punch item for follow-up. | Skipped or failed fields stay visible in the export. A checklist completion record identifies the reviewer and allows corrective items to remain open. |
| CompanyCam | **Improve** | Project photos support editing and annotations. [Public source](https://help.companycam.com/en/articles/6828430-editing-and-annotating-photos) · **Latest fetch** Readable | Attach a manually reviewed photo to an observation and retain the private original separately. Use an explicit redacted report export. | A report pairs evidence with date, location and issue. Sensitive or unnecessary metadata is excluded from export. Access stays within that project. |

#### AVP Charitable Trust

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| GlobalGiving | **Improve** | Project updates are subject to periodic reporting. [Public source](https://support.globalgiving.org/hc/en-us/articles/360026470391-When-are-my-project-reports-due) · **Latest fetch** Readable | Add a dated reporting log to existing Trust program pages with spent-to-date, services delivered and verified aggregate outcomes. | Each outcome carries a period, source and reviewer. Public reports omit beneficiary identifiers and distinguish planned from delivered services. |
| iVolunteer | **Improve** | Volunteer opportunity discovery includes listings and role details. [Public source](https://www.ivolunteer.in/search) · **Latest fetch** Readable | Replace simulated volunteer totals and false submission states with real opportunities or clearly labeled local drafts. Show location, time and role requirements. | A volunteer can tell whether a record is a local draft, an outbound application or an acknowledged submission. Filling the form never increments a public count without evidence. |
| NGO Darpan | **Link** | NITI Aayog describes NGO Darpan as infrastructure supporting voluntary organizations and their registry details. [Official docs](https://www.niti.gov.in/divisions/cell/voluntary-action-cell) · **Latest fetch** Readable | Publish Trust registration and audit links and the verified official registry reference when available. | A visitor can trace the published registration identifier and document date to the public issuer. Registry presence and tax eligibility have separate labels. |

#### Rakshak AI

| Site | Decision | Public workflow and evidence | Sevenseed action | Acceptance check |
| --- | --- | --- | --- | --- |
| Sanchar Saathi Chakshu | **Improve** | DoT describes Chakshu for reporting suspected fraud communications. [Official docs](https://www.pib.gov.in/PressReleaseIframePage.aspx?PRID=2223779&lang=2&reg=48) · **Latest fetch** Readable | Add an intent-based router for suspicious messages and calls, actual financial fraud and general complaints. Keep report submission with the receiving authority. | A suspicious contact leads to Chakshu. Financial loss routes immediately to the official cybercrime service. The screen makes no guarantee of a fund freeze, recovery or acknowledgement. |
| National Consumer Helpline | **Link** | Department of Consumer Affairs provides a pre-litigation grievance channel. [Public source](https://consumerhelpline.gov.in/public/index.php/about) · **Latest fetch** Readable | Offer an official handoff for appropriate consumer grievances and an optional local evidence checklist. | A visitor can choose a consumer complaint and get the right official channel. A local draft is clearly labeled and can be deleted. |
| Google Safe Browsing | **Link** | Google documents a public website safety status check and browser warnings. [Public source](https://safebrowsing.google.com/) · **Latest fetch** Readable | Provide a user-initiated external status check for public URLs alongside Rakshak’s defensive heuristic scan. | Heuristic and provider verdicts have separate source and uncertainty labels. No private links, tokens or query parameters are sent by default. |
| CERT-In | **Improve** | Public awareness materials support defensive online safety education. [Public source](https://www.cert-in.org.in/AwarenessBooklets.jsp) · **Latest fetch** Readable | Add a dated prevention checklist and source links in the relevant Rakshak help flows. | Support material remains accessible on mobile and points users to current prevention and reporting guidance. |

---

## Public reference scan and feature decisions

**Reviewed 21 November 2026 · 146 named references across 15 registry groups and 19 additional references**

**Build around four useful journeys first.** AVPU turns user-supplied learning material into practice and a review queue. AVP E-Mart helps a shopper compare sourced product quotes and their actual checkout totals. Breakdown Factor turns plan measurements into a traceable estimate and field punch list. Sevenforce runs repeatable, approved workflows inside an isolated workspace. Fix the old data and verification claims before promoting these journeys.

The [benchmark document](../REFERENCE_SITES.md), its [linked master matrix](../../advance-site/REFERENCE_SITES_MASTER_MATRIX.md), and the [active registry implementation](../../apps/sevenseed/backend/advance_site_router.py#L745) define the scope. The active registry has 127 entries across 15 groups. The earlier 122 count excludes the five Web3 entries. The additional 19 cover references named in the benchmark, linked research, and related first-party implementation sources. The original research remains below as historical context. Use this section for current priorities and code observations.

### What the evidence supports

- Inspected public pages, including homepages, product flows, feature pages and official docs where available. The first pass attempted 240 URLs across the 146 named references. Follow-ups used current destination pages, first-party help centers, docs, repositories or official search-index excerpts. Each reference has one decision and an evidence link or an access note.
- **Public** means the cited page or first-party public description was available. It may describe a feature behind login. **First-party fallback** means the assessment used alternative first-party material such as a help article, repository or indexed document. **Unverified** means the product or relevant current workflow could not be confirmed. Paywalled screens, provider accounts, paid transactions, internal algorithms, service quality and live Sevenseed deployments were outside the verification scope. Equations, thresholds and implementation choices in earlier research are Sevenseed proposals unless supported by first-party technical documentation.
- Scored each idea on user value, fit to the venture’s current task, trustworthy inputs, delivery effort and ongoing cost. **Fix** repairs a misleading journey. **Keep** reuses a suitable existing pattern. **Improve** extends an existing flow. **Build** fills a useful gap. **Pilot** tests a narrow version. **Link** sends the user to the responsible service. **Defer** waits on evidence, rights, capacity or demand. **Skip** has low fit or requires an operating model beyond this product.
- Sevenseed remains free to use. AI and optional provider connections use the visitor’s own credentials, with provider charges disclosed. Core tools should work with user inputs, public records or local calculations. Cross-device sync and background delivery require durable infrastructure because free Render instances use an ephemeral filesystem. For keys used by a provider that prohibits browser exposure, use an appropriate server-side path and keep secrets out of logs, URLs and exports. [Render free service behavior](https://render.com/docs/free), [OpenAI API key guidance](https://help.openai.com/en/articles/5112595-best-practices-for-api-key)

### Corrections that change decisions

| Reference | Verified finding | Product implication |
| --- | --- | --- |
| Learn Anything | The `.xyz` site surfaces topic search and curated resources. `learnanything.com` now advertises school marking against rubrics. LearnAnythingAI describes a YouTube classroom with quizzes, exercises and review. [Topic explorer](https://learn-anything.xyz/), [School marking](https://www.learnanything.com/), [YouTube classroom](https://www.learnanythingai.in/) | Model these as three AVPU journeys. Ship course creation and discovery first. Pilot criterion-based feedback independently. |
| 100 Days | The legacy no-code domain redirects to 100 School’s enterprise programs. The separate `100daysai.com` host did not resolve. [100 School](https://www.100school.com/) | Keep the original AVPU daily challenge and test shorter cohorts with deliverables. The daily calendar and progress model are Sevenseed design choices. |
| UX and growth | Laws of UX is a reference collection. Farnam Street presents a mental models catalog. Marketing Examples offers filterable case studies. Growth In Reverse presents creator-growth analyses. [Laws of UX](https://lawsofux.com/), [Mental Models](https://fs.blog/mental-models/), [Copywriting examples](https://marketingexamples.com/inspiration), [Growth In Reverse](https://growthinreverse.com/) | Use the content structures for learning and founder tools. Sevenseed’s UX experiments, decision worksheet and growth simulator are original proposals. |
| AutoMusk and AutomationOwl | AutoMusk’s public page identifies an AI agency and provides limited product evidence. AutomationOwl advertises lead generation, social, e-commerce and product-photo workflows. [AutoMusk](https://automusk.ai/), [AutomationOwl](https://automationowl.com/) | Ground the engineering workspace benchmark in Devin’s public docs. Pilot one approval-led business recipe from the AutomationOwl themes. |
| Commerce and public services | Xerve shows comparison, rewards and referrals. India Code’s older host points to `indiacode.gov.in`. The Trust’s filing workflow has a government source. [Xerve](https://www.xerve.in/prices), [India Code migration](https://www.indiacode.nic.in/), [Income Tax Department Form 10BD/10BE manual](https://www.incometax.gov.in/iec/foportal/newformpage/forms/form10bd-be/10bd-UM) | Use data provenance and outbound referrals for commerce and official services. Update outdated authority links, and distinguish Trust preparation from submission, recognition and issuance. |

### Fixes and reuse confirmed in the working tree

These are code observations from the current checkout. Existing test files help identify intended behavior. The competitive scan did not rerun the app suites or exercise signed-in provider flows.

| Area | Current evidence | Decision and completion check |
| --- | --- | --- |
| E-Mart price history and records | [Price tracker](../../apps/sevenseed/backend/static/avp-emart/price-tracker.html#L190) already calls `/api/emart/price-watch`. The same page contains scripted named-product “all-time low” and pre-sale verdicts. The [API](../../apps/sevenseed/backend/automusk_router.py#L673) groups on normalized product name and queries the shared table. | **P0.** Replace scripted verdicts with user-observed data. Use stable product/variant and store identifiers. Keep records local or scope access to the owner. Show observation count, first and latest dates, and insufficient-data states. Verify two users cannot see, write or alter one another’s observations. |
| E-Mart barcode | The [barcode page](../../apps/sevenseed/backend/static/avp-emart/barcode-scanner.html#L102) uses sample mappings and embedded price quotes under a real-time label. | **P0.** Remove those quotes and use manual EAN/UPC input plus supported camera reading. Return attributed product identity where an open lookup matches, with manual entry and checkout comparison for quotes. |
| AVPU credentials | The [certificate page](../../apps/sevenseed/backend/static/avpu/certifications.html#L1004) creates random IDs. The [verify page](../../apps/sevenseed/backend/static/avpu/verify.html#L390) uses `computeSha256Like`. The [AVPU homepage](../../apps/sevenseed/backend/static/avpu/index.html#L55) links the existing code lab, search and canonical daily challenge. | **P0.** Relabel existing exports as completion records or issue signed, persisted credentials tied to specific assessments. Test missing ID, tamper detection, restart/redeploy, expiry or revocation, and learner-name privacy. [1EdTech Open Badges](https://www.1edtech.org/standards/open-badges) |
| Comonk salaries | The [salary page](../../apps/sevenseed/backend/static/comonk/salary-insights.html#L804) uses embedded role, city and experience percentiles without an attached source. A real CTC calculation is tracked in the [roadmap](../../.gsd/ROADMAP.md). | **P0.** Make offer comparison and in-hand estimates the default. Accept offer components and disclose assumptions. Publish market ranges only with a documented dataset, date and consent model. |
| Breakdown field observations | The [defect scanner](../../apps/sevenseed/backend/static/breakdown/defect-scanner.html#L1367) lists, creates and resolves observations. The [API](../../apps/sevenseed/backend/automusk_router.py#L749) reads the shared table and resolves by observation ID. | **P0 before using real site records.** Scope list/create/resolve to an authenticated project. Prevent cross-project access and document which actions write shared state. Add ownership, photos or collaboration after isolation. |
| Sevenforce runs and knowledge | The [Brain AI code](../../apps/sevenforce/backend/brain_workspace.py#L183) resolves workspace credentials and also offers a shared public demo fallback. The [manual trigger](../../apps/sevenforce/backend/brain_workspace.py#L677) can invoke a saved recipe. | **P0 for private workloads.** Separate read-only demo content from private write paths and require explicit workspace selection for docs, connectors and runs. Persist run state and secrets appropriately before enabling schedules. |
| Rakshak and Pharmacy | The [password check](../../apps/sevenseed/backend/static/rakshak-ai/password-checker.html#L479), [URL check](../../apps/sevenseed/backend/static/rakshak-ai/url-risk-scanner.html#L467) and [lab decoder](../../apps/sevenseed/backend/static/pharmacy/lab-decoder.html#L225) already call their APIs. | **Keep and verify.** Preserve password-prefix privacy. Label URL risk as heuristic and show unavailable provider results. Add relevant source, edition, unit and scope beside lab information along with clinician review. |
| Research and discovery | The [research API](../../apps/sevenseed/backend/advance_site_router.py#L835) ranks a local source catalog and attempts a Wikipedia lookup. The [shared app script](../../apps/sevenseed/backend/static/app.js#L546) and [advance runtime](../../advance-site/runtime/quantum-enhancer.js#L972) already have palette code. | **P0 for research claims, P1 for discovery.** Label catalog results as such. Require evidence for live search claims. Reconcile the palette implementations and verify one keyboard flow on the served routes and their aliases. |
| Web3 | The [current Web3 engine](../../apps/sevenseed/backend/web3_engine.py#L136) returns an explicit unavailable response for execution. The [legacy advance-site router](../../advance-site/backend/advance_site_router.py#L630) still includes demo responses. | **Keep current read-only tools.** Check the mounted router after generation and deployment. Require real transaction lookup and remove any route exposure that claims confirmed external actions from sample data. |

### Ranked delivery plan

| Order | Product and workflow | Acceptance check and dependency |
| --- | --- | --- |
| P0 | **Shared data, truthful outputs and route parity.** Close the workspace and data-source issues above. Establish one owning source file per tool and verify that generated copies serve its current behavior. | Unknown, sample, user-entered and sourced values are distinguishable. Two isolated users cannot read or mutate one another’s data. A build and redeploy preserve required records. Browser checks cover default, empty, failure and keyboard states. [Sevenseed roadmap](../../.gsd/ROADMAP.md) |
| P1.1 | **AVPU learning loop.** Add transcript-to-course in the existing curriculum tool. After consent to send the transcript to the selected model, generate editable timestamped modules, quizzes and review cards. Feed approved cards into the existing SM-2 queue. Link the search, DAG, code-lab and challenge views to the learner progress store. | Test the same transcript through generation, edit, study, review and export. Verify timestamps link to source segments, repeat imports do not duplicate cards, and progress survives refresh. Existing public course and practice flows work without AI. [LearnAnythingAI](https://www.learnanythingai.in/), [YouTube caption-download permissions](https://developers.google.com/youtube/data/reference/rest/v3/captions/download) |
| P1.2 | **E-Mart quote-to-decision.** Merge discovery, comparison, landed-price calculation and watchlist into one saveable shortlist. Normalize exact variants and units. Make diff-only comparison and optional preference weights visible and editable. | User can compare real or user-entered offers with source and date. Checkout total distinguishes delivery, instant discounts, EMI fees and conditional rewards. Missing specs stay unknown. Tracking works without price feeds and charts show only the covered window. [Smartprix comparison](https://www.smartprix.com/mobiles/compare.php), [Buyhatke](https://buyhatke.com/) |
| P1.3 | **Breakdown plan-to-BOQ.** Import a PDF or image, calibrate against a known dimension, measure line/area/count, assign unit and rate, and export traceable quantities. Extend the scoped punch list with an owner, due date, linked photo and completion history. | A known-scale plan produces expected totals. Every estimate line resolves to a measurement and a rate source with edition and unit. Drafts survive disconnection without duplicate items. [Autodesk takeoff](https://construction.autodesk.com/tools/construction-takeoff-software/), [Procore punch list](https://www.procore.com/project-management/punch-list) |
| P1.4 | **Sevenforce event-to-approved-run.** Add scheduled or signed webhook triggers to saved recipes with a run log, retry policy and approval inbox. Persist checkpoints and require human approval before external actions. | Replaying the same event creates one run. Rejected runs make no external changes. An interrupted run can resume and approval is scoped to the correct workspace. Publish background scheduling only when hosting can meet its reliability requirements. [n8n schedule trigger](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.scheduletrigger/), [LangGraph overview](https://docs.langchain.com/oss/python/langgraph/overview), [Sintra Brain AI](https://sintra.ai/features/brain-ai) |
| P1.5 | **Decode Pharmacy and Rakshak care/reporting handoff.** Add source-dated Kendra and care links, official emergency/reporting paths, and label/recall provenance. Publish verified local health camps and free-care referrals with venue, provider, eligibility and last-confirmed date. Keep personal records and exports under the user’s control. | Official links are reachable on mobile and expose the correct region. Expired events, empty results, source failures and unconfirmed availability have different states. Clinician or responsible reviewer approves high-stakes content before release. [PMBI Kendra finder](https://janaushadhi.gov.in/locate-kendra), [openFDA enforcement](https://open.fda.gov/apis/drug/enforcement/), [India Emergency Response Support System](https://www.mha.gov.in/emergency-response-support-system-erss) |
| P2.1 | **Comonk application improvement.** Combine evidence-backed resume matching, structured mock interviews, a pattern-based practice tracker and offer comparison. | Every suggestion points to original text or rubric evidence. Entered compensation reconciles with its components over time. Users can export or delete their own CV and interview content. [Jobscan](https://www.jobscan.co/resume-scanner), [NeetCode roadmap](https://neetcode.io/roadmap) |
| P2.2 | **Hub and Trust decision workspaces.** Add a founder cap-table scenario and incorporation checklist, then an audited Trust impact page and charity ratio worksheet. | Scenarios expose input assumptions and export per-owner results. Trust figures carry reporting period and source. Filing preparation clearly links to the official review and issuance workflow. [YC SAFE documents](https://www.ycombinator.com/safe#downloads), [Charity Navigator methodology](https://www.charitynavigator.org/about-us/our-methodology/), [Form 10BD/10BE manual](https://www.incometax.gov.in/iec/foportal/newformpage/forms/form10bd-be/10bd-UM) |
| P2.3 | **Cross-venture navigation and accessible UI.** Index canonical tool URLs, surface loading and error states, and offer keyboard focus and motion controls. Prefer reusable forms, comparison tables and source labels. | Keyboard navigation reaches and exits the palette, results preserve focus, and comparisons work on small screens and with reduced motion. [Raycast manual](https://manual.raycast.com/), [WCAG 2.2](https://www.w3.org/TR/WCAG22/) |
| P3 | **Frontier tools and showcases.** Add editable diagram source, clearly attributed BYOK research, and selected CSV/cloud-data pilots where a real workflow exists. | A user can edit, export and reproduce a result from known inputs. Assess uptake before investing in additional live feeds, proprietary data, 3D effects, trading, wallets or a community marketplace. [Eraser diagram syntax](https://docs.eraser.io/architecture-diagram-syntax), [Exa search API](https://exa.ai/docs/reference/search), [Climate TRACE data](https://climatetrace.org/data) |

### Site-by-site decisions and evidence

Evidence coverage was **119 public**, **23 first-party fallbacks**, and **4 unverified**. The unverified rows record whether the domain or the relevant claimed workflow was unavailable.

#### Sevenseed Hub

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| ycombinator.com | **Improve** | Publishes post-money SAFE documents and model terms. | Extend `market-sizing` with editable multi-SAFE, option-pool and priced-round scenarios. Show each assumption and before/after ownership. | Public · [Source](https://www.ycombinator.com/safe#downloads) · **Latest fetch** Readable |
| carta.com | **Build** | Equity management centers on cap tables and ownership changes. | Reuse the same cap-table model for founders, options, SAFEs and exits. Export ownership and proceeds as CSV. | Public · [Source](https://carta.com/sg/en/) · **Latest fetch** Readable |
| angellist.com | **Defer** | Private-market infrastructure for funds, syndicates and investment vehicles. | Keep `syndicate-ruv` as an illustrative distribution calculator on user inputs. Fund administration and investing require a regulated operating model. | Public · [Source](https://www.angellist.com/) · **Latest fetch** Readable |
| crunchbase.com | **Skip** | Company, funding and investor intelligence uses proprietary data. | Keep market-sizing inputs and a source-linked founder worksheet. Company and funding search needs a data agreement. | Public · [Source](https://www.crunchbase.com/) · **Latest fetch** Readable |
| producthunt.com | **Defer** | Products launch on a discovery board with community feedback and launch points. | Offer a launch checklist and an exportable launch brief. A public voting feed needs real makers and moderation. | First-party fallback · [Source](https://help.producthunt.com/en/articles/10275873-what-are-points) · **Latest fetch** Readable |
| pitchbook.com | **Skip** | Private-company, transaction and comparable data is a commercial product. | Allow founder-provided comps with dates and sources. A cross-company benchmark product needs licensed data. | First-party fallback · [Source](https://pitchbook.com/data) · **Latest fetch** No usable response |
| stripe.com/atlas | **Improve** | Guided Delaware formation with legal documents and filing services. | Turn the existing incorporation route into a jurisdiction selector and checklist with authority links. Lead with the India workflow and keep filing with the official service. | Public · [Source](https://stripe.com/in/atlas) · **Latest fetch** Readable |
| openrouter.ai | **Keep** | A single API exposes multiple models through provider routing. | Reuse the six-provider BYOK gateway. Show selected provider, connection status, model and request failure. Provider charges are disclosed separately. | Public · [Source](https://openrouter.ai/docs/quickstart) · **Latest fetch** Readable |
| pulley.com | **Build** | Cap-table and equity workflows support scenario modelling for founders. | Make option grants, dilution and payout scenarios variants of the same hub model. Add a validation case for a top-up before a priced round. | Public · [Source](https://pulley.com/) · **Latest fetch** Readable |
| clerky.com | **Improve** | Guided legal paperwork follows incorporation and post-formation milestones. | Use milestone status, responsibility and deadlines in the incorporation planner. Keep official forms and professional review external. | Public · [Source](https://www.clerky.com/) · **Latest fetch** Readable |

#### AVPU

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| learn-anything.xyz | **Improve** | Topic search and exploration surfaces curated connected learning resources. | Connect `topic-search` to selected nodes in `learn-dag`. Give each node prerequisite reasons, source links and a keyboard-accessible list view. | Public · [Source](https://learn-anything.xyz/) · **Latest fetch** Readable |
| learnanything.com | **Pilot** | The current public product markets marking against exam-board rubrics, criterion-level feedback and teacher dashboards. | Add a personal rubric preview to AVPU projects. Show submission evidence per criterion and let the learner or instructor override AI feedback. Consider roster features after educator demand. | Public · [Source](https://www.learnanything.com/) · **Latest fetch** Readable |
| learnanythingai.in | **Build** | Turns YouTube material into modules, quizzes, coding exercises and spaced review. The public page advertises an in-player tutor. | Add Video to Course to `curriculum-synthesizer`. Accept a link plus a user-supplied transcript, cite its timestamps, let learners edit modules and feed approved cards into the existing review queue. | Public · [Source](https://www.learnanythingai.in/) · **Latest fetch** Readable |
| obsidian.md | **Build** | Linked Markdown notes and backlinks connect related information. | Attach personal notes to AVPU lesson IDs, resolve `[[links]]` and export Markdown. Extend the same notes model across courses if it gets used. | Public · [Source](https://obsidian.md/) · **Latest fetch** Readable |
| freecodecamp.org | **Improve** | The open curriculum combines hands-on editor challenges, checks and project certifications. | Add visible per-test results and a focused next exercise to `code-lab`. Ground any credential in issuer records tied to completed assessments. | First-party fallback · [Source](https://github.com/freeCodeCamp/freeCodeCamp) · **Latest fetch** Readable |
| duolingo.com | **Improve** | Daily streaks and flexible streak recovery support frequent short practice. | Connect short drills, review sessions and progress events. Use local-day completion and optional reminders. Keep practice available after errors. | Public · [Source](https://blog.duolingo.com/how-duolingo-streak-builds-habit/) · **Latest fetch** Metadata only |
| 100daysofnocode.com | **Improve** | The legacy address redirects to 100 School, which now markets shorter enterprise cohorts and measures changes after training. | Keep AVPU’s personal challenge calendar and add smaller cohorts with baseline, deliverable and reflection. The 100-day grid is a Sevenseed design choice. | Public · [Source](https://www.100school.com/) · **Latest fetch** Readable |
| 100daysai.com | **Defer** | The listed domain did not resolve during the scan. Current product features could not be confirmed. | Keep the original AVPU challenge format. Revisit a dedicated AI challenge benchmark if a first-party source is identified. | Unverified · **Latest fetch** No usable response |
| lawsofux.com | **Keep** | The public reference explains individual UX principles with examples and related material. | Make the existing AVPU UX exercises cite the matching principle, show instructions and work by keyboard. Use familiar page navigation across ventures. | Public · [Source](https://lawsofux.com/) · **Latest fetch** Readable |
| fs.blog/mental-models | **Improve** | A curated catalog groups models for structured decision-making across disciplines. | Give AVPU and the hub a reusable decision worksheet with assumptions, alternatives, consequences and an exportable memo. | Public · [Source](https://fs.blog/mental-models/) · **Latest fetch** Readable |
| marketingexamples.com | **Improve** | Short, category-filtered marketing teardowns and copywriting examples are browsable. | Use original annotated before/after examples in Comonk’s resume editor and Sevenforce copy drafts. User-supplied proof is required for any numeric claim. | Public · [Source](https://marketingexamples.com/inspiration) · **Latest fetch** Readable |
| growthinreverse.com | **Improve** | Newsletter archive presents creator growth case studies and strategies. | Add a hub experiment journal with hypothesis, baseline, channel, result and follow-up. Feed optional calculators with the founder’s numbers. | Public · [Source](https://growthinreverse.com/) · **Latest fetch** Readable |
| roadmap.sh | **Improve** | Role and skill roadmaps organize sequenced topics and resources. | Link recommended next steps in AVPU to evidence from completed lessons and reviews. Display unmet prerequisites and let learners override the suggested sequence. | Public · [Source](https://roadmap.sh/ai-engineer) · **Latest fetch** Readable |
| brilliant.org | **Pilot** | Interactive visual instruction teaches in small problem-solving steps. | Test one original, worked AI or data concept with input controls, a hint and a check before investing in a large content catalog. | Public · [Source](https://brilliant.org/) · **Latest fetch** Readable |
| ankiweb.net | **Build** | Official Anki documentation explains delimited-text imports, field mapping and duplicate handling. | Add AVPU CSV import/export with column preview, duplicate handling and explicit due-date defaults. Treat deck-file support as a separate feature. | Public · [Source](https://docs.ankiweb.net/manual/importing/text-files) · **Latest fetch** Readable |
| exercism.org | **Improve** | Language tracks organize coding exercises and offer mentorship. | Sequence beginner and practice exercises in AVPU. Explain failed checks and let learners retry. Human mentoring requires available reviewers. | Public · [Source](https://exercism.org/tracks/python/exercises) · **Latest fetch** Readable |
| khanacademy.org | **Improve** | Course and unit mastery summarize proficiency across skills. | Use AVPU’s actual quiz and review events to show mastery by concept. Expose the attempts and dates behind the estimate. | Public · [Source](https://support.khanacademy.org/hc/en-us/articles/115002552631-What-are-Course-and-Unit-Mastery) · **Latest fetch** Readable |

#### AVP E-Mart

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| smartprix.com | **Improve** | Mobile comparison exposes structured side-by-side specs and popular comparisons. | Compare two or three exact variants from user-entered or permitted data. Standardize units, highlight differences and show source, date and missing fields. | Public · [Source](https://www.smartprix.com/mobiles/compare.php) · **Latest fetch** Readable |
| google.com/shopping?udm=28 | **Keep** | Shopping browse surfaces cross-merchant discovery and product comparison. | Link out to the original search with the query preserved. Carry a shopping shortlist into E-Mart’s own comparison and record source links. | Public · [Source](https://www.google.com/shopping?udm=28) · **Latest fetch** Readable |
| buyhatke.com | **Improve** | Shows price history, alerts and comparison. The extension also markets assistance with coupons. | Use saved observations, a target price and visible coverage in E-Mart. Keep current payable price separate from conditional later rewards. | Public · [Source](https://buyhatke.com/) · **Latest fetch** Readable |
| xerve.in/prices | **Improve** | Public comparison page combines product discovery, price drops, coupons, wishlists and affiliate rewards. | Reuse the shortlist and price-breakdown patterns. Quote user-entered bank or coupon terms and show conditions. Rewards and cash-outs require partner operations. | Public · [Source](https://www.xerve.in/prices) · **Latest fetch** No usable response |
| camelcamelcamel.com | **Improve** | Official feature pages describe Amazon price history, price watches and alerts. | Let users distinguish chart data by retailer and variant. Support local target checks and clearly label the period actually covered. | First-party fallback · [Source](https://izer.camelcamelcamel.com/features) · **Latest fetch** No usable response |
| pricehistoryapp.com | **Improve** | Public tracker accepts product links and surfaces historical prices and drops. | Use the product URL as a source reference, show first and latest observed dates, and keep a single observation history per variant and store. | Public · [Source](https://pricehistoryapp.com/) · **Latest fetch** Readable |
| cashkaro.com | **Keep** | An affiliate flow tracks cashback from merchant referrals. | Keep the landed-price calculation on user-entered terms. Show instant discount, eligible cashback and confirmed cashback as different states. | Public · [Source](https://cashkaro.com/how-it-works) · **Latest fetch** Readable |
| blinkit.com | **Link** | The official FAQ describes location-dependent quick-commerce service. | Provide an outbound grocery search with a manual basket comparison. Stock, delivery estimates and fees belong to the retailer. | First-party fallback · [Source](https://blinkit.com/faq) · **Latest fetch** Readable |
| zepto.com | **Link** | The delivery terms describe serviceability and conditions for local fulfillment. | Offer an outbound store link and let shoppers enter the final basket quote alongside other stores. | First-party fallback · [Source](https://www.zepto.com/s/terms-of-service) · **Latest fetch** Shell only |
| myokb.in | **Defer** | The listed domain did not resolve. No first-party product evidence was found. | Leave it out of E-Mart planning until the reference can be identified. | Unverified · **Latest fetch** No usable response |
| desidime.com | **Defer** | The public deals feed organizes offers by activity and discussion. | Save deal links and let one user annotate verification dates. Community scoring can follow real participation and moderation. | First-party fallback · [Source](https://www.desidime.com/discussed) · **Latest fetch** No usable response |

#### Decode Forest Pharmacy

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| 1mg.com | **Improve** | Public pharmacy and lab flows support search by test, package and health concern. | In Decode Pharmacy, link plain-language test and medicine explainers to their sources. Connect navigation to the existing lab decoder and verified service directories. | Public · [Source](https://www.1mg.com/labs) · **Latest fetch** Readable |
| pharmeasy.in | **Improve** | Public site offers medicine ordering and health test discovery. | Keep user-entered medication reminders with local calendar export and refill dates. Use official service links for care and availability. | Public · [Source](https://pharmeasy.in/online-medicine-order) · **Latest fetch** Readable |
| medscape.com | **Improve** | The public professional drug interaction checker accepts drug combinations. | Show drug-label interaction excerpts and their dates for both selected medicines when available. Preserve `UNKNOWN` when coverage is incomplete. | Public · [Source](https://reference.medscape.com/drug-interactionchecker) · **Latest fetch** Readable |
| drugbank.com | **Defer** | Official materials describe a commercial clinical API and drug-interaction data modules. | Prioritize public label data. Consider a dedicated licensed source only if there is a supported agreement and an editorial workflow. | First-party fallback · [Source](https://pages.drugbank.com/hubfs/Marketing%20Assets/DrugBank%20Clinical%20API%20Overview.pdf) · **Latest fetch** Readable |
| janaushadhi.gov.in | **Improve** | PMBI publishes a product and MRP list and a Kendra search by location. | Show PMBJP pack size, price source and date. Add a nearby Kendra link. State that present stock is confirmed by the provider. | Public · [Source 1](https://janaushadhi.gov.in/sitemap), [Source 2](https://janaushadhi.gov.in/locate-kendra) · **Latest fetch** Metadata only |
| mdcalc.com | **Improve** | Clinical calculators pair structured inputs and results with method context. | Add units, inclusion criteria, version, source and boundaries to existing supported calculators. Release patient-facing tools only after clinical review. | Public · [Source](https://www.mdcalc.com/) · **Latest fetch** Readable |
| webmd.com | **Improve** | Symptom discovery guides users through structured input and a body map. | Prioritize clinician-reviewed urgency and escalation links, symptom education and a clear care-directory handoff. | Public · [Source](https://symptoms.webmd.com/) · **Latest fetch** Readable |
| drugs.com | **Link** | Its public description identifies an interaction checker for medicines and supplements. | Provide an outbound reference and contextual openFDA label links in Decode Pharmacy. Label limitations of available interaction coverage. | First-party fallback · [Source](https://www.drugs.com/drug_interactions.html) · **Latest fetch** No usable response |
| ncbi.nlm.nih.gov/books/NBK501922 (LactMed) | **Link** | NLM documents a referenced database about drugs and lactation. | Link the specific LactMed record with date and scope and surface pharmacist or clinician review. Relative infant dose alone cannot settle medication suitability. | First-party fallback · [Source](https://www.nlm.nih.gov/pubs/techbull/nd19/nd19_lactmed.html) · **Latest fetch** Readable |
| open.fda.gov | **Build** | FDA publishes separate labeling and enforcement APIs. | Show US scope, label date, matching drug or pack and recall status. Separate no matching record from API failure and from a confirmed recall. | Public · [Source 1](https://open.fda.gov/apis/drug/label/), [Source 2](https://open.fda.gov/apis/drug/enforcement/) · **Latest fetch** Readable |
| clinicaltrials.gov | **Defer** | The registry exposes study records and structured downloads. | Add relevant official registry links if users request them. Trial matching would need eligibility verification and appropriate geography. | First-party fallback · [Source](https://clinicaltrials.gov/data-api/how-download-study-records) · **Latest fetch** Readable |

#### Breakdown Factor

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| skyciv.com | **Improve** | The beam calculator exposes support, load and diagram inputs and outputs. | Keep Breakdown’s beam tool for preliminary checks and show units, assumed supports, load cases and documented limits. Validate against known examples. | Public · [Source](https://skyciv.com/free-beam-calculator/) · **Latest fetch** Readable |
| autodesk.com/takeoff | **Build** | First-party documentation describes drawing-based quantity takeoff with 2D and model workflows. | Start with a browser PDF/image upload, known-dimension calibration, lengths, areas and counts. Map measured totals to BOQ lines and export the trace. | First-party fallback · [Source](https://construction.autodesk.com/tools/construction-takeoff-software/) · **Latest fetch** Readable |
| procore.com | **Improve** | Punch-list software organizes field issues, assignees and completion status. | Extend the existing observations workflow with photo, location, owner, due date, status history and CSV export. Add offline draft and reconnect handling. | Public · [Source](https://www.procore.com/project-management/punch-list) · **Latest fetch** Readable |
| openspace.ai | **Improve** | Visual capture organizes jobsite documentation by location and time. | Start with manual plan pins and paired progress photos. Link each photo to a punch item. Dedicated 360 capture would require a separate field pilot. | Public · [Source](https://www.openspace.ai/) · **Latest fetch** Readable |
| hilti.com | **Improve** | PROFIS documents model-driven anchor calculations with engineering assumptions. | Expose material, geometry and boundary assumptions in Breakdown’s preliminary calculator. Require responsible engineer sign-off for field use. | First-party fallback · [Source](https://help.profisengineering.hilti.com/hc/en-us/articles/45117482044561-About-PROFIS-Engineering) · **Latest fetch** Readable |
| rsmeans.com | **Skip** | Publishes subscription cost data and estimating services. | Use edition-tagged public rates and project-specific overrides. A commercial rate book requires a licence. | Public · [Source](https://www.rsmeans.com/products/online) · **Latest fetch** Readable |
| cpwd.gov.in (DSR) | **Improve** | CPWD publishes edition-specific schedules and correction slips. | Record edition, code, unit, geography and revision on every BOQ rate. Keep override value and original reference visible in exports. | First-party fallback · [Source](https://www.cpwd.gov.in/WriteReadData/dar/62530.pdf) · **Latest fetch** Readable |
| happho.com | **Improve** | The first-party cost calculator collects construction inputs for an estimate. | Add a house-budget preset that totals user-entered or edition-tagged rates. Persist per-item assumptions through BOQ export. | First-party fallback · [Source](https://happho.com/construction-cost-calculator/) · **Latest fetch** Readable |

#### AVP Charitable Trust

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| giveindia.org | **Improve** | GiveIndia publishes program, annual report and governance information. | Publish Trust program pages with targets, dates, annual reports and documented outcomes. Keep beneficiary identities confidential. | Public · [Source](https://giveindia.org/) · **Latest fetch** Readable |
| charitynavigator.org | **Build** | Public methodology explains charity assessment dimensions. | Build a self-service ratios worksheet backed by audited statements. Show period, denominator and source with each ratio. | Public · [Source](https://www.charitynavigator.org/about-us/our-methodology/) · **Latest fetch** Readable |
| gitcoin.co | **Defer** | Public campaign pages group grants and community funding rounds. | Keep a transparent grant-plan worksheet. On-chain matching is low priority for current Trust services. | Public · [Source](https://gitcoin.co/) · **Latest fetch** Readable |
| ketto.org | **Improve** | Public offering centers on cause-based crowdfunding campaigns. | Use campaign updates and verified milestone evidence in Trust program pages. Make disbursement status attributable to uploaded records. | Public · [Source](https://www.ketto.org/) · **Latest fetch** Metadata only |
| milaap.org | **Improve** | Fundraiser pages organize cause narratives, updates and donation support. | Provide a consented update timeline and redacted supporting documents for Trust programs. Use a controlled publishing workflow. | Public · [Source](https://milaap.org/) · **Latest fetch** Readable |
| candid.org | **Improve** | Users research nonprofit profiles, grantmakers and funding data. | Build a first-party Trust profile with public registration, finance and impact links. External nonprofit datasets require applicable access. | Public · [Source](https://candid.org/) · **Latest fetch** Readable |
| gofundme.com | **Defer** | Public workflow covers campaign setup, publishing and payouts. | Retain campaign planning and updates. Taking payments or disbursing funds requires the Trust’s operational setup and verification. | Public · [Source](https://www.gofundme.com/c/how-it-works) · **Latest fetch** Readable |
| givewell.org | **Improve** | Publishes evaluation criteria and cost-effectiveness reasoning. | Show how cost per service or outcome is calculated from actual spending and counts. Mark estimated inputs and the reporting period. | First-party fallback · [Source](https://www.givewell.org/how-we-work/criteria) · **Latest fetch** Shell only |

#### Rakshak AI

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| citizen.com | **Skip** | Offers incident notifications and user video, supported by its own operational network. | Keep user-initiated emergency information and trusted agency links. A local incident feed needs official coverage and continuous operations. | Public · [Source](https://citizen.com/) · **Latest fetch** Readable |
| missingkids.org | **Link** | NCMEC publishes a missing-child response checklist and official reporting instructions for its service area. | Use the workflow as a reference for a jurisdiction-aware reporting checklist and official Indian referral. Avoid collecting a public database of children. | Public · [Source](https://www.missingkids.org/gethelpnow/isyourchildmissing) · **Latest fetch** Readable |
| indiacode.nic.in | **Improve** | The legacy India Code site points to a new domain with official acts. | Resolve each Rakshak legal citation to the current official act or section, label jurisdiction and status, and record source date. | Public · [Source](https://indiacode.gov.in/server/api/core/bitstreams/8007a80e-259b-429d-9ca4-1a2f474b5000/content) · **Latest fetch** Readable |
| haveibeenpwned.com | **Keep** | Pwned Passwords documents a hash-prefix range API; email breach lookup is separate. | Keep the wired password check. Verify that network errors and no matches show distinct states and that the password itself stays in the browser. | Public · [Source](https://haveibeenpwned.com/API/v3#PwnedPasswords) · **Latest fetch** Readable |
| virustotal.com | **Pilot** | The API exposes URL reputation reports under provider access terms. | If permitted, offer an opt-in report for URLs the visitor chooses. Clearly show which information travels to the provider and distinguish reputation from the current local checks. | Public · [Source](https://docs.virustotal.com/reference/url-info) · **Latest fetch** Readable |
| ecourts.gov.in | **Link** | Official eCourts services expose case status and court information. | Explain how to locate the correct court and proceed to the official form. Case completion remains on the portal. | Public · [Source](https://services.ecourts.gov.in/ecourtindia_v6/) · **Latest fetch** Readable |
| indiankanoon.org | **Improve** | Searchable judgments and cited cases provide case-law discovery. | Offer dated, attributed references with an official court link where possible. Display jurisdiction and distinguish primary statute from case commentary. | Public · [Source](https://indiankanoon.org/) · **Latest fetch** Readable |
| cybercrime.gov.in | **Keep** | India’s official portal and helpline handle online crime and financial fraud reports. | Keep a prominent verified reporting handoff and local evidence checklist. Indicate that portal submission occurs on the official service. | First-party fallback · [Source](https://cybercrime.gov.in/webform/Crime_NodalGrivanceList.aspx) · **Latest fetch** Shell only |

#### Comonk AI

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| levels.fyi | **Fix** | Offer evaluation and total compensation separate base, equity and bonus. Salary benchmarks come from its own dataset. | Replace unsourced percentiles with entered offers. Show vesting, one-off vs recurring compensation, currency and assumptions, then compare side by side. | First-party fallback · [Source](https://www.levels.fyi/calculator/) · **Latest fetch** No usable response |
| jobscan.co | **Improve** | Resume matching compares a CV and a job description and highlights possible gaps. | Keep matching local or explicit BYOK. Link each finding to the exact CV and job text and return evidence-backed edits for human acceptance. | Public · [Source](https://www.jobscan.co/resume-scanner) · **Latest fetch** Readable |
| tryexponent.com | **Improve** | Interview prep organizes realistic questions, levels and practice types. | Add structured question sets and visible behavioral, system-design and implementation rubrics to Comonk’s interview arena. | Public · [Source](https://www.aced.io/practice) · **Latest fetch** Readable |
| neetcode.io | **Build** | Coding roadmap groups problems by reusable patterns with a suggested order. | Give Comonk a pattern tracker with original notes, outbound links, status and next review. Reuse AVPU progress primitives where appropriate. | Public · [Source](https://neetcode.io/roadmap) · **Latest fetch** Metadata only |
| teamblind.com | **Skip** | Anonymous community conversation and compensation depend on a real user network. | Keep individual offer comparison and let users collect their own decision evidence. Employer sentiment and reviews need genuine, moderated submissions. | Public · [Source](https://www.teamblind.com/) · **Latest fetch** Readable |
| pramp.com | **Defer** | Its public page directs new peer practice sessions to Aced Practice. | Offer a reusable peer rubric and practice checklist. Live matching requires participation density, consent and moderation. | Public · [Source](https://www.pramp.com/) · **Latest fetch** Readable |
| ambitionbox.com | **Skip** | Employer reviews and salaries depend on its user-contributed data. | Provide a cited employer research checklist and outbound links. Keep employer ratings out of Comonk until a suitable dataset exists. | Public · [Source](https://www.ambitionbox.com/) · **Latest fetch** Readable |
| interviewing.io | **Improve** | Offers anonymous mock interviews and structured feedback from human or AI practice. | Use an evidenced rubric with examples from the attempt and a retake plan. Offer private transcript export and deletion. | Public · [Source](https://interviewing.io/) · **Latest fetch** Readable |

#### Sevenforce

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| devin.ai | **Keep** | The first-party docs describe task execution and review artifacts for a software engineering agent. | Keep Sevenforce’s scoped spec, plan and verification workspace. Add an audit trail and user approval before external writes. Limit the tool to authorized software development. | Public · [Source](https://docs.devin.ai/get-started/devin-intro) · **Latest fetch** Readable |
| crewai.com | **Improve** | Its docs describe Flow steps, routing and shared state for orchestrated work. | Improve saved Sevenforce recipes with typed step IO, explicit route conditions, per-step results and retry previews. | Public · [Source](https://docs.crewai.com/v1.15.44/en/concepts/flows) · **Latest fetch** Readable |
| n8n.io | **Build** | Supports schedule triggers and integrations for workflows. | Add signed webhooks and schedules for saved recipes after workspace isolation and durable run records. Support timezone, retries and duplicate-event protection. | Public · [Source](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.scheduletrigger) · **Latest fetch** Readable |
| langchain.com/langgraph | **Improve** | Docs emphasize stateful orchestration, persistence and human review. | Add durable checkpoints and resume to existing Sevenforce chains. Preserve rejected and failed runs for review and require explicit approval for side effects. | Public · [Source](https://docs.langchain.com/oss/python/langgraph/overview) · **Latest fetch** Readable |
| vapi.ai | **Defer** | Documents browser and phone voice agents with provider integrations. | Keep browser voice interaction and measure actual round-trip latency. Telephony requires opt-in, credentials, budget and operating controls. | Public · [Source 1](https://docs.vapi.ai/quickstart/web), [Source 2](https://docs.vapi.ai/quickstart/phone) · **Latest fetch** Readable |
| huggingface.co | **Improve** | The Hub documents model cards, licenses and metadata. | Show model source, provider, limits and licence in the BYOK or vision configuration. A sizing calculator should use the configured model’s real inputs. | Public · [Source](https://huggingface.co/docs/hub/model-cards) · **Latest fetch** Readable |
| zapier.com | **Build** | Webhook actions and integration events are composed into workflows. | Use the same Sevenforce trigger and run-history pipeline as schedules. Add a preview of mapping and a clear event receipt. | Public · [Source](https://zapier.com/apps/webhook/integrations) · **Latest fetch** Readable |
| RelevanceAI | **Improve** | Public docs describe agent and tool builders for multi-step workflows. | Add an approval inbox, per-run input/output evidence, and a reviewer outcome field. Populate metrics from run events. | Public · [Source](https://relevanceai.com/docs/get-started/introduction) · **Latest fetch** Readable |
| richautomate.in | **Improve** | Public features include WhatsApp shared inbox, approved templates, consent, scheduling and a BYOK bot. | Harden the existing WhatsApp workspace around consent history, opt-outs, delivery receipts and signed event retries. Require preview and approval for outbound campaigns. | First-party fallback · [Source](https://richautomate.in/features) · **Latest fetch** No usable response |

#### Frontier AI studios

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| perplexity.ai | **Fix** | Official API docs expose search and evidence-backed answers. | Make the research studio search with a configured provider, fetch or expose supporting passages, and show source URL and date per claim. Return a manual research mode if search is unavailable. | Public · [Source](https://docs.perplexity.ai/docs/getting-started/overview) · **Latest fetch** Readable |
| exa.ai | **Pilot** | Search API supports semantic retrieval and result content. | Try it as one optional BYOK search adapter behind per-claim citations. Expose empty results and retrieval limits. Cross-provider behavior stays consistent. | Public · [Source](https://exa.ai/docs/reference/search) · **Latest fetch** Readable |
| v0.dev | **Improve** | Public product and docs describe generating editable web-app code from prompts. | Keep the UI studio as an original component and code editor. Add export, an isolated preview and a visible file diff. | Public · [Source](https://v0.app/docs) · **Latest fetch** Readable |
| bolt.new | **Improve** | Prompt-based app building offers an editable workspace and a preview. | Let a visitor export the generated files and rerun previews in isolation. Start with static frontends and clear dependency errors. | Public · [Source](https://bolt.new/) · **Latest fetch** Readable |
| lovable.dev | **Improve** | Official documentation covers prompt-to-app workflows and source integrations. | Add export and optional explicit source handoff to the UI studio. Keep publishing a separately approved action. | Public · [Source](https://docs.lovable.dev/introduction/welcome) · **Latest fetch** Readable |
| excalidraw.com | **Improve** | The whiteboard supports visual diagramming and portable share/export patterns. | Use an opt-in compatible canvas if the licence and bundle budget fit. Prioritize keyboard-accessible editing, local save and JSON/SVG export. | First-party fallback · [Source](https://github.com/excalidraw/excalidraw) · **Latest fetch** Readable |
| eraser.io | **Build** | Architecture diagrams have a text syntax with groups, nodes and relationships. | Add editable, validated diagram-as-code and a safe renderer to the architecture studio. Export source and diagram together. | Public · [Source](https://docs.eraser.io/architecture-diagram-syntax) · **Latest fetch** Readable |
| linear.app | **Improve** | Issue cycles group scoped work and summarize delivery. | Make the sprint forecast consume uploaded or manually entered cycle history. Show scope changes and expose assumptions beside the range. | Public · [Source](https://linear.app/docs/use-cycles) · **Latest fetch** Readable |
| raycast.com | **Improve** | A keyboard-first search surface dispatches commands and actions. | Reuse the existing runtime palette where possible. Index canonical links, add aliases and let users search and escape fully by keyboard. | Public · [Source](https://manual.raycast.com/) · **Latest fetch** Readable |

#### Quant and finance

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| tradingview.com | **Pilot** | Offers charting, and its Lightweight Charts library accepts supplied data. | Use CSV uploads with explicit timestamps and labels for analytical charts. Keep live quotes and trading outside current scope. | Public · [Source](https://www.tradingview.com/lightweight-charts/) · **Latest fetch** Readable |
| openbb.co | **Defer** | A financial workspace and connectors assemble multiple data sources. | Use its source metadata pattern for uploaded data. Market connectors depend on source terms, credentials and data rights. | Public · [Source](https://docs.openbb.co/) · **Latest fetch** Readable |
| koyfin.com | **Skip** | Commercial financial research presents broad market datasets and dashboards. | Keep user-imported charts and calculations. Market data terminals require suitable licences and ongoing data operations. | Public · [Source](https://www.koyfin.com/) · **Latest fetch** Readable |
| streak.tech (Zerodha) | **Defer** | The first-party public page identifies a systematic trading platform and is sparse in the public fetch. | A later educational CSV backtest can show assumptions, costs and missing data. Prioritize the core ventures. | Public · [Source](https://www.streak.tech/) · **Latest fetch** Metadata only |

#### Climate and agriculture

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| electricitymaps.com | **Pilot** | Electricity data APIs expose grid carbon intensity and related signals. | Allow an explicit regional factor supplied by the user or an authorized BYOK connector. Store units, region, factor type, source and timestamp. | Public · [Source](https://www.electricitymaps.com/) · **Latest fetch** Readable |
| climatetrace.org | **Pilot** | Publishes downloadable emissions data and documents a public API access path. | Let users load a dated, attributed public dataset for context. Keep facility estimates separate from an organization’s own inventory. | Public · [Source](https://climatetrace.org/data) · **Latest fetch** Readable |
| cropin.com | **Defer** | The enterprise platform combines farm data, models, apps and advisory. | Keep focused irrigation and farm planning worksheets. Defer farm management without operators and data partners. | Public · [Source](https://www.cropin.com/products/) · **Latest fetch** Readable |
| fao.org (Penman-Monteith) | **Keep** | FAO-56 documents reference evapotranspiration and crop water practices. | Cite the method and show weather inputs, units and worked examples. Keep parameters visible and validate the existing implementation. | Public · [Source](https://www.fao.org/4/x0490e/x0490e00.htm) · **Latest fetch** Readable |

#### Property and real estate

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| zillow.com | **Skip** | Zestimate uses property and market information to estimate home values. | Keep transparent entered-property scenarios. Automated values require dependable regional comps and authorization. | Public · [Source](https://www.zillow.com/zestimate/) · **Latest fetch** Readable |
| matterport.com | **Defer** | 3D digital twins support property and site documentation. | Use a simple photo timeline first. Revisit immersive tours only if a capture workflow and audience justify it. | Public · [Source](https://matterport.com/) · **Latest fetch** Readable |
| 99acres.com | **Defer** | Direct site access was restricted. Indexed first-party city reports establish its real-estate scope; listing workflows were unavailable. | Offer user-entered local comps and relevant outbound searches. Defer a listing feed pending a verified data arrangement. | First-party fallback · [Source](https://imagecdn.99acres.com/microsite/wp-content/blogs.dir/6161/files/2018/10/bangalore.pdf) · **Latest fetch** Readable |
| airdna.co | **Skip** | Provides proprietary short-term rental occupancy, pricing and market analytics. | Use entered occupancy and nightly rates in a scenario calculator. Keep assumptions explicit and avoid market claims without data. | Public · [Source](https://www.airdna.co/vacation-rental-data) · **Latest fetch** Readable |

#### UI, animation and 3D

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| 21st.dev | **Improve** | Browseable library of components, templates and themes. | Use interaction patterns for a small shared set of original components. Evaluate accessible states and dependencies before reuse. | Public · [Source](https://21st.dev/) · **Latest fetch** Readable |
| unicorn.studio | **Defer** | The public product offers visual effects and web animation design. | Keep optional motion on editorial or launch pages. Use a static fallback and reduced-motion support on low-resource devices. | Public · [Source](https://www.unicorn.studio/) · **Latest fetch** Metadata only |
| motionsites.ai | **Defer** | Browseable inspiration library publishes prompts and designs for different page types. | Use as editorial inspiration only. Put time into tool navigation and feedback before additional motion. | Public · [Source](https://motionsites.ai/) · **Latest fetch** Readable |
| uiverse.io | **Improve** | Community library provides UI elements in several formats. | Use it to benchmark toggles, loaders and form states. Verify licences per asset and implement accessible controls across ventures. | Public · [Source](https://uiverse.io/elements) · **Latest fetch** Readable |
| ui.aceternity.com | **Improve** | React/Tailwind component library includes motion and presentation components. | Adapt restrained feedback and highlight states into original shared components. Make hover effects optional on touch and reduced-motion settings. | Public · [Source](https://ui.aceternity.com/components) · **Latest fetch** Readable |
| spline.com | **Defer** | Browser-based real-time 3D design supports interactive scenes. | Keep 3D optional in the dedicated studio and load it only after an explicit action on tool pages. Provide an ordinary fallback. | Public · [Source](https://spline.design/) · **Latest fetch** Readable |
| lusion.co | **Defer** | Portfolio showcases interactive 3D and motion storytelling. | Use it as an optional launch-page reference. Add performance gates before considering any effect in a user workflow. | Public · [Source](https://lusion.co/) · **Latest fetch** Readable |
| shadertoy.com | **Defer** | The main site blocked public fetching; shader sharing is the historical benchmark in the master matrix, with the current workflow unverified. | Keep GLSL editing and diagnostics isolated in the shader lab. Verify source attribution before reusing any public shader. | Unverified · [Source](https://www.shadertoy.com/) · **Latest fetch** No usable response |
| aura.build/browse/components | **Improve** | The public metadata advertises AI site creation and HTML/Figma export; the component browse was a client-rendered shell. | Apply useful hierarchy, loading and error states to Sevenseed’s existing tool views. Treat older telemetry HUD examples as Sevenseed concepts. | Public · [Source](https://www.aura.build/browse/components) · **Latest fetch** Metadata only |
| canva.com | **Improve** | Exports from an editable visual template catalog for multiple formats. | Use one original share-card template with text editing and PNG export for AVPU milestones or Trust reports. Avoid expanding into a general design suite. | Public · [Source](https://www.canva.com/features/) · **Latest fetch** Readable |
| framer.com | **Defer** | The public builder promotes editable canvas workflows and site publishing. | Keep preview and export for Sevenseed’s UI studio. Defer a hosting and publishing product. | Public · [Source](https://www.framer.com/) · **Latest fetch** Readable |

#### Web3

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| ethereum.org (ERC-4337 / EAS) | **Defer** | ERC-4337 describes smart account operations. EAS is separately documented. | Keep verification read-only for user-supplied proofs. For ordinary AVPU credentials, use an issuer-backed record with privacy and revocation first. | Public · [Source 1](https://eips.ethereum.org/EIPS/eip-4337), [Source 2](https://docs.attest.org/) · **Latest fetch** Readable |
| polygon.technology | **Keep** | Polygon docs identify PoS network and RPC options. | Keep chain ID, source and timestamp on read-only telemetry and distinguish unavailable RPC from valid results. | Public · [Source](https://docs.polygon.technology/pos) · **Latest fetch** Readable |
| base.org | **Keep** | Base docs publish chain settings and connection guidance. | Reuse the read-only network adapter and show whether a transaction was found on the selected chain. | Public · [Source](https://docs.base.org/get-started/connect-to-base) · **Latest fetch** Readable |
| solana.com | **Keep** | The official RPC reference documents transaction retrieval by signature. | Keep the read-only chain-specific lookup. Disclose unsupported transactions and distinguish wrong network, missing record and provider error. | First-party fallback · [Source](https://solana.com/docs/rpc/http/gettransaction) · **Latest fetch** Readable |
| allo.gitcoin.co | **Defer** | The listed host failed directly. Gitcoin’s official product page documents a protocol for pooled capital allocation. | Keep an off-chain transparent grants model for the Trust today. On-chain fund allocation would need a separate approved business case. | First-party fallback · [Source](https://gitcoin.co/apps/allo-protocol) · **Latest fetch** Readable |

#### Additional named references

| Reference | Decision | Public feature or access finding | Sevenseed action | Evidence |
| --- | --- | --- | --- | --- |
| thefitness.wiki | **Improve** | A guided introduction and index organize plain-language wellness topics and sources. | Use evidence-linked articles and an understandable index in Decode Pharmacy. Put the source and update date next to each claim. | Public · [Source](https://thefitness.wiki/getting-started-with-fitness/) · **Latest fetch** Readable |
| zerodha.com/varsity | **Improve** | Free finance modules group chapters by topic and sequence. | Use module, chapter, takeaway and practice structure for AVPU courses. Link finance content externally and attribute sources. | Public · [Source](https://zerodha.com/varsity/modules/) · **Latest fetch** Readable |
| swayam.gov.in | **Link** | The official catalog describes free and self-paced university courses. | Add verified external India course links, a dates field and separate availability and credential terms. | Public · [Source](https://swayam.gov.in/about) · **Latest fetch** Readable |
| sintra.ai | **Improve** | Brain AI exposes reusable business knowledge across helpers with brand or workspace separation. | Use the existing Brain AI and require explicit workspace selection for private documents. Cite retrieved context and show its source and last update. | Public · [Source](https://sintra.ai/features/brain-ai) · **Latest fetch** Readable |
| automationowl.com | **Pilot** | First-party metadata advertises lead generation, social media, product photography and e-commerce. A product photo service page is publicly indexed. | Pilot one reviewable, useful recipe such as a social draft queue or a product-photo brief. Compare approval and export flows before any scheduling integration. | Public · [Source 1](https://automationowl.com/), [Source 2](https://automationowl.com/service/69c25e2d6a8a9f7f79d872bd?currency=USD) · **Latest fetch** Metadata only |
| automusk.ai | **Defer** | The public page labels itself an AI agency and serves template metadata. The claimed autonomous coding workflow could not be confirmed. | Keep Sevenforce’s existing spec-plan-verify tool as an independent product decision. Reassess the reference when a first-party walkthrough is available. | Unverified · [Source](https://automusk.ai/) · **Latest fetch** Metadata only |
| rapidsos.com | **Link** | Markets verified emergency data and responder workflows for supported jurisdictions. | Provide Rakshak and Decode Pharmacy with source-dated local directories and an official emergency handoff. Direct integration needs a partner and geographic coverage. | Public · [Source](https://rapidsos.com/public-safety/unite/) · **Latest fetch** Readable |
| community.spline.design | **Defer** | A public community catalog provides discoverable 3D examples. | Use original assets in optional 3D areas. Review per-asset rights and offer static previews. | Public · [Source](https://community.spline.design/) · **Latest fetch** Readable |
| safe.global | **Defer** | Official docs distinguish smart contract accounts from ordinary externally owned accounts. | Keep non-custodial, read-only proofs. Add multisignature actions only after the actual need and review workflow are established. | Public · [Source](https://docs.safe.global/advanced/smart-account-overview) · **Latest fetch** Readable |
| plane.so | **Improve** | Cycles group issues by time interval with reporting and rollover. | Add explicit incomplete-item handling and imported cycle records to the sprint forecaster. | Public · [Source](https://docs.plane.so/core-concepts/cycles) · **Latest fetch** Readable |
| arbitrum.io | **Keep** | Official docs describe network architecture and connectivity. | Present it as a read-only chain option with explicit network and source. Use the same provider-failure states as other networks. | Public · [Source](https://docs.arbitrum.io/) · **Latest fetch** Readable |
| medisafe.com | **Improve** | Current site markets patient engagement and medication support for pharma and providers. | Retain user-entered reminders and calendar export as self-service utilities. Provider integrations require a care partner. | Public · [Source](https://medisafe.com/) · **Latest fetch** Readable |
| keepa.com | **Improve** | Public site identifies an Amazon price tracking service. | Use the chart and watchlist pattern for user-entered observations. Purchased feeds require permissible use and ongoing cost review. | Public · [Source](https://keepa.com/) · **Latest fetch** Metadata only |
| openfoodfacts.org | **Build** | Open barcode data has public API documentation, contribution rules and coverage limits. | Look up scanned grocery barcodes with required attribution. Show “no record” and network failure distinctly and let users enter details manually. | Public · [Source](https://openfoodfacts.github.io/openfoodfacts-server/api/) · **Latest fetch** Readable |
| pytorch.org | **Keep** | The public project documents model development and inference tooling. | Use for supported Breakdown model workflows where appropriate. Record artifact origin and version and ship only validated outputs. | Public · [Source](https://pytorch.org/) · **Latest fetch** Readable |
| ultralytics.com | **Improve** | Documents vision tasks and model deployment across environments. | Evaluate the provided property-damage model with labeled examples and confidence alongside manual review. Show unavailable when a model is absent. | Public · [Source](https://www.ultralytics.com/) · **Latest fetch** Readable |
| nptel.ac.in | **Link** | Public catalog connects learners to courses from IITs and IISc. | Link selected courses from AVPU tracks with title, term, source and enrolment state. | Public · [Source](https://nptel.ac.in/) · **Latest fetch** Readable |
| attest.org | **Defer** | EAS documents signed on-chain and off-chain attestations. | Consider portable proofs later if issuer identity and revocation are proven. Start with Sevenseed’s ordinary issuer-backed credential. | Public · [Source](https://docs.attest.org/) · **Latest fetch** Readable |
| youtube.com | **Keep** | Official caption-download documentation describes authenticated access and permission to edit the video. | Let the AVPU learner provide an authorized transcript and source URL. Validate timestamps and expose an editable transcript before generation. | Public · [Source](https://developers.google.com/youtube/data/reference/rest/v3/captions/download) · **Latest fetch** Readable |

---

## Earlier research and build notes

This material records previous research and implementation snapshots. The public reference scan above updates the findings and delivery priorities.

## Learning/Education Sites
- learn-anything.xyz: Interactive knowledge graphs (DAG), topic exploration, AI-powered learning paths, fuzzy search
- freecodecamp.org: Interactive coding challenges, progress tracking, certificates, curriculum structure  
- duolingo.com: Gamification, streaks, XP, leagues, spaced repetition
- lawsofux.com: Interactive examples for UX principles, visual explanations
- 100daysofcode.com / 100daysai.com: Challenge tracking, daily streaks, community

## E-commerce/Price Comparison
- smartprix.com: Side-by-side spec comparison, ratings, price history
- buyhatke.com: Price drop alerts, historical price graphs, coupons
- xerve.in: Price comparison across stores
- google.com/shopping: Unified product search with filters

## Features to Add to Sevenseed (Implemented — 2026-11-21)
1. **Interactive DAG/Knowledge Graph** — Upgraded [`avpu/learn-dag.html`](../../apps/sevenseed/backend/static/avpu/learn-dag.html) with Kahn topological prerequisite unlock states (`Mastered` / `Ready Next` / `Locked`), animated prerequisite-chain flow beams, direct **"Add Concept Card to SM-2 Queue"**, and unified XP sync.
2. **Spaced Repetition System** — Upgraded [`avpu/review-queue.html`](../../apps/sevenseed/backend/static/avpu/review-queue.html) (SuperMemo SM-2) with an inline **Custom Card Creator**, DAG-to-SRS card ingestion, **JSON Deck Export/Import**, and unified streak/XP sync.
3. **Gamification (XP, Streaks, Achievements, Tier Ladder)** — Built shared [`avpu/learner-store.js`](../../apps/sevenseed/backend/static/avpu/learner-store.js) unifying XP, real ISO consecutive-day streaks, 9 unlockable achievement badges, and 6 honest Mastery Tiers (`Bronze` -> `Obsidian`) across [`avpu/duo-league.html`](../../apps/sevenseed/backend/static/avpu/duo-league.html) (expanded to 12 real technical questions; removed fake `640 XP` / mock student leaderboard) and all AVPU labs.
4. **Price Comparison Engine** — Upgraded [`price-comparator.html`](../../apps/sevenseed/backend/static/price-comparator.html) (removed fake pre-load Sony metrics, leaked local path, mojibake, and `alert()`) with embedded **True Landed Price Calculator** (`/api/emart/landed-price`), **SQLite Price Watch & Fake-MRP Detector** (`/api/emart/price-watch` plotting logged trends to `#priceChart`), and cross-links to `avp-emart/price-tracker.html` & `spec-compare.html`.
5. **AI-Powered Search** — Upgraded [`avpu/topic-search.html`](../../apps/sevenseed/backend/static/avpu/topic-search.html) and [`avpu/data/topics.js`](../../apps/sevenseed/backend/static/avpu/data/topics.js) (indexing Progress Dashboard & Attendance/Outcomes alongside typo-tolerant Levenshtein + topological sort) with an inline **BYOK AI Concept Explainer** (`/api/llm/chat`).
6. **Interactive Learning Modules (Code Labs with Real Tests)** — Replaced fake `setTimeout` pass simulation in [`avpu/code-lab.html`](../../apps/sevenseed/backend/static/avpu/code-lab.html) with a real AST-validated Python sandbox endpoint (`POST /api/avpu/code-lab/run` in [`automusk_router.py`](../../apps/sevenseed/backend/automusk_router.py)), expanded from 4 to **6 challenges** (`attention`, `cosine`, `sampling`, `bpe`, `toposort`, `sm2`), persisted verified passes, and added SHA-256 certificate fingerprints.
7. **Progress Tracking Dashboard** — Built [`avpu/progress-dashboard.html`](../../apps/sevenseed/backend/static/avpu/progress-dashboard.html) aggregating unified XP, streak, 30-day real activity heatmap, DAG mastery, SM-2 retention, Code Lab completions, Hake gain `<g>`, 9 badges, smart Kahn-ordered Next Actions, and JSON backup/restore.

## UI/UX Improvements from Design References (Implemented — 2026-11-21)
- **21st.dev / Aceternity UI / Aura.build / uiverse.io:** Added shared [`avpu/ui-fx.css`](../../apps/sevenseed/backend/static/avpu/ui-fx.css) & [`avpu/ui-fx.js`](../../apps/sevenseed/backend/static/avpu/ui-fx.js) providing pointer-tracked spotlight hover borders (`.fx-spotlight`), animated grid-beam aura hero backdrops (`.fx-aura-hero`, `.fx-beam-line`), glassmorphic status pills (`.fx-pill-glass`), and accessible `@media (prefers-reduced-motion: reduce)` fallbacks.
- **Unicorn Studio / Spline:** Kept lightweight pure-Canvas/CSS/SVG visuals instead of heavy external 3D embeds to preserve fast page loads and 100% offline/free operation.

---

## Deep Scan Audit & Implemented Upgrades (2026-11-21)

> **Source Index:** Cross-examined all reference platforms in [`REFERENCE_SITES.md`](../REFERENCE_SITES.md), [`REFERENCE_SITES_DEEP_SCAN.md`](../REFERENCE_SITES_DEEP_SCAN.md), [`REFERENCE_SITES_MASTER_MATRIX.md`](../../advance-site/REFERENCE_SITES_MASTER_MATRIX.md), [`FEATURE_RESEARCH_2026-07.md`](../FEATURE_RESEARCH_2026-07.md), [`idea.txt`](../../idea.txt), live documentation, and all **255 canonical HTML files + backend routers** inside `E:\main\apps\sevenseed`.

### Selection Principles (Adopt vs. Reject)
1. **100% Free & Open Architecture:** Zero paywalls, zero SaaS seat fees, zero fake `$19/mo` or `$79/mo` Stripe/Razorpay checkout prompts — every tool runs via deterministic domain engines, public open APIs, or 6-provider BYOK keys (`/byok.html`, `/api/llm/chat`).
2. **Strict Data Honesty:** Reject invented hospital bed counts, fabricated generic medicine prices, fake police dispatch alerts, artificial `"70% off"` scrape theater, and blocking browser `alert()` dialogs.
3. **High-Leverage Practical Utility:** Favor actionable workflows, Indian statutory/compliance artifacts (Form 10BD Schedule VII CSV, IS-1200/CPWD BOQ, BNS 2023 / BNSS 173 / BSA Sec 63), privacy-first security (HIBP k-anonymity), and local/SQLite persistence.

### Venture-by-Venture Competitive Feature Matrix & Implemented Capabilities

#### 1. Sevenforce & AI Agent Orchestration (`sintra.ai`, `automationowl.com`, `automusk.ai`, `devin.ai`, `langgraph`, `richautomate.in`, `n8n.io`, `crewai.com`, `vapi.ai`)
- **Adopted & Deepened:**
  - Shared Brain AI workspace memory (SQLite BM25 retrieval) + 10 specialized employees & 12 recipes (`sevenforce/brain-ai.html`, `sevenforce/employees.html`, `sevenforce/workflows.html`).
  - Owl sequential multi-employee chains & AutoMusk Spec → Plan → Restricted AST Code Verifier Sandbox → HITL Approval Gates (`sevenforce/swarm-choreographer.html`, `sevenforce/devin-terminal.html`).
  - Meta WhatsApp Cloud API workspace (webhook signature verification, 24h window, opt-in broadcasts, interactive Flows v6.0) + Telegram BotFather, UPI links, and store sync (`sevenforce/waba-automation-hub.html`, `sevenforce/omnichannel-hub.html`).
- **Rejected / Cleaned:** Credit caps and fake subscription checkouts removed from [`pricing.html`](../../apps/sevenseed/backend/static/pricing.html) and [`sevenseed/pricing.html`](../../apps/sevenseed/backend/static/sevenseed/pricing.html); blocking `alert()` prompts replaced with inline status notices across `agent-dispatch.html`, `lead-validator.html`, `meeting-intelligence.html`, `recruiter-reachout.html`, and `social-syndicator.html`.

#### 2. Decode Forest Pharmacy (`1mg.com`, `medscape.com`, `janaushadhi.gov.in`, `pharmeasy.in`, `open.fda.gov`, `drugs.com`, `mdcalc.com`)
- **Adopted & Implemented:**
  - **Pathology Lab Biomarker Decoder & Race-Free CKD-EPI 2021 eGFR** (`LAB_REFERENCE_RANGES` for 13 blood/metabolic panels: `hba1c`, `fasting_glucose`, `total_cholesterol`, `ldl`, `hdl`, `triglycerides`, `tsh`, `hemoglobin`, `creatinine`, `vit_d`, `vit_b12`, `alt`, `uric_acid`; `POST /api/health/lab-decode` in [`health_engine.py`](../../apps/sevenseed/backend/health_engine.py) & [`automusk_router.py`](../../apps/sevenseed/backend/automusk_router.py); UI at [`pharmacy/lab-decoder.html`](../../apps/sevenseed/backend/static/pharmacy/lab-decoder.html)).
  - **Per-Prescription Monthly/Annual INR PMBJP Generic Savings** (`POST /api/health/prescription-savings`) and live **openFDA Clinical Label Lookup** (`GET /api/health/fda-label`).
  - **Offline RFC 5545 `.ics` Calendar Dose Export** & caregiver WhatsApp accountability share in [`pharmacy/medicine-reminders.html`](../../apps/sevenseed/backend/static/pharmacy/medicine-reminders.html).
- **Rejected / Cleaned:** Eliminated leftover `"24/7 ICU beds"` copy in [`operations-intelligence.html`](../../apps/sevenseed/backend/static/operations-intelligence.html), removed fake `"Studio pre-configured Gemini key"` prompts, and replaced `alert()` popups across `generic-finder.html`, `medicine-reminders.html`, `interaction-checker.html`, `doctor-booking.html`, `prescription-ocr.html`, and `health-camps.html`.

#### 3. Rakshak AI (`haveibeenpwned.com`, `virustotal.com`, `indiacode.nic.in`, `ecourts.gov.in`, `cybercrime.gov.in`, `citizen.com`)
- **Adopted & Implemented:**
  - **HIBP k-Anonymity Breach Check**: Client computes Web Crypto SHA-1 and sends only the first 5 hex characters to `GET /api/rakshak/pwned-range?prefix=` in [`rakshak-ai/password-checker.html`](../../apps/sevenseed/backend/static/rakshak-ai/password-checker.html).
  - **Non-Fetching URL DNS / SSRF / Punycode / Brand Lookalike Audit**: `POST /api/rakshak/url-audit` pairs client heuristics with server DNS resolution, private/loopback IP detection, `xn--` homograph checks, leetspeak brand impersonation rules (`sbi`, `hdfc`, `icici`, `paytm`, `phonepe`, `irctc`, `incometax`, `uidai`), and India `1930` / `cybercrime.gov.in` reporting guidance in [`rakshak-ai/url-risk-scanner.html`](../../apps/sevenseed/backend/static/rakshak-ai/url-risk-scanner.html).
  - **BNS 2023 <-> IPC Crosswalk, BNSS 173 e-FIR & BSA Sec 63 Certificate** in `fir-generator.html`, plus BYOK `/api/llm/chat` fallback in [`rakshak-ai/legal-rights.html`](../../apps/sevenseed/backend/static/rakshak-ai/legal-rights.html).
- **Rejected / Cleaned:** Removed fake `"EMERGENCY DEFCON 1 LOCKDOWN"` `alert()` in `threat-radar.html` and blocking `alert()` dialogs in `cyber-complaint.html`, `police-station-locator.html`, and `cv-sandbox.html`.

#### 4. AVP E-Mart (`buyhatke.com`, `pricehistoryapp.com`, `smartprix.com`, `xerve.in`, `camelcamelcamel.com`, `cashkaro.com`)
- **Adopted & Implemented:**
  - **Persistent Price Snapshot Watchlist & Inflated-MRP ("Fake Discount") Detector**: SQLite table `emart_price_observations` with `GET/POST /api/emart/price-watch` tracks real observed retailer snapshots, computes ATL/min/mean/stddev volatility, checks buy targets, and flags artificial MRP spikes (`>= 1.8x` mean with `>= 45%` claimed discount) inside [`avp-emart/price-tracker.html`](../../apps/sevenseed/backend/static/avp-emart/price-tracker.html).
  - **True Landed Price Calculator** (coupon + bank cap/min-order + EMI interest + cashback via `POST /api/emart/landed-price`).
- **Rejected / Cleaned:** Removed fake `"Redirecting to verified listing..."` / `"Scanning live catalogs..."` `alert()` dialogs across `price-tracker.html`, `deal-radar.html`, `qcommerce.html`, `barcode-scanner.html`, and `price-radar.html`.

#### 5. Breakdown Factor (`skyciv.com`, `rsmeans.com`, `cpwd.gov.in`, `hilti.com`, `procore.com`, `openspace.ai`)
- **Adopted & Implemented:**
  - **Unified CPWD/IS-1200 BOQ + SkyCiv Beam Solver + Hilti Anchor Design**: Wired [`breakdown/boq-estimator.html`](../../apps/sevenseed/backend/static/breakdown/boq-estimator.html) directly to `POST /api/boq-calculate`, `POST /api/skyciv/beam-solver`, and `POST /api/hilti/anchor-design`.
  - **Procore-Style Site Punch-List Observation Log + IS-1200 CSV Export**: SQLite table `breakdown_observations` via `GET/POST /api/breakdown/observations` and `PATCH /api/breakdown/observations/{obs_id}/resolve` embedded into [`breakdown/defect-scanner.html`](../../apps/sevenseed/backend/static/breakdown/defect-scanner.html).
- **Rejected / Cleaned:** Removed fallback `alert()` dialogs in `boq-estimator.html`, `cv-scanner.html`, and `webgpu-scanner.html`.

#### 6. AVPU, Comonk AI & AVP Charitable Trust (`tophat.com`, `gradescope.com`, `levels.fyi`, `jobscan.co`, `giveindia.org`, `ketto.org`, `charitynavigator.org`)
- **Adopted & Implemented:**
  - **DPDP-Safe Classroom OTP Check-In & Pre/Post Hake Learning Gain (`<g>`) Tracker**: Created [`avpu/attendance-outcomes.html`](../../apps/sevenseed/backend/static/avpu/attendance-outcomes.html) (no surveillance biometrics; local cryptographic OTP + CSV export) linked from `avpu/index.html` and `avpu/gpa-planner.html`.
  - **4-Year ESOP/RSU Vesting, Offer Comparator & Python Tax Engine Verification**: Upgraded [`comonk-ai/ctc-calculator.html`](../../apps/sevenseed/backend/static/comonk-ai/ctc-calculator.html) against `POST /api/recruitment/ctc-calculate`.
  - **Honest Form 10BD / Form 10BE Timing**: Clarified Form 10BD e-filing (due May 31) prerequisite in [`trust/tax-exemption.html`](../../apps/sevenseed/backend/static/trust/tax-exemption.html) alongside PAN validation and Schedule VII CSV generation (`/api/trust/form-10bd-prep`).
- **Rejected / Cleaned:** Removed blocking `alert()` prompts across `avpu/` (`courses.html`, `challenge-100days.html`, `certifications.html`, `curriculum-synthesizer.html`, `duo-league.html`, `laws-of-ux.html`) and `comonk-ai/` (`experience-board.html`, `interview-arena.html`, `mock-interview.html`, `resume-analyzer.html`).

### Verification Snapshot (2026-11-21)
- All **85** tracked modified/new files in `MODIFIED_RELATIVE_PATHS` verified 100% byte-identical across `apps/sevenseed/backend/static/`, `sites/`, and venture alias folders (`decode-forest-pharmacy/`, `breakdown-factor/`, `avp-charitable-trust/`, `comonk/`).
- [`tests/test_honest_tools.py`](../../tests/test_honest_tools.py): **20 passed in 44.59s**.
- Full offline pytest sweep (`pytest tests --ignore=tests/static_site/test_live_deployment.py --ignore=tests/static_site/test_browser_interactive.py -q`): **1242 passed, 1 skipped in 176.00s**.

---

## Feature Decisions for Every Reference Site (2026-11-21)

> Full per-site decisions, copied from [`REFERENCE_FEATURE_DECISIONS.md`](../REFERENCE_FEATURE_DECISIONS.md). That file stays the working copy; update both if decisions change.

**Date:** 2026-11-21 · **Scope:** every site in the `/api/reference-sites/registry` (122 entries across 14 groups) plus the extras in [`REFERENCE_SITES.md`](../REFERENCE_SITES.md) (thefitness.wiki, Zerodha Varsity, SWAYAM, Sintra, RapidSOS). Each one is judged against what our pages actually do today.

### How decisions were made

Each reference site was checked for what it really offers users. Live fetches covered the less-known ones; well-known products were assessed from public knowledge. Each feature was then judged on four rules:

1. **Real and useful for our visitors.** It works on the visitor's own input, a free public data source, or a real outbound link. No invented prices, salaries, reviews, ratings or "live" data (founder rule).
2. **Feasible for us.** It runs on the free Render host with BYOK AI keys and needs no paid data licence, business partnership or regulated licence.
3. **Not already done well.** If we already have it and it works, the decision is **Have**.
4. **No other companies' names** on our pages. Functional outbound links (store searches, government services) are fine.

Decisions: **Build** (new feature) · **Fix** (existing page breaks rule 1, so repair it first) · **Improve** (existing page, worth upgrading) · **Have** (done, works) · **Skip** (fails a rule; reason given).

**Relation to `REFERENCE_SITES_DEEP_SCAN.md`:** a parallel scan (same day, by another agent) covers about 45 of these sites in 6 clusters and is building some of the same fixes. This document covers every registry site one by one. Its statuses were checked against the code at 10:43 on 2026-11-21. Where that scan added backend endpoints whose pages are not wired yet, this document says **Finish wiring** rather than planning the work twice.

Unverified: `myokb.in` (domain does not resolve), `100daysai.com` (DNS failure). `desidime.com`, `learnanything.com` and `richautomate.in` blocked automated fetches, so they were assessed from search results and public knowledge.

---

### 1. Fix first: existing pages that break the no-fake-data rule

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

### 2. Decisions by site

#### Sevenseed Hub (startup studio)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| ycombinator.com | Startup School library, public post-money SAFE documents, co-founder matching | **Improve** | `market-sizing` already has a SAFE dilution model. Add multiple SAFEs/notes converting in a priced round, and drop the brand name from the title. Co-founder matching needs a user base: **Skip** for now. |
| carta.com, pulley.com | Cap tables, ESOP pools, round and exit scenario modelling | **Build** | A **Cap Table & Round Modeller** on the visitor's own numbers (founders, ESOP pool, SAFEs, priced round, exit waterfall) is high value for founders. It's pure maths, stored in localStorage, with a CSV export. |
| angellist.com | Syndicates, rolling funds, startup jobs | **Skip** | Investing flows are regulated. `syndicate-ruv` stays as a calculator only. |
| crunchbase.com, pitchbook.com | Proprietary company and funding databases | **Skip** | No licensed data. We'd only be inventing numbers. An outbound link to the MCA company master-data search (India, public) is fine. |
| producthunt.com | Launch board, upvotes, maker comments | **Skip** | Needs a community. Revisit when ventures have real users. |
| stripe.com/atlas, clerky.com | US incorporation, 83(b) filing, standard legal docs | **Improve** | Re-aim the page at our actual users: an **India incorporation planner** (SPICe+ steps, DIN/DSC, Startup India DPIIT recognition, 80-IAC eligibility checklist, deadline reminders), with links to the official MCA and Startup India portals. Keep the 83(b) deadline calculator as a secondary tab. Rename the page. |
| openrouter.ai | One API key for many models | **Have** | The 6-provider BYOK gateway (`llm_gateway.py`) already supports OpenRouter. |

#### AVPU (free university)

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

#### AVP Emart (shopping)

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

#### Decode Forest Pharmacy (health)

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

#### Breakdown Factor (construction)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| autodesk.com/takeoff | Quantity takeoff: measure lengths, areas and counts on drawings | **Build** | A **Plan Takeoff** tool: upload a PDF/image plan, calibrate the scale from one known dimension, then measure lines, areas and counts. Totals flow into `boq-estimator`. All in the browser (pdf.js + canvas). High value, no data licence needed. |
| procore.com, openspace.ai *(verified)* | Punch lists, RFIs, daily logs, photo progress per location | **Finish wiring + Improve** | `/api/breakdown/observations` (create, list, resolve) exists. Turn it into a full **Site Punch List** on `defect-scanner`/`site-visit-report`: photo, location, owner, due date, status, works offline, PDF/CSV export. 360° capture and drones: **Skip** (hardware). |
| skyciv.com | Beam and frame analysis | **Have** | `/api/skyciv/beam-solver` (rename the endpoint). |
| hilti.com | Anchor design | **Have** | `/api/hilti/anchor-design` (rename the endpoint). |
| rsmeans.com, cpwd.gov.in DSR | Unit cost databases | **Improve** | RSMeans is licensed, so **Skip** it. For the CPWD DSR, show the item code and edition beside every rate and let users override any rate. |
| happho.com *(verified)* | House construction cost calculator by city, floor-plan library | **Improve** | A whole-house cost estimate from `rcc-estimator` + `boq-estimator`, with user-editable city rates (no invented city prices). |

#### AVP Charitable Trust (non-profit)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| charitynavigator.org, candid.org, givewell.org | Charity ratings from public financials (programme-expense ratio, reserves, transparency) | **Build** | A **Charity Health Check**: enter a charity's figures from its audited accounts or Form 10B and get standard ratios explained, with no star ratings we can't stand behind. The Trust can publish its own figures this way too. |
| giveindia.org, ketto.org, milaap.org, gofundme.com | Fundraising pages with online payment and 80G receipts | **Skip** (for now) | Needs a payment gateway account and KYC for the trust. Revisit once the Trust has Razorpay set up. `crowdfunding-milestones` stays as a planner. |
| gitcoin.co | Quadratic funding rounds | **Skip** | Niche for our donors. |
| *(80G / Form 10BD)* | — | **Have** | `donation-80g-calculator`, `/api/trust/form-10bd-prep`. |

#### Rakshak AI (safety and legal)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| haveibeenpwned.com | Breach lookup; Pwned Passwords k-anonymity API (free, no key) | **Fix** (see §1) | Wire `password-checker` to the existing endpoint. Email breach lookup needs a paid key: offer it as BYOK, otherwise link out. |
| virustotal.com | URL/file reputation (API key) | **Finish wiring + Improve** | `POST /api/rakshak/url-audit` (real DNS, punycode and lookalike checks) exists but `url-risk-scanner` doesn't call it yet. Add an optional BYOK VirusTotal key for reputation. Without one, label the result "heuristic checks". |
| cybercrime.gov.in, 1930 | Official cyber-fraud reporting | **Have** | Outbound links and `cyber-complaint` exist. |
| indiacode.nic.in, indiankanoon.org | Official bare acts; case-law search | **Improve** | `legal-rights` and the BNS lookup should link each section to its India Code page. |
| ecourts.gov.in | Case status (captcha-protected) | **Improve** | Outbound link with step-by-step help. No scraping. |
| missingkids.org | Missing-children reporting | **Improve** | `missing-person` should send people to the official TrackTheMissingChild / police 112 channels, not keep its own database. |
| citizen.com | Live local incident alerts | **Skip** | No real incident feed. Simulated alerts would be dangerous. |

#### Comonk AI (careers)

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| levels.fyi, ambitionbox.com, teamblind.com | Crowd-sourced salaries and reviews | **Fix** (see §1) | We have no crowd data. Remove the invented salary table. Offer comparison and the in-hand calculator are real. |
| jobscan.co | Resume vs job description keyword match | **Have** | `resume-matcher` and `resume-scorer`, with anti-keyword-stuffing warnings. |
| tryexponent.com, pramp.com, interviewing.io | Mock interviews with rubrics, peer practice | **Have / Improve** | `interview-arena` uses BYOK AI. Peer matching needs users: **Skip**. Make the AI rubric scores show the exact criteria. |
| neetcode.io | Curated coding problems by pattern, with progress | **Build** (small) | A pattern-based practice tracker: our own curated list of problem patterns, with links out to the problems and progress kept locally. Useful for placement prep. |

#### Sevenforce (AI workforce)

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

#### Frontier AI studios

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| perplexity.ai, exa.ai | Answers with cited web sources | **Improve** | `perplexity-research` needs a real search backend: BYOK search key (SerpAPI is already in the BYOK list), and cite only URLs actually fetched. Rename the page. |
| v0.dev, bolt.new, lovable.dev | Prompt → UI/app code | **Have** | `ai-ui-builder`. |
| excalidraw.com | Open-source whiteboard | **Have / Improve** | `infinite-canvas` references it. Embedding the MIT-licensed Excalidraw would beat a home-made canvas. |
| eraser.io | Diagram-as-code | **Build** (small) | Mermaid rendering in `architecture-studio`, so AI-generated architecture becomes an editable diagram. |
| linear.app | Issue tracking, cycles | **Have** (as forecaster) | `linear-os` is a sprint Monte Carlo forecaster on user input. Rename it. |
| raycast.com | Command palette | **Have** | Global Cmd+K. |

#### Quant, climate, proptech showcases

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| tradingview.com | Charts with indicators | **Improve** | Open-source lightweight charts on a CSV the user uploads (no free licensed Indian market feed). |
| streak.tech | No-code strategy backtesting | **Build** (later) | A backtester on the user's CSV with simple rules. Medium value, and only after the main ventures. |
| openbb.co, koyfin.com | Data terminals | **Skip** | Licensed data. |
| electricitymaps.com, climatetrace.org | Grid carbon intensity; emissions inventory (free API tiers) | **Improve** | `climate-agritech`: optional BYOK Electricity Maps key for real grid intensity in Scope 2 maths. Otherwise the user enters their emission factor. |
| cropin.com | Farm-management SaaS | **Skip** | Enterprise product, no reusable feature for us. |
| fao.org (FAO-56) | Crop water requirement method | **Have** | Already implemented. |
| zillow.com, 99acres.com, airdna.co, matterport.com | Valuations and listings from proprietary data; 3D tours | **Skip** | No data. The calculators in `proptech-studio` (EMI, rent-vs-buy, cap rate) are the honest part, so keep them. |

#### UI / 3D design references

| Reference | What it really offers | Decision | Why / what exactly |
|---|---|---|---|
| 21st.dev, ui.aceternity.com, uiverse.io, aura.build, motionsites.ai *(verified: prompt library)*, unicorn.studio, spline.com, lusion.co, shadertoy.com | Component libraries, AI site prompts, WebGL effects | **Have** (patterns) / **Skip** (more effects) | Scroll reveals, tickers and 3D heroes are already in. More WebGL on tool pages slows phones and adds nothing to the tools. Spend effort on function instead. |
| canva.com, framer.com | Design and site builders | **Skip** | `canva-studio` and `framer-studio` should be renamed or retired, since they reproduce named products. |

---

### 3. Recommended build order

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
