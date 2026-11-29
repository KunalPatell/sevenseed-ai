# Architecture

Generated on 23 November 2026.

## Overview

Sevenseed uses a hub-and-spoke architecture. A FastAPI hub owns shared APIs,
static delivery, authentication, billing, contact handling, and routing. Eight
venture backends run as isolated child processes and receive API requests
through the hub. Static marketing and tool pages stay available while a child
service is stopped.

## System diagram

    Browser
      |
      +-- HTML, CSS, JavaScript --> FastAPI static mounts
      |
      +-- /api/* ----------------> Hub routers and shared services
      |
      +-- /{venture}/api/* ------> Child-process proxy
                                      |
                                      +-- AVP Emart
                                      +-- AVPU
                                      +-- Breakdown Factor
                                      +-- AVP Charitable Trust
                                      +-- Decode Forest Pharmacy
                                      +-- Sevenforce
                                      +-- Rakshak AI
                                      +-- Comonk AI

## Components

| Component | Location | Responsibility |
| --- | --- | --- |
| Hub entry point | apps/sevenseed/backend/main.py | FastAPI lifecycle, shared route registration, child proxy, static mounts |
| Shared configuration | apps/sevenseed/backend/app/config.py | Static path selection, database path, origins, provider status |
| Portfolio catalog | apps/sevenseed/backend/app/catalog.py | Venture metadata, studio knowledge, and idea catalog |
| Child supervisor | apps/sevenseed/backend/child_processes.py | On-demand process startup, request proxying, idle shutdown |
| Focused routers | apps/sevenseed/backend/*_router.py and engine modules | CRM, LLM gateway, advanced tools, Web3, and product APIs |
| Venture services | apps/*/backend | Venture-owned business logic and persistence |
| Runtime web artifact | apps/sevenseed/backend/static | Static pages and compiled frontend assets served in production |
| Marketing generator | generate_sites.py | Shared venture homepage HTML, CSS, and JavaScript templates |
| Static mirror | sites | Generated distribution mirror used by static hosting and deployment sync |
| Next.js source | apps/sevenseed/frontend | Source for the exported Sevenseed application |
| Quality gate | scripts/verify_site_structure.py | Landmark, metadata, ID, mirror, and deployment-file validation |

## Request flow

1. FastAPI receives the request.
2. Shared hub routes and registered routers handle matching API paths.
3. A venture API path starts or reuses the corresponding child process.
4. The proxy forwards the method, headers, query, and body to the child.
5. Static mounts serve venture pages from the runtime web artifact.
6. The root static mount handles remaining website paths.

The hub permits one concurrent child process. Idle children are stopped after
45 seconds to control memory use.

## Static artifact ownership

| Artifact | Owner | Rule |
| --- | --- | --- |
| Venture marketing homepage templates | generate_sites.py | Regenerate after template changes |
| Static-hosting distribution | sites | Treat as generated output |
| Production static tree | apps/sevenseed/backend/static | Required by the FastAPI runtime and Docker image |
| Next.js application source | apps/sevenseed/frontend | Build with its local package scripts |
| Next.js export | apps/sevenseed/backend/static/_next and related routes | Treat as compiled output |
| Legacy frontend snapshot | apps/sevenseed/frontend_old | Preserve for history and exclude from active development |

Files shared between sites and the runtime tree must remain byte-identical.
The structural verifier enforces this for deployable file types.

## Route ownership

Canonical venture API prefixes are avp-emart, avpu, breakdown, trust,
pharmacy, sevenforce, rakshak-ai, and comonk-ai. Long-form compatibility
prefixes map to the canonical static directories.

| Compatibility path | Canonical path |
| --- | --- |
| /comonk | /comonk-ai |
| /decode-forest-pharmacy | /pharmacy |
| /breakdown-factor | /breakdown |
| /avp-charitable-trust | /trust |

## Integration points

| Integration | Purpose |
| --- | --- |
| Groq, Gemini, OpenAI, Anthropic, Mistral, OpenRouter | Optional LLM providers through server or visitor-provided keys |
| SQLite or PostgreSQL | Local persistence and production database support |
| Render | Container hosting |
| Stripe and Razorpay | Billing webhook and payment workflows |
| Brevo, Resend, SMTP | Email and contact delivery |
| Twilio, Telegram, Discord | Optional communications integrations |
| GitHub, Adzuna, news, video, and search providers | Optional connected data workflows |

## Conventions

- Hub composition stays in main.py.
- Portfolio content stays in app/catalog.py.
- New API domains use focused routers.
- Venture business logic stays inside its owning app.
- Website navigation uses root-relative production paths.
- Marketing homepages include one main landmark, one H1, a primary navigation
  label, and a keyboard-visible skip link.
- Tests are grouped by venture and by cross-platform concern.

## Remaining technical debt

- Several root-level diagnostic scripts predate the scripts directory. Their
  callers should be confirmed before relocating them.
- frontend_old remains for historical recovery and should eventually move to
  an archive outside the active source tree.
- The root and app-local Dockerfiles remain duplicated because deployment
  settings still reference both locations. The quality gate verifies that
  their executable instructions match while allowing local explanatory comments.
- Compiled Next.js output is tracked with authored static tools, so code review
  should distinguish source changes from build artifacts.
