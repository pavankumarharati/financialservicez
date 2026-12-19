"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { QUIZ_QUESTIONS } from "@/lib/quiz-data";
import { supabase, authHeader } from "@/lib/supabase";

const TOTAL_STEPS = QUIZ_QUESTIONS.length + 1; // +1 for email

export default function QuizPage() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  // Signed in: fill in the account email so the score saves to their history.
  useEffect(() => {
    supabase().auth.getSession().then(({ data }) => {
      const e = data.session?.user?.email;
      if (e) setEmail(e);
    });
  }, []);

  const question = QUIZ_QUESTIONS[step];
  const progress = ((step) / TOTAL_STEPS) * 100;
  const isEmailStep = step === QUIZ_QUESTIONS.length;

  function selectAnswer(value: string) {
    const key = QUIZ_QUESTIONS[step].key;
    setAnswers((prev) => ({ ...prev, [key]: value }));
    setTimeout(() => setStep((s) => s + 1), 300);
  }

  async function submitQuiz() {
    if (!email || !email.includes("@")) {
      setError("Enter a valid email to get your score.");
      return;
    }
    setSubmitting(true);
    try {
      const payload = { ...answers, email, state: "CA" };
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/quiz/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(await authHeader()) },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error("API error");
      const data = await res.json();
      sessionStorage.setItem("score_result", JSON.stringify(data));
      sessionStorage.setItem("quiz_email", email);
      sessionStorage.setItem("quiz_answers", JSON.stringify(payload));
      router.push(`/score?id=${data.score_id}`);
    } catch {
      setError("Something went wrong. Please try again.");
      setSubmitting(false);
    }
  }

  return (
    <main className="min-h-screen bg-gray-950 flex flex-col items-center justify-center px-4 py-12">
      {/* Progress bar */}
      <div className="fixed top-0 left-0 right-0 h-1 bg-gray-800 z-50">
        <motion.div
          className="h-full bg-brand-500"
          animate={{ width: `${progress}%` }}
          transition={{ duration: 0.4 }}
        />
      </div>

      <div className="w-full max-w-xl">
        {/* Step counter */}
        <div className="text-center mb-8">
          <span className="text-sm text-gray-500">
            {isEmailStep ? "Last step" : `Question ${step + 1} of ${QUIZ_QUESTIONS.length}`}
          </span>
        </div>

        <AnimatePresence mode="wait">
          {!isEmailStep ? (
            <motion.div
              key={step}
              initial={{ opacity: 0, x: 40 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -40 }}
              transition={{ duration: 0.3 }}
              className="space-y-6"
            >
              <h2 className="text-2xl md:text-3xl font-bold text-center text-balance">
                {question.question}
              </h2>

              <div className="space-y-3">
                {question.options.map((opt) => (
                  <motion.button
                    key={opt.value}
                    onClick={() => selectAnswer(opt.value)}
                    className={`w-full text-left p-4 rounded-xl border transition-all ${
                      answers[question.key] === opt.value
                        ? "border-brand-500 bg-brand-500/10 text-white"
                        : "border-gray-700 bg-gray-900 hover:border-gray-500 text-gray-200"
                    }`}
                    whileHover={{ scale: 1.01 }}
                    whileTap={{ scale: 0.98 }}
                  >
                    <div className="font-medium">{opt.label}</div>
                    {opt.sublabel && (
                      <div className="text-sm text-gray-500 mt-0.5">{opt.sublabel}</div>
                    )}
                  </motion.button>
                ))}
              </div>
            </motion.div>
          ) : (
            <motion.div
              key="email"
              initial={{ opacity: 0, x: 40 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -40 }}
              transition={{ duration: 0.3 }}
              className="space-y-6"
            >
              <h2 className="text-2xl md:text-3xl font-bold text-center text-balance">
                Your score is ready — where should we send your full breakdown?
              </h2>
              <p className="text-center text-gray-400">
                Get your score now. We&apos;ll email your full gap analysis + action plan.
              </p>

              <div className="space-y-3">
                <input
                  type="email"
                  placeholder="your@email.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && submitQuiz()}
                  className="w-full px-4 py-4 rounded-xl bg-gray-900 border border-gray-700 text-white placeholder-gray-500 focus:outline-none focus:border-brand-500 text-lg"
                />
                {error && <p className="text-red-400 text-sm">{error}</p>}
                <motion.button
                  onClick={submitQuiz}
                  disabled={submitting}
                  className="w-full py-4 bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-bold text-lg rounded-xl transition-colors"
                  whileHover={{ scale: 1.01 }}
                  whileTap={{ scale: 0.98 }}
                >
                  {submitting ? "Calculating your score..." : "Show My Protection Score →"}
                </motion.button>
              </div>

              <p className="text-xs text-center text-gray-600">
                For informational and educational purposes only. Not financial, insurance, or legal advice.
                We never sell your data.
              </p>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Back button */}
        {step > 0 && !submitting && (
          <button
            onClick={() => setStep((s) => s - 1)}
            className="mt-8 mx-auto block text-sm text-gray-600 hover:text-gray-400 transition-colors"
          >
            ← Back
          </button>
        )}
      </div>
    </main>
  );
}
