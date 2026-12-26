export type CartLine = { dish_id: string; name: string; price: number; quantity: number; line_total: number };
export type Cart = {
  restaurant_name: string | null; items: CartLine[]; total: number;
  eta_minutes: number | null; budget: number; over_budget: boolean;
};
export type Order = {
  order_id: string; status: string; restaurant_name: string; total: number;
  eta_minutes: number; can_cancel: boolean;
};
export type Profile = {
  email: string; name: string; address: string; city: string;
  diet: string; allergens: string[]; budget: number;
};
export type GenieEvent =
  | { type: "tool_call"; name: string; args: Record<string, unknown> }
  | { type: "tool_result"; name: string; ok: boolean; result: any }
  | { type: "message" | "error"; text: string }
  | { type: "cart"; cart: Cart }
  | { type: "confirm"; total: number }
  | { type: "done" };

const KEY = "genie.token";
export const getToken = () => localStorage.getItem(KEY);
export const setToken = (t: string | null) =>
  t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY);

export class ApiError extends Error {
  constructor(message: string, public status: number) { super(message); }
}

async function send(path: string, init: RequestInit = {}) {
  const token = getToken();
  const res = await fetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const message = body?.error?.message ?? body?.detail?.[0]?.msg ?? `Request failed (${res.status})`;
    throw new ApiError(message, res.status);
  }
  return res;
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await send(path, { method, body: body ? JSON.stringify(body) : undefined });
  return res.status === 204 ? (undefined as T) : res.json();
}

/** Reads server-sent events with fetch, because EventSource cannot send a bearer token. */
export async function stream<T>(path: string, onEvent: (e: T) => void, init: RequestInit = {}) {
  const res = await send(path, init);
  const reader = res.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const parts = buffer.split("\n\n");
    buffer = parts.pop()!;
    for (const part of parts) {
      if (part.startsWith("data: ")) onEvent(JSON.parse(part.slice(6)));
    }
  }
}
