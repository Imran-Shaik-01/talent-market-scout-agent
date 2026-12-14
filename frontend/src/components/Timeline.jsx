// Shows each step the agent finished, newest at the bottom.
export default function Timeline({ events, status }) {
  const steps = events.filter((e) => e.type !== "info");
  if (!steps.length) {
    return (
      <p className="muted" aria-live="polite">
        Starting…
      </p>
    );
  }
  return (
    <ol className="timeline" aria-live="polite" aria-relevant="additions text">
      {steps.map((e) => (
        <li key={e.id} className={e.type}>
          <span className="dot" aria-hidden="true" />
          <div>
            <strong>{e.title}</strong>
            {e.notes?.length > 0 && (
              <ul className="notes">
                {e.notes.map((note, index) => (
                  <li key={`${e.id}-${index}`}>{note}</li>
                ))}
              </ul>
            )}
          </div>
        </li>
      ))}
      {status === "running" && (
        <li className="live">
          <span className="dot pulse" aria-hidden="true" />
          <div className="muted">Working…</div>
        </li>
      )}
    </ol>
  );
}
