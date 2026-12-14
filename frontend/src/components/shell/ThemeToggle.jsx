import { Monitor, Moon, Sun } from "lucide-react";

export default function ThemeToggle({ theme, onChange }) {
  const Icon = theme === "dark" ? Moon : theme === "light" ? Sun : Monitor;
  return (
    <label className="theme-select">
      <Icon aria-hidden="true" size={16} />
      <span className="sr-only">Color theme</span>
      <select aria-label="Color theme" value={theme} onChange={(event) => onChange(event.target.value)}>
        <option value="system">System</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </label>
  );
}
