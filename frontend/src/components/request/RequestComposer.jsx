import { ArrowRight, BriefcaseBusiness, Info, MapPin, Sparkles } from "lucide-react";
import { useState } from "react";
import SegmentedControl from "./SegmentedControl.jsx";
import RecentRequests from "./RecentRequests.jsx";
import Switch from "./Switch.jsx";

const STORAGE_KEY = "talent-market-scout-recent";
const CITIES = [
  "Bangalore",
  "Hyderabad",
  "Mumbai",
  "London",
  "Berlin",
  "Singapore",
  "Toronto",
  "Sydney",
  "Texas",
  "California",
];
const EXAMPLES = [
  {
    role: "Data Analyst",
    location: "Bangalore",
    label: "runs straight through",
    Icon: BriefcaseBusiness,
  },
  {
    role: "Engineer",
    location: "Texas",
    label: "will ask you questions",
    Icon: Sparkles,
  },
];
const INITIAL_FORM = {
  role: "",
  location: "",
  seniority: "",
  work_mode: "",
  currency: "",
  require_plan_approval: false,
};

function readRecentRequests() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(saved)
      ? saved
          .filter((item) => item && typeof item.role === "string")
          .slice(0, 5)
      : [];
  } catch {
    return [];
  }
}

function normalize(value) {
  return value.trim().replace(/\s+/g, " ");
}

export default function RequestComposer({ onSubmit, busy, initialValue }) {
  const [form, setForm] = useState(() => ({
    ...INITIAL_FORM,
    ...initialValue,
    role: initialValue?.role || "",
    location: initialValue?.location || "",
    seniority: initialValue?.seniority || "",
    work_mode: initialValue?.work_mode || "",
    currency: initialValue?.currency || "",
  }));
  const [recent, setRecent] = useState(readRecentRequests);
  const [showRefine, setShowRefine] = useState(false);
  const [selectedExample, setSelectedExample] = useState(null);
  const [submitError, setSubmitError] = useState("");

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function rememberRequest(request) {
    const entry = {
      id: `${Date.now()}-${request.role}-${request.location}`,
      role: request.role,
      location: request.location,
      seniority: request.seniority,
      work_mode: request.work_mode,
      currency: request.currency,
      require_plan_approval: request.require_plan_approval,
    };
    const next = [
      entry,
      ...recent.filter(
        (item) =>
          (item.role || "").toLowerCase() !== entry.role.toLowerCase() ||
          (item.location || "").toLowerCase() !== entry.location.toLowerCase(),
      ),
    ].slice(0, 5);
    setRecent(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Recent requests remain usable for the current page.
    }
  }

  function updateRecent(next) {
    setRecent(next);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Storage is optional.
    }
  }

  function submit(event) {
    event.preventDefault();
    const role = normalize(form.role);
    if (!role) {
      setSubmitError("Add a job title to start your market brief.");
      return;
    }

    const request = {
      ...form,
      role,
      location: normalize(form.location),
      seniority: normalize(form.seniority) || null,
      work_mode: form.work_mode || null,
      currency: form.currency || null,
    };
    setSubmitError("");
    rememberRequest(request);
    onSubmit(request);
  }

  return (
    <div className="landing">
      <section className="hero">
        <p className="eyebrow hero__eyebrow">
          <span className="eyebrow__dot" />
          Evidence before instinct
        </p>
        <h1 className="hero__title">How hard is it to hire this role?</h1>
        <p className="hero__description">
          A clear view of demand, pay and skills, grounded in real job postings.
        </p>
        <div className="proof-points" aria-label="How the market brief works">
          <span>Real postings</span>
          <span>Evidence-backed</span>
          <span>You stay in control</span>
        </div>
      </section>

      <form className="composer card card--raised" id="request-form" onSubmit={submit} noValidate>
        <div className="composer__intro">
          <span className="composer__step">01</span>
          <div>
            <p className="eyebrow">Start with the role</p>
            <p className="composer__intro-copy">A city gives the most useful comparison.</p>
          </div>
        </div>

        <div className="sentence-input">
          <span className="sentence-input__text">I’m hiring a</span>
          <label className="sr-only" htmlFor="request-role">
            Job title
          </label>
          <span className="sentence-input__field">
            <input
              id="request-role"
              autoComplete="organization-title"
              maxLength={120}
              placeholder="Data Analyst"
              value={form.role}
              disabled={busy}
              aria-invalid={Boolean(submitError)}
              aria-describedby="role-help role-count"
              onChange={(event) => {
                update("role", event.target.value);
                if (submitError) setSubmitError("");
              }}
            />
            <BriefcaseBusiness aria-hidden="true" size={17} />
          </span>
          <span className="sentence-input__text">in</span>
          <label className="sr-only" htmlFor="request-location">
            City, region or country
          </label>
          <span className="sentence-input__field">
            <input
              id="request-location"
              list="popular-locations"
              maxLength={120}
              placeholder="Bangalore"
              value={form.location}
              disabled={busy}
              aria-describedby="location-help"
              onChange={(event) => update("location", event.target.value)}
            />
            <MapPin aria-hidden="true" size={17} />
          </span>
          <datalist id="popular-locations">
            {CITIES.map((city) => (
              <option key={city} value={city} />
            ))}
          </datalist>
        </div>

        <div className="composer__field-notes">
          <p id="role-help" className={submitError ? "field-error" : "field-note"}>
            {submitError || "Use the title you expect candidates to search for."}
          </p>
          <p id="role-count" className="character-count">
            {form.role.length > 100 && `${form.role.length}/120`}
          </p>
          <p id="location-help" className="field-note">
            Leave blank to search the country. A city works best.
          </p>
        </div>

        <button
          type="button"
          className="refine-trigger"
          aria-expanded={showRefine}
          aria-controls="refine-panel"
          disabled={busy}
          onClick={() => setShowRefine((visible) => !visible)}
        >
          <span>{showRefine ? "Hide refinements" : "Refine (optional)"}</span>
          <span aria-hidden="true" className={`refine-trigger__chevron${showRefine ? " is-open" : ""}`}>
            ↓
          </span>
        </button>

        <div
          className={`refine-panel${showRefine ? " is-open" : ""}`}
          id="refine-panel"
          aria-hidden={!showRefine}
          inert={showRefine ? undefined : ""}
        >
          <div className="refine-panel__inner">
            <div className="refine-grid">
              <SegmentedControl
                label="Seniority"
                name="seniority"
                value={form.seniority}
                onChange={(value) => update("seniority", value)}
                disabled={busy}
                options={[
                  { value: "", label: "Any" },
                  { value: "Junior", label: "Junior" },
                  { value: "Mid", label: "Mid" },
                  { value: "Senior", label: "Senior" },
                  { value: "Lead", label: "Lead" },
                ]}
              />
              <div className="field-group">
                <SegmentedControl
                  label="Work mode"
                  name="work-mode"
                  value={form.work_mode}
                  onChange={(value) => update("work_mode", value)}
                  disabled={busy}
                  options={[
                    { value: "", label: "Any" },
                    { value: "remote", label: "Remote" },
                    { value: "on-site", label: "On-site" },
                    { value: "hybrid", label: "Hybrid" },
                  ]}
                />
                <p className="field-note work-mode-note">
                  <span className="not-applied-tag">Not applied</span>
                  <span>Adzuna has no reliable work-mode filter.</span>
                  <button
                    type="button"
                    className="work-mode-note__info"
                    aria-label="Your work-mode preference is saved with the request but does not filter job postings."
                    title="Your work-mode preference is saved with the request but does not filter job postings."
                  >
                    <Info size={14} aria-hidden="true" />
                  </button>
                </p>
              </div>
              <label className="field-group" htmlFor="currency">
                <span className="field-label">Currency preference</span>
                <select
                  id="currency"
                  value={form.currency}
                  disabled={busy}
                  onChange={(event) => update("currency", event.target.value)}
                >
                  <option value="">Auto (market currency)</option>
                  {["INR", "USD", "GBP", "EUR", "AUD", "CAD", "SGD"].map((currency) => (
                    <option key={currency} value={currency}>
                      {currency}
                    </option>
                  ))}
                </select>
                <span className="field-note">Display preference only; no conversion.</span>
              </label>
            </div>
          </div>
        </div>

        <Switch
          checked={form.require_plan_approval}
          onChange={(checked) => update("require_plan_approval", checked)}
          label="Review the search plan"
          description="Pause before fetching so you can approve or edit the titles and date range."
          disabled={busy}
        />

        <div className="composer__footer">
          <p className="composer__submit-note">
            {submitError
              ? "Fix the highlighted field to continue."
              : form.role.trim()
                ? "Usually takes a minute or two."
                : "Add a job title to start your market brief."}
          </p>
          <button
            type="submit"
            className="button button--primary composer__submit"
            disabled={busy || !form.role.trim()}
          >
            {busy ? (
              <>
                <span className="loading-spinner" aria-hidden="true" />
                Starting
              </>
            ) : (
              <>
                Create market brief
                <ArrowRight className="composer__arrow" aria-hidden="true" size={17} />
              </>
            )}
          </button>
        </div>
      </form>

      <section className="examples-section" aria-label="Example requests">
        <div className="examples-section__heading">
          <span className="eyebrow">See what happens</span>
          <span className="examples-section__hint">Choose a starting point</span>
        </div>
        <div className="example-chips">
          {EXAMPLES.map(({ role, location, label, Icon }) => (
            <button
              type="button"
              className={`example-chip${selectedExample === role ? " is-selected" : ""}`}
              key={role}
              onClick={() => {
                update("role", role);
                update("location", location);
                setSelectedExample(role);
              }}
              onFocus={() => setSelectedExample(role)}
              onBlur={() => setSelectedExample(null)}
              onMouseEnter={() => setSelectedExample(role)}
              onMouseLeave={() => setSelectedExample(null)}
            >
              <Icon aria-hidden="true" size={17} />
              <span className="example-chip__request">
                {role} <span>·</span> {location}
              </span>
              <span className="example-chip__outcome">{label}</span>
            </button>
          ))}
        </div>
      </section>

      <RecentRequests
        items={recent}
        onSelect={(item) => {
        setForm((current) => ({
          ...current,
          role: item.role,
          location: item.location || "",
          seniority: item.seniority || "",
          work_mode: item.work_mode || "",
          currency: item.currency || "",
          require_plan_approval: Boolean(item.require_plan_approval),
        }));
        if (item.seniority || item.work_mode || item.currency) setShowRefine(true);
        }}
        onRemove={(id) => updateRecent(recent.filter((item) => item.id !== id))}
        onClear={() => updateRecent([])}
      />
    </div>
  );
}
