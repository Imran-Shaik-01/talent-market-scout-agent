import { KeyRound, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

export default function TokenDialog({ open, onSubmit, onCancel }) {
  const [token, setToken] = useState("");
  const inputRef = useRef(null);
  const previousFocus = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    previousFocus.current = document.activeElement;
    inputRef.current?.focus();
    return () => previousFocus.current?.focus?.();
  }, [open]);

  function handleKeyDown(event) {
    if (event.key === "Escape") {
      event.preventDefault();
      onCancel();
      return;
    }
    if (event.key !== "Tab") return;

    const dialog = event.currentTarget;
    const focusable = [...dialog.querySelectorAll("button:not(:disabled), input:not(:disabled)")];
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last?.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first?.focus();
    }
  }

  if (!open) return null;

  return (
    <div className="dialog-backdrop">
      <section
        className="access-dialog card card--raised"
        role="dialog"
        aria-modal="true"
        aria-labelledby="token-dialog-title"
        aria-describedby="token-dialog-description"
        onKeyDown={handleKeyDown}
      >
        <button
          type="button"
          className="icon-button access-dialog__close"
          aria-label="Close token dialog"
          onClick={onCancel}
        >
          <X aria-hidden="true" size={18} />
        </button>
        <span className="access-dialog__icon">
          <KeyRound aria-hidden="true" size={22} />
        </span>
        <p className="eyebrow">Protected endpoint</p>
        <h2 id="token-dialog-title">Enter the access token</h2>
        <p id="token-dialog-description" className="field-note">
          The token is kept in this browser session and sent only to the configured API.
        </p>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            if (token.trim()) onSubmit(token.trim());
          }}
        >
          <label className="field-group" htmlFor="api-access-token">
            <span className="field-label">API access token</span>
            <input
              ref={inputRef}
              id="api-access-token"
              type="password"
              autoComplete="current-password"
              value={token}
              onChange={(event) => setToken(event.target.value)}
              required
            />
          </label>
          <div className="access-dialog__actions">
            <button type="button" className="button button--quiet" onClick={onCancel}>
              Cancel
            </button>
            <button type="submit" className="button button--primary">
              Continue
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}
