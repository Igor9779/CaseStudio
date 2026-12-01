import { Search } from "lucide-react";
import { Link } from "react-router";
import type { JsonValue, Unit } from "@case-studio/config-schema";
import type { ReactNode } from "react";
import type { EngineeringIndex, Selection } from "../../domain/engineering";
import { sameSelection, selectionHref } from "../../domain/engineering";
import { unitLabels } from "../../domain/display";
import { useInspection } from "./context";
import { Button, Select } from "../ui/controls";

export function PanelHeader({ title, meta }: { title: string; meta?: ReactNode }) {
  return (
    <div className="panel-toolbar">
      <div className="panel-title">
        <h2>{title}</h2>
      </div>
      {meta && <span className="toolbar-meta">{meta}</span>}
    </div>
  );
}

export function SearchField({
  label,
  value,
  onChange,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="search-field">
      <Search size={15} aria-hidden="true" />
      <input
        type="search"
        className="field"
        aria-label={label}
        placeholder={label}
        value={value}
        onChange={(event) => onChange(event.currentTarget.value)}
      />
    </label>
  );
}

export type FilterOption = readonly [value: string, label: string];

export function FilterSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: readonly FilterOption[];
}) {
  return (
    <Select
      aria-label={label}
      value={value}
      onChange={(event) => onChange(event.currentTarget.value)}
    >
      {options.map(([id, text]) => (
        <option key={id} value={id}>
          {text}
        </option>
      ))}
    </Select>
  );
}

export function optionList(
  values: readonly string[],
  format: (value: string) => string = (value) => value,
) {
  return [...new Set(values)]
    .sort((a, b) => format(a).localeCompare(format(b)))
    .map((value): FilterOption => [value, format(value)]);
}

export function NoMatches({ onReset }: { onReset: () => void }) {
  return (
    <div className="explorer-empty">
      <p>No records match these filters.</p>
      <Button onClick={onReset}>Clear filters</Button>
    </div>
  );
}

export function InspectLink({
  selection,
  index,
  children,
  onClick,
}: {
  selection: Selection;
  index: EngineeringIndex;
  children?: ReactNode;
  onClick?: () => void;
}) {
  const active = useInspection();
  return (
    <Link
      className="inspect-link"
      to={selectionHref(selection, index)}
      onClick={onClick}
      aria-current={sameSelection(selection, active) ? "true" : undefined}
      aria-label={children === undefined ? `Inspect ${index.label(selection)}` : undefined}
    >
      {children ?? index.label(selection)}
    </Link>
  );
}

export function ExactValue({
  value,
  unit,
  absent = "Unavailable",
}: {
  value: JsonValue | undefined;
  unit?: Unit | null;
  absent?: string;
}) {
  if (value === undefined || value === null) return <span className="muted">{absent}</span>;
  if (typeof value === "object")
    return <code className="inline-json">{JSON.stringify(value)}</code>;
  const display = typeof value === "boolean" ? (value ? "On" : "Off") : String(value);
  return (
    <span className={typeof value === "number" ? "digits" : undefined}>
      {display}
      {typeof value === "number" && unit && unitLabels[unit] && (
        <span className="measure-unit"> {unitLabels[unit]}</span>
      )}
    </span>
  );
}
