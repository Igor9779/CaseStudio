import type {
  Category,
  EditLevel,
  GeometryPlan,
  PlanValidationRecord,
} from "@case-studio/config-schema";
import { filterByLevel, isParameterVisible } from "@case-studio/shared";
import { Download, Layers3, LockKeyhole, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router";
import { findingLabels, findingStatus, measurements, nameOf, numeric } from "../domain/display";
import { isSectionId, sections } from "../domain/sections";
import type { SectionId } from "../domain/sections";
import { referencePlanUrl } from "../services/reference-fixture";
import { selectCurrentPlan, useConfiguration } from "../stores/configuration";
import { useWorkspace } from "../stores/workspace";
import { PlanPreview } from "../components/layout/PlanPreview";
import { MeasurementRow, ParameterRow } from "../components/ui/data-rows";
import { SegmentedControl, Select, Tabs } from "../components/ui/controls";
import { Badge, EmptyState, SectionHeader } from "../components/ui/presentation";
import { NotFound } from "./LibraryPages";

const modes = [
  { value: "basic", label: "Basic" },
  { value: "advanced", label: "Advanced" },
  { value: "expert", label: "Expert" },
] satisfies { value: EditLevel; label: string }[];

const views = [
  { value: "overview", label: "Overview" },
  { value: "parameters", label: "Parameters" },
] as const;

function PanelHeader({ title, meta }: { title: string; meta?: string }) {
  return (
    <div className="panel-toolbar">
      <div className="panel-title">
        <h2>{title}</h2>
      </div>
      {meta && <span className="toolbar-meta">{meta}</span>}
    </div>
  );
}

function Dimensions({ plan, ids }: { plan: GeometryPlan; ids: readonly string[] }) {
  const rows = measurements(plan, ids);
  if (!rows.length) return null;
  return (
    <section className="panel" aria-label="Reference measurements">
      <PanelHeader title="Reference measurements" meta="GeometryPlan" />
      <table className="data-table dimension-table">
        <thead>
          <tr>
            <th scope="col">Measurement</th>
            <th scope="col">Value</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <MeasurementRow
              key={row.id}
              measurement={row}
              digits={row.id.startsWith("validation.optics.") ? 6 : 2}
            />
          ))}
        </tbody>
      </table>
    </section>
  );
}

function Catalog({
  section,
  level,
  plan,
}: {
  section: SectionId;
  level: EditLevel;
  plan: GeometryPlan;
}) {
  const library = useConfiguration((state) => state.library);
  if (!library) return null;
  const categories = new Set<Category>(sections[section].categories);
  const input = plan.resolvedConfiguration?.values ?? {};
  const values = Object.fromEntries(Object.entries(input).map(([id, data]) => [id, data.value]));
  const definitions = [...library.catalog.definitions, ...library.cameraCatalog.definitions].filter(
    (item) => categories.has(item.category) && isParameterVisible(item, values),
  );
  const shown = filterByLevel(definitions, level);
  return (
    <section className="panel" aria-label="Read-only parameters">
      <PanelHeader title="Parameter catalog" meta={`${shown.length} visible`} />
      {shown.length ? (
        <table className="data-table parameter-table">
          <thead>
            <tr>
              <th scope="col">Parameter</th>
              <th scope="col">Reference value</th>
              <th scope="col">Access</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((definition) => (
              <ParameterRow
                key={definition.id}
                definition={definition}
                {...(input[definition.id] ? { resolved: input[definition.id] } : {})}
              />
            ))}
          </tbody>
        </table>
      ) : (
        <div className="inline-note">
          <LockKeyhole size={16} /> No parameters at this display level.
          {level !== "expert" && " Select a more detailed level to inspect the catalog."}
        </div>
      )}
    </section>
  );
}

const highlighted = [
  "keepout.dielectricThickness",
  "optics.flash.rear-flash",
  "optics.lens.rear-camera-1",
  "optics.lens.rear-camera-2",
];

export function Findings({
  records,
  title = "Engineering findings",
}: {
  records: PlanValidationRecord[];
  title?: string;
}) {
  const [filter, setFilter] = useState("all");
  const ordered = [
    ...highlighted.flatMap((id) => records.filter(({ result }) => result.checkId === id)),
    ...records.filter(({ result }) => !highlighted.includes(result.checkId)),
  ];
  const rows = ordered.filter(
    ({ evidence }) =>
      filter === "all" ||
      (filter === "open"
        ? ["inconclusive", "notRun", "unsupported"].includes(evidence.status)
        : evidence.status === filter),
  );
  return (
    <section className="panel">
      <div className="panel-toolbar">
        <div className="panel-title">
          <h2>{title}</h2>
        </div>
        <Select
          aria-label="Filter findings"
          value={filter}
          onChange={(event) => setFilter(event.currentTarget.value)}
        >
          <option value="all">All statuses</option>
          <option value="fail">Failures</option>
          <option value="open">Incomplete</option>
          <option value="pass">Passed</option>
        </Select>
      </div>
      {rows.length ? (
        <ul className="findings-list">
          {rows.map(({ result, evidence, domain }) => {
            const status = findingStatus[evidence.status];
            return (
              <li key={result.checkId}>
                <div className="finding-title">
                  <h3>{findingLabels[result.checkId] ?? nameOf(result.checkId)}</h3>
                  <Badge tone={status.tone}>{status.label}</Badge>
                </div>
                <p>{result.diagnostic?.message ?? nameOf(domain)}</p>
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
        <p className="inline-note">No findings match this filter.</p>
      )}
    </section>
  );
}

function openingSpan(plan: GeometryPlan, id: string) {
  const value = plan.measurements.find((entry) => entry.id === id + ".totalSpan")?.value;
  return value === undefined ? "—" : `${numeric(value)} mm`;
}

function Openings({ plan }: { plan: GeometryPlan }) {
  const rows = plan.geometry.body?.openings ?? [];
  return (
    <section className="panel">
      <PanelHeader title="Access openings" meta={`${rows.length} zones`} />
      <table className="data-table dimension-table">
        <thead>
          <tr>
            <th scope="col">Zone</th>
            <th scope="col">Span</th>
            <th scope="col">Cut depth</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <th scope="row">{nameOf(row.side)}</th>
              <td>{openingSpan(plan, row.id)}</td>
              <td>{numeric(row.cutDepthMm)} mm</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function Exports({ plan }: { plan: GeometryPlan }) {
  const targets = useConfiguration((state) => state.library?.template.exportTargets);
  return (
    <div className="section-stack">
      <section className="panel">
        <PanelHeader title="Archived calculation" meta={`JSON · v${plan.schemaVersion}`} />
        <div className="panel-action-row">
          <span>GeometryPlan reference snapshot</span>
          <a
            className="button button-primary"
            href={referencePlanUrl}
            download="iphone16-v64-geometry-plan.json"
          >
            <Download size={16} aria-hidden="true" /> Download JSON
          </a>
        </div>
      </section>
      <section className="panel">
        <PanelHeader title="Native export targets" meta="Planned" />
        <table className="data-table">
          <thead>
            <tr>
              <th scope="col">Format</th>
              <th scope="col">Target</th>
              <th scope="col">Availability</th>
            </tr>
          </thead>
          <tbody>
            {targets?.map((target) => (
              <tr key={`${target.format}-${target.targetRole}`}>
                <th scope="row">{target.format.toUpperCase()}</th>
                <td>{nameOf(target.targetRole)}</td>
                <td>Native executor required</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}

function Overview({ section, plan }: { section: SectionId; plan: GeometryPlan }) {
  const library = useConfiguration((state) => state.library);
  if (section === "validation") return <Findings records={plan.validation.records} />;
  if (section === "export") return <Exports plan={plan} />;
  if (section === "manufacturing")
    return (
      <Findings
        title="Manufacturing and physical checks"
        records={plan.validation.records.filter((row) =>
          ["manufacturing", "physical", "nativeCAD", "rf"].includes(row.domain),
        )}
      />
    );
  if (section === "functional-zones") return <Openings plan={plan} />;
  return (
    <div className="section-stack">
      {section === "case-body" && plan.geometry.body && <PlanPreview plan={plan} />}
      {section === "phone-profile" && library && (
        <div className="panel panel-action-row">
          <div>
            <strong>{library.profile.identity.modelName}</strong>
            <p className="muted">Manufacturer profile · {library.profile.profileRevision}</p>
          </div>
          <Link className="button button-secondary" to="/phone-library">
            Phone library
          </Link>
        </div>
      )}
      {section === "camera-system" && plan.geometry.camera && (
        <div className="panel panel-action-row">
          <div className="panel-title">
            <Layers3 size={18} />
            <strong>Shared aperture and separate frame</strong>
          </div>
          <Badge tone="info">{nameOf(plan.geometry.camera.strategy)}</Badge>
        </div>
      )}
      <Dimensions plan={plan} ids={sections[section].measurements} />
    </div>
  );
}

function WorkspaceSection({ section }: { section: SectionId }) {
  const [view, setView] = useState<"overview" | "parameters">("overview");
  const plan = useConfiguration(selectCurrentPlan);
  const calculation = useConfiguration((state) => state.calculation);
  const level = useWorkspace((state) => state.level);
  const setLevel = useWorkspace((state) => state.setLevel);
  const info = sections[section];
  return (
    <>
      <SectionHeader
        title={info.name}
        description={info.description}
        actions={
          <SegmentedControl
            label="Detail level"
            options={modes}
            value={level}
            onChange={setLevel}
          />
        }
      />
      {plan ? (
        <Tabs label="Section view" options={views} value={view} onChange={setView}>
          {view === "overview" ? (
            <Overview section={section} plan={plan} />
          ) : (
            <Catalog section={section} level={level} plan={plan} />
          )}
        </Tabs>
      ) : calculation === "stale" ? (
        <EmptyState title="Calculation required">
          The configuration changed. Results from the earlier snapshot are outdated.
        </EmptyState>
      ) : calculation === "error" ? (
        <EmptyState title="No current result">
          A GeometryPlan is required to show the reference data.
        </EmptyState>
      ) : null}
    </>
  );
}

export function WorkspacePage() {
  const { section } = useParams();
  return isSectionId(section) ? <WorkspaceSection key={section} section={section} /> : <NotFound />;
}
