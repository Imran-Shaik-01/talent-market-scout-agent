import { ChevronDown, Clock3 } from "lucide-react";
import { useEffect, useRef } from "react";

function relativeTime(timestamp) {
  const date = Date.parse(timestamp || "");
  if (!Number.isFinite(date)) return "Just now";
  const seconds = Math.max(0, Math.floor((Date.now() - date) / 1000));
  if (seconds < 60) return "Just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  return `${Math.floor(minutes / 60)} hr ago`;
}

export default function ActivityLog({ events = [], status, reconnecting }) {
  const listRef = useRef(null);
  const pinnedToBottom = useRef(true);
  const visibleEvents = events.filter((event) => event.type !== "info");

  useEffect(() => {
    if (pinnedToBottom.current && listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, [visibleEvents.length]);

  return (
    <section className="activity-panel card" aria-labelledby="activity-heading">
      <div className="activity-panel__heading">
        <div>
          <p className="eyebrow">Run log</p>
          <h2 id="activity-heading">What’s happening</h2>
        </div>
        {status === "running" && (
          <span className="activity-panel__live">
            <span className="live-dot" />
            Live
          </span>
        )}
      </div>

      {reconnecting && (
        <p className="reconnecting-pill" role="status">
          <Clock3 aria-hidden="true" size={14} />
          Reconnecting…
        </p>
      )}

      <ol
        className="activity-log"
        ref={listRef}
        aria-live="polite"
        aria-relevant="additions text"
        onScroll={(event) => {
          const element = event.currentTarget;
          pinnedToBottom.current =
            element.scrollHeight - element.scrollTop - element.clientHeight < 32;
        }}
      >
        {visibleEvents.length ? (
          visibleEvents.map((event) => (
            <li className={`activity-event activity-event--${event.type}`} key={event.id}>
              <span className="activity-event__dot" aria-hidden="true" />
              <div className="activity-event__body">
                <div className="activity-event__meta">
                  <strong>{event.title}</strong>
                  <time dateTime={event.at}>{relativeTime(event.at)}</time>
                </div>
                {event.notes?.length > 0 && (
                  <details className="activity-event__details">
                    <summary>
                      Details
                      <ChevronDown aria-hidden="true" size={14} />
                    </summary>
                    <ul>
                      {event.notes.map((note, index) => (
                        <li key={`${event.id}-${index}`}>{note}</li>
                      ))}
                    </ul>
                  </details>
                )}
              </div>
            </li>
          ))
        ) : (
          <li className="activity-log__empty">The agent is preparing the first step.</li>
        )}
      </ol>
    </section>
  );
}
