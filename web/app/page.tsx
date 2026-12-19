"use client";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";

export default function HomePage() {
  const router = useRouter();

  return (
    <main className="min-h-screen flex flex-col items-center justify-center px-4 py-16 bg-gradient-to-b from-gray-950 via-gray-900 to-gray-950">
      <motion.div
        className="max-w-2xl w-full text-center space-y-8"
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6 }}
      >
        {/* Badge */}
        <div className="inline-flex items-center gap-2 bg-brand-500/10 border border-brand-500/30 text-brand-500 text-sm font-medium px-4 py-1.5 rounded-full">
          <span className="w-2 h-2 rounded-full bg-brand-500 animate-pulse" />
          Free · 60 seconds · No login required
        </div>

        {/* Headline */}
        <div className="space-y-4">
          <h1 className="text-5xl md:text-6xl font-extrabold tracking-tight text-balance">
            What&apos;s Your{" "}
            <span className="text-brand-500">Protection Score?</span>
          </h1>
          <p className="text-xl text-gray-400 text-balance">
            Like a credit score — but for life insurance. See exactly where your
            family is covered and where you&apos;re exposed.
          </p>
        </div>

        {/* Stats row */}
        <div className="grid grid-cols-3 gap-4 py-6 border-y border-gray-800">
          {[
            { value: "$800B", label: "Life insurance market" },
            { value: "70M+", label: "Americans underinsured" },
            { value: "60s", label: "To get your score" },
          ].map((stat) => (
            <div key={stat.label} className="space-y-1">
              <div className="text-2xl font-bold text-white">{stat.value}</div>
              <div className="text-sm text-gray-500">{stat.label}</div>
            </div>
          ))}
        </div>

        {/* CTA */}
        <motion.button
          onClick={() => router.push("/quiz")}
          className="w-full md:w-auto px-12 py-4 bg-brand-500 hover:bg-brand-600 text-white font-bold text-lg rounded-2xl transition-colors animate-pulse-glow"
          whileHover={{ scale: 1.02 }}
          whileTap={{ scale: 0.98 }}
        >
          Get My Free Protection Score →
        </motion.button>

        <p className="text-sm text-gray-400">
          Already have an account?{" "}
          <button onClick={() => router.push("/login")} className="text-brand-500 hover:underline">
            Sign in to see your history
          </button>
        </p>

        <p className="text-sm text-gray-600">
          For informational and educational purposes only. Not financial or insurance advice.
        </p>
      </motion.div>
    </main>
  );
}
