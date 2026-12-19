"use client";
import { useEffect, useState, useRef } from "react";
import { useRouter } from "next/navigation";
import { motion, useAnimation } from "framer-motion";
import { supabase } from "@/lib/supabase";

type Gap = { type: string; severity: string; label: string; points_lost: number };
type ScoreResult = {
  score: number;
  label: string;
  color: string;
  life_insurance_pts: number;
  mortgage_debt_pts: number;
  retirement_pts: number;
  estate_planning_pts: number;
  life_stage_pts: number;
  gaps: Gap[];
  recommendations_preview: object[];
  user_id: string;
  score_id: string;
  gap_analysis?: string;
  needs?: { has_dependents: boolean; coverage_gap_usd: number; need_multiple: number };
};

const COLOR_MAP: Record<string, { ring: string; text: string; bg: string }> = {
  critical:       { ring: "#ef4444", text: "text-red-400",    bg: "bg-red-500/10" },
  underprotected: { ring: "#f97316", text: "text-orange-400", bg: "bg-orange-500/10" },
  partial:        { ring: "#eab308", text: "text-yellow-400", bg: "bg-yellow-500/10" },
  well:           { ring: "#22c55e", text: "text-green-400",  bg: "bg-green-500/10" },
  optimized:      { ring: "#a855f7", text: "text-purple-400", bg: "bg-purple-500/10" },
};

const SEVERITY_ICON: Record<string, string> = {
  critical: "🔴",
  warning: "🟡",
  info: "⚪",
};

const DIMENSIONS = [
  { key: "life_insurance_pts",  label: "Life Insurance",      max: 250 },
  { key: "mortgage_debt_pts",   label: "Mortgage Protection", max: 200 },
  { key: "retirement_pts",      label: "Retirement",          max: 200 },
  { key: "estate_planning_pts", label: "Estate Planning",     max: 150 },
  { key: "life_stage_pts",      label: "Life Stage",          max: 50  },
];

function ScoreRing({ score, color }: { score: number; color: string }) {
  const [displayed, setDisplayed] = useState(0);
  const circumference = 565;
  const targetOffset = circumference - (score / 850) * circumference;

  useEffect(() => {
    let start = 0;
    const duration = 2000;
    const startTime = performance.now();
    function animate(now: number) {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplayed(Math.round(eased * score));
      if (progress < 1) requestAnimationFrame(animate);
    }
    requestAnimationFrame(animate);
  }, [score]);

  return (
    <div className="relative w-56 h-56 mx-auto">
      <svg className="w-full h-full -rotate-90" viewBox="0 0 200 200">
        <circle cx="100" cy="100" r="90" fill="none" stroke="#1f2937" strokeWidth="12" />
        <motion.circle
          cx="100" cy="100" r="90"
          fill="none"
          stroke={color}
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: targetOffset }}
          transition={{ duration: 2, ease: "easeOut" }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-5xl font-extrabold tabular-nums">{displayed}</span>
        <span className="text-sm text-gray-400 mt-1">out of 850</span>
      </div>
    </div>
  );
}

export default function ScorePage() {
  const router = useRouter();
  const [result, setResult] = useState<ScoreResult | null>(null);
  const [signedIn, setSignedIn] = useState(false);
  const [email, setEmail] = useState("");

  useEffect(() => {
    const raw = sessionStorage.getItem("score_result");
    if (raw) setResult(JSON.parse(raw));
    const quiz = sessionStorage.getItem("quiz_email");
    if (quiz) setEmail(quiz);
    supabase().auth.getSession().then(({ data }) => setSignedIn(!!data.session));
  }, []);

  if (!result) {
    return (
      <main className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="text-gray-400 animate-pulse">Loading your score...</div>
      </main>
    );
  }

  const colors = COLOR_MAP[result.color] ?? COLOR_MAP.partial;

  return (
    <main className="min-h-screen bg-gray-950 px-4 py-12">
      <div className="max-w-2xl mx-auto space-y-10">

        {/* Score ring */}
        <motion.div
          className="text-center space-y-4"
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
        >
          <h1 className="text-3xl font-bold">Your Financial Protection Score</h1>
          <ScoreRing score={result.score} color={colors.ring} />
          <div className={`text-xl font-semibold ${colors.text}`}>{result.label}</div>
          <p className="text-gray-400 text-sm max-w-md mx-auto">
            For informational and educational purposes only. Not financial or insurance advice.
          </p>
          {result.gap_analysis && (
            <p className="text-gray-300 max-w-md mx-auto">{result.gap_analysis}</p>
          )}
          {result.needs?.has_dependents && result.needs.coverage_gap_usd > 0 && (
            <p className="text-sm text-gray-400">
              Estimated life insurance gap: <span className="text-white font-semibold">
                ${result.needs.coverage_gap_usd.toLocaleString()}</span>
            </p>
          )}
        </motion.div>

        {/* Dimension breakdown */}
        <motion.div
          className="bg-gray-900 rounded-2xl p-6 space-y-4"
          initial={{ opacity: 0, y: 24 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, delay: 0.3 }}
        >
          <h2 className="font-bold text-lg">Score Breakdown</h2>
          {DIMENSIONS.map(({ key, label, max }) => {
            const pts = result[key as keyof ScoreResult] as number;
            const pct = (pts / max) * 100;
            return (
              <div key={key} className="space-y-1">
                <div className="flex justify-between text-sm">
                  <span className="text-gray-300">{label}</span>
                  <span className="text-gray-400">{pts} / {max}</span>
                </div>
                <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
                  <motion.div
                    className="h-full rounded-full"
                    style={{ backgroundColor: pct < 40 ? "#ef4444" : pct < 70 ? "#eab308" : "#22c55e" }}
                    initial={{ width: 0 }}
                    animate={{ width: `${pct}%` }}
                    transition={{ duration: 1, delay: 0.5 }}
                  />
                </div>
              </div>
            );
          })}
        </motion.div>

        {/* Gap cards */}
        {result.gaps.length > 0 && (
          <motion.div
            className="space-y-4"
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5, delay: 0.5 }}
          >
            <h2 className="font-bold text-lg">Your Coverage Gaps</h2>
            {result.gaps.map((gap, i) => (
              <motion.div
                key={`${gap.type}-${i}`}
                className={`p-4 rounded-xl border ${
                  gap.severity === "critical"
                    ? "border-red-800 bg-red-500/5"
                    : gap.severity === "warning"
                    ? "border-yellow-800 bg-yellow-500/5"
                    : "border-gray-700 bg-gray-900"
                }`}
                initial={{ opacity: 0, x: -16 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.6 + i * 0.1 }}
              >
                <div className="flex items-start gap-3">
                  <span className="text-xl">{SEVERITY_ICON[gap.severity]}</span>
                  <div>
                    <div className="font-medium text-white">{gap.label}</div>
                    <div className="text-sm text-gray-500 mt-0.5">
                      {gap.points_lost} points below maximum
                    </div>
                  </div>
                </div>
              </motion.div>
            ))}
          </motion.div>
        )}

        {/* CTA to recommendations */}
        <motion.div
          className="text-center space-y-4"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1 }}
        >
          <h2 className="text-xl font-bold">
            See how to close your gaps →
          </h2>
          <motion.button
            onClick={() => router.push(`/recommendations?score_id=${result.score_id}&user_id=${result.user_id}`)}
            className="px-10 py-4 bg-brand-500 hover:bg-brand-600 text-white font-bold text-lg rounded-2xl transition-colors"
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.98 }}
          >
            View My Personalized Recommendations
          </motion.button>
          <div>
            <button onClick={() => router.push("/quotes")} className="text-sm text-brand-500 hover:underline">
              Compare life insurance prices side by side →
            </button>
          </div>
          <div>
            {signedIn ? (
              <button onClick={() => router.push("/dashboard")} className="text-sm text-gray-400 hover:text-gray-200">
                See your score history →
              </button>
            ) : (
              <button
                onClick={() => router.push(`/login?mode=signup&email=${encodeURIComponent(email)}`)}
                className="text-sm text-gray-400 hover:text-gray-200"
              >
                Save this score and track it over time — create a free account →
              </button>
            )}
          </div>
        </motion.div>

      </div>
    </main>
  );
}
