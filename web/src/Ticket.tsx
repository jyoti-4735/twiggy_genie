import { useState } from "react";
import { api, type Cart } from "./api";

export default function Ticket({ cart, onChange }: { cart: Cart | null; onChange: (c: Cart) => void }) {
  const [error, setError] = useState("");

  async function setQuantity(dish_id: string, quantity: number) {
    setError("");
    try {
      onChange(await api<Cart>("/api/cart/items", "POST", { dish_id, quantity, mode: "set" }));
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <section className="ticket" aria-label="Your cart">
      <h2>Your cart</h2>
      {!cart || cart.items.length === 0 ? (
        <p>Nothing here yet. Ask Genie for a dish.</p>
      ) : (
        <>
          <p className="from">{cart.restaurant_name}</p>
          <ul>
            {cart.items.map((i) => (
              <li key={i.dish_id}>
                <span>{i.name}</span>
                <span className="price">₹{i.line_total}</span>
                <span className="stepper">
                  <button aria-label={`One less ${i.name}`} onClick={() => setQuantity(i.dish_id, i.quantity - 1)}>−</button>
                  {i.quantity}
                  <button aria-label={`One more ${i.name}`} onClick={() => setQuantity(i.dish_id, i.quantity + 1)}>+</button>
                </span>
              </li>
            ))}
          </ul>
          <p className="total"><span>Total</span><span>₹{cart.total}</span></p>
          <p>Arrives in about {cart.eta_minutes} minutes.</p>
          {cart.over_budget && <p className="error">Above your usual ₹{cart.budget}.</p>}
        </>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  );
}
