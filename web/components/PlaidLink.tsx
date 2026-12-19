"use client";
import { useEffect, useCallback, useState } from "react";
import { usePlaidLink } from "react-plaid-link";

interface Props {
  userId: string;
  onSuccess?: () => void;
}

export function PlaidLinkButton({ userId, onSuccess }: Props) {
  const [linkToken, setLinkToken] = useState<string | null>(null);
  const [linking, setLinking] = useState(false);
  const [linked, setLinked] = useState(false);

  useEffect(() => {
    fetch(`${process.env.NEXT_PUBLIC_API_URL}/plaid/link-token`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId }),
    })
      .then((r) => r.json())
      .then((d) => setLinkToken(d.link_token))
      .catch(() => {});
  }, [userId]);

  const onPlaidSuccess = useCallback(
    async (publicToken: string | null) => {
      if (!publicToken) return;
      setLinking(true);
      await fetch(`${process.env.NEXT_PUBLIC_API_URL}/plaid/exchange-token`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_id: userId, public_token: publicToken }),
      });
      setLinked(true);
      setLinking(false);
      onSuccess?.();
    },
    [userId, onSuccess]
  );

  const { open, ready } = usePlaidLink({
    token: linkToken ?? "",
    onSuccess: onPlaidSuccess,
  });

  if (linked) {
    return (
      <div className="flex items-center gap-2 text-green-400 text-sm font-medium">
        <span>✓</span> Bank linked — score auto-updates on life events
      </div>
    );
  }

  return (
    <button
      onClick={() => open()}
      disabled={!ready || !linkToken || linking}
      className="px-6 py-3 bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white font-semibold rounded-xl transition-colors text-sm"
    >
      {linking ? "Linking..." : "🏦 Link Bank for Auto-Updates"}
    </button>
  );
}
