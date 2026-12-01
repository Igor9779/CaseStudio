import type { EditLevel, GeometryPlan } from "@case-studio/config-schema";
import { Download } from "lucide-react";
import { Link, useParams, useSearchParams } from "react-router";
import { measurements, nameOf, numeric } from "../domain/display";
import { isSectionId, sections } from "../domain/sections";
import type { SectionId } from "../domain/sections";
import { referencePlanUrl } from "../services/reference-fixture";
import { useWorkspacePlan } from "../stores/live-calculation";
import { downloadJson, planFilename } from "../services/download";
import { Button } from "../components/ui/controls";
import { useConfiguration } from "../stores/configuration";
import { useWorkspace } from "../stores/workspace";
import { PlanPreview } from "../components/layout/PlanPreview";
import { MeasurementRow } from "../components/ui/data-rows";
import { SegmentedControl, Tabs } from "../components/ui/controls";
import { EmptyState, SectionHeader } from "../components/ui/presentation";
import { useEngineeringIndex } from "../components/engineering/context";
import {
  ComponentExplorer,
  MeasurementExplorer,
  ValidationExplorer,
} from "../components/engineering/Explorers";
import { CameraStrategies, ParameterBrowser } from "../components/engineering/ParameterBrowser";
import { FusionBuildPanel } from "../components/engineering/FusionBuildPanel";
import { EngineeringSketch } from "../components/engineering/EngineeringSketch";
import { InspectLink, PanelHeader } from "../components/engineering/elements";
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

function Dimensions({ plan, ids }: { plan: GeometryPlan; ids: readonly string[] }) {
  const index = useEngineeringIndex();
  const rows = measurements(plan, ids);
  if (!rows.length) return null;
  return (
    <section
      className="panel"
      aria-label={
        plan.provenance.archivedBinding ? "Reference measurements" : "Calculated measurements"
      }
    >
      <PanelHeader
        title={
          plan.provenance.archivedBinding ? "Reference measurements" : "Calculated measurements"
        }
        meta="GeometryPlan"
      />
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
              name={
                index ? (
                  <InspectLink index={index} selection={{ kind: "measurement", id: row.id }} />
                ) : undefined
              }
              digits={row.id.startsWith("validation.optics.") ? 6 : 2}
            />
          ))}
        </tbody>
      </table>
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
  const { result, source } = useWorkspacePlan();
  return (
    <div className="section-stack">
      <section className="panel">
        <PanelHeader
          title={
            source === "current"
              ? "Calculated GeometryPlan"
              : source === "previous"
                ? "Previous calculation"
                : "Archived calculation"
          }
          meta={`JSON · v${plan.schemaVersion}`}
        />
        <div className="panel-action-row">
          {result ? (
            <>
              <span>
                Result SHA-256 <code className="plan-digest">{plan.identity.resultSha256}</code>
              </span>
              <Button
                variant="primary"
                onClick={() => downloadJson(planFilename(plan.identity.resultSha256), result.json)}
              >
                <Download size={16} aria-hidden="true" />{" "}
                {source === "previous" ? "Download previous GeometryPlan" : "Download JSON"}
              </Button>
            </>
          ) : (
            <>
              <span>GeometryPlan reference snapshot</span>
              <a
                className="button button-primary"
                href={referencePlanUrl}
                download="iphone16-v64-geometry-plan.json"
              >
                <Download size={16} aria-hidden="true" /> Download JSON
              </a>
            </>
          )}
        </div>
      </section>
      <FusionBuildPanel />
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

function PlanDiagnostics({ plan }: { plan: GeometryPlan }) {
  if (plan.readiness.calculation === "complete") return null;
  const codes = new Set(
    plan.stages
      .filter((stage) => stage.status === "failed")
      .flatMap((stage) => stage.diagnosticCodes),
  );
  const diagnostics = plan.diagnostics.filter((item) => codes.has(item.code));
  return (
    <section className="panel" aria-label="Calculation diagnostics">
      <PanelHeader
        title={
          plan.readiness.calculation === "partial" ? "Partial calculation" : "Calculation failed"
        }
      />
      <div className="plan-diagnostics">
        {plan.stages
          .filter((stage) => stage.status === "failed" || stage.status === "skipped")
          .map((stage) => (
            <span key={stage.id}>
              <strong>{nameOf(stage.id)}</strong> · {nameOf(stage.status)}
            </span>
          ))}
        {diagnostics.map((entry, index) => (
          <div key={`${entry.code}-${index}`}>
            <code>{entry.code}</code>
            <p>{entry.reason}</p>
          </div>
        ))}
      </div>
    </section>
  );
}

function Overview({ section, plan }: { section: SectionId; plan: GeometryPlan }) {
  const library = useConfiguration((state) => state.library);
  const index = useEngineeringIndex();
  if (section === "validation")
    return (
      index && (
        <div className="section-stack">
          <PlanDiagnostics plan={plan} />
          <ValidationExplorer index={index} records={plan.validation.records} />
        </div>
      )
    );
  if (section === "export") return <Exports plan={plan} />;
  if (section === "manufacturing")
    return (
      index && (
        <ValidationExplorer
          index={index}
          scope="manufacturing"
          title="Manufacturing and physical checks"
          records={plan.validation.records.filter((row) =>
            ["manufacturing", "physical", "nativeCAD", "rf"].includes(row.domain),
          )}
        />
      )
    );
  if (section === "functional-zones")
    return (
      <div className="section-stack">
        <PlanDiagnostics plan={plan} />
        <EngineeringSketch plan={plan} kind="openings" />
        <Openings plan={plan} />
      </div>
    );
  return (
    <div className="section-stack">
      <PlanDiagnostics plan={plan} />
      {section === "case-body" && plan.geometry.body && <PlanPreview plan={plan} />}
      {section === "camera-system" && (
        <>
          <CameraStrategies plan={plan} />
          {plan.geometry.camera && plan.geometry.body ? (
            <PlanPreview plan={plan} variant="camera" />
          ) : (
            <EmptyState title="Camera geometry unavailable">
              The current plan contains no camera contour to display.
            </EmptyState>
          )}
          {plan.geometry.camera && !plan.geometry.camera.frameSurfaceRef && (
            <EmptyState title="Camera frame surface unavailable">
              See the component state and calculation diagnostics.
            </EmptyState>
          )}
        </>
      )}
      {section === "magsafe" && plan.geometry.magSafe && (
        <PlanPreview plan={plan} variant="magsafe" />
      )}
      {section === "screen-protection" && <EngineeringSketch plan={plan} kind="screen" />}
      {section === "materials" && <EngineeringSketch plan={plan} kind="materials" />}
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
      <Dimensions plan={plan} ids={sections[section].measurements} />
    </div>
  );
}

function WorkspaceSection({ section }: { section: SectionId }) {
  const [query, setQuery] = useSearchParams();
  const view = query.get("view") === "parameters" ? "parameters" : "overview";
  const index = useEngineeringIndex();
  const setView = (next: "overview" | "parameters") => {
    const options = new URLSearchParams(query);
    if (next === "overview") options.delete("view");
    else options.set("view", next);
    setQuery(options, { replace: true });
  };
  const { plan } = useWorkspacePlan();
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
            index && <ParameterBrowser section={section} level={level} index={index} />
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
  const index = useEngineeringIndex();
  const phase = useConfiguration((state) => state.calculation);
  if (section === "measurements" || section === "components")
    return (
      <>
        <SectionHeader title={section === "measurements" ? "Measurements" : "Components"} />
        {!index && (phase === "stale" || phase === "error") && (
          <EmptyState title="No current result">
            A current GeometryPlan is required to inspect these records.
          </EmptyState>
        )}
        {index &&
          (section === "measurements" ? (
            <MeasurementExplorer index={index} />
          ) : (
            <ComponentExplorer index={index} />
          ))}
      </>
    );
  return isSectionId(section) ? <WorkspaceSection key={section} section={section} /> : <NotFound />;
}
