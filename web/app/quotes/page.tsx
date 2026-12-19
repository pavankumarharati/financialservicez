"use client";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";

type Quote = {
  provider: string;
  carrier: string;
  product_name: string;
  product_type: "term_life" | "final_expense";
  monthly_premium: number;
  annual_premium?: number;
  coverage: number;
  term?: number | null;
  am_best_rating?: string | null;
  issue_type?: string | null;
  apply_url?: string | null;
  is_estimate: boolean;
};
type Source = { provider: string; status: string; message?: string | null; count: number };
type QuoteResponse = { quotes: Quote[]; sources: Source[]; estimated: boolean; disclaimer: string };

const AGE_BAND_MIDPOINT: Record<string, number> = {
  under_30: 27, "30_44": 37, "45_54": 50, "55_64": 60, "65_plus": 68,
};
const INCOME_MIDPOINT: Record<string, number> = {
  under_40k: 30000, "40k_75k": 57500, "75k_150k": 112500, "150k_300k": 225000, over_300k: 400000,
};
const US_STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(" ");
const PROVIDER_LABEL: Record<string, string> = { ladder: "Ladder", ethos: "Ethos", estimate: "Estimate" };

const money = (n: number, cents = false) =>
  n.toLocaleString(undefined, { style: "currency", currency: "USD", maximumFractionDigits: cents ? 2 : 0 });

const input =
  "w-full px-3 py-2.5 rounded-lg bg-gray-900 border border-gray-700 text-white focus:outline-none focus:border-brand-500";

function QuotesInner() {
  const params = useSearchParams();
  const [form, setForm] = useState({
    product_type: (params.get("product") === "final_expense" ? "final_expense" : "term_life") as Quote["product_type"],
    age: "37",
    sex: "male",
    state: "CA",
    zipcode: "",
    tobacco: "no",
    health_class: "above",
    coverage: params.get("coverage") ?? "500000",
    term: params.get("term") ?? "20",
    height_inches: "",
    weight_pounds: "",
    household_income: "",
  });
  const [result, setResult] = useState<QuoteResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Prefill from the quiz the person just took.
  useEffect(() => {
    const answers = JSON.parse(sessionStorage.getItem("quiz_answers") ?? "{}");
    const score = JSON.parse(sessionStorage.getItem("score_result") ?? "{}");
    setForm((f) => ({
      ...f,
      age: answers.age_band ? String(AGE_BAND_MIDPOINT[answers.age_band]) : f.age,
      state: answers.state ?? f.state,
      household_income: answers.income_band ? String(INCOME_MIDPOINT[answers.income_band]) : f.household_income,
      coverage:
        params.get("coverage") ??
        (score?.needs?.coverage_gap_usd > 0 ? String(score.needs.coverage_gap_usd) : f.coverage),
    }));
  }, [params]);

  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));
  const isTerm = form.product_type === "term_life";

  async function getQuotes(e?: React.FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setError("");
    const num = (v: string) => (v === "" ? undefined : Number(v));
    const body = {
      product_type: form.product_type,
      age: Number(form.age),
      sex: form.sex,
      state: form.state,
      zipcode: form.zipcode || undefined,
      tobacco: form.tobacco === "yes",
      health_class: form.health_class,
      coverage: Number(form.coverage),
      term: isTerm ? Number(form.term) : undefined,
      height_inches: num(form.height_inches),
      weight_pounds: num(form.weight_pounds),
      household_income: num(form.household_income),
    };
    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}/quotes`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) {
        const detail = await res.json().catch(() => ({}));
        throw new Error(detail?.detail?.[0]?.msg ?? "Check your details and try again.");
      }
      setResult(await res.json());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  const cheapest = useMemo(
    () => (result && !result.estimated ? Math.min(...result.quotes.map((q) => q.monthly_premium)) : null),
    [result],
  );

  return (
    <main className="min-h-screen bg-gray-950 px-4 py-12">
      <div className="max-w-4xl mx-auto space-y-8">
        <div className="space-y-2">
          <h1 className="text-3xl font-bold">Compare life insurance prices</h1>
          <p className="text-gray-400">Side by side, from every insurer we work with. Takes 30 seconds.</p>
        </div>

        <form onSubmit={getQuotes} className="bg-gray-900 rounded-2xl p-6 grid grid-cols-2 md:grid-cols-4 gap-4">
          <label className="col-span-2 md:col-span-4 flex gap-2">
            {(["term_life", "final_expense"] as const).map((pt) => (
              <button
                type="button"
                key={pt}
                onClick={() => set("product_type", pt)}
                className={`px-4 py-2 rounded-lg text-sm font-medium border ${
                  form.product_type === pt ? "border-brand-500 bg-brand-500/10" : "border-gray-700 text-gray-400"
                }`}
              >
                {pt === "term_life" ? "Term life" : "Final expense"}
              </button>
            ))}
          </label>

          <Field label="Age"><input className={input} type="number" min={18} max={85} value={form.age} onChange={(e) => set("age", e.target.value)} /></Field>
          <Field label="Sex">
            <select className={input} value={form.sex} onChange={(e) => set("sex", e.target.value)}>
              <option value="male">Male</option><option value="female">Female</option>
            </select>
          </Field>
          <Field label="State">
            <select className={input} value={form.state} onChange={(e) => set("state", e.target.value)}>
              {US_STATES.map((s) => <option key={s}>{s}</option>)}
            </select>
          </Field>
          <Field label="Tobacco or nicotine (last 12 months)">
            <select className={input} value={form.tobacco} onChange={(e) => set("tobacco", e.target.value)}>
              <option value="no">No</option><option value="yes">Yes</option>
            </select>
          </Field>
          <Field label="Health">
            <select className={input} value={form.health_class} onChange={(e) => set("health_class", e.target.value)}>
              <option value="excellent">Excellent</option>
              <option value="above">Good</option>
              <option value="average">Average</option>
              <option value="below">Some health issues</option>
            </select>
          </Field>
          <Field label="Coverage amount">
            <input className={input} type="number" step={isTerm ? 50000 : 1000} min={5000} value={form.coverage} onChange={(e) => set("coverage", e.target.value)} />
          </Field>
          {isTerm && (
            <Field label="Term (years)">
              <select className={input} value={form.term} onChange={(e) => set("term", e.target.value)}>
                {[10, 15, 20, 25, 30].map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </Field>
          )}
          <Field label="ZIP (optional)"><input className={input} inputMode="numeric" maxLength={5} value={form.zipcode} onChange={(e) => set("zipcode", e.target.value)} /></Field>

          {isTerm && (
            <details className="col-span-2 md:col-span-4 text-sm text-gray-400">
              <summary className="cursor-pointer">More details for more accurate prices (optional)</summary>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-3">
                <Field label="Height (inches)"><input className={input} type="number" value={form.height_inches} onChange={(e) => set("height_inches", e.target.value)} /></Field>
                <Field label="Weight (lbs)"><input className={input} type="number" value={form.weight_pounds} onChange={(e) => set("weight_pounds", e.target.value)} /></Field>
                <Field label="Household income"><input className={input} type="number" value={form.household_income} onChange={(e) => set("household_income", e.target.value)} /></Field>
              </div>
            </details>
          )}

          <button
            type="submit"
            disabled={busy}
            className="col-span-2 md:col-span-4 py-3 bg-brand-500 hover:bg-brand-600 disabled:opacity-50 text-white font-bold rounded-xl"
          >
            {busy ? "Getting prices..." : "Compare prices"}
          </button>
          {error && <p className="col-span-2 md:col-span-4 text-red-400 text-sm">{error}</p>}
        </form>

        {result && (
          <section className="space-y-4">
            {result.estimated && (
              <div className="rounded-xl border border-yellow-800 bg-yellow-500/5 p-4 text-sm text-yellow-200">
                These are estimates based on average market rates, not quotes from an insurer. Live prices
                from insurers will appear here once they are connected.
              </div>
            )}

            <div className="overflow-x-auto rounded-2xl border border-gray-800">
              <table className="w-full text-sm">
                <thead className="bg-gray-900 text-gray-400 text-left">
                  <tr>
                    <th className="p-3">Insurer</th>
                    <th className="p-3">Monthly</th>
                    <th className="p-3">{isTerm ? "Term" : "Type"}</th>
                    <th className="p-3">Coverage</th>
                    <th className="p-3">Rating</th>
                    <th className="p-3"></th>
                  </tr>
                </thead>
                <tbody>
                  {result.quotes.map((q, i) => (
                    <tr key={i} className="border-t border-gray-800">
                      <td className="p-3">
                        <div className="font-medium text-white">{q.is_estimate ? "Estimate" : q.carrier}</div>
                        <div className="text-xs text-gray-500">{q.product_name}{q.issue_type ? ` · ${q.issue_type}` : ""}</div>
                      </td>
                      <td className="p-3">
                        <span className="text-lg font-bold text-white">{money(q.monthly_premium, true)}</span>
                        {cheapest === q.monthly_premium && (
                          <span className="ml-2 text-xs text-brand-500 font-semibold">Lowest</span>
                        )}
                        {q.is_estimate && <div className="text-xs text-gray-500">approx.</div>}
                      </td>
                      <td className="p-3 text-gray-300">{q.term ? `${q.term} years` : "Whole life"}</td>
                      <td className="p-3 text-gray-300">{money(q.coverage)}</td>
                      <td className="p-3 text-gray-300">{q.am_best_rating ?? "—"}</td>
                      <td className="p-3 text-right">
                        {q.apply_url ? (
                          <a href={q.apply_url} target="_blank" rel="noopener noreferrer"
                             className="px-4 py-2 bg-brand-500 hover:bg-brand-600 text-white font-semibold rounded-lg">
                            Apply
                          </a>
                        ) : (
                          <span className="text-xs text-gray-500">{q.is_estimate ? "Estimate only" : "Apply link coming"}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <p className="text-xs text-gray-500">
              Sources: {result.sources.map((s) => `${PROVIDER_LABEL[s.provider] ?? s.provider} (${s.status.replace("_", " ")})`).join(" · ")}
            </p>
            <p className="text-xs text-gray-600">{result.disclaimer}</p>
          </section>
        )}
      </div>
    </main>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="space-y-1 block">
      <span className="text-xs text-gray-400">{label}</span>
      {children}
    </label>
  );
}

export default function QuotesPage() {
  return (
    <Suspense>
      <QuotesInner />
    </Suspense>
  );
}
