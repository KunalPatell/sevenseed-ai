"use client";

import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { Sparkles, Briefcase, Bell, Mic, BookOpen, Award, FileCheck, Send, Trophy, LogIn } from "lucide-react";
import { GlowCard } from "@/components/GlowCard";
import { authApi } from "@/lib/api";
import type { ComonkUser } from "@/lib/auth";
import type { PanelId } from "@/lib/panels";

const TIPS = [
  "Tailor your resume's keywords to each job description — ATS systems reward exact matches.",
  "Follow up on applications after 5-7 business days if you haven't heard back.",
  "Quantify your achievements: 'increased X by Y%' beats 'responsible for X' every time.",
  "Your LinkedIn headline is prime real estate — make it about impact, not just your title.",
  "Practice the STAR method (Situation, Task, Action, Result) before every interview.",
];

interface Summary {
  signed_in: boolean;
  applications?: { total: number; by_status: Record<string, number>; followups_due: number };
  interviews?: { sessions: number; scored: number; average_score: number | null };
  learning?: { total: number; done: number };
  profile?: { complete: number; of: number; missing: string[] };
}

const STAGES: [string, string][] = [
  ["saved", "Saved"], ["applied", "Applied"], ["replied", "Replied"],
  ["interview", "Interview"], ["offer", "Offer"], ["rejected", "Rejected"],
];

const MISSING_LABEL: Record<string, string> = {
  name: "your name", target_role: "a target role", city: "your city",
  skills: "your skills", resume: "your resume", phone: "a phone number",
};

export function OverviewPanel({
  user,
  onNavigate,
}: {
  user: ComonkUser | null;
  onNavigate: (id: PanelId) => void;
}) {
  const [tip] = useState(() => TIPS[Math.floor(Math.random() * TIPS.length)]);
  const [s, setS] = useState<Summary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    authApi("GET", "/api/me/summary")
      .then((d: Summary) => setS(d))
      .catch((e: Error) => setError(e.message));
  }, [user]);

  const signedIn = !!s?.signed_in;
  const apps = s?.applications;
  const iv = s?.interviews;
  const learn = s?.learning;
  const prof = s?.profile;
  const pct = prof ? Math.round((100 * prof.complete) / prof.of) : 0;

  const kpis: { label: string; value: string; sub?: string; icon: typeof Briefcase; action: PanelId; hot?: boolean }[] = [
    { label: "Applications tracked", value: apps ? String(apps.total) : "—", icon: Briefcase, action: "tracker",
      sub: apps ? `${apps.by_status.interview || 0} interviews · ${apps.by_status.offer || 0} offers` : undefined },
    { label: "Follow-ups due", value: apps ? String(apps.followups_due) : "—", icon: Bell, action: "tracker",
      sub: apps?.followups_due ? "Send a polite nudge today" : "Nothing due", hot: !!apps?.followups_due },
    { label: "Mock interviews", value: iv ? String(iv.sessions) : "—", icon: Mic, action: "interview",
      sub: iv?.average_score != null ? `Average score ${iv.average_score}` : "No scored answers yet" },
    { label: "Learning done", value: learn ? `${learn.done}/${learn.total}` : "—", icon: BookOpen, action: "learning",
      sub: learn?.total ? undefined : "Start a learning plan" },
  ];

  const achievements = [
    { label: "First application", icon: Send, ok: (apps?.total || 0) >= 1 },
    { label: "10 applications", icon: Briefcase, ok: (apps?.total || 0) >= 10 },
    { label: "First interview", icon: Mic, ok: (apps?.by_status.interview || 0) >= 1 },
    { label: "5 mock interviews", icon: Mic, ok: (iv?.sessions || 0) >= 5 },
    { label: "First offer", icon: Trophy, ok: (apps?.by_status.offer || 0) >= 1 },
    { label: "5 skills learned", icon: BookOpen, ok: (learn?.done || 0) >= 5 },
    { label: "Profile complete", icon: FileCheck, ok: !!prof && prof.complete === prof.of },
    { label: "Verified", icon: Award, ok: !!user?.is_verified },
  ];

  return (
    <div className="flex flex-col gap-5">
      {!signedIn && s && (
        <GlowCard className="tcard flex flex-col md:flex-row md:items-center gap-4">
          <div className="flex-1">
            <p className="font-black text-base">Track your whole job search in one place</p>
            <p className="text-sm text-[#9090b0] mt-1">
              Sign in to save applications, get follow-up reminders, keep your mock interview scores and build a learning plan.
              Your progress is saved and works on any device.
            </p>
          </div>
          <a
            href="/account/?next=/comonk-ai/app/"
            className="flex items-center gap-2 text-sm font-bold text-white px-4 py-2.5 rounded-xl no-underline shrink-0"
            style={{ background: "linear-gradient(115deg, var(--primary), var(--secondary))" }}
          >
            <LogIn className="h-4 w-4" /> Sign in with Sevenseed
          </a>
        </GlowCard>
      )}

      <div className="grid md:grid-cols-3 gap-5">
        <GlowCard className="tcard md:col-span-1 flex flex-col items-center justify-center text-center">
          <div className="relative h-28 w-28">
            <svg viewBox="0 0 100 100" className="h-28 w-28 -rotate-90" aria-hidden="true">
              <circle cx="50" cy="50" r="42" fill="none" stroke="var(--bg-3)" strokeWidth="8" />
              <motion.circle
                cx="50" cy="50" r="42" fill="none" stroke="url(#scoreGrad)" strokeWidth="8" strokeLinecap="round"
                strokeDasharray={2 * Math.PI * 42}
                initial={{ strokeDashoffset: 2 * Math.PI * 42 }}
                animate={{ strokeDashoffset: 2 * Math.PI * 42 * (1 - pct / 100) }}
                transition={{ duration: 1.0, ease: "easeOut" }}
              />
              <defs>
                <linearGradient id="scoreGrad" x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0%" stopColor="var(--primary)" />
                  <stop offset="100%" stopColor="var(--secondary)" />
                </linearGradient>
              </defs>
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-2xl font-black">{signedIn ? `${pct}%` : "—"}</span>
            </div>
          </div>
          <p className="text-xs font-bold text-[#9090b0] mt-3">Profile complete</p>
          {signedIn && prof && prof.missing.length > 0 && (
            <button
              onClick={() => onNavigate("resume-studio")}
              className="text-[11px] text-[#a78bfa] mt-1 bg-transparent border-none cursor-pointer"
            >
              Add {prof.missing.slice(0, 2).map((m) => MISSING_LABEL[m] || m).join(" and ")}
            </button>
          )}
        </GlowCard>

        <GlowCard className="tcard md:col-span-2 flex flex-col justify-center">
          <div className="flex items-center gap-2 mb-2">
            <Sparkles className="h-4 w-4 text-[#a78bfa]" />
            <p className="text-xs font-bold uppercase tracking-wide text-[#55556a]">Today&apos;s Career Tip</p>
          </div>
          <p className="text-sm leading-relaxed">{tip}</p>
          {error && <p className="text-xs text-[#f87171] mt-3">Couldn&apos;t load your progress: {error}</p>}
        </GlowCard>
      </div>

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((k) => (
          <button
            key={k.label}
            onClick={() => onNavigate(k.action)}
            className={`tcard text-left cursor-pointer transition-all ${k.hot ? "ring-1 ring-[#f59e0b]/60" : ""}`}
          >
            <k.icon className={`h-5 w-5 mb-2 ${k.hot ? "text-[#f59e0b]" : "text-[#a78bfa]"}`} />
            <p className="text-2xl font-black">{signedIn ? k.value : "—"}</p>
            <p className="text-xs text-[#9090b0] mt-0.5">{k.label}</p>
            {signedIn && k.sub && <p className="text-[11px] text-[#55556a] mt-1">{k.sub}</p>}
          </button>
        ))}
      </div>

      {signedIn && apps && (
        <div className="tcard">
          <div className="flex items-center justify-between mb-3">
            <p className="text-xs font-bold uppercase tracking-wide text-[#55556a]">Your pipeline</p>
            <button onClick={() => onNavigate("tracker")} className="text-xs text-[#a78bfa] bg-transparent border-none cursor-pointer">
              Open tracker →
            </button>
          </div>
          {apps.total === 0 ? (
            <p className="text-sm text-[#9090b0]">
              No applications yet. Add companies you&apos;re applying to and Comonk reminds you when it&apos;s time to follow up.
            </p>
          ) : (
            <div className="grid grid-cols-3 sm:grid-cols-6 gap-2">
              {STAGES.map(([key, label]) => (
                <div key={key} className="rounded-xl bg-white/[0.03] border border-white/5 p-3 text-center">
                  <p className="text-xl font-black">{apps.by_status[key] || 0}</p>
                  <p className="text-[11px] text-[#9090b0]">{label}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="tcard">
        <p className="text-xs font-bold uppercase tracking-wide text-[#55556a] mb-3">Quick Actions</p>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
          {([
            ["Ask AI Counselor", "counselor"],
            ["Practice Interview", "interview"],
            ["Check ATS Score", "ats"],
            ["Find Companies", "targets"],
          ] as [string, PanelId][]).map(([label, id]) => (
            <button
              key={id}
              onClick={() => onNavigate(id)}
              className="text-xs font-semibold text-left px-3 py-2.5 rounded-lg bg-white/5 hover:bg-white/10 border border-white/5 cursor-pointer transition-colors"
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {signedIn && (
        <div className="tcard">
          <p className="text-xs font-bold uppercase tracking-wide text-[#55556a] mb-3">Milestones</p>
          <div className="grid grid-cols-4 sm:grid-cols-8 gap-3">
            {achievements.map((a) => (
              <div key={a.label} className="flex flex-col items-center gap-1.5 text-center" title={a.ok ? "Reached" : "Not yet"}>
                <div
                  className={`h-11 w-11 rounded-full flex items-center justify-center border ${
                    a.ok ? "border-[#7c3aed]/40 bg-[#7c3aed]/15 text-[#a78bfa]" : "border-white/5 bg-white/[0.02] text-[#3a3a4a]"
                  }`}
                >
                  <a.icon className="h-4 w-4" />
                </div>
                <span className="text-[9px] text-[#55556a] leading-tight">{a.label}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
