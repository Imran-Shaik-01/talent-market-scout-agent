import { useCallback, useEffect, useRef, useState } from "react";

const WAIT_MS = 420;

const CLEAR_STEPS = [
  ["intake", "Read the hiring request"],
  ["check_clarity", "Confirmed the request is clear"],
  ["plan_search", "Prepared the search plan"],
  ["fetch_postings", "Fetched sample job postings"],
  ["prepare_analysis", "Prepared the analysis"],
  ["analyse_batch", "Analysed sample postings"],
  ["analyse_batch", "Analysed another sample batch"],
  ["merge_analysis", "Combined demand, pay and skills"],
  ["write_brief", "Prepared the market brief"],
];

const EMPTY_STEPS = [
  ["intake", "Read the hiring request"],
  ["check_clarity", "Confirmed the request is clear"],
  ["plan_search", "Prepared the search plan"],
  ["fetch_postings", "No sample postings found"],
  ["broaden", "Broadened the sample search"],
  ["prepare_analysis", "Prepared the analysis"],
  ["merge_analysis", "Confirmed there is no market data"],
  ["write_brief", "Prepared an empty-state brief"],
];

function sleep() {
  return new Promise((resolve) => window.setTimeout(resolve, WAIT_MS));
}

export default function useDemoRun(scenario) {
  const [run, setRun] = useState(null);
  const [busy, setBusy] = useState(false);
  const sequence = useRef(0);

  const appendEvent = useCallback((generation, type, node, title, notes = []) => {
    if (sequence.current !== generation) return;
    const event = {
      id: Date.now() + Math.random(),
      type,
      node,
      title,
      notes,
      at: new Date().toISOString(),
    };
    setRun((current) => {
      if (!current || sequence.current !== generation) return current;
      const events = [...current.events, event];
      return { ...current, events, last_event_id: events.length };
    });
  }, []);

  const setStatus = useCallback((generation, update) => {
    if (sequence.current !== generation) return;
    setRun((current) => (current ? { ...current, ...update } : current));
  }, []);

  const playSteps = useCallback(
    async (generation, steps) => {
      for (const [node, title] of steps) {
        await sleep();
        if (sequence.current !== generation) return false;
        appendEvent(generation, "step", node, title);
      }
      return true;
    },
    [appendEvent],
  );

  const finish = useCallback(
    async (generation, request, selectedScenario, answers = []) => {
      const { getDemoFixture } = await import("./fixtures.js");
      if (sequence.current !== generation) return;
      const result = getDemoFixture(selectedScenario, request, answers);
      setStatus(generation, { status: "done", pause: null, result, error: null });
      appendEvent(generation, "done", null, "Demo market brief ready");
    },
    [appendEvent, setStatus],
  );

  const start = useCallback(
    async (request) => {
      const generation = ++sequence.current;
      setBusy(true);
      setRun({
        run_id: `demo-${Date.now()}`,
        status: "running",
        request,
        events: [
          {
            id: Date.now(),
            type: "info",
            node: null,
            title: "Demo run started",
            notes: [],
            at: new Date().toISOString(),
          },
        ],
        last_event_id: 1,
        pause: null,
        result: null,
        error: null,
      });
      setBusy(false);

      if (scenario === "error") {
        await playSteps(generation, CLEAR_STEPS.slice(0, 4));
        if (sequence.current !== generation) return;
        appendEvent(generation, "error", "fetch_postings", "The sample search could not finish");
        setStatus(generation, {
          status: "error",
          error: "Demo error: the sample job search failed. Try another scenario.",
        });
        return;
      }

      if (scenario === "ambiguous") {
        const done = await playSteps(generation, CLEAR_STEPS.slice(0, 2));
        if (!done) return;
        appendEvent(generation, "pause", "ask_user", "Waiting for your clarification");
        setStatus(generation, {
          status: "waiting",
          pause: {
            type: "clarify",
            questions: ["What kind of engineer do you mean?", "Which city or region in Texas?"],
          },
        });
        return;
      }

      if (scenario === "plan") {
        const done = await playSteps(generation, CLEAR_STEPS.slice(0, 3));
        if (!done) return;
        appendEvent(generation, "pause", "review_plan", "Waiting for your plan approval");
        setStatus(generation, {
          status: "waiting",
          pause: {
            type: "approve_plan",
            plan: {
              title_variants: [
                "Software Engineer",
                "Software Developer",
                "Full Stack Engineer",
                "Applications Developer",
              ],
              location: "Dallas, Texas",
              country: "us",
              max_days_old: 30,
              target_postings: 100,
            },
          },
        });
        return;
      }

      const steps = scenario === "empty" ? EMPTY_STEPS : CLEAR_STEPS;
      const done = await playSteps(generation, steps);
      if (done) await finish(generation, request, scenario);
    },
    [appendEvent, finish, playSteps, scenario, setStatus],
  );

  const resume = useCallback(
    async (runId, reply) => {
      const generation = sequence.current;
      const current = run;
      if (!current || current.run_id !== runId) return;
      setBusy(true);
      setStatus(generation, { status: "running", pause: null });
      appendEvent(generation, "info", null, "Continuing demo run");
      await sleep();
      if (sequence.current !== generation) return;

      if (current.pause?.type === "clarify") {
        appendEvent(generation, "step", "ask_user", "Received your answers");
        const steps = CLEAR_STEPS.slice(2);
        const done = await playSteps(generation, steps);
        if (done) await finish(generation, current.request, "ambiguous", reply.answers || []);
      } else {
        appendEvent(generation, "step", "review_plan", "Search plan approved");
        const done = await playSteps(generation, CLEAR_STEPS.slice(3));
        if (done) await finish(generation, current.request, "plan");
      }
      if (sequence.current === generation) setBusy(false);
    },
    [appendEvent, finish, playSteps, run, setStatus],
  );

  const reset = useCallback(() => {
    sequence.current += 1;
    setBusy(false);
    setRun(null);
  }, []);

  useEffect(() => () => {
    sequence.current += 1;
  }, []);

  return { run, events: run?.events || [], error: "", busy, reconnecting: false, start, resume, reset };
}
