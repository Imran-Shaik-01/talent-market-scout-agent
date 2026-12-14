import { useState } from "react";

// Pause 2 (optional): approve or edit the search plan before fetching jobs.
export default function PlanPanel({ plan, onApprove, onEdit, busy }) {
  const [titles, setTitles] = useState((plan.title_variants || []).join(", "));
  const [location, setLocation] = useState(plan.location || "");
  const [days, setDays] = useState(plan.max_days_old ?? 30);
  const [target, setTarget] = useState(plan.target_postings ?? 100);

  const originalTitles = (plan.title_variants || []).join(", ");
  const changed =
    titles.trim() !== originalTitles ||
    location.trim() !== (plan.location || "") ||
    Number(days) !== plan.max_days_old ||
    Number(target) !== plan.target_postings;

  function save(e) {
    e.preventDefault();
    onEdit({
      title_variants: titles.split(",").map((t) => t.trim()).filter(Boolean),
      location: location.trim(),
      max_days_old: Number(days),
      target_postings: Number(target),
    });
  }

  return (
    <form className="card pause" onSubmit={save}>
      <h2>
        <span className="pause-tag">Paused</span> Review the search plan
      </h2>
      <p className="muted">
        Country: <strong>{(plan.country || "").toUpperCase()}</strong>. Edit anything below, or
        approve as it is.
      </p>
      <label>
        Job titles to search (comma separated)
        <input value={titles} onChange={(e) => setTitles(e.target.value)} />
      </label>
      <div className="grid3">
        <label>
          Location
          <input value={location} onChange={(e) => setLocation(e.target.value)} />
        </label>
        <label>
          Posted in the last (days)
          <input type="number" min="1" max="365" value={days} onChange={(e) => setDays(e.target.value)} />
        </label>
        <label>
          Target postings
          <input
            type="number"
            min="10"
            max="300"
            value={target}
            onChange={(e) => setTarget(e.target.value)}
          />
        </label>
      </div>
      <div className="row">
        <button className="btn primary" type="button" onClick={onApprove} disabled={busy || changed}>
          Approve plan
        </button>
        <button className="btn" type="submit" disabled={busy || !changed}>
          Save changes and continue
        </button>
      </div>
    </form>
  );
}
