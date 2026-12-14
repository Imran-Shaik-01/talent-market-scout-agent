import { useState } from "react";

// Pause 1: the agent asks 1-3 questions. The answers resume the graph.
export default function ClarifyPanel({ questions, onSubmit, busy }) {
  const [answers, setAnswers] = useState(() => questions.map(() => ""));

  const update = (i) => (e) =>
    setAnswers((old) => old.map((a, idx) => (idx === i ? e.target.value : a)));

  return (
    <form
      className="card pause"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(answers.map((a) => a.trim() || "not sure"));
      }}
    >
      <h2>
        <span className="pause-tag">Paused</span> The agent needs a little more detail
      </h2>
      <p className="muted">Short answers are fine. If you are not sure, leave it blank and the agent will pick a sensible default.</p>
      {questions.map((q, i) => (
        <label key={i}>
          {i + 1}. {q}
          <input value={answers[i]} onChange={update(i)} maxLength={500} autoFocus={i === 0} />
        </label>
      ))}
      <button className="btn primary" type="submit" disabled={busy}>
        {busy ? "Sending…" : "Continue"}
      </button>
    </form>
  );
}
