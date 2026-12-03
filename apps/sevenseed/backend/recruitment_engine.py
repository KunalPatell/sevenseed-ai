# -*- coding: utf-8 -*-
"""
Comonk AI — Recruitment Intelligence, Verified IT/AIML Directory & ATS Matcher Engine
Synthesized from E:\\Project\\comonk and E:\\Project\\resume-jd-matcher.
Provides:
1. Vetted Ahmedabad, GIFT City, and National IT/AIML Employers Directory.
2. 40+ Canonical Skill Taxonomy ATS Matcher (offline-first lexical + BYOK LLM).
3. Google XYZ Formula Bullet Recommender.
4. Indian CTC to In-Hand Monthly Salary Calculator (FY 2025-26 Tax Regimes).
"""
from __future__ import annotations

import re
import math
from typing import List, Dict, Any, Optional

# ── Canonical Tech Skill Taxonomy (Ported from resume-jd-matcher) ──────────────
SKILL_TAXONOMY: Dict[str, List[str]] = {
    "Python": ["python", "py"],
    "JavaScript": ["javascript", "js", "ecmascript"],
    "TypeScript": ["typescript", "ts"],
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs", "next js"],
    "Node.js": ["node.js", "nodejs", "node js"],
    "HTML/CSS": ["html", "css", "tailwind", "tailwindcss", "sass"],
    "FastAPI": ["fastapi"],
    "Flask": ["flask"],
    "REST APIs": ["rest api", "rest apis", "restful", "api integration", "graphql"],
    "SQL": ["sql", "mysql", "mariadb"],
    "PostgreSQL": ["postgresql", "postgres", "pg"],
    "Supabase": ["supabase"],
    "Firebase": ["firebase", "firestore"],
    "Vector DB": ["vector database", "vector db", "pgvector", "pinecone", "chroma", "faiss", "weaviate", "qdrant"],
    "Embeddings": ["embedding", "embeddings", "sentence-transformers", "minilm"],
    "RAG": ["rag", "retrieval augmented", "retrieval-augmented generation"],
    "LLM APIs": ["llm", "openai", "gpt-4", "claude", "gemini", "anthropic", "chatgpt", "groq", "deepseek"],
    "LangChain": ["langchain", "langgraph", "llamaindex"],
    "AI Agents": ["ai agent", "ai agents", "agentic", "multi-agent", "swarm", "autonomous agent"],
    "Prompt Engineering": ["prompt engineering", "prompting", "structured output", "few-shot"],
    "Automation": ["automation", "workflow", "n8n", "zapier", "make.com", "playwright", "selenium"],
    "NLP": ["nlp", "natural language", "tokenization", "spacy", "bert"],
    "Machine Learning": ["machine learning", "ml", "scikit-learn", "sklearn", "xgboost"],
    "Deep Learning": ["deep learning", "tensorflow", "pytorch", "keras", "cnn", "transformer"],
    "Computer Vision": ["computer vision", "opencv", "yolo", "yolov8", "object detection", "segmentation", "litert"],
    "Git & GitHub": ["git", "github", "gitlab", "version control", "pr"],
    "Docker & Containers": ["docker", "container", "dockerfile", "containerization"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Cloud Architecture": ["aws", "gcp", "azure", "cloud", "s3", "ec2", "lambda", "render", "vercel"],
    "CI/CD": ["ci/cd", "continuous integration", "github actions", "jenkins"],
    "Microservices": ["microservices", "distributed systems", "event-driven", "kafka", "rabbitmq"],
    "System Design": ["system design", "scalability", "load balancing", "high availability", "caching", "redis"],
    "Pandas & NumPy": ["pandas", "numpy", "data analysis", "data preprocessing"],
}

# No employer directory: the old list named real companies with guessed HR emails and
# invented open roles. Search real openings on job boards or company career pages.
VERIFIED_COMPANIES: List[Dict[str, Any]] = []


class RecruitmentEngine:
    """Core career matching, company search, and resume optimization engine."""

    def __init__(self):
        self.skill_taxonomy = SKILL_TAXONOMY
        self.companies = VERIFIED_COMPANIES

    def _extract_skills_from_text(self, text: str) -> set[str]:
        """Scans free text and returns canonical skills present."""
        low = " " + text.lower() + " "
        found = set()
        for canon, aliases in self.skill_taxonomy.items():
            for alias in aliases:
                # Use word-boundary-aware search
                pattern = r'(?:\b|_)' + re.escape(alias) + r'(?:\b|_)'
                if re.search(pattern, low):
                    found.add(canon)
                    break
        return found

    def _tokenize(self, text: str) -> set[str]:
        words = re.findall(r'[a-zA-Z0-9+#.]+', text.lower())
        return {w for w in words if len(w) > 2}

    def _jaccard_similarity(self, a: str, b: str) -> float:
        ta, tb = self._tokenize(a), self._tokenize(b)
        if not ta or not tb:
            return 0.0
        return len(ta & tb) / len(ta | tb)

    @staticmethod
    def _evidence(text: str, aliases: List[str], limit: int = 1) -> List[str]:
        """Sentences from the text that mention one of the aliases (the proof behind each finding)."""
        out = []
        for sent in re.split(r"(?<=[.!?;])\s+|\n+", text or ""):
            low = sent.lower()
            if any(re.search(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", low) for a in aliases):
                out.append(sent.strip()[:240])
                if len(out) >= limit:
                    break
        return out

    def analyze_resume_fit(self, resume_text: str, jd_text: str) -> Dict[str, Any]:
        """Skill coverage of the job description by the resume, with the sentences that show it.

        Every matched skill quotes the resume line that shows it, and every missing skill
        quotes the job-description line that asks for it. Nothing is assumed: if no known
        skills are found in the job description, there is no score.
        """
        jd_skills = self._extract_skills_from_text(jd_text or "")
        res_skills = self._extract_skills_from_text(resume_text or "")
        if not jd_skills:
            return {"status": "no_skills_found", "ats_score": None, "matched_skills": [], "missing_skills": [],
                    "message": "No skills from our list were found in the job description, so there is nothing to score. "
                               "Paste the full description, including the requirements section."}

        matched = sorted(jd_skills & res_skills)
        missing = sorted(jd_skills - res_skills)
        coverage_ratio = len(matched) / len(jd_skills)
        lexical_sim = self._jaccard_similarity(resume_text, jd_text)
        ats_score = round(100 * (0.70 * coverage_ratio + 0.30 * lexical_sim))

        if ats_score >= 82:
            verdict, verdict_badge = "Strong match: the resume covers most skills the role asks for", "EXCELLENT"
        elif ats_score >= 65:
            verdict, verdict_badge = "Good match: a few skills the role asks for are not shown", "COMPETITIVE"
        elif ats_score >= 45:
            verdict, verdict_badge = "Partial match: several required skills are not shown", "MODERATE"
        else:
            verdict, verdict_badge = "Low match: most required skills are not shown in the resume", "REVISION NEEDED"

        def aliases(skill):
            return SKILL_TAXONOMY.get(skill, [skill.lower()])

        evidence = {
            "matched": [{"skill": s, "resume_says": self._evidence(resume_text, aliases(s))} for s in matched],
            "missing": [{"skill": s, "job_asks": self._evidence(jd_text, aliases(s))} for s in missing],
        }
        # Templates only: the numbers must come from the candidate's real work.
        xyz_bullets = [{"skill": s, "bullet": f"Used {s} to [what you built], which [result you measured, e.g. cut X by Y%] for [who or how many]."}
                       for s in missing[:3]]

        res_low, jd_low = (resume_text or "").lower(), (jd_text or "").lower()
        keyword_coverage, stuffed_warnings = [], []
        for skill in sorted(jd_skills):
            al = aliases(skill)
            res_count = sum(len(re.findall(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", res_low)) for a in al)
            jd_count = sum(len(re.findall(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", jd_low)) for a in al)
            status = "missing" if res_count == 0 else ("stuffed" if res_count > 4 and res_count > max(3, jd_count * 2) else "optimal")
            keyword_coverage.append({"skill": skill, "resume_count": res_count, "jd_count": jd_count, "status": status})
            if status == "stuffed":
                stuffed_warnings.append(f"'{skill}' appears {res_count} times in your resume vs {jd_count} in the job description. "
                                        "Two or three natural mentions read better.")

        return {
            "status": "success",
            "ats_score": ats_score,
            "score_method": "70% share of the job's skills shown in the resume + 30% word overlap. An estimate, not any employer's ATS.",
            "verdict": verdict,
            "verdict_badge": verdict_badge,
            "matched_skills": matched,
            "missing_skills": missing,
            "evidence": evidence,
            "total_jd_skills_found": len(jd_skills),
            "lexical_similarity_pct": round(lexical_sim * 100, 1),
            "keyword_coverage": keyword_coverage,
            "anti_stuffing_warnings": stuffed_warnings,
            "stuffing_risk": "HIGH" if stuffed_warnings else "LOW",
            "google_xyz_recommendations": xyz_bullets,
        }

    def search_companies(self, query: str = "", category: str = "", location: str = "", city: str = "") -> List[Dict[str, Any]]:
        """Filter verified IT/AIML tech companies."""
        q = query.lower().strip()
        cat = category.lower().strip()
        loc = (location or city).lower().strip()

        results = []
        for c in self.companies:
            match_q = (not q) or (q in c["name"].lower() or q in " ".join(c["open_roles"]).lower() or q in " ".join(c["tech_stack"]).lower())
            match_cat = (not cat) or (cat in c["category"].lower())
            match_loc = (not loc) or (loc in c["location"].lower() or loc in c.get("hub", "").lower())

            if match_q and match_cat and match_loc:
                results.append(c)
        return results

    def calculate_in_hand_salary(self, ctc_annual: float, regime: str = "new") -> Dict[str, Any]:
        """
        Computes monthly in-hand take-home salary from Annual Gross CTC under India FY 2025-26 rules.
        """
        ctc = float(ctc_annual)

        # Standard employee benefits deductions
        basic_annual = ctc * 0.40  # Typically 40% of CTC
        epf_annual = min(basic_annual * 0.12, 21600.0)  # Employee PF
        gratuity_annual = basic_annual * (15 / 26) / 12  # Statutory Gratuity provision
        prof_tax_annual = 2400.0  # Professional tax (~₹200/mo)

        # Taxable income calculation
        if regime.lower() == "new":
            std_deduction = 75000.0  # FY 2025-26 Budget revised standard deduction
            taxable_income = max(0.0, ctc - std_deduction)

            # New Regime Slabs (FY 2025-26)
            # Up to 3L: Nil, 3-7L: 5%, 7-10L: 10%, 10-12L: 15%, 12-15L: 20%, >15L: 30%
            tax = 0.0
            if taxable_income <= 700000.0:
                tax = 0.0  # Section 87A rebate makes tax up to 7L zero
            else:
                if taxable_income > 1500000:
                    tax += (taxable_income - 1500000) * 0.30
                    taxable_income = 1500000
                if taxable_income > 1200000:
                    tax += (taxable_income - 1200000) * 0.20
                    taxable_income = 1200000
                if taxable_income > 1000000:
                    tax += (taxable_income - 1000000) * 0.15
                    taxable_income = 1000000
                if taxable_income > 700000:
                    tax += (taxable_income - 700000) * 0.10
                    taxable_income = 700000
                if taxable_income > 300000:
                    tax += (taxable_income - 300000) * 0.05
        else:
            # Old Regime (allows 80C, 80D, HRA etc)
            std_deduction = 50000.0
            taxable_income = max(0.0, ctc - std_deduction - epf_annual)
            tax = 0.0
            if taxable_income <= 500000.0:
                tax = 0.0
            else:
                if taxable_income > 1000000:
                    tax += (taxable_income - 1000000) * 0.30
                    taxable_income = 1000000
                if taxable_income > 500000:
                    tax += (taxable_income - 500000) * 0.20
                    taxable_income = 500000
                if taxable_income > 250000:
                    tax += (taxable_income - 250000) * 0.05

        # 4% Health & Education Cess
        cess = tax * 0.04
        total_tax_annual = tax + cess

        # Total deductions
        total_deductions_annual = epf_annual + gratuity_annual + prof_tax_annual + total_tax_annual
        net_inhand_annual = max(0.0, ctc - total_deductions_annual)
        net_inhand_monthly = round(net_inhand_annual / 12.0)

        return {
            "status": "success",
            "annual_ctc": f"₹{int(ctc):,}",
            "monthly_in_hand": f"₹{int(net_inhand_monthly):,}",
            "monthly_in_hand_numeric": net_inhand_monthly,
            "annual_in_hand": f"₹{int(net_inhand_annual):,}",
            "breakdown": {
                "monthly_gross": f"₹{int(ctc / 12):,}",
                "monthly_epf": f"₹{int(epf_annual / 12):,}",
                "monthly_tax_tds": f"₹{int(total_tax_annual / 12):,}",
                "monthly_prof_tax": f"₹{int(prof_tax_annual / 12):,}",
                "monthly_gratuity": f"₹{int(gratuity_annual / 12):,}"
            },
            "tax_regime": regime.upper(),
            "effective_tax_rate": f"{round((total_tax_annual / ctc) * 100, 1)}%" if ctc > 0 else "0%"
        }


# Singleton instance
_recruitment_instance = RecruitmentEngine()

def get_recruitment_engine() -> RecruitmentEngine:
    return _recruitment_instance
