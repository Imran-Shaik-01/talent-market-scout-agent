import { Clock3, X } from "lucide-react";

export default function RecentRequests({ items, onSelect, onRemove, onClear }) {
  if (!items.length) return null;

  return (
    <section className="recent-requests" aria-label="Recent requests">
      <div className="recent-requests__heading">
        <span>
          <Clock3 aria-hidden="true" size={14} />
          Recent
        </span>
        <button type="button" className="text-button" onClick={onClear}>
          Clear recent
        </button>
      </div>
      <ul className="recent-requests__list">
        {items.map((item) => (
          <li className="recent-request" key={item.id}>
            <button
              type="button"
              className="recent-request__select"
              onClick={() => onSelect(item)}
            >
              {item.role}
              {item.location && <span> · {item.location}</span>}
            </button>
            <button
              type="button"
              className="recent-request__remove"
              aria-label={`Remove ${item.role}${item.location ? ` in ${item.location}` : ""}`}
              onClick={() => onRemove(item.id)}
            >
              <X aria-hidden="true" size={14} />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
