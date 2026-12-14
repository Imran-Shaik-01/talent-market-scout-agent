import { ArrowLeft, ArrowRight, Check, MessageCircleQuestion } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";

export default function ClarifyFlow({ questions, request, onSubmit, busy }) {
  const reducedMotion = useReducedMotion();
  const [answers, setAnswers] = useState(() => questions.map(() => ""));
  const [step, setStep] = useState(0);
  const [reviewing, setReviewing] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const answerRef = useRef(null);
  const reviewHeadingRef = useRef(null);
  const questionCount = questions.length;

  useEffect(() => {
    if (reviewing) reviewHeadingRef.current?.focus();
    else answerRef.current?.focus();
    setAnnouncement(reviewing ? "Review your answers before resuming." : `Question ${step + 1} of ${questionCount}.`);
  }, [reviewing, step, questionCount]);

  useEffect(() => {
    const handleShortcut = (event) => {
      if (event.key === "Enter" && (event.metaKey || event.ctrlKey) && !busy) {
        event.preventDefault();
        finish();
      }
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, [answers, busy, onSubmit]);

  function changeAnswer(value) {
    setAnswers((current) => current.map((answer, index) => (index === step ? value : answer)));
  }

  function advance() {
    if (step < questionCount - 1) {
      setStep((current) => current + 1);
      return;
    }
    setReviewing(true);
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      advance();
    }
  }

  function finish() {
    onSubmit(answers.map((answer) => answer.trim()));
  }

  return (
    <section className="pause-flow card card--raised" aria-labelledby="clarify-heading">
      <div className="pause-banner">
        <span className="pause-banner__mark">
          <MessageCircleQuestion aria-hidden="true" size={19} />
        </span>
        <div>
          <p className="eyebrow">A quick clarification</p>
          <h1 id="clarify-heading">A little more detail will sharpen the search.</h1>
        </div>
      </div>

      <div className="request-context" aria-label="Your original request">
        <span>{request?.role || "Role not specified"}</span>
        {request?.location && <span>· {request.location}</span>}
      </div>

      <p className="pause-flow__helper">
        Short answers are fine. You can leave any answer blank to keep the original request.
      </p>

      {questionCount > 1 && (
        <div className="question-progress" aria-label={`Question ${step + 1} of ${questionCount}`}>
          <div className="question-progress__dots">
            {questions.map((_, index) => (
              <span
                key={`question-${index}`}
                className={index <= step ? "is-current" : ""}
                aria-hidden="true"
              />
            ))}
          </div>
          <span>
            {reviewing ? "Review" : `${step + 1} of ${questionCount}`}
          </span>
        </div>
      )}

      <div className="sr-only" aria-live="polite">
        {announcement}
      </div>

      <AnimatePresence mode="wait" initial={false}>
        {reviewing ? (
          <motion.div
            key="review"
            className="clarify-review"
            initial={reducedMotion ? false : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reducedMotion ? undefined : { opacity: 0, y: -6 }}
            transition={{ duration: reducedMotion ? 0 : 0.22 }}
          >
            <h2 ref={reviewHeadingRef} tabIndex="-1">Review your answers</h2>
            <ul className="clarify-review__list">
              {questions.map((question, index) => (
                <li key={`answer-${index}`}>
                  <div>
                    <span className="field-note">{question}</span>
                    <strong>{answers[index].trim() || "Original request will be kept"}</strong>
                  </div>
                  <button
                    type="button"
                    className="text-button"
                    onClick={() => {
                      setStep(index);
                      setReviewing(false);
                    }}
                  >
                    Edit
                  </button>
                </li>
              ))}
            </ul>
            <div className="pause-actions">
              <button
                className="button button--quiet"
                type="button"
                onClick={() => setReviewing(false)}
                disabled={busy}
              >
                <ArrowLeft aria-hidden="true" size={16} />
                Back to answers
              </button>
              <button className="button button--primary" type="button" onClick={finish} disabled={busy}>
                {busy ? <span className="loading-spinner" aria-hidden="true" /> : <Check aria-hidden="true" size={16} />}
                {busy ? "Resuming" : "Resume the search"}
              </button>
            </div>
          </motion.div>
        ) : (
          <motion.div
            key={`question-${step}`}
            className="question-step"
            initial={reducedMotion ? false : { opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            exit={reducedMotion ? undefined : { opacity: 0, y: -6 }}
            transition={{ duration: reducedMotion ? 0 : 0.22 }}
          >
            <div className="question-card">
              <span className="question-card__avatar" aria-hidden="true">
                <MessageCircleQuestion size={18} />
              </span>
              <div>
                <p className="eyebrow">The agent asks</p>
                <h2>{questions[step]}</h2>
              </div>
            </div>
            <label className="field-group" htmlFor={`answer-${step}`}>
              <span className="field-label">Your answer</span>
              <textarea
                ref={answerRef}
                id={`answer-${step}`}
                rows={2}
                maxLength={500}
                value={answers[step] || ""}
                disabled={busy}
                placeholder="Type a short answer…"
                aria-describedby={`answer-count-${step}`}
                onChange={(event) => changeAnswer(event.target.value)}
                onKeyDown={handleKeyDown}
              />
              <span className="character-count" id={`answer-count-${step}`}>
                {(answers[step] || "").length}/500
              </span>
            </label>
            <div className="clarify-skip">
              <button
                type="button"
                className="text-button"
                onClick={() => changeAnswer("")}
                aria-label="Keep the original request for this question"
              >
                Keep original request
              </button>
              <span className="clarify-skip__tip">
                Leave blank to keep your original role or location in the search.
              </span>
            </div>
            <div className="pause-actions">
              {step > 0 ? (
                <button
                  className="button button--quiet"
                  type="button"
                  onClick={() => setStep((current) => current - 1)}
                  disabled={busy}
                >
                  <ArrowLeft aria-hidden="true" size={16} />
                  Back
                </button>
              ) : (
                <span />
              )}
              <button className="button button--primary" type="button" onClick={advance} disabled={busy}>
                {step === questionCount - 1 ? "Review answers" : "Next question"}
                <ArrowRight aria-hidden="true" size={16} />
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
