import { useEffect, useState } from "react";
import { api, stream, type Order } from "./api";

const STAGES = [
  ["PLACED", "Placed"], ["ACCEPTED", "Accepted"], ["PREPARING", "Preparing"],
  ["OUT_FOR_DELIVERY", "Out for delivery"], ["DELIVERED", "Delivered"],
];

export default function Tracker({ orderId }: { orderId: string }) {
  const [order, setOrder] = useState<Order | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const abort = new AbortController();
    stream<Order>(`/api/orders/${orderId}/events`, setOrder, { signal: abort.signal })
      .catch((e) => e.name !== "AbortError" && setError("Live tracking stopped. Reload to resume."));
    return () => abort.abort();
  }, [orderId]);

  if (!order) return null;
  const current = STAGES.findIndex(([key]) => key === order.status);

  async function cancel() {
    try {
      setOrder(await api<Order>(`/api/orders/${orderId}/cancel`, "POST"));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section className="tracker" aria-label="Order status">
      <h2>{order.status === "CANCELLED" ? "Order cancelled" : `Order from ${order.restaurant_name}`}</h2>
      <p>{order.order_id}, ₹{order.total}</p>
      {order.status !== "CANCELLED" && (
        <ol>
          {STAGES.map(([key, label], i) => (
            <li key={key} className={i <= current ? "done" : ""} aria-current={i === current ? "step" : undefined}>{label}</li>
          ))}
        </ol>
      )}
      {order.can_cancel && <button className="quiet" onClick={cancel}>Cancel order</button>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
