import { useCallback, useEffect, useRef, useState } from "react";
import { getRun, resumeRun, startRun } from "./api.js";

const POLL_MS = 1200;
const MAX_FAILED_POLLS = 5;

// Keeps one agent run in React state. Polls the backend while the run is "running".
export function useRun() {
  const [run, setRun] = useState(null); // latest run view from the API
  const [events, setEvents] = useState([]); // all events so far (we only fetch new ones)
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false); // true while a start/resume request is in flight
  const lastEventId = useRef(0);
  const failedPolls = useRef(0);

  const absorb = useCallback((view) => {
    setRun(view);
    if (view.events.length) {
      // The resume endpoint returns every event again, so keep each id only once.
      setEvents((old) => {
        const seen = new Set(old.map((e) => e.id));
        return [...old, ...view.events.filter((e) => !seen.has(e.id))];
      });
    }
    lastEventId.current = view.last_event_id;
  }, []);

  const start = useCallback(async (body) => {
    setError("");
    setBusy(true);
    setEvents([]);
    lastEventId.current = 0;
    failedPolls.current = 0;
    try {
      absorb(await startRun(body));
    } catch (e) {
      setRun(null);
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }, [absorb]);

  const resume = useCallback(async (id, body) => {
    setError("");
    setBusy(true);
    try {
      absorb(await resumeRun(id, body));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }, [absorb]);

  const reset = useCallback(() => {
    setRun(null);
    setEvents([]);
    setError("");
    lastEventId.current = 0;
  }, []);

  // Poll only while the agent is working.
  const runId = run?.run_id;
  const status = run?.status;
  useEffect(() => {
    if (!runId || status !== "running") return undefined;
    const timer = setInterval(async () => {
      try {
        absorb(await getRun(runId, lastEventId.current));
        failedPolls.current = 0;
      } catch (e) {
        failedPolls.current += 1;
        if (failedPolls.current >= MAX_FAILED_POLLS) {
          setError(e.message);
          setRun((old) => (old ? { ...old, status: "error", error: e.message } : old));
        }
      }
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [runId, status, absorb]);

  return { run, events, error, busy, start, resume, reset };
}
