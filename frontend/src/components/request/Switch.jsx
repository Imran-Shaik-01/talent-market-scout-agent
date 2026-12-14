export default function Switch({ checked, onChange, label, description, disabled = false }) {
  return (
    <label className="switch-row">
      <span className="switch">
        <input
          type="checkbox"
          role="switch"
          checked={checked}
          disabled={disabled}
          onChange={(event) => onChange(event.target.checked)}
        />
        <span className="switch__track" aria-hidden="true">
          <span className="switch__thumb" />
        </span>
      </span>
      <span className="switch-row__copy">
        <span className="switch-row__label">{label}</span>
        <span className="switch-row__description">{description}</span>
      </span>
    </label>
  );
}
