import { useEffect, useMemo, useState } from "react";

const MICROCOPY = [
  {
    nodes: ["intake", "check_clarity", "ask_user"],
    phrases: ["Understanding the request", "Checking the hiring context"],
  },
  {
    nodes: ["plan_search", "review_plan"],
    phrases: ["Preparing the search", "Checking search coverage"],
  },
  {
    nodes: ["fetch_postings", "broaden"],
    phrases: ["Reading available postings", "Checking posting freshness"],
  },
  {
    nodes: ["prepare_analysis", "analyse_batch", "merge_analysis"],
    phrases: ["Comparing market evidence", "Calculating pay and skill signals"],
  },
  {
    nodes: ["write_brief"],
    phrases: ["Writing the brief", "Checking the final evidence"],
  },
];

function elapsedSeconds(startedAt) {
  const start = Date.parse(startedAt || "");
  return Number.isFinite(start) ? Math.max(0, Math.floor((Date.now() - start) / 1000)) : 0;
}

function formatElapsed(seconds) {
  const minutes = Math.floor(seconds / 60);
  const remainder = seconds % 60;
  return minutes ? `${minutes}:${String(remainder).padStart(2, "0")}` : `0:${String(remainder).padStart(2, "0")}`;
}

export default function ElapsedTimer({ events, status }) {
  const startedAt = events.find((event) => event.at)?.at;
  const lastNode = [...events].reverse().find((event) => event.node)?.node;
  const copy = useMemo(
    () => MICROCOPY.find((item) => item.nodes.includes(lastNode)) || {
      phrases: ["Preparing the market brief"],
    },
    [lastNode],
  );
  const [seconds, setSeconds] = useState(() => elapsedSeconds(startedAt));
  const [copyIndex, setCopyIndex] = useState(0);

  useEffect(() => {
    setCopyIndex(0);
  }, [lastNode]);

  useEffect(() => {
    setSeconds(elapsedSeconds(startedAt));
    if (!["running", "waiting"].includes(status)) return undefined;
    const timer = window.setInterval(() => setSeconds(elapsedSeconds(startedAt)), 1000);
    return () => window.clearInterval(timer);
  }, [startedAt, status]);

  useEffect(() => {
    if (status !== "running") return undefined;
    const timer = window.setInterval(
      () => setCopyIndex((index) => (index + 1) % copy.phrases.length),
      5000,
    );
    return () => window.clearInterval(timer);
  }, [status, copy.phrases.length]);

  return (
    <div className="elapsed-timer" role="status" aria-live="polite">
      <span className="elapsed-timer__copy">{copy.phrases[copyIndex]}</span>
      <span className="elapsed-timer__value numeric">{formatElapsed(seconds)}</span>
      {seconds > 60 && (
        <span className="elapsed-timer__slow">Rate limits can slow this down. Still working.</span>
      )}
    </div>
  );
}
