import type { PlanValidationRecord } from "@case-studio/config-schema";
import { TriangleAlert } from "lucide-react";
import { useMemo } from "react";
import { findingStatus, labelFor, nameOf, numeric, unitLabels } from "../../domain/display";
import {
  componentTypes,
  domainLabels,
  findingLabel,
  matchesSearch,
  measurementCategory,
  measurementKind,
  parameterLabel,
} from "../../domain/engineering";
import type { EngineeringIndex } from "../../domain/engineering";
import { useExplorerFilters } from "../../stores/workspace";
import { Badge } from "../ui/presentation";
import {
  FilterSelect,
  InspectLink,
  NoMatches,
  PanelHeader,
  SearchField,
  optionList,
} from "./elements";

export function MeasurementExplorer({ index }: { index: EngineeringIndex }) {
  const { filters, set, reset } = useExplorerFilters("measurements");
  const query = filters.query ?? "";
  const component =
    filters.component && index.components.has(filters.component) ? filters.component : "all";
  const category = filters.category ?? "all";
  const sort = filters.sort ?? "name";
  const items = useMemo(
    () =>
      [...index.measurements.values()].map((row) => {
        const findings = index.measurementFindings(row.id);
        const domain = findings[0]?.domain;
        return {
          row,
          name: labelFor(row.id),
          category: measurementCategory(row, domain && domainLabels[domain]),
          kind: measurementKind(
            row,
            findings.some(({ result }) => result.stage === "nativeBRep"),
          ),
        };
      }),
    [index],
  );
  const visible = items.filter(
    ({ row, name, category: group, kind }) =>
      (component === "all" || row.componentRef === component) &&
      (category === "all" || group === category) &&
      matchesSearch(query, name, row.id, row.method, row.componentRef, group, kind),
  );
  visible.sort(
    (a, b) =>
      (sort === "id"
        ? a.row.id.localeCompare(b.row.id)
        : sort === "category"
          ? a.category.localeCompare(b.category)
          : 0) || a.name.localeCompare(b.name),
  );

  return (
    <section className="panel" aria-label="Measurement results">
      <PanelHeader
        title="Measurement Explorer"
        meta={`${visible.length} of ${items.length} measurements`}
      />
      <div className="explorer-tools">
        <SearchField
          label="Search measurements"
          value={query}
          onChange={(value) => set("query", value)}
        />
        <FilterSelect
          label="Measurement component"
          value={component}
          onChange={(value) => set("component", value)}
          options={[["all", "All components"], ...optionList([...index.components.keys()], nameOf)]}
        />
        <FilterSelect
          label="Measurement category"
          value={category}
          onChange={(value) => set("category", value)}
          options={[
            ["all", "All categories"],
            ...optionList(items.map(({ category }) => category)),
          ]}
        />
        <FilterSelect
          label="Sort measurements"
          value={sort}
          onChange={(value) => set("sort", value)}
          options={[
            ["name", "Name A–Z"],
            ["id", "Canonical ID"],
            ["category", "Category"],
          ]}
        />
      </div>
      {visible.length ? (
        <table className="data-table explorer-table">
          <thead>
            <tr>
              <th scope="col">Measurement</th>
              <th scope="col">Value</th>
              <th scope="col">Evidence</th>
              <th className="wide-column" scope="col">
                Component
              </th>
            </tr>
          </thead>
          <tbody>
            {visible.map(({ row, name, category: group, kind }) => (
              <tr key={row.id}>
                <th scope="row">
                  <InspectLink index={index} selection={{ kind: "measurement", id: row.id }}>
                    {name}
                  </InspectLink>
                  <small className="table-subtitle">
                    {group} · {row.id}
                  </small>
                </th>
                <td className="numeric-cell" title={String(row.value)}>
                  <span className="digits">{numeric(row.value, row.unit === "count" ? 0 : 4)}</span>
                  {unitLabels[row.unit] && (
                    <span className="measure-unit">{unitLabels[row.unit]}</span>
                  )}
                </td>
                <td>
                  <span>{kind}</span>
                  <small className="table-subtitle">{nameOf(row.source)}</small>
                </td>
                <td className="wide-column">
                  {index.components.has(row.componentRef) ? (
                    <InspectLink
                      index={index}
                      selection={{ kind: "component", id: row.componentRef }}
                    />
                  ) : (
                    <span className="muted">Unavailable</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <NoMatches onReset={reset} />
      )}
    </section>
  );
}

export function ComponentExplorer({ index }: { index: EngineeringIndex }) {
  const { filters, set, reset } = useExplorerFilters("components");
  const query = filters.query ?? "";
  const kind = filters.kind ?? "all";
  const items = [...index.components.values()];
  const visible = items.filter(
    (row) =>
      (kind === "all" || kind === row.kind) &&
      matchesSearch(query, nameOf(row.id), row.id, row.purpose, row.material ?? ""),
  );
  return (
    <section className="panel" aria-label="GeometryPlan components">
      <PanelHeader
        title="Component Explorer"
        meta={`${visible.length} of ${items.length} components`}
      />
      <div className="explorer-tools">
        <SearchField
          label="Search components"
          value={query}
          onChange={(value) => set("query", value)}
        />
        <FilterSelect
          label="Component type"
          value={kind}
          onChange={(value) => set("kind", value)}
          options={[["all", "All component types"], ...Object.entries(componentTypes)]}
        />
      </div>
      {visible.length ? (
        <table className="data-table explorer-table">
          <thead>
            <tr>
              <th scope="col">Component</th>
              <th scope="col">Type</th>
              <th scope="col">Build state</th>
              <th className="wide-column" scope="col">
                Material
              </th>
            </tr>
          </thead>
          <tbody>
            {visible.map((row) => (
              <tr key={row.id}>
                <th scope="row">
                  <InspectLink index={index} selection={{ kind: "component", id: row.id }}>
                    {nameOf(row.id)}
                  </InspectLink>
                  <small className="table-subtitle">{row.id}</small>
                </th>
                <td>{componentTypes[row.kind]}</td>
                <td>
                  <Badge>{nameOf(row.buildStatus)}</Badge>
                </td>
                <td className="wide-column">{row.material ?? "Unknown"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <NoMatches onReset={reset} />
      )}
    </section>
  );
}

const priority = [
  "keepout.dielectricThickness",
  "optics.flash.rear-flash",
  "optics.lens.rear-camera-1",
  "optics.lens.rear-camera-2",
];

export function ValidationExplorer({
  index,
  records,
  scope = "validation",
  title = "Engineering findings",
}: {
  index: EngineeringIndex;
  records: PlanValidationRecord[];
  scope?: string;
  title?: string;
}) {
  const { filters, set, reset } = useExplorerFilters(scope);
  const query = filters.query ?? "";
  const status = filters.status ?? "all";
  const severity = filters.severity ?? "all";
  const domain = filters.domain ?? "all";
  const component =
    filters.component && index.components.has(filters.component) ? filters.component : "all";
  const parameter =
    filters.parameter && index.parameters.has(filters.parameter) ? filters.parameter : "all";
  const parameters = useMemo(
    () =>
      [...new Set(records.flatMap((row) => row.parameterRefs))]
        .flatMap((id) => {
          const record = index.parameters.get(id);
          return record ? [[id, parameterLabel(record)] as const] : [];
        })
        .sort((a, b) => a[1].localeCompare(b[1])),
    [index, records],
  );
  const visible = records.filter(
    ({ result, evidence, domain: category, componentRefs, parameterRefs }) =>
      (status === "all" ||
        evidence.status === status ||
        (status === "open" &&
          ["inconclusive", "notRun", "unsupported"].includes(evidence.status))) &&
      (severity === "all" || result.severity === severity) &&
      (domain === "all" || category === domain) &&
      (component === "all" || componentRefs.includes(component)) &&
      (parameter === "all" || parameterRefs.includes(parameter)) &&
      matchesSearch(
        query,
        findingLabel(result.checkId),
        result.checkId,
        domainLabels[category],
        result.diagnostic?.message ?? "",
      ),
  );
  const order = (record: PlanValidationRecord) => {
    const rank = priority.indexOf(record.result.checkId);
    return rank < 0 ? priority.length : rank;
  };
  visible.sort((a, b) => order(a) - order(b));
  const keepout = records.find(({ result }) => result.checkId === "keepout.dielectricThickness");
  const keepoutStatus = keepout && findingStatus[keepout.evidence.status];

  return (
    <section className="panel" aria-label="Validation results">
      <PanelHeader
        title={title}
        meta={
          <>
            <span>
              {visible.length} of {records.length} checks
            </span>
            {keepoutStatus && (
              <Badge tone={keepoutStatus.tone}>Keepout 2 · {keepoutStatus.label}</Badge>
            )}
          </>
        }
      />
      <div className="explorer-tools">
        <SearchField
          label="Search findings"
          value={query}
          onChange={(value) => set("query", value)}
        />
        <FilterSelect
          label="Filter findings"
          value={status}
          onChange={(value) => set("status", value)}
          options={[
            ["all", "All statuses"],
            ["open", "Incomplete"],
            ...Object.entries(findingStatus).map(([id, item]) => [id, item.label] as const),
          ]}
        />
        <FilterSelect
          label="Finding severity"
          value={severity}
          onChange={(value) => set("severity", value)}
          options={[
            ["all", "All severities"],
            ["info", "Info"],
            ["warning", "Warning"],
            ["error", "Error"],
          ]}
        />
        <FilterSelect
          label="Finding category"
          value={domain}
          onChange={(value) => set("domain", value)}
          options={[["all", "All categories"], ...Object.entries(domainLabels)]}
        />
        <FilterSelect
          label="Finding component"
          value={component}
          onChange={(value) => set("component", value)}
          options={[["all", "All components"], ...optionList([...index.components.keys()], nameOf)]}
        />
        <FilterSelect
          label="Finding parameter"
          value={parameter}
          onChange={(value) => set("parameter", value)}
          options={[["all", "All related parameters"], ...parameters]}
        />
      </div>
      {visible.length ? (
        <ul className="findings-list">
          {visible.map(({ result, evidence, domain }) => {
            const badge = findingStatus[evidence.status];
            return (
              <li key={result.checkId}>
                <div className="finding-title">
                  <h3>
                    <InspectLink index={index} selection={{ kind: "finding", id: result.checkId }}>
                      {findingLabel(result.checkId)}
                    </InspectLink>
                  </h3>
                  <Badge tone={badge.tone}>{badge.label}</Badge>
                </div>
                <span className="table-subtitle">
                  {domainLabels[domain]} · {nameOf(result.severity)}
                  {result.unit && result.measured !== undefined && (
                    <>
                      {" "}
                      · <span className="digits">{numeric(result.measured, 4)}</span>{" "}
                      {unitLabels[result.unit]}
                    </>
                  )}
                </span>
                <p>{result.diagnostic?.message ?? domainLabels[domain]}</p>
                {result.exception && (
                  <p className="finding-exception">
                    <TriangleAlert size={14} aria-hidden="true" />
                    Archived experimental exception. {result.exception.reason}
                  </p>
                )}
              </li>
            );
          })}
        </ul>
      ) : (
        <NoMatches onReset={reset} />
      )}
    </section>
  );
}
