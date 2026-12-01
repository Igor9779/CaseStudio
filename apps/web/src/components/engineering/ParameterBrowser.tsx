import { useMemo } from "react";
import type {
  Category,
  EditLevel,
  GeometryPlan,
  ParameterDefinition,
} from "@case-studio/config-schema";
import { filterByLevel, isParameterVisible } from "@case-studio/shared";
import {
  cameraGroupOrder,
  cameraGroups,
  categoryLabels,
  classificationLabels,
  matchesSearch,
  parameterLabel,
} from "../../domain/engineering";
import type { EngineeringIndex, ParameterEntry } from "../../domain/engineering";
import { nameOf } from "../../domain/display";
import { sections } from "../../domain/sections";
import type { SectionId } from "../../domain/sections";
import { useExplorerFilters } from "../../stores/workspace";
import { ParameterRow } from "../ui/data-rows";
import { DraftSection } from "./DraftSection";
import { Badge } from "../ui/presentation";
import {
  FilterSelect,
  InspectLink,
  NoMatches,
  PanelHeader,
  SearchField,
  optionList,
} from "./elements";
import type { FilterOption } from "./elements";

type PublishedParameter = ParameterEntry & { definition: ParameterDefinition };

export function parameterSupport(item: ParameterEntry) {
  return item.resolved?.support ?? item.definition?.implementation ?? "unknown";
}

export function applies(item: ParameterEntry) {
  return item.resolved?.applicable === true
    ? "Applicable"
    : item.resolved?.applicable === false
      ? "Not applicable"
      : "Unknown";
}

export function groupName(section: SectionId, item: PublishedParameter) {
  if (section === "camera-system" && item.id.startsWith("camera-system.")) {
    return cameraGroups[item.id.slice("camera-system.".length)] ?? "Camera settings";
  }
  if (section === "camera-system")
    return `Reference · ${categoryLabels[item.definition.category] ?? nameOf(item.definition.category)}`;
  return categoryLabels[item.definition.category] ?? nameOf(item.definition.category);
}

export function browserRows(index: EngineeringIndex, section: SectionId, level: EditLevel) {
  const categories = new Set<Category>(sections[section].categories);
  const values = Object.fromEntries(
    [...index.parameters].map(([id, row]) => [id, row.resolved?.value]),
  );
  const items = [...index.parameters.values()].filter((item): item is PublishedParameter => {
    if (!item.definition) return false;
    return (
      (categories.has(item.definition.category) ||
        (section === "camera-system" && item.id.startsWith("camera-system."))) &&
      isParameterVisible(item.definition, values)
    );
  });
  const shown = new Set(
    filterByLevel(
      items.map((item) => item.definition),
      level,
    ).map((item) => item.id),
  );
  return items.filter((item) => shown.has(item.id));
}

export function CameraStrategies({ plan }: { plan: GeometryPlan }) {
  const current = plan.geometry.camera;
  const modes = plan.resolvedConfiguration?.strategies;
  if (!modes) return null;
  const controls = Object.entries(plan.resolvedConfiguration?.values ?? {}).filter(([id]) =>
    id.startsWith("camera-system."),
  );
  const supported = controls.filter(([, value]) => value.support.startsWith("supported")).length;
  return (
    <section className="panel strategy-panel" aria-label="Camera strategy support">
      <PanelHeader
        title="Camera strategies"
        meta={`${supported} of ${controls.length} parameters supported`}
      />
      <div className="strategy-list">
        {Object.entries(modes).map(([id, support]) => (
          <div key={id} className={current?.strategy === id ? "strategy-current" : ""}>
            <span>{id === "auto" ? "Automatic" : nameOf(id)}</span>
            <Badge tone={current?.strategy === id ? "info" : "neutral"}>
              {current?.strategy === id
                ? plan.provenance.archivedBinding
                  ? "Active in snapshot"
                  : "Calculated strategy"
                : nameOf(support)}
            </Badge>
          </div>
        ))}
      </div>
      {current && (
        <p className="strategy-note">
          Requested <strong>{nameOf(current.requested)}</strong>. Resolved{" "}
          <strong>{nameOf(current.strategy)}</strong>.
        </p>
      )}
    </section>
  );
}

export function ParameterBrowser({
  section,
  level,
  index,
}: {
  section: SectionId;
  level: EditLevel;
  index: EngineeringIndex;
}) {
  const { filters, set, reset } = useExplorerFilters(`parameters:${section}`);
  const items = useMemo(() => browserRows(index, section, level), [index, section, level]);
  const groups = new Map<string, PublishedParameter[]>();
  const query = filters.query ?? "";
  const classification = filters.classification ?? "all";
  const support = filters.support ?? "all";
  const applicability = filters.applicability ?? "all";
  const sort = filters.sort ?? "name";
  const filtered = items.filter(
    (item) =>
      (classification === "all" || classification === item.definition.classification) &&
      (support === "all" || support === parameterSupport(item)) &&
      (applicability === "all" || applicability === applies(item)) &&
      matchesSearch(
        query,
        parameterLabel(item),
        item.id,
        groupName(section, item),
        ...Object.values(item.definition.title),
      ),
  );
  for (const item of filtered) {
    const group = groupName(section, item);
    const rows = groups.get(group) ?? [];
    rows.push(item);
    groups.set(group, rows);
  }
  const groupOrder = [...groups.keys()].sort((a, b) => {
    if (section === "camera-system") {
      const rank = (name: string) =>
        cameraGroupOrder.includes(name) ? cameraGroupOrder.indexOf(name) : Infinity;
      return rank(a) - rank(b) || a.localeCompare(b);
    }
    return a.localeCompare(b);
  });
  const classOptions = Object.entries(classificationLabels);
  const sortOptions: FilterOption[] = [
    ["name", "Name A–Z"],
    ["id", "Canonical ID"],
    ["level", "Detail level"],
  ];
  const rank = { basic: 0, advanced: 1, expert: 2 };
  const order = (a: PublishedParameter, b: PublishedParameter) =>
    sort === "id"
      ? a.id.localeCompare(b.id)
      : (sort === "level" ? rank[a.definition.level] - rank[b.definition.level] : 0) ||
        parameterLabel(a).localeCompare(parameterLabel(b));
  return (
    <div className="section-stack">
      <DraftSection section={section} level={level} index={index} query={query} />
      {section === "camera-system" && <CameraStrategies plan={index.plan} />}
      <section className="panel" aria-label="Read-only parameters">
        <PanelHeader
          title="Parameter catalog"
          meta={`${filtered.length} of ${items.length} at this level`}
        />
        <div className="explorer-tools">
          <SearchField
            label="Search parameters"
            value={query}
            onChange={(value) => set("query", value)}
          />
          <FilterSelect
            label="Parameter classification"
            value={classification}
            onChange={(value) => set("classification", value)}
            options={[["all", "All classes"], ...classOptions]}
          />
          <FilterSelect
            label="Mathematical support"
            value={support}
            onChange={(value) => set("support", value)}
            options={[
              ["all", "All support"],
              ...optionList(
                [...items.map(parameterSupport), ...(support === "all" ? [] : [support])],
                nameOf,
              ),
            ]}
          />
          <FilterSelect
            label="Parameter applicability"
            value={applicability}
            onChange={(value) => set("applicability", value)}
            options={[
              ["all", "All applicability"],
              ["Applicable", "Applicable"],
              ["Not applicable", "Not applicable"],
              ["Unknown", "Unknown"],
            ]}
          />
          <FilterSelect
            label="Sort parameters"
            value={sort}
            onChange={(value) => set("sort", value)}
            options={sortOptions}
          />
        </div>
        {!items.length ? (
          <p className="inline-note">
            No parameters at this display level. Select a more detailed level to inspect the
            catalog.
          </p>
        ) : !filtered.length ? (
          <NoMatches onReset={reset} />
        ) : (
          groupOrder.map((name) => {
            const rows = groups.get(name) ?? [];
            const subgroups = new Map<string, PublishedParameter[]>();
            for (const row of rows.sort(order)) {
              const label = row.definition.subcategory
                ? nameOf(row.definition.subcategory)
                : classificationLabels[row.definition.classification];
              const group = subgroups.get(label) ?? [];
              group.push(row);
              subgroups.set(label, group);
            }
            return (
              <section className="parameter-group" key={name}>
                <h3>
                  {name}
                  <small>{rows.length}</small>
                </h3>
                <table className="data-table parameter-table">
                  <thead>
                    <tr>
                      <th scope="col">Parameter</th>
                      <th scope="col">
                        {index.plan.provenance.archivedBinding
                          ? "Reference value"
                          : "Resolved value"}
                      </th>
                      <th scope="col">Access</th>
                    </tr>
                  </thead>
                  {[...subgroups.entries()].map(([label, entries]) => (
                    <tbody key={label}>
                      <tr className="parameter-subgroup">
                        <th scope="rowgroup" colSpan={3}>
                          {label}
                        </th>
                      </tr>
                      {entries.map((item) => (
                        <ParameterRow
                          key={item.id}
                          definition={item.definition}
                          name={
                            <InspectLink
                              index={index}
                              selection={{ kind: "parameter", id: item.id }}
                            >
                              {parameterLabel(item)}
                            </InspectLink>
                          }
                          {...(item.resolved ? { resolved: item.resolved } : {})}
                        />
                      ))}
                    </tbody>
                  ))}
                </table>
              </section>
            );
          })
        )}
      </section>
    </div>
  );
}
