"""Curated Sevenseed portfolio data used by the hub API and RAG index.

Keeping this content outside main.py makes the application entry point about
composition and routing. Product copy and portfolio metadata can evolve here
without expanding the server bootstrap module.
"""

VENTURES = [
    {
        "name": "Comonk Technology",
        "sector": "AI Career Intelligence",
        "stage": "Live",
        "color": "indigo",
        "ai_stack": "LangGraph multi-agent, Groq LLaMA 3.3 70B, ChromaDB RAG, FastAPI",
        "url": "/comonk-ai/",
        "description": "Enterprise AI career platform — multi-agent counselors, ATS optimizer, mock interviews.",
    },
    {
        "name": "Sevenforce",
        "sector": "AI Workforce Automation",
        "stage": "Live",
        "color": "cyan",
        "ai_stack": "LangGraph multi-agent, 7 autonomous agents, Groq LLaMA 3.3 70B, ChromaDB",
        "url": "/sevenforce/",
        "description": "Hire a team of 7 autonomous AI employees for marketing, sales, hiring, meetings, and data.",
    },
    {
        "name": "Alpaben Vipulbhai Patel University",
        "sector": "AI Education",
        "stage": "Building",
        "color": "blue",
        "ai_stack": "Groq LLaMA, Adaptive ML, RAG Embeddings, NLP Assessment, AI Agent",
        "url": "/avpu/",
        "description": "AI-powered university — personal AI tutor, adaptive learning, AI placement matching.",
    },
    {
        "name": "Decode Forest Pharmacy",
        "sector": "AI Healthcare",
        "stage": "Building",
        "color": "emerald",
        "ai_stack": "OCR+Vision (prescription), LLM drug interactions, Recommender, Groq LLaMA, ML Forecasting",
        "url": "/pharmacy/",
        "description": "AI pharmacy — reads prescriptions, checks drug interactions, predicts refills.",
    },
    {
        "name": "Breakdown Factor Construction",
        "sector": "AI Construction",
        "stage": "Building",
        "color": "amber",
        "ai_stack": "Computer Vision (YOLO safety), ML Forecasting, LangGraph Copilot, LLM+Vision defect detection",
        "url": "/breakdown/",
        "description": "AI-driven construction — site safety monitoring, cost forecasting, defect detection.",
    },
    {
        "name": "AVP Charitable Trust",
        "sector": "AI Social Impact",
        "stage": "Building",
        "color": "rose",
        "ai_stack": "ML Analytics (needs), RAG Embeddings (beneficiary matching), LLM Reports, Anomaly Detection",
        "url": "/trust/",
        "description": "AI for good — finds where help matters, matches beneficiaries, transparent impact reporting.",
    },
    {
        "name": "AVP Emart",
        "sector": "AI E-Commerce",
        "stage": "Live",
        "color": "orange",
        "ai_stack": "Live price aggregation, ML scoring, Groq LLaMA shopping assistant, NLP reviews",
        "url": "/avp-emart/",
        "description": "AI smart-shopping — compares live prices, ML best-value scoring, LLM assistant.",
    },
    {
        "name": "Rakshak AI",
        "sector": "AI Vision Security",
        "stage": "Live",
        "color": "crimson",
        "ai_stack": "Computer Vision (Mask PPE, Face Matching, YOLO Occupancy), OpenCV, PyTorch, Groq LLaMA",
        "url": "/rakshak-ai/",
        "description": "AI-powered vision security suite — live mask PPE detection, facial attendance recognition, and YOLO chair occupancy monitoring.",
    },
]

STUDIO_KNOWLEDGE = [
    (
        "Sevenseed — About",
        "Sevenseed is an AI-native startup studio that ideates, incubates, and launches AI ventures. "
        "All eight ventures share a common AI backbone: LLM gateway, vector store, and multi-agent framework. "
        "Founded in Ahmedabad, Gujarat.",
    ),
    (
        "Shared AI Stack",
        "The portfolio combines Groq, Gemini, and OpenAI model support with LangGraph workflows, "
        "vector retrieval, FastAPI backends, and React, Next.js, or focused HTML tools.",
    ),
    (
        "Venture Ideation Process",
        "Step 1 — research the market and user problem. Step 2 — assess feasibility and the business model. "
        "Step 3 — prototype the smallest useful workflow. Step 4 — incubate it on the shared platform. "
        "Step 5 — launch, measure, and improve.",
    ),
    (
        "How to Pitch to Sevenseed",
        "We evaluate whether AI is essential to the product, whether the problem is validated, whether the "
        "founder has relevant capability, and how the product complements the portfolio. Email hello@sevenseed.in.",
    ),
    (
        "Cross-Portfolio Synergies",
        "The shared platform shortens delivery time. Comonk supports career workflows, AVPU supports learning, "
        "Decode Forest supports health tools, Breakdown Factor supports construction, AVP Trust supports social "
        "impact, AVP Emart supports shopping, Rakshak AI supports safety, and Sevenforce supports operations.",
    ),
    (
        "Business Model",
        "Revenue can come from venture subscriptions, consulting, CSR partnerships, and commerce. "
        "Each venture is responsible for presenting its current pricing and availability.",
    ),
    (
        "AI Ethics Policy",
        "Sevenseed prioritizes transparent output, privacy-aware data handling, human review for high-stakes "
        "decisions, and clear boundaries between demonstrations and connected services.",
    ),
    (
        "Technology Investment Thesis",
        "Sevenseed focuses on applied AI products for education, healthcare, construction, commerce, "
        "career development, operations, safety, and social impact.",
    ),
]

VENTURE_IDEAS = [
    {
        "name": "AgriAI — Smart Farming",
        "sector": "Agriculture",
        "market": "India agriculture",
        "ai_angle": "Crop health analysis, weather-aware planning, price signals, and yield forecasting",
        "fit": "High — complements rural impact programs",
    },
    {
        "name": "LegalAI — Document Automation",
        "sector": "Legal Tech",
        "market": "India legal services",
        "ai_angle": "Contract drafting, clause extraction, research retrieval, and case tracking",
        "fit": "High — reuses document and retrieval capabilities",
    },
    {
        "name": "FinBot — SME Finance AI",
        "sector": "FinTech",
        "market": "India MSMEs",
        "ai_angle": "Cash-flow analysis, bookkeeping assistance, and tax document workflows",
        "fit": "Medium-High — complements commerce tools",
    },
    {
        "name": "TravelAI — Itinerary Planner",
        "sector": "Travel Tech",
        "market": "Travel planning",
        "ai_angle": "Itinerary generation, local knowledge retrieval, price comparison, and travel document guidance",
        "fit": "Medium — a consumer planning workflow",
    },
    {
        "name": "HRBot — AI Recruitment",
        "sector": "HR Tech",
        "market": "Recruiting teams",
        "ai_angle": "Job matching, interview practice, structured evaluation, and onboarding assistance",
        "fit": "Very High — extends Comonk and Sevenforce capabilities",
    },
]
