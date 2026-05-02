"use client";
import { useEffect, useState, Suspense } from "react";
import { useParams, useSearchParams } from "next/navigation";
import { motion } from "framer-motion";

type AppStatus =
  | "pending" | "submitted" | "under_review"
  | "approved" | "signature_requested" | "issued"
  | "declined" | "error";

type Application = {
  application_id: string;
  status: AppStatus;
  carrier: string;
  coverage_amount: number;
  monthly_premium: number;
  carrier_application_id: string;
  docusign_signing_url: string;
  applied_at: string | null;
  approved_at: string | null;
  issued_at: string | null;
  commission_usd: number;
};

const STATUS_STEPS: { key: AppStatus; label: string; description: string }[] = [
  { key: "submitted",          label: "Application Submitted",    description: "AI submitted your application to the carrier" },
  { key: "under_review",       label: "Under Review",             description: "Carrier is reviewing your application" },
  { key: "approved",           label: "Approved",                 description: "Application approved — signature needed" },
  { key: "signature_requested",label: "Signature Requested",      description: "Review and sign your policy documents" },
  { key: "issued",             label: "Policy Issued",            description: "Your coverage is now active" },
];

const STATUS_ORDER: AppStatus[] = [
  "pending", "submitted", "under_review", "approved", "signature_requested", "issued"
];

function statusIndex(s: AppStatus): number {
  return STATUS_ORDER.indexOf(s);
}

function StatusBadge({ status }: { status: AppStatus }) {
  const config: Record<AppStatus, { color: string; label: string }> = {
    pending:              { color: "text-gray-400 bg-gray-800",    label: "Pending" },
    submitted:            { color: "text-blue-400 bg-blue-900/30", label: "Submitted" },
    under_review:         { color: "text-yellow-400 bg-yellow-900/30", label: "Under Review" },
    approved:             { color: "text-green-400 bg-green-900/30",   label: "Approved ✓" },
    signature_requested:  { color: "text-purple-400 bg-purple-900/30", label: "Signature Needed" },
    issued:               { color: "text-green-400 bg-green-900/30",   label: "Policy Issued 🎉" },
    declined:             { color: "text-red-400 bg-red-900/30",       label: "Declined" },
    error:                { color: "text-red-400 bg-red-900/30",       label: "Error" },
  };
  const c = config[status] ?? config.pending;
  return (
    <span className={`px-3 py-1 rounded-full text-sm font-semibold ${c.color}`}>
      {c.label}
    </span>
  );
}

function ApplicationStatusContent() {
  const params = useParams();
  const searchParams = useSearchParams();
  const id = params.id as string;
  const userId = searchParams.get("user_id") ?? "";
  const justSigned = searchParams.get("signed") === "1";

  const [app, setApp] = useState<Application | null>(null);
  const [loading, setLoading] = useState(true);

  async function fetchStatus() {
    try {
      const res = await fetch(
        `${process.env.NEXT_PUBLIC_API_URL}/applications/${id}?user_id=${userId}`
      );
      if (res.ok) setApp(await res.json());
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    fetchStatus();
    // Poll every 10s while in-flight
    const interval = setInterval(() => {
      if (app && ["issued", "declined", "error"].includes(app.status)) return;
      fetchStatus();
    }, 10000);
    return () => clearInterval(interval);
  }, [id, userId]);

  if (loading) {
    return (
      <main className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="text-gray-400 animate-pulse">Loading your application...</div>
      </main>
    );
  }

  if (!app) {
    return (
      <main className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="text-red-400">Application not found.</div>
      </main>
    );
  }

  const currentStep = statusIndex(app.status);
  const isDeclined = app.status === "declined" || app.status === "error";
  const isIssued = app.status === "issued";

  return (
    <main className="min-h-screen bg-gray-950 px-4 py-12">
      <div className="max-w-lg mx-auto space-y-8">

        {/* Header */}
        <motion.div className="space-y-3" initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }}>
          <div className="text-sm text-gray-500">Application #{id.slice(0, 8).toUpperCase()}</div>
          <div className="flex items-center justify-between">
            <h1 className="text-2xl font-bold">{app.carrier}</h1>
            <StatusBadge status={app.status} />
          </div>
          <div className="flex gap-6 text-sm text-gray-400">
            <span>${(app.coverage_amount ?? 0).toLocaleString()} coverage</span>
            {app.monthly_premium > 0 && <span>${app.monthly_premium}/month</span>}
          </div>
        </motion.div>

        {/* What the AI just did — YC differentiator callout */}
        <motion.div
          className="bg-brand-500/10 border border-brand-500/30 rounded-xl p-4 space-y-2"
          initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2 }}
        >
          <div className="text-brand-500 font-semibold text-sm">What the AI did for you</div>
          <ul className="text-sm text-gray-300 space-y-1">
            <li>✓ Matched your gaps to the right carrier and coverage amount</li>
            <li>✓ Prefilled your application using your Protection Score profile</li>
            <li>✓ Submitted directly to {app.carrier}&apos;s API — no forms for you</li>
            {app.status !== "pending" && <li>✓ Tracking approval status in real-time</li>}
          </ul>
        </motion.div>

        {/* Declined */}
        {isDeclined && (
          <motion.div className="bg-red-900/20 border border-red-800 rounded-xl p-5 space-y-3" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
            <h3 className="font-semibold text-red-400">Application not approved</h3>
            <p className="text-sm text-gray-400">
              This sometimes happens with instant-issue carriers. We can match you to another carrier that may have different underwriting criteria.
            </p>
            <a href="/recommendations" className="block text-center py-3 bg-brand-500 hover:bg-brand-600 text-white font-semibold rounded-xl transition-colors text-sm">
              See Alternative Carriers →
            </a>
          </motion.div>
        )}

        {/* Progress steps */}
        {!isDeclined && (
          <motion.div className="space-y-3" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.3 }}>
            {STATUS_STEPS.map((s, i) => {
              const done = currentStep > i;
              const active = currentStep === i;
              return (
                <div key={s.key} className={`flex items-start gap-4 p-4 rounded-xl border transition-colors ${
                  done ? "border-green-800 bg-green-900/10" :
                  active ? "border-brand-500/50 bg-brand-500/5" :
                  "border-gray-800 bg-gray-900/50 opacity-40"
                }`}>
                  <div className={`w-7 h-7 rounded-full flex items-center justify-center shrink-0 text-sm font-bold ${
                    done ? "bg-green-500 text-white" :
                    active ? "bg-brand-500 text-white animate-pulse" :
                    "bg-gray-800 text-gray-500"
                  }`}>
                    {done ? "✓" : i + 1}
                  </div>
                  <div>
                    <div className="font-semibold text-sm text-white">{s.label}</div>
                    <div className="text-xs text-gray-500 mt-0.5">{s.description}</div>
                  </div>
                </div>
              );
            })}
          </motion.div>
        )}

        {/* DocuSign CTA */}
        {app.status === "signature_requested" && app.docusign_signing_url && (
          <motion.div
            className="bg-purple-900/20 border border-purple-700 rounded-xl p-5 space-y-3"
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
          >
            <h3 className="font-bold text-purple-300">Your policy is ready to sign</h3>
            <p className="text-sm text-gray-400">
              {app.carrier} has approved your application. Sign your policy documents to activate your coverage.
            </p>
            <a
              href={app.docusign_signing_url}
              className="block text-center py-3 bg-purple-600 hover:bg-purple-700 text-white font-bold rounded-xl transition-colors"
            >
              Sign My Policy →
            </a>
          </motion.div>
        )}

        {/* Issued */}
        {isIssued && (
          <motion.div
            className="bg-green-900/20 border border-green-700 rounded-xl p-5 space-y-2 text-center"
            initial={{ opacity: 0, scale: 0.97 }}
            animate={{ opacity: 1, scale: 1 }}
          >
            <div className="text-4xl">🎉</div>
            <h3 className="font-bold text-green-400 text-lg">Policy Issued — You&apos;re Covered</h3>
            <p className="text-sm text-gray-400">
              Your {app.carrier} policy is active. Check your email for your policy documents.
            </p>
          </motion.div>
        )}

        {/* Disclaimer */}
        <p className="text-xs text-gray-600 text-center">
          For informational and educational purposes only. Not financial, insurance, or legal advice.
          All insurance sales require appropriate state licensure.
        </p>
      </div>
    </main>
  );
}

export default function ApplicationStatusPage() {
  return (
    <Suspense fallback={
      <main className="min-h-screen bg-gray-950 flex items-center justify-center">
        <div className="text-gray-400 animate-pulse">Loading...</div>
      </main>
    }>
      <ApplicationStatusContent />
    </Suspense>
  );
}
