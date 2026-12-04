// Curated map of the Super-Suite's tools, grouped by domain. Forms are generated
// from the live OpenAPI schema (see schema.ts) — this file only supplies the
// human framing: which endpoint, its friendly name, blurb, icon, and group.
//
// Planned tools that are not built yet are left out on purpose.

export interface Tool {
  path: string;
  method: "GET" | "POST";
  label: string;
  desc: string;
  icon: string; // Font Awesome 6 class (without the "fas ")
}

export interface Group {
  id: string;
  label: string;
  icon: string;
  accent: string; // hex
  tools: Tool[];
}

export const GROUPS: Group[] = [
  {
    id: "career",
    label: "Career Intelligence",
    icon: "fa-briefcase",
    accent: "#8b5cf6",
    tools: [
      { path: "/api/career-roadmap", method: "POST", label: "Career Roadmap", desc: "A personalised skill-by-skill roadmap to your target role.", icon: "fa-route" },
      { path: "/api/mock-interview", method: "POST", label: "Mock Interview", desc: "Role-specific interview questions to practise with.", icon: "fa-comments" },
      { path: "/api/ats-optimize", method: "POST", label: "ATS Optimizer", desc: "Rewrites a resume to pass applicant-tracking systems.", icon: "fa-file-circle-check" },
      { path: "/api/linkedin-optimize", method: "POST", label: "LinkedIn Optimizer", desc: "Sharpens your LinkedIn About section for a target role.", icon: "fa-linkedin" },
      { path: "/api/analyze-jd", method: "POST", label: "JD Analyzer", desc: "Matches your skills to a job description and flags gaps.", icon: "fa-magnifying-glass-chart" },
      { path: "/api/cover-letter", method: "POST", label: "Cover Letter Writer", desc: "Drafts a tailored cover letter for a specific role.", icon: "fa-envelope-open-text" },
      { path: "/api/cheat-sheet", method: "POST", label: "Tech Cheat Sheet", desc: "A quick-reference cheat sheet for any technology + level.", icon: "fa-layer-group" },
      { path: "/api/visual-roadmap", method: "POST", label: "Visual Learning Roadmap", desc: "A time-boxed learning plan for a role.", icon: "fa-diagram-project" },
      { path: "/api/grammar-check", method: "POST", label: "Grammar Check", desc: "Cleans up any text, in your chosen language.", icon: "fa-spell-check" },
      { path: "/api/salary-insights", method: "GET", label: "Salary Insights", desc: "An AI estimate of salary ranges for a role and city. Not survey data.", icon: "fa-indian-rupee-sign" },
      { path: "/api/live-jobs", method: "GET", label: "Live Jobs", desc: "Remote job openings from RemoteOK, filtered by your skills.", icon: "fa-list-check" },
      { path: "/api/jobs/match", method: "POST", label: "Live Job Matcher", desc: "Live remote listings from public job boards, ranked by how many of your skills they mention.", icon: "fa-bolt" },
      { path: "/api/quiz/generate", method: "POST", label: "Quiz Generator", desc: "A multiple-choice quiz on any topic, with answers and explanations.", icon: "fa-circle-question" },
      { path: "/api/exam/practice", method: "POST", label: "Exam Practice Task", desc: "An original practice task in the style of IELTS, PTE, GRE and more.", icon: "fa-pen-to-square" },
      { path: "/api/free-resources", method: "GET", label: "Free Learning Resources", desc: "Curated free courses & material.", icon: "fa-graduation-cap" },
    ],
  },
  {
    id: "growth",
    label: "Growth & Outreach",
    icon: "fa-rocket",
    accent: "#06b6d4",
    tools: [
      { path: "/api/outreach/verify-email", method: "POST", label: "Email Deliverability", desc: "MX + SMTP check before you send cold email.", icon: "fa-at" },
      { path: "/api/outreach/sequence", method: "POST", label: "Outreach Sequence", desc: "A 3-step multi-channel cold outreach drip.", icon: "fa-diagram-successor" },
      { path: "/api/ba/prd", method: "POST", label: "PRD / BRD Generator", desc: "Turns a concept into a structured product/requirements doc.", icon: "fa-file-lines" },
    ],
  },
  {
    id: "hiring",
    label: "Hiring & HR",
    icon: "fa-user-tie",
    accent: "#f59e0b",
    tools: [
      { path: "/api/hiring/questions", method: "POST", label: "Interview Kit", desc: "Role + level based technical interview questions.", icon: "fa-clipboard-question" },
      { path: "/api/hiring/evaluate", method: "POST", label: "Answer Evaluator", desc: "Five simple text checks on a candidate answer. You judge the content.", icon: "fa-ranking-star" },
    ],
  },
  {
    id: "biz",
    label: "Meetings, Docs & Support",
    icon: "fa-file-signature",
    accent: "#a855f7",
    tools: [
      { path: "/api/meeting/summarize", method: "POST", label: "Meeting Notetaker", desc: "Decisions and owner-tagged action items picked from your transcript.", icon: "fa-microphone-lines" },
      { path: "/api/support/ticket", method: "POST", label: "Support Reply Drafter", desc: "Triages a customer message and drafts a reply for you to review.", icon: "fa-headset" },
    ],
  },
  {
    id: "live",
    label: "Live Data",
    icon: "fa-signal",
    accent: "#22c55e",
    tools: [
      { path: "/api/crypto/prices", method: "GET", label: "Crypto Prices", desc: "Live coin prices and 24h change from CoinGecko.", icon: "fa-coins" },
    ],
  },
];

export const TOTAL_TOOLS = GROUPS.reduce((n, g) => n + g.tools.length, 0);
