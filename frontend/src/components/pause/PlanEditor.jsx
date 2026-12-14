import { ArrowRight, Check, LockKeyhole, RotateCcw, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";

const COUNTRY_FLAGS = {
  au: "🇦🇺",
  ca: "🇨🇦",
  de: "🇩🇪",
  fr: "🇫🇷",
  gb: "🇬🇧",
  in: "🇮🇳",
  nl: "🇳🇱",
  nz: "🇳🇿",
  sg: "🇸🇬",
  us: "🇺🇸",
};

function splitTitles(value) {
  return value
    .split(",")
    .map((title) => title.trim())
    .filter(Boolean);
}

export default function PlanEditor({ plan, onApprove, onEdit, busy }) {
  const headingRef = useRef(null);
  const [titles, setTitles] = useState(() => [...(plan.title_variants || [])]);
  const [draftTitle, setDraftTitle] = useState("");
  const [location, setLocation] = useState(plan.location || "");
  const [days, setDays] = useState(plan.max_days_old ?? 30);
  const [target, setTarget] = useState(plan.target_postings ?? 100);
  const [titleError, setTitleError] = useState("");
  const [notice, setNotice] = useState("");

  const suggestedTitles = plan.title_variants || [];
  const edits = useMemo(() => {
    const changed = {};
    if (JSON.stringify(titles) !== JSON.stringify(suggestedTitles)) changed.title_variants = titles;
    if (location.trim() !== (plan.location || "")) changed.location = location.trim();
    if (Number(days) !== plan.max_days_old) changed.max_days_old = Number(days);
    if (Number(target) !== plan.target_postings) changed.target_postings = Number(target);
    return changed;
  }, [titles, suggestedTitles, location, plan.location, days, plan.max_days_old, target, plan.target_postings]);

  const country = (plan.country || "").toLowerCase();
  const flag = COUNTRY_FLAGS[country] || "🌐";
  const hasEdits = Object.keys(edits).length > 0;

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  function addTitle(rawTitle = draftTitle) {
    const title = rawTitle.trim();
    if (!title) return;
    if (titles.length >= 5) {
      setTitleError("You can search up to 5 job titles.");
      return;
    }
    if (title.length > 80) {
      setTitleError("Each title must be 80 characters or fewer.");
      return;
    }
    if (titles.some((item) => item.toLowerCase() === title.toLowerCase())) {
      setTitleError("That title is already in the search plan.");
      return;
    }
    setTitles((current) => [...current, title]);
    setDraftTitle("");
    setTitleError("");
  }

  function handleTitleKeyDown(event) {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addTitle();
    } else if (event.key === "Backspace" && !draftTitle && titles.length) {
      setTitles((current) => current.slice(0, -1));
    }
  }

  function handleTitlePaste(event) {
    const pasted = event.clipboardData.getData("text");
    if (!pasted.includes(",")) return;
    event.preventDefault();
    const incoming = splitTitles(pasted);
    const unique = incoming.filter(
      (title, index) =>
        !titles.some((current) => current.toLowerCase() === title.toLowerCase()) &&
        incoming.findIndex((value) => value.toLowerCase() === title.toLowerCase()) === index,
    );
    if (unique.length + titles.length > 5) {
      setTitleError("You can search up to 5 job titles.");
      return;
    }
    if (unique.some((title) => title.length > 80)) {
      setTitleError("Each title must be 80 characters or fewer.");
      return;
    }
    setTitles((current) => [...current, ...unique]);
    setDraftTitle("");
    setTitleError("");
  }

  function resetPlan() {
    setTitles([...suggestedTitles]);
    setLocation(plan.location || "");
    setDays(plan.max_days_old ?? 30);
    setTarget(plan.target_postings ?? 100);
    setDraftTitle("");
    setTitleError("");
    setNotice("Suggested plan restored.");
  }

  function submit(event) {
    event.preventDefault();
    if (titles.length === 0) {
      setTitleError("Add at least one job title.");
      return;
    }
    if (hasEdits) onEdit(edits);
    else onApprove();
  }

  return (
    <form className="plan-editor card card--raised" onSubmit={submit}>
      <div className="pause-banner">
        <span className="pause-banner__mark">
          <Check aria-hidden="true" size={19} />
        </span>
        <div>
          <p className="eyebrow">Human review</p>
          <h1 id="plan-editor-heading" ref={headingRef} tabIndex="-1">
            Review the search plan
          </h1>
        </div>
      </div>
      <p className="plan-editor__intro">
        Check the titles and coverage before the agent gathers postings. Country is set from your location.
      </p>

      <section className="plan-field">
        <div className="plan-field__heading">
          <label className="field-label" htmlFor="plan-title">
            Job titles
          </label>
          <span className="field-note">{titles.length} of 5</span>
        </div>
        <div className={`tag-input${titleError ? " has-error" : ""}`}>
          {titles.map((title) => (
            <span className="title-tag" key={title}>
              {title}
              <button
                type="button"
                disabled={busy}
                aria-label={`Remove ${title}`}
                onClick={() => {
                  setTitles((current) => current.filter((item) => item !== title));
                  setTitleError(titles.length === 1 ? "Add at least one job title." : "");
                }}
              >
                <X aria-hidden="true" size={13} />
              </button>
            </span>
          ))}
          <input
            id="plan-title"
            value={draftTitle}
            disabled={busy || titles.length >= 5}
            maxLength={80}
            placeholder={titles.length < 5 ? "Add a title, then press Enter" : "Title limit reached"}
            aria-describedby="plan-title-help"
            onChange={(event) => setDraftTitle(event.target.value)}
            onKeyDown={handleTitleKeyDown}
            onPaste={handleTitlePaste}
          />
        </div>
        <span className={titleError ? "field-error" : "field-note"} id="plan-title-help">
          {titleError || "Press Enter or comma to add a title. Backspace removes the last title."}
        </span>
      </section>

      <div className="plan-editor__grid">
        <label className="field-group" htmlFor="plan-location">
          <span className="field-label">
            Location
            {Object.hasOwn(edits, "location") && <span className="edited-mark">Edited</span>}
          </span>
          <input
            id="plan-location"
            maxLength={120}
            value={location}
            disabled={busy}
            onChange={(event) => setLocation(event.target.value)}
          />
          <span className="field-note">{location.length}/120 characters</span>
        </label>
        <div className="field-group">
          <span className="field-label">Country</span>
          <span className="country-badge" title="Set from your location">
            <span aria-hidden="true">{flag}</span>
            {country.toUpperCase() || "Unknown"}
            <LockKeyhole aria-label="Locked" size={14} />
          </span>
          <span className="field-note">Set from your location</span>
        </div>
      </div>

      <label className="range-field" htmlFor="plan-days">
        <span className="range-field__heading">
          <span className="field-label">
            Posted within
            {Object.hasOwn(edits, "max_days_old") && <span className="edited-mark">Edited</span>}
          </span>
          <span className="range-value numeric">{days} days</span>
        </span>
        <input
          id="plan-days"
          type="range"
          min="1"
          max="365"
          step="1"
          value={days}
          disabled={busy}
          onChange={(event) => setDays(Number(event.target.value))}
        />
        <span className="range-ticks" aria-hidden="true">
          <span style={{ left: "0%" }}>1</span>
          <span style={{ left: "2%" }}>7</span>
          <span style={{ left: "8%" }}>30</span>
          <span style={{ left: "25%" }}>90</span>
          <span style={{ left: "100%" }}>365 days</span>
        </span>
      </label>

      <label className="range-field" htmlFor="plan-target">
        <span className="range-field__heading">
          <span className="field-label">
            Target postings
            {Object.hasOwn(edits, "target_postings") && <span className="edited-mark">Edited</span>}
          </span>
          <span className="range-value numeric">{target} postings</span>
        </span>
        <input
          id="plan-target"
          type="range"
          min="10"
          max="300"
          step="5"
          value={target}
          disabled={busy}
          onChange={(event) => setTarget(Number(event.target.value))}
        />
        <span className="field-note">More postings mean a slower, more thorough search.</span>
      </label>

      {notice && <p className="sr-only" role="status">{notice}</p>}
      <div className="plan-editor__footer">
        <button type="button" className="text-button" onClick={resetPlan} disabled={busy}>
          <RotateCcw aria-hidden="true" size={14} />
          Reset to suggested
        </button>
        <button
          className="button button--primary"
          type="submit"
          disabled={busy || titles.length === 0}
        >
          {busy ? (
            <>
              <span className="loading-spinner" aria-hidden="true" />
              Continuing
            </>
          ) : hasEdits ? (
            <>
              Save changes and fetch
              <ArrowRight aria-hidden="true" size={16} />
            </>
          ) : (
            <>
              Approve and fetch jobs
              <ArrowRight aria-hidden="true" size={16} />
            </>
          )}
        </button>
      </div>
    </form>
  );
}
