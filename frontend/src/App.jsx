import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { Suspense, lazy, useCallback, useEffect, useRef, useState } from "react";
import { setRequestTokenHandler } from "./api.js";
import RequestComposer from "./components/request/RequestComposer.jsx";
import Footer from "./components/shell/Footer.jsx";
import Header from "./components/shell/Header.jsx";
import TokenDialog from "./components/ui/TokenDialog.jsx";
import DemoRibbon from "./components/ui/DemoRibbon.jsx";
import useTheme from "./hooks/useTheme.js";
import useDemoRun from "./demo/useDemoRun.js";
import { useRun } from "./usePollRun.js";

const ReportView = lazy(() => import("./components/report/ReportView.jsx"));
const ClarifyFlow = lazy(() => import("./components/pause/ClarifyFlow.jsx"));
const PlanEditor = lazy(() => import("./components/pause/PlanEditor.jsx"));
const ActivityLog = lazy(() => import("./components/progress/ActivityLog.jsx"));
const ElapsedTimer = lazy(() => import("./components/progress/ElapsedTimer.jsx"));
const PipelineStepper = lazy(() => import("./components/progress/PipelineStepper.jsx"));
const ProgressWorkspace = lazy(() => import("./components/progress/ProgressWorkspace.jsx"));
const RunError = lazy(() => import("./components/ui/RunError.jsx"));
const VALID_SCENARIOS = new Set(["clear", "ambiguous", "plan", "empty", "error"]);

function getDemoScenario() {
  const params = new URLSearchParams(window.location.search);
  if (params.get("demo") !== "1") return null;
  const scenario = params.get("scenario") || "clear";
  return VALID_SCENARIOS.has(scenario) ? scenario : "clear";
}

function TokenRequest({ open, onResolve }) {
  return (
    <TokenDialog
      open={open}
      onSubmit={(token) => onResolve(token)}
      onCancel={() => onResolve(null)}
    />
  );
}

export default function App() {
  const reducedMotion = useReducedMotion();
  const [theme, setTheme] = useTheme();
  const demoScenario = getDemoScenario();
  const liveRun = useRun();
  const demoRun = useDemoRun(demoScenario || "clear");
  const runner = demoScenario ? demoRun : liveRun;
  const { run, events, error, busy, reconnecting, start, resume, reset } = runner;
  const [lastRequest, setLastRequest] = useState(null);
  const [initialRequest, setInitialRequest] = useState(null);
  const [tokenDialogOpen, setTokenDialogOpen] = useState(false);
  const tokenResolver = useRef(null);
  const status = run?.status;
  const activeError = run?.error || error;
  const pause = run?.pause;
  const runView = Boolean(run);

  const requestToken = useCallback(
    () =>
      new Promise((resolve) => {
        tokenResolver.current = resolve;
        setTokenDialogOpen(true);
      }),
    [],
  );

  useEffect(() => {
    setRequestTokenHandler(requestToken);
    return () => setRequestTokenHandler(null);
  }, [requestToken]);

  useEffect(() => {
    const titles = {
      running: "Working · Talent Market Scout",
      waiting: "Needs your input · Talent Market Scout",
      done: "Market brief · Talent Market Scout",
      error: "Run interrupted · Talent Market Scout",
    };
    document.title = titles[status] || "Talent Market Scout";
  }, [status]);

  useEffect(() => {
    if (status === "done") return undefined;
    if (!["waiting", "error"].includes(status)) return undefined;
    const frame = window.requestAnimationFrame(() => {
      const target = document.querySelector(
        status === "error" ? "#run-error-heading" : "#clarify-heading, #plan-editor-heading",
      );
      target?.focus?.();
    });
    return () => window.cancelAnimationFrame(frame);
  }, [status, pause?.type]);

  useEffect(() => {
    if (runView || busy) return undefined;
    const handleShortcut = (event) => {
      if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
        event.preventDefault();
        document.getElementById("request-form")?.requestSubmit();
      }
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, [runView, busy]);

  const handleStart = useCallback(
    (request) => {
      setLastRequest(request);
      setInitialRequest(request);
      return start(request);
    },
    [start],
  );

  const openComposer = useCallback(
    (request = null) => {
      setInitialRequest(request);
      setLastRequest(request);
      reset();
      window.scrollTo({ top: 0, behavior: "smooth" });
    },
    [reset],
  );

  function resolveToken(token) {
    tokenResolver.current?.(token);
    tokenResolver.current = null;
    setTokenDialogOpen(false);
  }

  const phaseMotion = reducedMotion
    ? {}
    : {
        initial: { opacity: 0, y: 8 },
        animate: { opacity: 1, y: 0 },
        exit: { opacity: 0, y: -6 },
        transition: { duration: 0.24 },
      };

  return (
    <div className="app-shell">
      {demoScenario && <DemoRibbon scenario={demoScenario} />}
      <Header
        status={status}
        theme={theme}
        onThemeChange={setTheme}
        onNewRequest={runView ? () => openComposer() : null}
      />
      <main id="main-content" className="main-content">
        <Suspense fallback={<div className="report-loading card">Loading the next step…</div>}>
          <AnimatePresence mode="wait" initial={false}>
            {!runView ? (
              <motion.div className="phase-view" key="landing" {...phaseMotion}>
                {activeError && lastRequest && (
                  <RunError
                    compact
                    message={activeError}
                    onRetry={() => start(lastRequest)}
                    onEdit={() => openComposer(lastRequest)}
                  />
                )}
                <RequestComposer
                  initialValue={initialRequest}
                  onSubmit={handleStart}
                  busy={busy}
                />
              </motion.div>
            ) : status === "done" ? (
              <motion.div className="phase-view" key="report" {...phaseMotion}>
                <Suspense fallback={<div className="report-loading card">Preparing your brief…</div>}>
                  <ReportView
                    result={run.result || {}}
                    runId={run.run_id}
                    events={events}
                    demo={Boolean(demoScenario)}
                    onNewRequest={() => openComposer()}
                    onEditRequest={() => openComposer(run.request || lastRequest)}
                  />
                </Suspense>
              </motion.div>
            ) : status === "error" ? (
              <motion.div className="phase-view phase-view--centered" key="error" {...phaseMotion}>
                <RunError
                  message={activeError}
                  onRetry={lastRequest ? () => start(lastRequest) : null}
                  onEdit={() => openComposer(run.request || lastRequest)}
                />
                <ActivityLog events={events} status={status} />
              </motion.div>
            ) : (
              <motion.div className="phase-view run-view" key="run" {...phaseMotion}>
                <PipelineStepper events={events} status={status} pause={pause} />
                {status === "running" ? (
                  <ProgressWorkspace events={events} status={status} reconnecting={reconnecting} />
                ) : (
                  <div className="pause-workspace">
                    <div className="pause-workspace__main">
                      {pause?.type === "clarify" && (
                        <ClarifyFlow
                          questions={pause.questions || []}
                          request={run.request}
                          busy={busy}
                          onSubmit={(answers) => resume(run.run_id, { answers })}
                        />
                      )}
                      {pause?.type === "approve_plan" && (
                        <PlanEditor
                          plan={pause.plan || {}}
                          busy={busy}
                          onApprove={() => resume(run.run_id, {})}
                          onEdit={(plan_edits) => resume(run.run_id, { plan_edits })}
                        />
                      )}
                    </div>
                    <aside className="pause-workspace__aside">
                      <ElapsedTimer events={events} status={status} />
                      <ActivityLog events={events} status={status} reconnecting={reconnecting} />
                    </aside>
                  </div>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </Suspense>
      </main>
      <Footer />
      <TokenRequest open={tokenDialogOpen} onResolve={resolveToken} />
    </div>
  );
}
