# Sevenseed Platform

Sevenseed is a multi-venture web platform. One FastAPI hub serves the shared
website, mounts static venture frontends, and proxies API requests to eight
isolated child services.

## Repository map

| Path | Responsibility |
| --- | --- |
| apps/sevenseed/backend | Hub API, routing, shared services, and deployed static output |
| apps/sevenseed/backend/static | Production web artifact served by FastAPI |
| apps/sevenseed/frontend | Next.js source for the Sevenseed application |
| apps/* | Venture-specific backend services |
| sites | Static-hosting mirror of generated marketing pages |
| generate_sites.py | Source template for venture marketing homepages |
| scripts | Build, deployment, maintenance, and verification commands |
| tests | Backend, browser, security, and static-site regression coverage |
| docs/ARCHITECTURE.md | Runtime boundaries, routing, ownership, and data flow |
| docs/STACK.md | Runtime, dependencies, infrastructure, and configuration |

The deployed source of truth is apps/sevenseed/backend/static. Marketing
homepages originate in generate_sites.py, are emitted to sites, and are copied
into the deployed static tree by the deployment workflow. Files shared by
sites and the deployed static tree must remain byte-identical.

The root frontend directory is ignored local build output. frontend_old is a
legacy snapshot and is not a deployment source.

## Local verification

Run the structural quality gate.

    python scripts/verify_site_structure.py

Run the offline application suite.

    python -m pytest -p no:cacheprovider -o addopts= --tb=short -q --ignore=tests/static_site

Run the Next.js checks when changing apps/sevenseed/frontend.

    cd apps/sevenseed/frontend
    npm run lint
    npm run build

## Editing rules

- Change marketing templates in generate_sites.py and regenerate their output.
- Change application pages in their owning frontend or static tool directory.
- Keep sites and apps/sevenseed/backend/static synchronized for shared deployable files.
- Add hub APIs through focused router modules and register them in main.py.
- Keep portfolio copy and metadata in apps/sevenseed/backend/app/catalog.py.
- Run the structural quality gate before deployment.

## Deployment

The root Dockerfile is the production container definition. It installs the
unified Python dependencies, copies the hub and eight venture backends, and
starts the FastAPI hub on port 8000. The hub starts child services on demand
and limits concurrent child processes to fit the deployment memory budget.

The deployment script performs synchronization, stages a release, and pushes
to configured remotes. Review its changes before running it because deployment
is an external state change.
