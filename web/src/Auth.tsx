import { useState, type FormEvent } from "react";
import { api, setToken } from "./api";
import { FoodFields, type Food } from "./Fields";

export default function Auth({ onDone }: { onDone: () => void }) {
  const [creating, setCreating] = useState(true);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [food, setFood] = useState<Food>({ city: "Bengaluru", diet: "veg", allergens: [], budget: 500, address: "" });
  const [error, setError] = useState("");

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError("");
    try {
      const path = creating ? "/api/auth/signup" : "/api/auth/login";
      const body = creating ? { email, password, ...food } : { email, password };
      const { token } = await api<{ token: string }>(path, "POST", body);
      setToken(token);
      onDone();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form className="auth" onSubmit={submit}>
      <h1>Twiggy Genie</h1>
      <p>Say what you feel like eating. Genie never orders without your yes.</p>
      <label>Email
        <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      </label>
      <label>Password
        <input type="password" required minLength={creating ? 8 : 1} value={password}
          onChange={(e) => setPassword(e.target.value)} />
      </label>
      {creating && <FoodFields value={food} onChange={setFood} />}
      {error && <p className="error" role="alert">{error}</p>}
      <button type="submit">{creating ? "Create account" : "Sign in"}</button>
      <button type="button" className="quiet" onClick={() => { setCreating(!creating); setError(""); }}>
        {creating ? "I already have an account" : "Create a new account"}
      </button>
    </form>
  );
}
