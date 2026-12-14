import { Check, CircleAlert, LoaderCircle, Plus, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import Logo from "./Logo.jsx";
import ThemeToggle from "./ThemeToggle.jsx";

const statusDetails = {
  running: { label: "Working", Icon: LoaderCircle },
  waiting: { label: "Needs you", Icon: CircleAlert },
  done: { label: "Done", Icon: Check },
  error: { label: "Failed", Icon: CircleAlert },
};

export default function Header({ status, theme, onThemeChange, onNewRequest }) {
  const [scrolled, setScrolled] = useState(false);
  const statusDetail = statusDetails[status];

  useEffect(() => {
    const updateScroll = () => setScrolled(window.scrollY > 8);
    updateScroll();
    window.addEventListener("scroll", updateScroll, { passive: true });
    return () => window.removeEventListener("scroll", updateScroll);
  }, []);

  return (
    <header className={`site-header${scrolled ? " is-scrolled" : ""}`}>
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      <div className="site-header__inner">
        <a className="brand" href="/" aria-label="Talent Market Scout home">
          <Logo className="brand__mark" />
          <span className="brand__text">
            <span className="brand__name">Talent Market Scout</span>
            <span className="brand__descriptor">Hiring intelligence, grounded in evidence</span>
          </span>
        </a>

        <div className="site-header__actions">
          {statusDetail && (
            <span
              className={`status-pill status-pill--${status}`}
              role="status"
              aria-live="polite"
              aria-label={statusDetail.label}
            >
              <statusDetail.Icon
                className={status === "running" ? "spin" : ""}
                aria-hidden="true"
                size={15}
              />
              <span className="status-pill__label">{statusDetail.label}</span>
            </span>
          )}
          <ThemeToggle theme={theme} onChange={onThemeChange} />
          {onNewRequest && (
            <button
              type="button"
              className="button button--small button--quiet"
              aria-label="New request"
              onClick={onNewRequest}
            >
              <Plus aria-hidden="true" size={16} />
              <span className="header-new-request__label">New request</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
