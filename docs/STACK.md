# Technology Stack

Generated on 23 November 2026.

## Runtime

| Technology | Version or range | Purpose |
| --- | --- | --- |
| Python | 3.12 in Docker | Hub and venture backend runtime |
| FastAPI | 0.110 or newer | HTTP APIs, middleware, and static mounts |
| Uvicorn | 0.29 or newer | ASGI server |
| Pydantic | 2.x | Request and response validation |
| Next.js | 16.2.10 | Sevenseed application source and static export |
| React | 19.2.4 | Application UI |
| TypeScript | 5.x | Typed frontend source |
| SQLite | Python runtime | Local persistence |
| PostgreSQL | Optional production service | Shared production persistence |

## Python dependencies

| Area | Packages |
| --- | --- |
| AI orchestration | LangChain, LangGraph, LangGraph SQLite checkpointing |
| Model providers | langchain-groq, langchain-openai, langchain-google-genai, OpenAI |
| Retrieval and ML | ChromaDB, scikit-learn, NumPy |
| Documents | pandas, openpyxl, pdfplumber, pypdf, python-docx, fpdf2 |
| Computer vision | opencv-python-headless |
| Database and auth | SQLAlchemy, psycopg, PyJWT, cryptography, bcrypt |
| Networking | httpx, requests, dnspython |
| Communication | Twilio |

The deploy image also installs system libraries required by OpenCV and
InsightFace consumers.

## Frontend dependencies

| Package | Version | Purpose |
| --- | --- | --- |
| next | 16.2.10 | Static-export application framework |
| react and react-dom | 19.2.4 | Component runtime |
| three | 0.180.x | 3D rendering |
| @react-three/fiber | 9.3.x | React renderer for Three.js |
| @react-three/drei | 10.7.x | Three.js helpers |
| framer-motion | 12.42.x | Motion and transitions |
| lucide-react | 1.24.x | Interface icons |
| Tailwind CSS | 4.x | Styling toolchain |
| ESLint | 9.x | Frontend static analysis |

## Infrastructure

| Service | Role |
| --- | --- |
| Docker | Reproducible Python runtime and venture packaging |
| Render | Production container hosting and health checks |
| GitHub | Source hosting and release remotes |
| Static export | Precompiled frontend delivery without Node.js in production |

## Important configuration

| Variable | Purpose | Requirement |
| --- | --- | --- |
| PORT | Hub listen port | Optional, defaults to 8000 |
| DATABASE_URL | PostgreSQL connection | Optional |
| DB_PATH | SQLite path | Optional |
| ALLOWED_ORIGINS | Additional CORS origins | Optional |
| RENDER_EXTERNAL_URL | Production same-origin URL | Set by hosting |
| GROQ_API_KEY | Server-side Groq access | Optional |
| GEMINI_API_KEY | Server-side Gemini access | Optional |
| OPENAI_API_KEY | Server-side OpenAI access | Optional |
| ADMIN_KEY | Protected administrative endpoints | Required for administration |
| JWT_SECRET | Authentication signing | Required in production |
| AUTH_SECRET | Shared feature authentication | Required in production |
| STRIPE_WEBHOOK_SECRET | Stripe webhook verification | Required when enabled |
| RAZORPAY_WEBHOOK_SECRET | Razorpay webhook verification | Required when enabled |
| SMTP_HOST and related SMTP variables | Contact email delivery | Optional |
| AGENT_DATA_DIR | Agent persistence location | Optional |

Additional provider keys are feature-specific. The Render blueprint documents
their deployment names. Secret values belong in environment configuration and
must never be committed.

## Build and validation

The Next.js application uses static export, unoptimized images, and trailing
slashes. The root Dockerfile packages prebuilt static files and all child
backends. Use the following checks before release.

    python scripts/verify_site_structure.py
    python -m pytest -p no:cacheprovider -o addopts= --tb=short -q --ignore=tests/static_site
    cd apps/sevenseed/frontend
    npm run lint
    npm run build
