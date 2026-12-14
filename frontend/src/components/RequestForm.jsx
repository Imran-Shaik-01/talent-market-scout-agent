import { useState } from "react";

const EXAMPLES = [
  { role: "Data Analyst", location: "Bangalore", note: "clear request" },
  { role: "Engineer", location: "Texas", note: "triggers the pause" },
];

export default function RequestForm({ onSubmit, busy }) {
  const [form, setForm] = useState({
    role: "",
    location: "",
    seniority: "",
    work_mode: "",
    currency: "",
    require_plan_approval: false,
  });
  const [showMore, setShowMore] = useState(false);

  const set = (key) => (e) =>
    setForm((f) => ({ ...f, [key]: e.target.type === "checkbox" ? e.target.checked : e.target.value }));

  function submit(e) {
    e.preventDefault();
    const body = {
      ...form,
      role: form.role.trim(),
      location: form.location.trim(),
    };
    // Keep empty optional fields explicit for the API schema.
    ["seniority", "work_mode", "currency"].forEach((k) => {
      body[k] = body[k].trim() || null;
    });
    onSubmit(body);
  }

  return (
    <form className="card form" onSubmit={submit}>
      <h2>New hiring request</h2>

      <div className="examples">
        <span>Try:</span>
        {EXAMPLES.map((ex) => (
          <button
            key={ex.role}
            type="button"
            className="chip"
            onClick={() => setForm((f) => ({ ...f, role: ex.role, location: ex.location }))}
            title={ex.note}
          >
            {ex.role}, {ex.location}
          </button>
        ))}
      </div>

      <div className="grid2">
        <label>
          Role <span className="req">*</span>
          <input
            value={form.role}
            onChange={set("role")}
            placeholder="e.g. Data Analyst"
            maxLength={120}
            required
          />
        </label>
        <label>
          Location
          <input
            value={form.location}
            onChange={set("location")}
            placeholder="e.g. Bangalore"
            maxLength={120}
          />
        </label>
      </div>

      <button
        type="button"
        className="link"
        onClick={() => setShowMore((s) => !s)}
        aria-expanded={showMore}
      >
        {showMore ? "Hide optional details" : "Add optional details"}
      </button>

      {showMore && (
        <div className="grid3">
          <label>
            Seniority
            <input
              value={form.seniority}
              onChange={set("seniority")}
              placeholder="e.g. Senior"
              maxLength={40}
            />
          </label>
          <label>
            Work mode (not applied)
            <select value={form.work_mode} onChange={set("work_mode")}>
              <option value="">Any</option>
              <option value="remote">Remote</option>
              <option value="on-site">On-site</option>
              <option value="hybrid">Hybrid</option>
            </select>
          </label>
          <label>
            Currency preference (no conversion)
            <input value={form.currency} onChange={set("currency")} placeholder="e.g. INR" maxLength={40} />
          </label>
        </div>
      )}
      {showMore && (
        <p className="hint">
          Adzuna does not provide a reliable work-mode filter. Salary is shown in the market currency;
          currency conversion is not performed.
        </p>
      )}

      <label className="check">
        <input
          type="checkbox"
          checked={form.require_plan_approval}
          onChange={set("require_plan_approval")}
        />
        Let me review the search plan before the agent fetches jobs
      </label>

      <button className="btn primary" type="submit" disabled={busy || !form.role.trim()}>
        {busy ? "Starting…" : "Create market brief"}
      </button>
    </form>
  );
}
