"use client";
import { useEffect, useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { motion } from "framer-motion";
import { ApplyModal } from "@/components/ApplyModal";

type Rec = {
  id: string;
  product_type: string;
  carrier: string;
  headline: string;
  body: string;
  cta_label: string;
  cta_url: string;
  approval_odds: string;
  estimated_savings_label: string;
  disclaimer: string;
  rank: number;
};

const PRODUCT_ICONS: Record<string, string> = {
  term_life:      "🛡️",
  iul:            "📈",
  "401k_rollover": "💰",
  will_trust:     "📋",
  final_expense:  "🤝",
};

const ODDS_COLOR: Record<string, string> = {
  High:   "text-green-400 bg-green-400/10",
  Medium: "text-yellow-400 bg-yellow-400/10",
  Low:    "text-red-400 bg-red-400/10",
};

function RecommendationsContent() {
  const params = useSearchParams();
  const scoreId = params.get("score_id");
  const userId = params.get("user_id");

  const [recs, setRecs] = useState<Rec[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [applyingRec, setApplyingRec] = useState<Rec | null>(null);

  useEffect(() => {
    // Try to get from sessionStorage first (already fetched during quiz submit)
    const cached = sessionStorage.getItem("score_result");
    if (cached) {
      const data = JSON.parse(cached);
      if (data.recommendations_preview?.length) {
        setRecs(data.recommendations_preview);
        setLoading(false);
        return;
      }
    }

    // Fallback: fetch fresh
    if (!scoreId || !userId) { setLoading(false); return; }
    fetch(`${process.env.NEXT_PUBLIC_API_URL}/recommendations?score_id=${scoreId}&user_id=${userId}`)
      .then((r) => r.json())
      .then((data) => { setRecs(data.recommendations ?? []); setLoading(false); })
      .catch(() => { setError("Could not load recommendations."); setLoading(false); });
  }, [scoreId, userId]);

  if (loading) {
    return (
      <main className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="text-gray-400 animate-pulse">Building your personalized plan...</div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-gray-950 px-4 py-12">
      <div className="max-w-2xl mx-auto space-y-8">

        <motion.div
          className="text-center space-y-2"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
        >
          <h1 className="text-3xl font-bold">Your Protection Plan</h1>
          <p className="text-gray-400">
            AI-matched to your gaps. Ranked by urgency and impact.
          </p>
        </motion.div>

        {error && (
          <div className="text-red-400 text-center">{error}</div>
        )}

        {recs.length === 0 && !error && (
          <div className="text-center text-gray-500 py-12">
            No recommendations generated. <a href="/quiz" className="text-brand-500 underline">Retake quiz</a>
          </div>
        )}

        <div className="space-y-4">
          {recs.map((rec, i) => (
            <motion.div
              key={rec.id ?? i}
              className="bg-gray-900 border border-gray-800 rounded-2xl p-6 space-y-4"
              initial={{ opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.15 }}
            >
              {/* Header */}
              <div className="flex items-start justify-between gap-4">
                <div className="flex items-center gap-3">
                  <span className="text-3xl">{PRODUCT_ICONS[rec.product_type] ?? "📄"}</span>
                  <div>
                    <div className="text-xs text-gray-500 uppercase tracking-wide font-medium">
                      #{rec.rank ?? i + 1} · {rec.carrier}
                    </div>
                    <div className="font-bold text-lg text-white mt-0.5">{rec.headline}</div>
                  </div>
                </div>
                {rec.approval_odds && (
                  <span className={`text-xs font-semibold px-2.5 py-1 rounded-full shrink-0 ${ODDS_COLOR[rec.approval_odds] ?? ""}`}>
                    {rec.approval_odds} odds
                  </span>
                )}
              </div>

              {/* Body */}
              <p className="text-gray-400 text-sm leading-relaxed">{rec.body}</p>

              {/* Savings label */}
              {rec.estimated_savings_label && (
                <div className="text-brand-500 text-sm font-medium">
                  ✓ {rec.estimated_savings_label}
                </div>
              )}

              {/* CTAs — AI apply (for insurable products) or affiliate link */}
              <div className="flex gap-2">
                {["term_life", "iul", "final_expense"].includes(rec.product_type) ? (
                  <>
                    <button
                      onClick={() => setApplyingRec(rec)}
                      className="flex-1 py-3 bg-brand-500 hover:bg-brand-600 text-white font-bold rounded-xl transition-colors text-sm"
                    >
                      Apply — AI handles it →
                    </button>
                    {["term_life", "final_expense"].includes(rec.product_type) ? (
                      <a
                        href={`/quotes?product=${rec.product_type}`}
                        className="px-4 py-3 border border-gray-600 text-gray-300 hover:text-white rounded-xl transition-colors text-sm"
                      >
                        Compare prices
                      </a>
                    ) : (
                      <a
                        href={rec.cta_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="px-4 py-3 border border-gray-600 text-gray-400 hover:text-white rounded-xl transition-colors text-sm"
                      >
                        Apply myself
                      </a>
                    )}
                  </>
                ) : (
                  <a
                    href={rec.cta_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex-1 block text-center py-3 bg-brand-500 hover:bg-brand-600 text-white font-semibold rounded-xl transition-colors"
                  >
                    {rec.cta_label ?? "Get Started →"}
                  </a>
                )}
              </div>

              {/* Disclaimer */}
              <p className="text-xs text-gray-600 leading-relaxed">
                {rec.disclaimer ?? "For informational and educational purposes only. Not financial, insurance, or legal advice."}
              </p>
            </motion.div>
          ))}
        </div>

        {/* Apply modal */}
        {applyingRec && (
          <ApplyModal
            rec={applyingRec}
            userId={userId ?? ""}
            scoreId={scoreId ?? ""}
            onClose={() => setApplyingRec(null)}
          />
        )}

        {/* Retake / share */}
        <div className="text-center space-y-3 pt-4">
          <p className="text-sm text-gray-500">
            Life changes? Your score can too.
          </p>
          <a
            href="/quiz"
            className="text-brand-500 hover:text-brand-400 text-sm underline transition-colors"
          >
            Retake quiz to update your score →
          </a>
        </div>

      </div>
    </main>
  );
}

export default function RecommendationsPage() {
  return (
    <Suspense fallback={
      <main className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="text-gray-400 animate-pulse">Loading...</div>
      </main>
    }>
      <RecommendationsContent />
    </Suspense>
  );
}
