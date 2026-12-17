import { useEffect, useState } from "react";
import { loadApi } from "../lib/api";
import type { ProductAccess as Access } from "../lib/types";
import { useToast } from "./ui";

const day = (d: string) => new Date(`${d}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" });

/** The other GeoEstate products the organization has: their licence, seats in use, and who may open each. For owners and administrators. */
export default function ProductAccess({ onChanged }: { onChanged?: () => void }) {
  const toast = useToast();
  const [items, setItems] = useState<Access[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  useEffect(() => { void loadApi().then((api) => api.productAccess()).then(setItems, () => setItems([])); }, []);
  if (!items || items.length === 0) return null;

  async function toggle(p: Access, userId: string, granted: boolean) {
    setBusy(`${p.product}:${userId}`);
    try {
      const next = await (await loadApi()).setProductAccess(p.product, userId, granted);
      setItems((all) => (all ?? []).map((x) => (x.product === next.product ? next : x)));
      onChanged?.();
    } catch (e) { toast(e instanceof Error ? e.message : "Could not change access.", "error"); } finally { setBusy(null); }
  }

  return (
    <section className="card" aria-labelledby="org-products-h">
      <h2 id="org-products-h">Products</h2>
      <p className="field-hint">Owners and administrators can open every product. Tick the other people who should have a place in each one.</p>
      {items.map((p) => (
        <div key={p.product} className="org-product">
          <h3>{p.plan_name} <span className="badge">{p.status_name}</span></h3>
          <p className="muted">
            {p.subscription_ends ? `Runs until ${day(p.subscription_ends)}. ` : ""}
            <span className="tnum"><strong>{p.used}</strong>{p.seats != null ? ` of ${p.seats} seats in use` : " people have access"}</span>
          </p>
          <ul className="org-access">
            {p.people.map((m) => (
              <li key={m.user_id}>
                <label>
                  <input type="checkbox" checked={m.has} disabled={m.always || busy === `${p.product}:${m.user_id}`}
                    aria-label={`${m.name} can open ${p.name}`} onChange={(e) => void toggle(p, m.user_id, e.target.checked)} />
                  {" "}{m.name}
                </label>
                {m.always && <span className="muted"> · always, as {m.role === "owner" ? "owner" : "administrator"}</span>}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </section>
  );
}
