export default function SkeletonReport() {
  return (
    <aside className="skeleton-report card" aria-label="Market brief preview">
      <p className="eyebrow">Your report is taking shape</p>
      <div className="skeleton-report__title">
        <span className="skeleton skeleton--medium" />
        <span className="skeleton skeleton--short" />
      </div>
      <div className="skeleton-report__outlook">
        <span className="skeleton skeleton--short" />
        <span className="skeleton" />
      </div>
      <div className="skeleton-report__rows">
        <span className="skeleton" />
        <span className="skeleton skeleton--medium" />
        <span className="skeleton" />
      </div>
      <span className="sr-only">A report preview will appear when analysis is complete.</span>
    </aside>
  );
}
