import { useCallback, useEffect, useState } from "react";
import { api, getToken, setToken, type Cart, type Order, type Profile } from "./api";
import Auth from "./Auth";
import Chat from "./Chat";
import ProfilePanel from "./ProfilePanel";
import Ticket from "./Ticket";
import Tracker from "./Tracker";

export default function App() {
  const [signedIn, setSignedIn] = useState(Boolean(getToken()));
  const [profile, setProfile] = useState<Profile | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);
  const [orderId, setOrderId] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);

  const signOut = useCallback(() => {
    setToken(null);
    sessionStorage.clear();
    setProfile(null);
    setCart(null);
    setOrderId(null);
    setSignedIn(false);
  }, []);

  const refreshCart = useCallback(() => api<Cart>("/api/cart").then(setCart), []);

  useEffect(() => {
    if (!signedIn) return;
    Promise.all([
      api<Profile>("/api/profile").then(setProfile),
      refreshCart(),
      api<Order[]>("/api/orders").then((all) => {
        const active = all.find((o) => o.status !== "DELIVERED" && o.status !== "CANCELLED");
        setOrderId(active?.order_id ?? null);
      }),
    ]).catch((e) => e.status === 401 && signOut());
  }, [signedIn, refreshCart, signOut]);

  if (!signedIn) return <Auth onDone={() => setSignedIn(true)} />;
  if (!profile) return <p className="loading">Opening your kitchen ticket…</p>;

  return (
    <div className="app">
      <header>
        <h1>Twiggy Genie</h1>
        <p>
          {profile.city}, {profile.diet}
          {profile.allergens.length > 0 && `, avoiding ${profile.allergens.join(", ").replace(/_/g, " ")}`}
        </p>
        <button className="quiet" onClick={() => setEditing((v) => !v)}>
          {editing ? "Close profile" : "Edit profile"}
        </button>
        <button className="quiet" onClick={signOut}>Sign out</button>
      </header>

      {editing && (
        <ProfilePanel
          profile={profile}
          onSaved={(p) => { setProfile(p); setEditing(false); refreshCart(); }}
        />
      )}

      <main>
        <Chat onCart={setCart} onOrder={setOrderId} />
        <aside>
          {orderId && <Tracker key={orderId} orderId={orderId} />}
          <Ticket cart={cart} onChange={setCart} />
        </aside>
      </main>
    </div>
  );
}
