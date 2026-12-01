import { Search } from "lucide-react";
import { useEffect, useId, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { kindLabels, searchWorkspace, selectionHref, selectionKey } from "../../domain/engineering";
import { useWorkspace } from "../../stores/workspace";
import { Dialog } from "../ui/controls";
import { useEngineeringIndex } from "./context";
import { FilterSelect } from "./elements";

export function GlobalSearch({ open, onClose }: { open: boolean; onClose: () => void }) {
  const index = useEngineeringIndex();
  const navigate = useNavigate();
  const query = useWorkspace((state) => state.searchQuery);
  const setQuery = useWorkspace((state) => state.setSearchQuery);
  const [kind, setKind] = useState("all");
  const [active, setActive] = useState(0);
  const id = useId();
  const results = useMemo(
    () => (index && open && query.trim() ? searchWorkspace(index, query, kind) : []),
    [index, open, query, kind],
  );
  const shown = results.slice(0, 30);
  const current = Math.min(active, Math.max(0, shown.length - 1));
  useEffect(() => {
    document.getElementById(`${id}-item-${current}`)?.scrollIntoView?.({ block: "nearest" });
  }, [id, current, query]);
  const choose = (position: number) => {
    const row = shown[position];
    if (!row || !index) return;
    onClose();
    void navigate(selectionHref(row, index));
    setQuery("");
    setActive(0);
  };
  return (
    <Dialog open={open} title="Search workspace" onClose={onClose}>
      <div className="global-search-tools">
        <label className="search-field">
          <Search size={15} aria-hidden="true" />
          <input
            data-initial-focus
            className="field"
            role="combobox"
            aria-label="Search workspace records"
            aria-expanded={!!shown.length}
            aria-autocomplete="list"
            aria-controls={id}
            aria-activedescendant={shown.length ? `${id}-item-${current}` : undefined}
            placeholder="Name or canonical ID"
            value={query}
            onChange={(event) => {
              setQuery(event.currentTarget.value);
              setActive(0);
            }}
            onKeyDown={(event) => {
              if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                const shift = event.key === "ArrowDown" ? 1 : -1;
                if (shown.length) setActive((current + shift + shown.length) % shown.length);
              }
              if (event.key === "Enter") {
                event.preventDefault();
                choose(current);
              }
            }}
          />
        </label>
        <FilterSelect
          label="Search result type"
          value={kind}
          onChange={(value) => {
            setKind(value);
            setActive(0);
          }}
          options={[
            ["all", "All records"],
            ["parameter", "Parameters"],
            ["measurement", "Measurements"],
            ["component", "Components"],
            ["finding", "Validation"],
          ]}
        />
      </div>
      <p className="search-summary" aria-live="polite">
        {!index
          ? "Load the reference plan to search records."
          : !query.trim()
            ? "Search parameters, measurements, components and validation checks."
            : !results.length
              ? "No matching records."
              : `${results.length} matching records${results.length > shown.length ? ` · showing ${shown.length}` : ""}`}
      </p>
      <div className="search-results" role="listbox" aria-label="Workspace results" id={id}>
        {shown.map((row, position) => (
          <button
            key={selectionKey(row)}
            type="button"
            id={`${id}-item-${position}`}
            role="option"
            tabIndex={-1}
            aria-selected={position === current}
            onPointerMove={() => setActive(position)}
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => choose(position)}
          >
            <span>
              <strong>{row.label}</strong>
              <small>{row.id}</small>
            </span>
            <span className="search-result-type">
              {kindLabels[row.kind]} · {row.section}
            </span>
          </button>
        ))}
      </div>
    </Dialog>
  );
}
