const SCENARIOS = ["clear", "ambiguous", "plan", "empty", "error"];

export default function DemoRibbon({ scenario }) {
  return (
    <div className="demo-ribbon" role="status">
      <span className="demo-ribbon__copy">
        <strong>Demo data</strong>
        <span>Historical fixtures · illustrative inputs · no API calls</span>
      </span>
      <label>
        <span className="sr-only">Choose demo scenario</span>
        <select
          value={scenario}
          onChange={(event) => {
            const url = new URL(window.location.href);
            url.searchParams.set("demo", "1");
            url.searchParams.set("scenario", event.target.value);
            window.location.assign(url);
          }}
        >
          {SCENARIOS.map((item) => (
            <option value={item} key={item}>
              {item[0].toUpperCase() + item.slice(1)} scenario
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
