export default function Logo({ className = "" }) {
  return (
    <svg
      className={className}
      viewBox="0 0 44 44"
      fill="none"
      aria-hidden="true"
    >
      <circle cx="22" cy="22" r="19" stroke="currentColor" strokeWidth="1.5" />
      <circle cx="22" cy="22" r="11.5" stroke="currentColor" strokeOpacity=".45" />
      <path
        d="M22 3v6m0 26v6M3 22h6m26 0h6M22 22l10-12"
        stroke="currentColor"
        strokeLinecap="round"
        strokeWidth="1.7"
      />
      <path d="M22 18.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7Z" fill="var(--signal)" />
    </svg>
  );
}
