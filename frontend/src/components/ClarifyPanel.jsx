import { useState } from "react";

// Pause 1: the agent asks 1-3 questions. The answers resume the graph.
// Blank answers are allowed: the agent picks a default and lists it in the brief's assumptions.
export default function ClarifyPanel({ questions, onSubmit, busy }) {
  const [answers, setAnswers] = useState(() => questions.map(() => ""));

  const update = (i) => (e) =>
    setAnswers((old) => old.map((a, idx) => (idx === i ? e.target.value : a)));

  const blanks = answers.filter((a) => !a.trim()).length;
  const allBlank = blanks === questions.length;

  return (
    <form
      className="card pause"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(answers.map((a) => a.trim()));
      }}
    >
      <h2>
        <span className="pause-tag">Paused</span> The agent needs a little more detail
      </h2>
      <p className="muted">Short answers are fine. Every question is optional.</p>
      {questions.map((q, i) => (
        <label key={i}>
          {i + 1}. {q}
          <input
            value={answers[i]}
            onChange={update(i)}
            maxLength={500}
            placeholder="Optional. Leave blank to let the agent choose"
            autoFocus={i === 0}
          />
        </label>
      ))}
      {blanks > 0 && (
        <p className="hint" role="status">
          {blanks === 1 ? "1 question is" : `${blanks} questions are`} unanswered. The agent will
          pick a sensible default and list it under "Assumptions" in the brief.
        </p>
      )}
      <button className="btn primary" type="submit" disabled={busy}>
        {busy ? "Sending…" : allBlank ? "Continue with defaults" : "Continue"}
      </button>
    </form>
  );
}
