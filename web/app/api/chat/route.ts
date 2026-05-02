import { NextRequest, NextResponse } from "next/server";

export async function POST(req: NextRequest) {
  const { user_id, thread_id, message } = await req.json();

  const res = await fetch(`${process.env.API_URL}/service/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ user_id, thread_id, message }),
  });

  if (!res.ok) {
    return NextResponse.json({ error: "Agent error" }, { status: 500 });
  }

  const data = await res.json();
  return NextResponse.json(data);
}
