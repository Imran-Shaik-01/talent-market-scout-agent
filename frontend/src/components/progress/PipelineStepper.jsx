import { Check, Circle, LoaderCircle } from "lucide-react";
import { currentPhaseIndex, PHASES } from "./phaseMap.js";

export default function PipelineStepper({ events, status, pause }) {
  const active = currentPhaseIndex(events, status, pause);
  const isPaused = status === "waiting";
  const broadened = events.filter((event) => event.node === "broaden").length;
  const batches = events.filter((event) => event.node === "analyse_batch").length;
  const activeLabel = PHASES[active]?.name || "Understand";

  return (
    <nav className="pipeline" aria-label="Market brief progress">
      <p className="pipeline__mobile-label" aria-live="polite" aria-atomic="true">
        {isPaused ? "Paused · " : "Current phase · "}
        <strong>{activeLabel}</strong>
      </p>
      <ol className="pipeline__steps">
        {PHASES.map((phase, index) => {
          const phaseState =
            index < active || status === "done"
              ? "done"
              : index === active
                ? isPaused
                  ? "paused"
                  : status === "running"
                    ? "active"
                    : "pending"
                : "pending";
          const Icon =
            phaseState === "done" ? Check : phaseState === "active" ? LoaderCircle : Circle;
          return (
            <li className={`pipeline__step is-${phaseState}`} key={phase.name}>
              <span className="pipeline__marker" aria-hidden="true">
                <Icon className={phaseState === "active" ? "spin" : ""} size={17} />
              </span>
              <span className="pipeline__name">{phase.name}</span>
              {phaseState === "paused" && <span className="pipeline__pause">Paused</span>}
              {phase.name === "Fetch" && broadened > 0 && (
                <span className="pipeline__detail">Broadened ×{broadened}</span>
              )}
              {phase.name === "Analyse" && batches > 0 && (
                <span className="pipeline__detail">Batches {batches}</span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
