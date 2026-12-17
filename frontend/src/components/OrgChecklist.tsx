import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { loadApi } from "../lib/api";
import type { ChecklistItem } from "../lib/types";

/** The first steps for a new organization's owner. It ticks itself as each is done, and goes away when they all are. */
export default function OrgChecklist({ refreshKey }: { refreshKey?: unknown }) {
  const [items, setItems] = useState<ChecklistItem[] | null>(null);
  useEffect(() => { void loadApi().then((api) => api.checklist()).then(setItems, () => setItems([])); }, [refreshKey]);
  if (!items || items.length === 0 || items.every((i) => i.done)) return null;
  const left = items.filter((i) => !i.done).length;
  const go = (to: string) => document.getElementById(to)?.scrollIntoView({ behavior: "smooth", block: "start" });
  return (
    <section className="card" aria-labelledby="org-start-h">
      <h2 id="org-start-h">Getting started <span className="muted">{left} to go</span></h2>
      <ul className="org-start">
        {items.map((i) => (
          <li key={i.key} className={i.done ? "is-done" : ""}>
            <span aria-hidden>{i.done ? "\u2713" : "\u25CB"}</span>{" "}
            {i.done ? <span className="muted">{i.title}</span>
              : i.to.startsWith("/") ? <Link to={i.to}><strong>{i.title}</strong></Link>
              : <button type="button" className="link-btn" onClick={() => go(i.to)}><strong>{i.title}</strong></button>}
            {!i.done && <div className="muted">{i.hint}</div>}
          </li>
        ))}
      </ul>
    </section>
  );
}
