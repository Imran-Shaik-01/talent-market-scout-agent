import { ExternalLink } from "lucide-react";

export default function Footer() {
  return (
    <footer className="site-footer">
      <p>Adzuna postings, analysed with care.</p>
      <p>Numbers are computed from real postings, not guessed by the model.</p>
      <a href="https://github.com/Imran-Shaik-01/talent-market-scout-agent#readme">
        Project notes <ExternalLink aria-hidden="true" size={13} />
      </a>
    </footer>
  );
}
