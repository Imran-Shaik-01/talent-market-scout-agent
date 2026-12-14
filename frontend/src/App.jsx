import { useRun } from "./usePollRun.js";
import RequestForm from "./components/RequestForm.jsx";
import Timeline from "./components/Timeline.jsx";
import ClarifyPanel from "./components/ClarifyPanel.jsx";
import PlanPanel from "./components/PlanPanel.jsx";
import BriefView from "./components/BriefView.jsx";

export default function App() {
  const { run, events, error, busy, start, resume, reset } = useRun();
  const status = run?.status;
  const pause = run?.pause;

  return (
    <div className="page">
      <header className="top">
        <div className="brand">
          <span className="logo" aria-hidden="true">
            ◎
          </span>
          <div>
            <h1>Talent Market Scout</h1>
            <p>Turn a hiring request into an evidence-backed market brief.</p>
          </div>
        </div>
        {run && (
          <button className="btn ghost" onClick={reset}>
            New request
          </button>
        )}
      </header>

      <main>
        {!run && <RequestForm onSubmit={start} busy={busy} />}

        {error && (
          <div className="alert error" role="alert">
            {error}
          </div>
        )}

        {run && (
          <div className={status === "done" ? "layout done" : "layout"}>
            <section className="card side">
              <h2>
                Progress
                <StatusBadge status={status} />
              </h2>
              <Timeline events={events} status={status} />
            </section>

            <section className="main-col">
              {status === "waiting" && pause?.type === "clarify" && (
                <ClarifyPanel
                  questions={pause.questions}
                  busy={busy}
                  onSubmit={(answers) => resume(run.run_id, { answers })}
                />
              )}
              {status === "waiting" && pause?.type === "approve_plan" && (
                <PlanPanel
                  plan={pause.plan}
                  busy={busy}
                  onApprove={() => resume(run.run_id, {})}
                  onEdit={(plan_edits) => resume(run.run_id, { plan_edits })}
                />
              )}
              {status === "running" && (
                <div className="card working" aria-live="polite">
                  <div className="spinner" aria-hidden="true" />
                  <p>
                    The agent is working. A large search or rate limit may take a few minutes.
                  </p>
                </div>
              )}
              {status === "error" && (
                <div className="alert error" role="alert">
                  {run.error || "The run failed. Please try again."}
                  <div>
                    <button className="btn" onClick={reset}>
                      Start again
                    </button>
                  </div>
                </div>
              )}
              {status === "done" && run.result && (
                <BriefView result={run.result} runId={run.run_id} />
              )}
            </section>
          </div>
        )}
      </main>

      <footer>
        Data from the Adzuna API. Numbers are computed from real postings, not guessed by the model.
      </footer>
    </div>
  );
}

function StatusBadge({ status }) {
  const labels = {
    running: "Working",
    waiting: "Needs you",
    done: "Done",
    error: "Failed",
  };
  return <span className={`badge ${status}`}>{labels[status] || status}</span>;
}
