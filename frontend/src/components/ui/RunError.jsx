import { AlertTriangle, ArrowRight, RefreshCw } from "lucide-react";
import { useEffect, useRef } from "react";
import { API_URL } from "../../api.js";

function describeError(message) {
  const text = message || "The run stopped unexpectedly.";
  if (text.toLowerCase().includes("cannot reach")) {
    return {
      title: "We couldn’t reach the market service.",
      description: `${text} API address: ${API_URL}`,
    };
  }
  if (text.includes("404") || text.toLowerCase().includes("expired")) {
    return {
      title: "This run has expired.",
      description: "Runs are temporary. Start a new request to gather a fresh market brief.",
    };
  }
  if (text.includes("429") || text.toLowerCase().includes("too many runs")) {
    return {
      title: "The service is at capacity.",
      description: "Please wait a few seconds, then try the same request again.",
    };
  }
  return {
    title: "The run didn’t finish.",
    description: text,
  };
}

export default function RunError({ message, onRetry, onEdit, compact = false }) {
  const details = describeError(message);
  const headingRef = useRef(null);

  useEffect(() => {
    headingRef.current?.focus();
  }, []);

  return (
    <section className={`run-error card${compact ? " run-error--compact" : ""}`} role="alert">
      <span className="run-error__icon">
        <AlertTriangle aria-hidden="true" size={23} />
      </span>
      <p className="eyebrow">Run interrupted</p>
      {compact ? (
        <h2 id="run-error-heading" ref={headingRef} tabIndex="-1">
          {details.title}
        </h2>
      ) : (
        <h1 id="run-error-heading" ref={headingRef} tabIndex="-1">
          {details.title}
        </h1>
      )}
      <p>{details.description}</p>
      <div className="run-error__actions">
        {onRetry && (
          <button type="button" className="button button--primary" onClick={onRetry}>
            <RefreshCw aria-hidden="true" size={16} />
            Try again
          </button>
        )}
        {onEdit && (
          <button type="button" className="button button--quiet" onClick={onEdit}>
            Edit request
            <ArrowRight aria-hidden="true" size={16} />
          </button>
        )}
      </div>
    </section>
  );
}
