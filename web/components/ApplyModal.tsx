"use client";
import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useRouter } from "next/navigation";

interface Rec {
  id: string;
  product_type: string;
  carrier: string;
  cta_url: string;
  rank: number;
}

interface Props {
  rec: Rec;
  userId: string;
  scoreId: string;
  onClose: () => void;
}

const STEPS = [
  { id: "personal", label: "Your details" },
  { id: "health",   label: "Health info" },
  { id: "beneficiary", label: "Beneficiary" },
];

export function ApplyModal({ rec, userId, scoreId, onClose }: Props) {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    first_name: "", last_name: "", date_of_birth: "", gender: "prefer_not_to_say",
    tobacco_use: false, height_inches: 68, weight_lbs: 165,
    health_rating: "good", beneficiary_name: "", beneficiary_relationship: "spouse",
  });

  function set(key: string, value: string | number | boolean) {
    setForm((p) => ({ ...p, [key]: value }));
  }

  async function submit() {
    setSubmitting(true);
    setError("");
    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/applications/apply`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: userId,
          score_id: scoreId,
          recommendation_id: rec.id,
          product_type: rec.product_type,
          carrier: rec.carrier,
          coverage_amount: 750000,   // from recommendation — hardcoded MVP
          term_years: 20,
          ...form,
        }),
      });
      if (!res.ok) throw new Error("API error");
      const data = await res.json();
      router.push(`/apply/${data.application_id}?user_id=${userId}`);
    } catch {
      setError("Something went wrong. Please try again.");
      setSubmitting(false);
    }
  }

  const canAdvance = [
    form.first_name && form.last_name && form.date_of_birth,
    true,
    form.beneficiary_name && form.beneficiary_relationship,
  ];

  return (
    <div className="fixed inset-0 bg-black/80 z-50 flex items-center justify-center p-4" onClick={onClose}>
      <motion.div
        className="bg-gray-900 border border-gray-700 rounded-2xl w-full max-w-md p-6 space-y-6"
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="space-y-1">
          <div className="text-xs text-gray-500 uppercase tracking-wide">AI applies on your behalf</div>
          <h2 className="text-xl font-bold">{rec.carrier} Application</h2>
          <p className="text-sm text-gray-400">
            Fill in 3 quick sections. Our AI submits directly to {rec.carrier} — you get a decision in minutes.
          </p>
        </div>

        {/* Step indicators */}
        <div className="flex gap-2">
          {STEPS.map((s, i) => (
            <div key={s.id} className={`flex-1 h-1 rounded-full transition-colors ${i <= step ? "bg-brand-500" : "bg-gray-700"}`} />
          ))}
        </div>

        <AnimatePresence mode="wait">
          {/* Step 0 — Personal */}
          {step === 0 && (
            <motion.div key="personal" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} className="space-y-3">
              <h3 className="font-semibold text-sm text-gray-300">Personal Details</h3>
              <div className="grid grid-cols-2 gap-3">
                <input placeholder="First name" value={form.first_name} onChange={(e) => set("first_name", e.target.value)}
                  className="col-span-1 px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500" />
                <input placeholder="Last name" value={form.last_name} onChange={(e) => set("last_name", e.target.value)}
                  className="col-span-1 px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500" />
              </div>
              <input type="date" placeholder="Date of birth" value={form.date_of_birth} onChange={(e) => set("date_of_birth", e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500" />
              <select value={form.gender} onChange={(e) => set("gender", e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500">
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="prefer_not_to_say">Prefer not to say</option>
              </select>
            </motion.div>
          )}

          {/* Step 1 — Health */}
          {step === 1 && (
            <motion.div key="health" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} className="space-y-3">
              <h3 className="font-semibold text-sm text-gray-300">Health Information</h3>
              <p className="text-xs text-gray-500">Used by {rec.carrier} for instant underwriting. No exam required.</p>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs text-gray-500 mb-1 block">Height (inches)</label>
                  <input type="number" value={form.height_inches} onChange={(e) => set("height_inches", +e.target.value)}
                    className="w-full px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500" />
                </div>
                <div>
                  <label className="text-xs text-gray-500 mb-1 block">Weight (lbs)</label>
                  <input type="number" value={form.weight_lbs} onChange={(e) => set("weight_lbs", +e.target.value)}
                    className="w-full px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500" />
                </div>
              </div>
              <div>
                <label className="text-xs text-gray-500 mb-1 block">Overall health</label>
                <select value={form.health_rating} onChange={(e) => set("health_rating", e.target.value)}
                  className="w-full px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500">
                  <option value="excellent">Excellent</option>
                  <option value="good">Good</option>
                  <option value="fair">Fair</option>
                </select>
              </div>
              <label className="flex items-center gap-3 cursor-pointer">
                <input type="checkbox" checked={form.tobacco_use} onChange={(e) => set("tobacco_use", e.target.checked)}
                  className="w-4 h-4 accent-brand-500" />
                <span className="text-sm text-gray-300">I use tobacco or nicotine products</span>
              </label>
            </motion.div>
          )}

          {/* Step 2 — Beneficiary */}
          {step === 2 && (
            <motion.div key="beneficiary" initial={{ opacity: 0, x: 20 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -20 }} className="space-y-3">
              <h3 className="font-semibold text-sm text-gray-300">Primary Beneficiary</h3>
              <p className="text-xs text-gray-500">Who receives the benefit if you pass away?</p>
              <input placeholder="Full legal name" value={form.beneficiary_name} onChange={(e) => set("beneficiary_name", e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500" />
              <select value={form.beneficiary_relationship} onChange={(e) => set("beneficiary_relationship", e.target.value)}
                className="w-full px-3 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-white text-sm focus:outline-none focus:border-brand-500">
                <option value="spouse">Spouse / Partner</option>
                <option value="child">Child</option>
                <option value="parent">Parent</option>
                <option value="sibling">Sibling</option>
                <option value="other">Other</option>
              </select>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Error */}
        {error && <p className="text-red-400 text-sm">{error}</p>}

        {/* Disclaimer */}
        <p className="text-xs text-gray-600">
          For informational and educational purposes only. Not financial, insurance, or legal advice.
          All insurance sales require appropriate state licensure.
        </p>

        {/* Actions */}
        <div className="flex gap-3">
          {step > 0 && (
            <button onClick={() => setStep(s => s - 1)} className="flex-1 py-3 border border-gray-700 text-gray-300 font-medium rounded-xl hover:bg-gray-800 transition-colors text-sm">
              Back
            </button>
          )}
          {step < STEPS.length - 1 ? (
            <button
              onClick={() => canAdvance[step] && setStep(s => s + 1)}
              disabled={!canAdvance[step]}
              className="flex-1 py-3 bg-brand-500 hover:bg-brand-600 disabled:opacity-40 text-white font-semibold rounded-xl transition-colors text-sm"
            >
              Continue →
            </button>
          ) : (
            <button
              onClick={submit}
              disabled={submitting || !canAdvance[step]}
              className="flex-1 py-3 bg-brand-500 hover:bg-brand-600 disabled:opacity-40 text-white font-bold rounded-xl transition-colors"
            >
              {submitting ? "AI is submitting your application..." : "Submit — AI handles the rest →"}
            </button>
          )}
        </div>
      </motion.div>
    </div>
  );
}
