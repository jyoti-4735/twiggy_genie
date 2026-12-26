import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { api, stream, type Cart, type GenieEvent } from "./api";
import { canListen, listen, speak } from "./voice";

type Step = { name: string; args: object; ok?: boolean; result?: unknown };
type Message = { from: "you" | "genie" | "error"; text: string; steps?: Step[] };

const LABELS: Record<string, string> = {
  search_restaurants: "Searched restaurants", get_menu: "Read a menu",
  add_to_cart: "Updated the cart", view_cart: "Checked the cart",
  preview_order: "Previewed the order", place_order: "Placed the order",
  track_order: "Tracked the order", cancel_order: "Cancelled the order",
};
const SUGGESTIONS = ["Something spicy under ₹300", "A dessert under ₹150", "Kuch light khana hai, 30 minutes mein"];

const bold = (text: string): ReactNode[] =>
  text.split("**").map((part, i) => (i % 2 ? <strong key={i}>{part}</strong> : part));

function load(): Message[] {
  try { return JSON.parse(sessionStorage.getItem("genie.chat") ?? "[]"); } catch { return []; }
}

export default function Chat({ onCart, onOrder }: { onCart: (c: Cart) => void; onOrder: (id: string) => void }) {
  const [messages, setMessages] = useState<Message[]>(load);
  const [steps, setSteps] = useState<Step[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmTotal, setConfirmTotal] = useState<number | null>(null);
  const [voice, setVoice] = useState(false);
  const [listening, setListening] = useState(false);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => { sessionStorage.setItem("genie.chat", JSON.stringify(messages)); }, [messages]);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [messages, steps]);

  async function sendMessage(text: string) {
    if (!text.trim() || busy) return;
    setBusy(true);
    setDraft("");
    setConfirmTotal(null);
    setMessages((m) => [...m, { from: "you", text }]);
    const trace: Step[] = [];
    try {
      await stream<GenieEvent>("/api/chat", (e) => {
        if (e.type === "tool_call") {
          trace.push({ name: e.name, args: e.args });
          setSteps([...trace]);
        } else if (e.type === "tool_result") {
          const open = trace.find((s) => s.name === e.name && s.ok === undefined);
          if (open) Object.assign(open, { ok: e.ok, result: e.result });
          else trace.push({ name: e.name, args: {}, ok: e.ok, result: e.result });
          setSteps([...trace]);
          if (e.ok && e.name === "add_to_cart") onCart(e.result);
          if (e.ok && e.name === "place_order") onOrder(e.result.order_id);
        } else if (e.type === "message" || e.type === "error") {
          const from = e.type === "message" ? "genie" : "error";
          setMessages((m) => [...m, { from, text: e.text, steps: [...trace] }]);
          setSteps([]);
          if (voice) speak(e.text);
        } else if (e.type === "cart") {
          onCart(e.cart);
        } else if (e.type === "confirm") {
          setConfirmTotal(e.total);
        }
      }, { method: "POST", body: JSON.stringify({ message: text }) });
    } catch (err) {
      setMessages((m) => [...m, { from: "error", text: (err as Error).message }]);
    } finally {
      setSteps([]);
      setBusy(false);
    }
  }

  async function reset() {
    await api("/api/chat", "DELETE");
    setMessages([]);
    setConfirmTotal(null);
  }

  const submit = (e: FormEvent) => { e.preventDefault(); sendMessage(draft); };

  return (
    <section className="chat" aria-label="Chat with Genie">
      <div className="log" aria-live="polite">
        {messages.length === 0 && (
          <div className="empty">
            <h2>What are you hungry for?</h2>
            {SUGGESTIONS.map((s) => <button key={s} className="chip" onClick={() => sendMessage(s)}>{s}</button>)}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.from}`}>
            {m.steps && m.steps.length > 0 && <Trace steps={m.steps} />}
            <p>{bold(m.text)}</p>
          </div>
        ))}
        {busy && (
          <div className="msg genie">
            <Trace steps={steps} />
            <p className="thinking">Working on it…</p>
          </div>
        )}
        <div ref={end} />
      </div>

      {confirmTotal !== null && !busy && (
        <button className="confirm" onClick={() => sendMessage("yes")}>Yes, place order for ₹{confirmTotal}</button>
      )}

      <form onSubmit={submit}>
        <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={1000}
          aria-label="Your message" placeholder="Order in English or Hinglish" />
        {canListen && (
          <button type="button" className="quiet" disabled={busy || listening}
            onClick={() => { setListening(true); listen(sendMessage, () => setListening(false)); }}>
            {listening ? "Listening…" : "Speak"}
          </button>
        )}
        <button type="submit" disabled={busy || !draft.trim()}>Send</button>
      </form>
      <div className="options">
        <label className="check">
          <input type="checkbox" checked={voice} onChange={(e) => { setVoice(e.target.checked); speechSynthesis?.cancel(); }} />
          Read replies aloud
        </label>
        <button className="quiet" onClick={reset} disabled={busy}>New chat</button>
      </div>
    </section>
  );
}

function Trace({ steps }: { steps: Step[] }) {
  return (
    <ul className="trace">
      {steps.map((s, i) => (
        <li key={i} className={s.ok === false ? "failed" : s.ok ? "ok" : "running"}>
          <details>
            <summary>{LABELS[s.name] ?? s.name}{s.ok === false && " (blocked)"}</summary>
            <pre>{s.name} {JSON.stringify(s.args)}{s.ok === false ? `\n${s.result}` : ""}</pre>
          </details>
        </li>
      ))}
    </ul>
  );
}
