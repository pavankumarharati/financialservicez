"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { supabase, authHeader } from "@/lib/supabase";

type Gap = { type: string; severity: string; label: string };
type ScoreRow = {
  id: string;
  score: number;
  label: string;
  color: string;
  life_insurance_pts: number;
  mortgage_debt_pts: number;
  retirement_pts: number;
  estate_planning_pts: number;
  life_stage_pts: number;
  gaps: Gap[];
  created_at: string;
};

const COLORS: Record<string, string> = {
  critical: "#ef4444",
  underprotected: "#f97316",
  partial: "#eab308",
  well: "#22c55e",
  optimized: "#a855f7",
};

const DIMENSIONS = [
  { key: "life_insurance_pts", label: "Life Insurance", max: 250 },
  { key: "mortgage_debt_pts", label: "Mortgage Protection", max: 200 },
  { key: "retirement_pts", label: "Retirement", max: 200 },
  { key: "estate_planning_pts", label: "Estate Planning", max: 150 },
  { key: "life_stage_pts", label: "Life Stage", max: 50 },
] as const;

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

/** Score over time. Plain SVG so there is no chart library to load. */
function ScoreChart({ scores }: { scores: ScoreRow[] }) {
  const W = 600, H = 220, PAD = 36;
  const x = (i: number) =>
    scores.length === 1 ? W / 2 : PAD + (i * (W - 2 * PAD)) / (scores.length - 1);
  const y = (s: number) => H - PAD - (s / 850) * (H - 2 * PAD);
  const path = scores.map((s, i) => `${i ? "L" : "M"}${x(i)},${y(s.score)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Protection Score over time">
      {[0, 300, 500, 650, 850].map((t) => (
        <g key={t}>
          <line x1={PAD} x2={W - PAD} y1={y(t)} y2={y(t)} stroke="#1f2937" strokeWidth="1" />
          <text x={PAD - 6} y={y(t) + 4} textAnchor="end" fontSize="11" fill="#6b7280">{t}</text>
        </g>
      ))}
      {scores.length > 1 && <path d={path} fill="none" stroke="#22c55e" strokeWidth="2.5" />}
      {scores.map((s, i) => (
        <g key={s.id}>
          <circle cx={x(i)} cy={y(s.score)} r="5" fill={COLORS[s.color] ?? "#22c55e"} />
          <title>{`${formatDate(s.created_at)}: ${s.score}`}</title>
        </g>
      ))}
    </svg>
  );
}

export default function DashboardPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [confirmed, setConfirmed] = useState(true);
  const [scores, setScores] = useState<ScoreRow[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      const { data } = await supabase().auth.getSession();
      if (!data.session) {
        router.replace("/login");
        return;
      }
      try {
        const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/me/scores`, {
          headers: await authHeader(),
        });
        if (res.status === 401) {
          router.replace("/login");
          return;
        }
        if (!res.ok) throw new Error();
        const body = await res.json();
        setEmail(body.email);
        setConfirmed(body.email_confirmed);
        setScores(body.scores);
      } catch {
        setError("Could not load your scores. Please try again.");
        setScores([]);
      }
    })();
  }, [router]);

  async function signOut() {
    await supabase().auth.signOut();
    router.push("/");
  }

  if (scores === null) {
    return (
      <main className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="text-gray-400 animate-pulse">Loading your history...</div>
      </main>
    );
  }

  const latest = scores[scores.length - 1];
  const previous = scores.length > 1 ? scores[scores.length - 2] : null;
  const change = latest && previous ? latest.score - previous.score : null;

  return (
    <main className="min-h-screen bg-gray-950 px-4 py-12">
      <div className="max-w-2xl mx-auto space-y-8">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold">Your Protection Score</h1>
            <p className="text-sm text-gray-500">{email}</p>
          </div>
          <button onClick={signOut} className="text-sm text-gray-400 hover:text-gray-200">Sign out</button>
        </div>

        {error && <p className="text-red-400 text-sm">{error}</p>}
        {!confirmed && (
          <p className="text-yellow-400 text-sm">Confirm your email to link your past quiz results.</p>
        )}

        {!latest ? (
          <div className="bg-gray-900 rounded-2xl p-8 text-center space-y-4">
            <p className="text-gray-300">No scores yet. Take the 60-second quiz to get your first one.</p>
            <button
              onClick={() => router.push("/quiz")}
              className="px-8 py-3 bg-brand-500 hover:bg-brand-600 text-white font-bold rounded-xl"
            >
              Get my score
            </button>
          </div>
        ) : (
          <>
            <div className="bg-gray-900 rounded-2xl p-6 flex items-end justify-between">
              <div>
                <div className="text-5xl font-extrabold tabular-nums">{latest.score}</div>
                <div className="font-semibold" style={{ color: COLORS[latest.color] }}>{latest.label}</div>
                <div className="text-xs text-gray-500 mt-1">as of {formatDate(latest.created_at)}</div>
              </div>
              {change !== null && (
                <div className={`text-lg font-bold ${change >= 0 ? "text-green-400" : "text-red-400"}`}>
                  {change >= 0 ? "▲" : "▼"} {Math.abs(change)} since last time
                </div>
              )}
            </div>

            <div className="bg-gray-900 rounded-2xl p-6 space-y-2">
              <h2 className="font-bold">Score over time</h2>
              <ScoreChart scores={scores} />
            </div>

            <div className="bg-gray-900 rounded-2xl p-6 space-y-4">
              <h2 className="font-bold">Latest breakdown</h2>
              {DIMENSIONS.map(({ key, label, max }) => {
                const pts = latest[key];
                const pct = (pts / max) * 100;
                return (
                  <div key={key} className="space-y-1">
                    <div className="flex justify-between text-sm">
                      <span className="text-gray-300">{label}</span>
                      <span className="text-gray-400">{pts} / {max}</span>
                    </div>
                    <div className="h-2 bg-gray-800 rounded-full overflow-hidden">
                      <div
                        className="h-full rounded-full"
                        style={{ width: `${pct}%`, backgroundColor: pct < 40 ? "#ef4444" : pct < 70 ? "#eab308" : "#22c55e" }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>

            {latest.gaps?.length > 0 && (
              <div className="bg-gray-900 rounded-2xl p-6 space-y-3">
                <h2 className="font-bold">Open gaps</h2>
                {latest.gaps.map((g, i) => (
                  <div key={i} className="text-sm text-gray-300">
                    {g.severity === "critical" ? "🔴" : g.severity === "warning" ? "🟡" : "⚪"} {g.label}
                  </div>
                ))}
              </div>
            )}

            <div className="bg-gray-900 rounded-2xl p-6 space-y-2">
              <h2 className="font-bold">History</h2>
              {[...scores].reverse().map((s) => (
                <div key={s.id} className="flex justify-between text-sm border-b border-gray-800 py-2 last:border-0">
                  <span className="text-gray-400">{formatDate(s.created_at)}</span>
                  <span className="font-semibold" style={{ color: COLORS[s.color] }}>{s.score} · {s.label}</span>
                </div>
              ))}
            </div>

            <div className="text-center">
              <button
                onClick={() => router.push("/quiz")}
                className="px-8 py-3 bg-brand-500 hover:bg-brand-600 text-white font-bold rounded-xl"
              >
                Retake the quiz
              </button>
              <p className="text-xs text-gray-500 mt-2">Life changed? A new job, a home or a baby can change your score.</p>
            </div>
          </>
        )}

        <p className="text-xs text-center text-gray-600">
          For informational and educational purposes only. Not financial, insurance, or legal advice.
        </p>
      </div>
    </main>
  );
}
