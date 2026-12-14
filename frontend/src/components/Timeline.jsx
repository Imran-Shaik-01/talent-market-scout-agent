// Shows each step the agent finished, newest at the bottom.
export default function Timeline({ events, status }) {
  const steps = events.filter((e) => e.type !== "info");
  if (!steps.length) {
    return <p className="muted">Starting…</p>;
  }
  return (
    <ol className="timeline">
      {steps.map((e) => (
        <li key={e.id} className={e.type}>
          <span className="dot" aria-hidden="true" />
          <div>
            <strong>{e.title}</strong>
            {e.notes?.length > 0 && (
              <ul className="notes">
                {e.notes.map((n, i) => (
                  <li key={i}>{n}</li>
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
