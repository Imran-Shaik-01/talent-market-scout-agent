export default function SegmentedControl({
  label,
  name,
  options,
  value,
  onChange,
  note,
  disabled = false,
}) {
  return (
    <fieldset className="field-group">
      <legend className="field-label">{label}</legend>
      <div className="segmented-control" role="group" aria-label={label}>
        {options.map((option) => (
          <button
            key={option.value}
            id={`${name}-${option.value || "any"}`}
            className="segmented-control__item"
            type="button"
            aria-pressed={value === option.value}
            disabled={disabled}
            onClick={() => onChange(option.value)}
          >
            {option.label}
          </button>
        ))}
      </div>
      {note && <p className="field-note">{note}</p>}
    </fieldset>
  );
}
