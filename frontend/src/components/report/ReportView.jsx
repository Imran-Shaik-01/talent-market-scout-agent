import {
  AlertTriangle,
  ArrowDownToLine,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  CircleHelp,
  Copy,
  ExternalLink,
  FileJson2,
  FileText,
  Info,
  Printer,
  RefreshCw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { downloadFile } from "../../api.js";

const SECTIONS = [
  ["summary", "Summary"],
  ["outlook", "Outlook"],
  ["insights", "Insights"],
  ["recommendations", "Recommendations"],
  ["market-detail", "Market detail"],
  ["run-notes", "Run notes"],
];
const SKILL_CAVEAT =
  "Skill findings are directional: Adzuna descriptions may be truncated, so some requested skills can be missing.";

const numberFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 });

function formatNumber(value, digits = 0) {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  return new Intl.NumberFormat(undefined, {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  }).format(Number(value));
}

function formatPercent(value) {
  return value == null || !Number.isFinite(Number(value))
    ? "—"
    : `${Math.round(Number(value) * 100)}%`;
}

function formatCurrency(value, currency) {
  if (value == null || !Number.isFinite(Number(value))) return "—";
  try {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: currency || "USD",
      maximumFractionDigits: 0,
    }).format(Number(value));
  } catch {
    return `${currency || ""} ${numberFormat.format(Number(value))}`.trim();
  }
}

function safeUrl(url) {
  return /^https?:\/\//i.test(url || "");
}

function useSectionSpy() {
  const [active, setActive] = useState("summary");

  useEffect(() => {
    const targets = SECTIONS.map(([id]) => document.getElementById(id)).filter(Boolean);
    if (!targets.length || !("IntersectionObserver" in window)) return undefined;
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries
          .filter((entry) => entry.isIntersecting)
          .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
        if (visible[0]) setActive(visible[0].target.id);
      },
      { rootMargin: "-18% 0px -68% 0px" },
    );
    targets.forEach((target) => observer.observe(target));
    return () => observer.disconnect();
  }, []);

  return active;
}

function CountUp({ value, format = formatNumber }) {
  const reducedMotion = useReducedMotion();
  const [displayValue, setDisplayValue] = useState(reducedMotion ? value : 0);

  useEffect(() => {
    if (!Number.isFinite(value)) return undefined;
    if (reducedMotion) {
      setDisplayValue(value);
      return undefined;
    }

    let frame;
    const start = performance.now();
    const duration = 900;
    const tick = (now) => {
      const progress = Math.min(1, (now - start) / duration);
      const eased = 1 - (1 - progress) ** 4;
      setDisplayValue(value * eased);
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value, reducedMotion]);

  return <>{format(displayValue)}</>;
}

function SectionHeading({ eyebrow, title, action, id }) {
  return (
    <div className="report-section__heading">
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h2 id={id}>{title}</h2>
      </div>
      {action}
    </div>
  );
}

function Warnings({ brief }) {
  const warning = brief.data_warning
    ?.replace(/Skill findings are directional(?: because|:)[^.]*\./i, "")
    .trim();
  return (
    <div className="report-warnings">
      {warning && (
        <div className="alert alert--warning" role="status">
          <AlertTriangle className="alert__icon" aria-hidden="true" size={18} />
          <p>
            <strong>Read with care.</strong> {warning}
          </p>
        </div>
      )}
      {brief.model_warning && (
        <div className="alert alert--warning" role="status">
          <ShieldAlert className="alert__icon" aria-hidden="true" size={18} />
          <p>
            <strong>Model fallback used.</strong> {brief.model_warning}
          </p>
        </div>
      )}
    </div>
  );
}

function Outlook({ outlook }) {
  const labels = ["Favourable", "Competitive", "Hard to fill"];
  const index = Math.max(0, labels.indexOf(outlook.label));
  const position = `${((index + 0.5) / labels.length) * 100}%`;
  const outlookClass = outlook.label.toLowerCase().replace(/\s+/g, "-");

  return (
    <section className="report-section" id="outlook">
      <SectionHeading eyebrow="Demand-side estimate" title="Hiring outlook" id="outlook-heading" />
      <div className="outlook-card card">
        <p className={`outlook-card__label outlook-card__label--${outlookClass}`}>
          {outlook.label}
        </p>
        <div
          className="outlook-meter"
          role="img"
          aria-label={`Outlook: ${outlook.label}. ${outlook.reason}`}
          style={{ "--meter-position": position }}
        >
          <span className="outlook-meter__marker" />
          <div className="outlook-meter__track" aria-hidden="true">
            <span />
            <span />
            <span />
          </div>
          <div className="outlook-meter__labels" aria-hidden="true">
            {labels.map((label) => (
              <span key={label}>{label}</span>
            ))}
          </div>
        </div>
        <p className="outlook-card__reason">{outlook.reason}</p>
        <p className="field-note">
          A demand-side estimate based on listings. Adzuna has no data on how many candidates are
          available.
        </p>
      </div>
    </section>
  );
}

function KpiStrip({ brief, analysis }) {
  const recency = analysis?.demand?.recency;
  const employers = analysis?.demand?.employers;
  const compensation = analysis?.compensation;
  const metrics = [
    {
      label: "Postings analysed",
      value: brief.run_notes?.postings_analysed,
      format: (value) => formatNumber(value),
    },
    {
      label: "Distinct employers",
      value: employers?.distinct,
      format: (value) => formatNumber(value),
    },
    {
      label: "Postings disclosing pay",
      value: compensation?.share_with_pay,
      format: formatPercent,
    },
    {
      label: "Median posting age",
      value: recency?.median_age_days,
      format: (value) => `${formatNumber(value, 1)} days`,
    },
  ].filter((metric) => metric.value != null && Number.isFinite(Number(metric.value)));

  if (!metrics.length) return null;

  return (
    <div className="kpi-strip card" aria-label="Market facts">
      {metrics.map((metric) => (
        <div className="kpi" key={metric.label}>
          <span className="kpi__value numeric">
            <CountUp value={Number(metric.value)} format={metric.format} />
          </span>
          <span className="kpi__label">{metric.label}</span>
        </div>
      ))}
    </div>
  );
}

function ConfidencePill({ confidence }) {
  const levels = { Low: 1, Medium: 2, High: 3 };
  const Icon = confidence === "High" ? CheckCircle2 : confidence === "Medium" ? CircleHelp : Info;
  const count = levels[confidence] || 1;
  return (
    <span className={`confidence-pill confidence-pill--${(confidence || "Low").toLowerCase()}`}>
      <Icon aria-hidden="true" size={14} />
      {confidence || "Low"}
      <span className="confidence-pill__meter" aria-hidden="true">
        {[1, 2, 3].map((level) => (
          <span className={level <= count ? "is-filled" : ""} key={level} />
        ))}
      </span>
    </span>
  );
}

function EvidenceDrawer({ evidence }) {
  if (!Array.isArray(evidence) || !evidence.length) {
    return <p className="field-note">No individual posting links were supplied for this finding.</p>;
  }
  return (
    <details className="evidence-drawer">
      <summary>
        Inspect source postings
        <ChevronDown aria-hidden="true" size={15} />
      </summary>
      <ul className="evidence-drawer__list">
        {evidence.map((item, index) => (
          <li className="evidence-drawer__item" key={item.id || `${item.title}-${index}`}>
            <span>
              {safeUrl(item.url) ? (
                <a href={item.url} target="_blank" rel="noopener noreferrer">
                  {item.title || item.id || "View posting"}
                  <ExternalLink aria-hidden="true" size={12} />
                </a>
              ) : (
                <strong>{item.title || item.id || "Posting"}</strong>
              )}
              {item.company && <span className="evidence-drawer__company"> · {item.company}</span>}
            </span>
          </li>
        ))}
      </ul>
    </details>
  );
}

function InsightCard({ insight, index }) {
  const reducedMotion = useReducedMotion();
  return (
    <motion.article
      className="insight-card card"
      initial={reducedMotion ? false : { opacity: 0, y: 8 }}
      whileInView={reducedMotion ? undefined : { opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.15 }}
      transition={{ duration: 0.32, delay: Math.min(index * 0.04, 0.16) }}
    >
      <div className="insight-card__top">
        <p className="insight-card__text">{insight.text}</p>
        <ConfidencePill confidence={insight.confidence} />
      </div>
      <div className="insight-card__meta">
        <span>Based on {formatNumber(insight.evidence_count)} postings</span>
      </div>
      <EvidenceDrawer evidence={insight.evidence} />
    </motion.article>
  );
}

function SalaryRange({ band, compensation, onCopy }) {
  if (band.median == null) {
    return (
      <div className="salary-empty">
        <span className="salary-empty__icon">
          <CircleHelp aria-hidden="true" size={18} />
        </span>
        <p className="recommendation-title">No posting disclosed pay</p>
        <p className="field-note">
          Adzuna listings often omit salary. No pay band is shown rather than estimating one.
        </p>
      </div>
    );
  }

  const low = band.low ?? compensation?.p25;
  const high = band.high ?? compensation?.p75;
  const min = compensation?.min ?? low;
  const max = compensation?.max ?? high;
  const canPlot = low != null && high != null && min != null && max != null;
  const range = Number(max) - Number(min);
  const position = (value) =>
    range > 0 ? Math.max(0, Math.min(100, ((Number(value) - Number(min)) / range) * 100)) : 50;
  const rangeStart = position(low);
  const rangeEnd = position(high);
  const medianPosition = position(band.median);

  return (
    <div className="salary-range">
      <div className="salary-range__header">
        <div>
          <p className="eyebrow">Annual salary range</p>
          <p className="salary-range__median">{formatCurrency(band.median, band.currency)}</p>
          <p className="field-note">Median of {formatNumber(band.based_on_postings)} postings that disclose pay.</p>
        </div>
        <button type="button" className="icon-button" aria-label="Copy salary median" onClick={() => onCopy(formatCurrency(band.median, band.currency))}>
          <Copy aria-hidden="true" size={16} />
        </button>
      </div>
      {canPlot ? (
        <div
          className="salary-plot"
          role="img"
          aria-label={`Median ${formatCurrency(band.median, band.currency)}; middle 50 percent from ${formatCurrency(low, band.currency)} to ${formatCurrency(high, band.currency)}.`}
          style={{
            "--range-start": `${Math.min(rangeStart, rangeEnd)}%`,
            "--range-width": `${Math.max(0, rangeEnd - rangeStart)}%`,
            "--median-position": `${medianPosition}%`,
          }}
        >
          <span className="salary-plot__track" />
          <span className="salary-plot__range" />
          <span className="salary-plot__median" />
          <span className="salary-plot__value">{formatCurrency(band.median, band.currency)}</span>
          <span className="salary-plot__endpoints">
            <span>{formatCurrency(min, band.currency)}</span>
            <span>{formatCurrency(max, band.currency)}</span>
          </span>
        </div>
      ) : (
        <p className="field-note">The median is available, but not enough range values were supplied for a chart.</p>
      )}
      {band.note && <p className="field-note">{band.note}</p>}
    </div>
  );
}

function SkillBars({ skills }) {
  if (!skills.length) {
    return <p className="field-note">No skills could be identified in the available postings.</p>;
  }
  const maxShare = Math.max(...skills.map((item) => Number(item.share) || 0), 0.01);
  const skillList = skills.map((item) => item.skill).filter(Boolean).join(", ");
  return (
    <>
      <ul className="skill-bars">
        {skills.map((skill, index) => (
          <li className="skill-bar" key={skill.skill || index}>
            <div className="skill-bar__meta">
              <span className="skill-bar__name">{skill.skill}</span>
              <span className="skill-bar__detail">
                {formatNumber(skill.postings)} · {formatPercent(skill.share)}
              </span>
            </div>
            <div className="bar-track" aria-hidden="true">
              <span
                className="bar-track__fill"
                style={{ "--bar-value": `${Math.max(2, (Number(skill.share || 0) / maxShare) * 100)}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
      <span className="sr-only">{skillList}</span>
    </>
  );
}

function EmployerBars({ employers }) {
  const top = Array.isArray(employers?.top) ? employers.top.slice(0, 10) : [];
  if (!top.length) return null;
  const maxCount = Math.max(...top.map((item) => Number(item.postings) || 0), 1);
  return (
    <section className="chart-card card" aria-labelledby="employer-chart-title">
      <h3 id="employer-chart-title">Top employers</h3>
      <ul className="employer-bars">
        {top.map((item) => (
          <li className="employer-bar" key={item.employer}>
            <div className="employer-bar__meta">
              <span className="employer-bar__name">{item.employer}</span>
              <span className="employer-bar__detail">
                {formatNumber(item.postings)} · {formatPercent(item.share)}
              </span>
            </div>
            <div className="bar-track" aria-hidden="true">
              <span
                className="bar-track__fill"
                style={{ "--bar-value": `${(Number(item.postings) / maxCount) * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

function RecencyBars({ recency }) {
  const periods = [
    ["Last 7 days", recency?.share_last_7_days],
    ["Last 14 days", recency?.share_last_14_days],
    ["Last 30 days", recency?.share_last_30_days],
  ].filter(([, value]) => value != null && Number.isFinite(Number(value)));
  if (!periods.length) return null;
  return (
    <section className="chart-card card" aria-labelledby="recency-chart-title">
      <h3 id="recency-chart-title">Posting recency</h3>
      <ul className="recency-bars">
        {periods.map(([label, value]) => (
          <li className="recency-bar" key={label}>
            <span className="recency-bar__detail">{formatPercent(value)}</span>
            <span className="recency-bar__track" aria-hidden="true">
              <span className="recency-bar__fill" style={{ "--bar-value": `${Number(value) * 100}%` }} />
            </span>
            <span className="field-note">{label}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function MarketDetails({ analysis }) {
  const employers = analysis?.demand?.employers;
  const recency = analysis?.demand?.recency;
  const extraction = analysis?.skills?.extraction;
  const hasExtraction =
    extraction?.llm_postings != null || extraction?.keyword_fallback_postings != null;
  if (!employers?.top?.length && !recency && !hasExtraction) return null;

  return (
    <section className="report-section" id="market-detail">
      <SectionHeading eyebrow="Under the surface" title="Market detail" />
      <div className="market-details-grid">
        <EmployerBars employers={employers} />
        <RecencyBars recency={recency} />
        {hasExtraction && (
          <section className="chart-card card chart-card--wide">
            <h3>Skill extraction coverage</h3>
            <p className="field-note">
              {formatNumber(extraction.llm_postings)} postings analysed with the language model;{" "}
              {formatNumber(extraction.keyword_fallback_postings)} with keyword fallback.
            </p>
          </section>
        )}
      </div>
    </section>
  );
}

function RunNotes({ notes }) {
  const groups = [
    ["Questions and answers", notes.questions_and_answers],
    ["Assumptions", notes.assumptions],
    ["Other notes", notes.notes],
  ];
  return (
    <section className="report-section" id="run-notes">
      <SectionHeading eyebrow="How this brief was made" title="Run notes" />
      <div className="run-notes card">
        {groups.map(([title, entries]) => (
          <details className="run-notes__group" key={title}>
            <summary>
              <span>
                {title} <span className="run-notes__count">{entries?.length || 0}</span>
              </span>
              <ChevronDown aria-hidden="true" size={15} />
            </summary>
            {entries?.length ? (
              <ul>
                {entries.map((entry, index) => (
                  <li key={`${title}-${index}`}>{entry}</li>
                ))}
              </ul>
            ) : (
              <p className="field-note">None.</p>
            )}
          </details>
        ))}
      </div>
    </section>
  );
}

function EmptyState({ warning, onEditRequest }) {
  return (
    <section className="empty-state card" aria-labelledby="empty-heading">
      <svg className="empty-state__mark" viewBox="0 0 96 96" fill="none" aria-hidden="true">
        <circle cx="48" cy="48" r="36" stroke="currentColor" strokeWidth="2" />
        <circle cx="48" cy="48" r="22" stroke="currentColor" strokeOpacity=".35" />
        <path d="M48 13v12m0 46v12M13 48h12m46 0h12M48 48l18-20" stroke="currentColor" strokeWidth="2" />
        <circle cx="48" cy="48" r="5" fill="var(--signal)" />
      </svg>
      <p className="eyebrow">No postings to compare</p>
      <h2 id="empty-heading">We didn’t find enough market evidence.</h2>
      <p>{warning || "Try a broader title or location, or widen the date range."}</p>
      <ul className="empty-state__suggestions">
        <li>Broaden the job title</li>
        <li>Try a nearby city or region</li>
        <li>Widen the date range</li>
      </ul>
      <button type="button" className="button button--primary" onClick={onEditRequest}>
        Edit and re-run
        <ArrowRight aria-hidden="true" size={16} />
      </button>
    </section>
  );
}

export default function ReportView({
  result = {},
  runId,
  events = [],
  demo = false,
  onNewRequest,
  onEditRequest,
}) {
  const reducedMotion = useReducedMotion();
  const [filter, setFilter] = useState("All");
  const [toast, setToast] = useState("");
  const [downloadBusy, setDownloadBusy] = useState("");
  const toastTimer = useRef(null);
  const activeSection = useSectionSpy();
  const brief = result.brief || {};
  const analysis = result.analysis || {};
  const recommendations = brief.recommendations || {};
  const band = recommendations.salary_band || {};
  const outlook = brief.hiring_outlook || { label: "Competitive", reason: "No outlook data was supplied." };
  const notes =
    brief.run_notes ||
    (Array.isArray(result.run_notes) ? { notes: result.run_notes } : result.run_notes) ||
    {};
  const insights = Array.isArray(brief.insights) ? brief.insights : [];
  const skills = Array.isArray(recommendations.top_skills) ? recommendations.top_skills : [];
  const fetchFailed = analysis.search?.fetch_failed;
  const postingCount = notes.postings_analysed ?? analysis.postings_analysed;
  const noPostings = postingCount != null && Number(postingCount) === 0;
  const doneAt = events.findLast?.((event) => event.type === "done")?.at;
  const marketHasDetails =
    Boolean(analysis.demand?.employers?.top?.length) ||
    Boolean(analysis.demand?.recency) ||
    analysis.skills?.extraction?.llm_postings != null ||
    analysis.skills?.extraction?.keyword_fallback_postings != null;
  const visibleSections = noPostings || fetchFailed
    ? SECTIONS.filter(([id]) => id === "run-notes")
    : SECTIONS.filter(([id]) => id !== "market-detail" || marketHasDetails);

  useEffect(() => () => window.clearTimeout(toastTimer.current), []);

  useEffect(() => {
    document.getElementById("report-title")?.focus();
  }, []);

  const showToast = (message) => {
    setToast(message);
    window.clearTimeout(toastTimer.current);
    toastTimer.current = window.setTimeout(() => setToast(""), 3000);
  };

  async function copyText(value, successMessage) {
    try {
      await navigator.clipboard.writeText(value || "");
      showToast(successMessage);
    } catch {
      showToast("Copy failed. Select and copy the text instead.");
    }
  }

  async function download(kind, filename) {
    setDownloadBusy(kind);
    try {
      if (demo) {
        const content =
          kind === "brief.json"
            ? JSON.stringify(brief, null, 2)
            : result.brief_markdown || "";
        const type = kind === "brief.json" ? "application/json" : "text/markdown";
        const url = URL.createObjectURL(new Blob([content], { type }));
        const link = document.createElement("a");
        link.href = url;
        link.download = filename;
        link.click();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      } else {
        await downloadFile(runId, kind, filename);
      }
      showToast(`${filename} downloaded.`);
    } catch (error) {
      showToast(error.message || "Download failed. Please try again.");
    } finally {
      setDownloadBusy("");
    }
  }

  const motionProps = reducedMotion
    ? {}
    : { initial: { opacity: 0, y: 10 }, animate: { opacity: 1, y: 0 }, transition: { duration: 0.35 } };

  const filteredInsights =
    filter === "All" ? insights : insights.filter((insight) => insight.confidence === filter);

  return (
    <>
      <div className="report-layout">
        <motion.article
          className="report"
          {...motionProps}
          aria-labelledby="report-title"
        >
          <header className="report-header card card--raised">
            <div className="report-header__top">
              <p className="eyebrow">
                <span className="eyebrow__dot" />
                Talent market brief
              </p>
              <span className="report-header__meta">
                <Sparkles aria-hidden="true" size={14} />
                {doneAt ? `Completed ${new Date(doneAt).toLocaleString()}` : "Current run"}
              </span>
            </div>
            <h1 className="report-header__title" id="report-title" tabIndex="-1">
              {brief.role || "Hiring market"}
            </h1>
            {brief.location && <p className="report-header__location">{brief.location}</p>}
            <div className="report-actions">
              <button
                type="button"
                className="button button--primary"
                onClick={() => copyText(result.brief_markdown, "Brief copied to clipboard.")}
              >
                <Copy aria-hidden="true" size={16} />
                Copy brief
              </button>
              <details className="action-menu">
                <summary className="button button--quiet">
                  <ArrowDownToLine aria-hidden="true" size={16} />
                  Download
                  <ChevronDown aria-hidden="true" size={14} />
                </summary>
                <div className="action-menu__items">
                  <button
                    type="button"
                    disabled={Boolean(downloadBusy)}
                    onClick={() => download("brief.md", "talent-market-brief.md")}
                  >
                    {downloadBusy === "brief.md" ? <span className="loading-spinner" /> : <FileText size={15} />}
                    Markdown
                  </button>
                  <button
                    type="button"
                    disabled={Boolean(downloadBusy)}
                    onClick={() => download("brief.json", "talent-market-brief.json")}
                  >
                    {downloadBusy === "brief.json" ? <span className="loading-spinner" /> : <FileJson2 size={15} />}
                    JSON
                  </button>
                  {!demo && (
                    <button
                      type="button"
                      disabled={Boolean(downloadBusy)}
                      onClick={() => download("postings.csv", "talent-market-postings.csv")}
                    >
                      {downloadBusy === "postings.csv" ? <span className="loading-spinner" /> : <ArrowDownToLine size={15} />}
                      Postings CSV
                    </button>
                  )}
                </div>
              </details>
              <button type="button" className="button button--quiet" onClick={() => window.print()}>
                <Printer aria-hidden="true" size={16} />
                Print / Save PDF
              </button>
              {onEditRequest && (
                <button type="button" className="button button--quiet" onClick={onEditRequest}>
                  <RefreshCw aria-hidden="true" size={15} />
                  Edit and re-run
                </button>
              )}
              {onNewRequest && (
                <button type="button" className="button button--quiet" onClick={onNewRequest}>
                  New request
                </button>
              )}
            </div>
          </header>

          <Warnings brief={brief} />

          {noPostings || fetchFailed ? (
            <div className="report-section">
              <EmptyState warning={brief.data_warning} onEditRequest={onEditRequest || onNewRequest} />
              <RunNotes notes={notes} />
            </div>
          ) : (
            <>
              <section className="report-section" id="summary">
                <SectionHeading eyebrow="At a glance" title="The short read" />
                <motion.div
                  className="summary-card card"
                  initial={reducedMotion ? false : { opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.4 }}
                >
                  <p>{brief.summary || "A summary was not supplied for this run."}</p>
                </motion.div>
                <div className="report-section__kpis">
                  <KpiStrip brief={brief} analysis={analysis} />
                </div>
              </section>

              <Outlook outlook={outlook} />

              <section className="report-section" id="insights">
                <SectionHeading
                  eyebrow="What the postings say"
                  title="Market insights"
                  action={
                    <div className="insight-section-actions">
                      <details className="confidence-help">
                        <summary>
                          <CircleHelp aria-hidden="true" size={15} />
                          Confidence guide
                        </summary>
                        <div className="confidence-help__content">
                          <p>High: 30+ postings. Medium: 10–29. Low: fewer than 10.</p>
                          <p>Pay findings drop a level when disclosed pay varies widely.</p>
                        </div>
                      </details>
                    </div>
                  }
                />
                <div className="insight-filters" role="group" aria-label="Filter findings by confidence">
                  {["All", "High", "Medium", "Low"].map((level) => (
                    <button
                      type="button"
                      className={`filter-chip${filter === level ? " is-active" : ""}`}
                      aria-pressed={filter === level}
                      key={level}
                      onClick={() => setFilter(level)}
                    >
                      {level}{level === "All" ? ` · ${insights.length}` : ""}
                    </button>
                  ))}
                </div>
                {filteredInsights.length ? (
                  <div className="insight-list">
                    {filteredInsights.map((insight, index) => (
                      <InsightCard
                        insight={insight}
                        index={index}
                        key={`${insight.confidence}-${insight.text}-${index}`}
                      />
                    ))}
                  </div>
                ) : (
                  <p className="field-note">
                    {filter === "All"
                      ? "No market findings were supplied."
                      : `No ${filter.toLowerCase()} confidence findings in this brief.`}
                  </p>
                )}
              </section>

              <section className="report-section" id="recommendations">
                <SectionHeading eyebrow="What to do next" title="Recommendations" />
                <div className="recommendation-grid">
                  <section className="recommendation-card card">
                    <p className="eyebrow">Suggested job title</p>
                    <h3 className="recommendation-title">{recommendations.job_title || "—"}</h3>
                    {recommendations.title_reason && (
                      <p className="field-note">{recommendations.title_reason}</p>
                    )}
                    {recommendations.job_title && (
                      <button
                        type="button"
                        className="text-button"
                        onClick={() => copyText(recommendations.job_title, "Job title copied.")}
                      >
                        <Copy aria-hidden="true" size={14} />
                        Copy title
                      </button>
                    )}
                  </section>
                  <section className="recommendation-card card recommendation-card--wide">
                    <SectionHeading eyebrow="Pay reported by employers" title="Salary range" />
                    <SalaryRange
                      band={band}
                      compensation={analysis.compensation}
                      onCopy={(value) => copyText(value, "Salary copied.")}
                    />
                  </section>
                  <section className="recommendation-card card recommendation-card--wide">
                    <div className="report-section__heading">
                      <div>
                        <p className="eyebrow">Skills mentioned in postings</p>
                        <h3 className="recommendation-title">Lead with these skills</h3>
                      </div>
                      {skills.length > 0 && (
                        <button
                          type="button"
                          className="text-button"
                          onClick={() => copyText(skills.map((skill) => skill.skill).join(", "), "Skill list copied.")}
                        >
                          <Copy aria-hidden="true" size={14} />
                          Copy skill list
                        </button>
                      )}
                    </div>
                    <SkillBars skills={skills} />
                    <p className="field-note skill-caveat">{SKILL_CAVEAT}</p>
                  </section>
                </div>
              </section>

              <MarketDetails analysis={analysis} />
              <RunNotes notes={notes} />
            </>
          )}

          <p className="report-method-note">
            Adzuna job postings are the source. Summary metrics are calculated from collected postings;
            the hiring outlook is a demand-side estimate.
          </p>
        </motion.article>

        {visibleSections.length > 0 && (
          <div className="report-navigation">
            <nav className="report-rail" aria-label="Jump to report section">
              <p className="report-rail__label">In this brief</p>
              {visibleSections.map(([id, label]) => (
                <a
                  key={id}
                  href={`#${id}`}
                  aria-current={activeSection === id ? "location" : undefined}
                >
                  {label}
                </a>
              ))}
            </nav>
            <details className="report-jump">
              <summary>
                Jump to a section
                <ChevronDown aria-hidden="true" size={15} />
              </summary>
              <nav aria-label="Jump to report section">
                {visibleSections.map(([id, label]) => (
                  <a
                    key={id}
                    href={`#${id}`}
                    aria-current={activeSection === id ? "location" : undefined}
                  >
                    {label}
                  </a>
                ))}
              </nav>
            </details>
          </div>
        )}
      </div>
      {toast && (
        <div className="toast" role="status" aria-live="polite">
          <CheckCircle2 aria-hidden="true" size={17} />
          {toast}
        </div>
      )}
    </>
  );
}
