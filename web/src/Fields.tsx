export const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];
const ALLERGENS = ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"];

export type Food = { city: string; diet: string; allergens: string[]; budget: number; address: string };

export function FoodFields({ value, onChange }: { value: Food; onChange: (v: Food) => void }) {
  const set = (patch: Partial<Food>) => onChange({ ...value, ...patch });
  return (
    <>
      <label>City
        <select value={value.city} onChange={(e) => set({ city: e.target.value })}>
          {CITIES.map((c) => <option key={c}>{c}</option>)}
        </select>
      </label>
      <label>Diet
        <select value={value.diet} onChange={(e) => set({ diet: e.target.value })}>
          <option value="veg">Vegetarian</option>
          <option value="jain">Jain</option>
          <option value="eggetarian">Eggetarian</option>
          <option value="nonveg">Non-vegetarian</option>
        </select>
      </label>
      <fieldset>
        <legend>Allergies</legend>
        {ALLERGENS.map((a) => (
          <label key={a} className="check">
            <input
              type="checkbox"
              checked={value.allergens.includes(a)}
              onChange={(e) => set({
                allergens: e.target.checked
                  ? [...value.allergens, a]
                  : value.allergens.filter((x) => x !== a),
              })}
            />
            {a.replace("_", " ")}
          </label>
        ))}
      </fieldset>
      <label>Usual budget (₹)
        <input type="number" min={1} required value={value.budget || ""}
          onChange={(e) => set({ budget: Number(e.target.value) })} />
      </label>
      <label>Delivery address
        <input value={value.address} onChange={(e) => set({ address: e.target.value })}
          placeholder="Flat, street, area" />
      </label>
    </>
  );
}
