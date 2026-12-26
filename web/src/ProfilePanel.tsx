import { useState, type FormEvent } from "react";
import { api, type Profile } from "./api";
import { FoodFields, type Food } from "./Fields";

export default function ProfilePanel({ profile, onSaved }: { profile: Profile; onSaved: (p: Profile) => void }) {
  const [food, setFood] = useState<Food>(profile);
  const [error, setError] = useState("");

  async function save(e: FormEvent) {
    e.preventDefault();
    const { city, diet, allergens, budget, address } = food;
    try {
      // Sending an unchanged city would reset the saved location.
      onSaved(await api<Profile>("/api/profile", "PATCH", {
        diet, allergens, budget, address, ...(city !== profile.city ? { city } : {}),
      }));
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <form className="profile" onSubmit={save}>
      <FoodFields value={food} onChange={setFood} />
      {error && <p className="error" role="alert">{error}</p>}
      <button type="submit">Save profile</button>
    </form>
  );
}
