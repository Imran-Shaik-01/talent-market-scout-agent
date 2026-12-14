import { useState } from "react";
import { downloadFile } from "../api.js";

const pct = (x) => `${Math.round((x || 0) * 100)}%`;
const money = (x, cur) => (x == null ? "n/a" : `${cur} ${Math.round(x).toLocaleString("en-US")}`);
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

export default function BriefView({ result, runId }) {
  const [copyStatus, setCopyStatus] = useState("");
  const [downloadStatus, setDownloadStatus] = useState("");
  const b = result.brief;
  const rec = b.recommendations;
  const band = rec.salary_band;
  const outlook = b.hiring_outlook;
  const notes = b.run_notes;
  const outlookClass = outlook.label.toLowerCase().replace(/\s+/g, "-");
  const download = async (kind, filename) => {
    try {
      await downloadFile(runId, kind, filename);
      setDownloadStatus("");
    } catch (error) {
      setDownloadStatus(error.message);
    }
  };

  return (
    <article className="brief">
      <div className="card head">
        <div>
          <p className="eyebrow">Talent market brief</p>
          <h2>
            {b.role}
            {b.location ? `, ${b.location}` : ""}
          </h2>
        </div>
        <div className="downloads">
          <button
            className="btn"
            onClick={() => download("brief.md", "talent-market-brief.md")}
          >
            Download Markdown
          </button>
          <button
            className="btn"
            onClick={() => download("brief.json", "talent-market-brief.json")}
          >
            Download JSON
          </button>
          <button
            className="btn"
            onClick={() => download("postings.csv", "talent-market-postings.csv")}
          >
            Download postings CSV
          </button>
          <button
            className="btn"
            onClick={async () => {
              try {
                await navigator.clipboard.writeText(result.brief_markdown);
                setCopyStatus("Brief copied.");
              } catch {
                setCopyStatus("Copy failed; use Download Markdown instead.");
              }
            }}
          >
            Copy brief
          </button>
          <span className="sr-only" aria-live="polite">{copyStatus || downloadStatus}</span>
        </div>
      </div>

      {b.data_warning && (
        <div className="alert warn" role="status">
          <strong>Heads up:</strong> {b.data_warning}
        </div>
      )}
      {b.model_warning && (
        <div className="alert warn" role="status">
          <strong>Model fallback:</strong> {b.model_warning}
        </div>
      )}

      <div className="card">
        <h3>Summary</h3>
        <p>{b.summary}</p>
      </div>

      <div className={`card outlook ${outlookClass}`}>
        <h3>Hiring outlook</h3>
        <p className="outlook-label">{outlook.label}</p>
        <p>{outlook.reason}</p>
      </div>

      <div className="card">
        <h3>Insights</h3>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Insight</th>
                <th>Confidence</th>
                <th className="num">Postings</th>
                <th>Evidence</th>
              </tr>
            </thead>
            <tbody>
              {b.insights.map((i, idx) => (
                <tr key={idx}>
                  <td>{i.text}</td>
                  <td>
                    <span className={`tag ${i.confidence.toLowerCase()}`}>{i.confidence}</span>
                  </td>
                  <td className="num">{i.evidence_count}</td>
                  <td>
                    {i.evidence?.length ? (
                      <details>
                        <summary>{i.evidence.length} postings</summary>
                        <ul>
                          {i.evidence.map((item) => (
                            <li key={item.id}>
                              {/^https?:\/\//i.test(item.url || "") ? (
                                <a href={item.url} target="_blank" rel="noreferrer">
                                  {item.title || item.id}
                                </a>
                              ) : (
                                item.title || item.id
                              )}
                              {item.company ? ` — ${item.company}` : ""}
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted confidence-legend">
          Confidence: High (30+ postings), Medium (10–29), Low (fewer than 10). Skill findings are
          Low confidence because Adzuna descriptions may be truncated.
        </p>
      </div>

      <div className="card">
        <h3>Recommendations</h3>
        <div className="rec-grid">
          <div>
            <p className="label">Suggested job title</p>
            <p className="big">{rec.job_title}</p>
            {rec.title_reason && <p className="muted">{rec.title_reason}</p>}
          </div>
          <div>
            <p className="label">Salary band ({band.period})</p>
            {band.median != null ? (
              <>
                <p className="big">
                  {money(band.low, band.currency)} to {money(band.high, band.currency)}
                </p>
                <p className="muted">
                  Median {money(band.median, band.currency)}, from{" "}
                  {plural(band.based_on_postings, "posting")} that disclose pay.
                </p>
              </>
            ) : (
              <p className="muted">Not available. {band.note}</p>
            )}
            {band.median != null && band.note && <p className="muted">{band.note}</p>}
          </div>
        </div>

        <p className="label">Lead the job description with</p>
        {rec.top_skills.length ? (
          <ul className="skills">
            {rec.top_skills.map((s) => (
              <li key={s.skill}>
                <span className="skill-name">{s.skill}</span>
                <span className="bar" aria-hidden="true">
                  <span style={{ width: pct(s.share) }} />
                </span>
                <span className="skill-count">
                  {plural(s.postings, "posting")} · {pct(s.share)}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted">No skills could be found in the postings.</p>
        )}
      </div>

      <details className="card notes-card">
        <summary>Run notes ({plural(notes.postings_analysed, "posting")} analysed)</summary>
        <h4>Questions asked and answers given</h4>
        {notes.questions_and_answers.length ? (
          <ul>
            {notes.questions_and_answers.map((q, i) => (
              <li key={i}>{q}</li>
            ))}
          </ul>
        ) : (
          <p className="muted">None. The request was clear.</p>
        )}
        <h4>Assumptions</h4>
        {notes.assumptions.length ? (
          <ul>
            {notes.assumptions.map((a, i) => (
              <li key={i}>{a}</li>
            ))}
          </ul>
        ) : (
          <p className="muted">None.</p>
        )}
        <h4>Other notes</h4>
        {notes.notes.length ? (
          <ul>
            {notes.notes.map((n, i) => (
              <li key={i}>{n}</li>
            ))}
          </ul>
        ) : (
          <p className="muted">None.</p>
        )}
      </details>
    </article>
  );
}
