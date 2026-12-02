import { useState } from "react";
import type {
  FusionNativeBodyReport,
  FusionPhysicalTarget,
  GeometryPlan,
} from "@case-studio/config-schema";
import {
  availableFusionTargets,
  experimentalAcknowledgement,
  fusionPlanIssue,
  preflightOf,
} from "@case-studio/shared/fusion-build";
import type { FusionBuildSummary, PrepareFusionBuild } from "@case-studio/shared/fusion-build";
import { useEngineeringDraft } from "../../stores/engineering-draft";
import { useLiveCalculation, useWorkspacePlan } from "../../stores/live-calculation";
import { isCurrentFusionBuild, useFusionBuilds } from "../../stores/fusion-builds";
import { parseReportFile, readBuildPackage } from "../../services/fusion-builds";
import { downloadJson } from "../../services/download";
import { Button, Checkbox } from "../ui/controls";
import { PanelHeader } from "./elements";

function PrepareForm({
  plan,
  calculation,
}: {
  plan: GeometryPlan;
  calculation: NonNullable<ReturnType<typeof useWorkspacePlan>["result"]>;
}) {
  const targets = availableFusionTargets(plan);
  const [selected, setSelected] = useState(targets);
  const [accepted, setAccepted] = useState(false);
  const active = useLiveCalculation((state) => state.active);
  const phase = useFusionBuilds((state) => state.phase);
  const important = plan.validation.records.filter((row) =>
    ["keepout.dielectricThickness", "optics.flash.rear-flash", "mechanics.fit"].includes(
      row.result.checkId,
    ),
  );

  async function prepare() {
    const state = useEngineeringDraft.getState();
    const live = useLiveCalculation.getState();
    const [first, second] = selected;
    if (
      !accepted ||
      !first ||
      !state.created ||
      state.revision !== calculation.revision ||
      Object.keys(state.pending).length ||
      live.last?.job.id !== calculation.job.id ||
      live.active
    )
      return;
    const intent: PrepareFusionBuild = {
      calculationJobId: calculation.job.id,
      calculationRequestSha256: calculation.job.requestSha256,
      resultSha256: plan.identity.resultSha256,
      draftRevision: calculation.revision,
      targetComponents: second ? [first, second] : [first],
      acknowledgement: experimentalAcknowledgement,
    };
    setAccepted(false);
    await useFusionBuilds.getState().prepare(intent);
  }

  function toggle(id: FusionPhysicalTarget) {
    setSelected((values) =>
      targets.filter((target) => (target === id ? !values.includes(id) : values.includes(target))),
    );
    setAccepted(false);
  }

  return (
    <div className="fusion-build-form">
      <fieldset>
        <legend>Physical components</legend>
        <div className="draft-actions">
          {targets.map((id) => (
            <Checkbox
              key={id}
              label={id}
              checked={selected.includes(id)}
              onChange={() => toggle(id)}
            />
          ))}
        </div>
      </fieldset>
      {selected.includes("Camera_Frame") && (
        <small>Frame preflight includes the TPU operations it depends on.</small>
      )}
      <p>
        Experimental preflight. Production {plan.readiness.production}. Engineering{" "}
        {plan.readiness.engineering}.
      </p>
      {important.length > 0 && (
        <ul className="fusion-build-findings">
          {important.map(({ result, evidence }) => (
            <li key={result.checkId}>
              {result.checkId} · {evidence.status}
            </li>
          ))}
        </ul>
      )}
      <Checkbox
        label="I acknowledge the engineering findings and accept experimental preflight"
        checked={accepted}
        onChange={(event) => setAccepted(event.currentTarget.checked)}
      />
      <Button
        variant="primary"
        disabled={!accepted || !selected.length || Boolean(active) || phase !== "idle"}
        onClick={() => {
          void prepare();
        }}
      >
        {phase === "preparing" ? "Preparing package…" : "Prepare Fusion Build"}
      </Button>
    </div>
  );
}

function PackageResult({ entry, current }: { entry: FusionBuildSummary; current: boolean }) {
  const phase = useFusionBuilds((state) => state.phase);
  const [problem, setProblem] = useState("");
  const [loading, setLoading] = useState(false);
  const report = entry.report;
  const preflight = report ? preflightOf(report) : null;
  const native = report?.type === "FusionNativeBodyReport" ? report : null;

  async function download() {
    setProblem("");
    setLoading(true);
    try {
      downloadJson(`case-studio-${entry.id}.build.json`, await readBuildPackage(entry));
    } catch (error) {
      setProblem(
        error instanceof Error ? error.message : "The Build Package could not be downloaded.",
      );
    } finally {
      setLoading(false);
    }
  }

  async function upload(file: File) {
    setProblem("");
    try {
      await useFusionBuilds.getState().importReport(entry, await parseReportFile(file));
    } catch (error) {
      setProblem(error instanceof Error ? error.message : "The build report could not be read.");
    }
  }

  return (
    <div className="fusion-build-result">
      <h3>{current ? "Package prepared" : "Previous Build Package"}</h3>
      <code className="plan-digest">{entry.id}</code>
      <p>
        {entry.manifest.targetComponents.join(", ")} · Draft revision {entry.manifest.draftRevision}
      </p>
      <div className="draft-actions">
        <Button
          disabled={loading}
          onClick={() => {
            void download();
          }}
        >
          {current ? "Download Build Package" : "Download previous package"}
        </Button>
        <label className="fusion-import">
          <span>Import BuildResult</span>
          <input
            type="file"
            accept=".json,application/json"
            disabled={phase !== "idle"}
            onChange={(event) => {
              const file = event.currentTarget.files?.[0];
              event.currentTarget.value = "";
              if (file) void upload(file);
            }}
          />
        </label>
      </div>
      <dl>
        <div>
          <dt>Preflight</dt>
          <dd>{report ? "pass" : "Report pending"}</dd>
        </div>
        <div>
          <dt>Native Body Prototype</dt>
          <dd>{native?.nativeBuild ?? "notRun"}</dd>
        </div>
        <div>
          <dt>TPU base body BRep</dt>
          <dd>{native?.nativeBRep ?? "notRun"}</dd>
        </div>
        <div>
          <dt>Production</dt>
          <dd>blocked</dd>
        </div>
      </dl>
      {preflight && <p>{preflight.operations.length} declarations checked in preflight.</p>}
      {native && <NativeBodyEvidence report={native} />}
      {problem && (
        <p role="alert" className="field-error">
          {problem}
        </p>
      )}
    </div>
  );
}

const displayNumber = (value: number | null) => (value === null ? "—" : Number(value.toFixed(5)));

function NativeBodyEvidence({ report }: { report: FusionNativeBodyReport }) {
  const completed = report.operations.filter((row) => row.status === "completed").length;
  const operations = new Map(report.preflight.operations.map((row) => [row.id, row]));
  return (
    <div className="fusion-build-result">
      <p>
        {report.component} base body · {completed} completed ·{" "}
        {report.operations.length - completed} remaining
      </p>
      <p>
        Stage {report.stage} · Fusion {report.runtime.fusionVersion}
      </p>
      {report.result.errors.map((error) => (
        <p key={error.code} role="alert" className="field-error">
          {error.code} · {error.message}
        </p>
      ))}
      <details open>
        <summary>BRep checks</summary>
        <ul className="fusion-build-findings">
          {report.checks.map((row) => (
            <li key={row.id}>
              {row.id} · {row.status} · {row.detail}
            </li>
          ))}
        </ul>
      </details>
      <details>
        <summary>Measurements and deviations</summary>
        <div className="fusion-measurements">
          <table className="data-table">
            <thead>
              <tr>
                {["Measurement", "Plan", "Fusion", "Deviation", "Tolerance", "Unit", "Status"].map(
                  (label) => (
                    <th scope="col" key={label}>
                      {label}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {report.measurements.map((row) => (
                <tr key={row.id}>
                  <th scope="row">{row.id}</th>
                  <td>{displayNumber(row.expected)}</td>
                  <td>{displayNumber(row.actual)}</td>
                  <td>{displayNumber(row.deviation)}</td>
                  <td title={row.toleranceSource ?? undefined}>{displayNumber(row.tolerance)}</td>
                  <td>{row.unit === "mm3" ? "mm³" : row.unit}</td>
                  <td>{row.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <details>
        <summary>CAD operations</summary>
        <ul className="fusion-build-findings">
          {report.operations.map((row) => (
            <li key={row.id}>
              {row.id} · {operations.get(row.id)?.kind} · {row.status}
              {row.blockedBy.length ? " · " + row.blockedBy.join(", ") : ""}
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

export function FusionBuildPanel() {
  const workspace = useWorkspacePlan();
  const { plan, source, result } = workspace;
  const last = useFusionBuilds((state) => state.last);
  const issue = useFusionBuilds((state) => state.issue);
  const connection = useLiveCalculation((state) => state.connection);
  const planIssue =
    plan && result && source === "current"
      ? fusionPlanIssue(plan)
      : "Calculate the current draft before preparing a Fusion package.";
  const apiUnavailable = connection.state === "unreachable";
  const current = isCurrentFusionBuild(last, workspace);

  return (
    <section className="panel" aria-label="Fusion build preparation">
      <PanelHeader title="Fusion build preparation" meta="Manual exchange" />
      <div className="fusion-build-panel">
        {planIssue || apiUnavailable ? (
          <p role="status">
            {apiUnavailable ? "The local Fusion preparation API is unavailable." : planIssue}
          </p>
        ) : plan && result ? (
          <PrepareForm key={result.job.id} plan={plan} calculation={result} />
        ) : null}
        {last && <PackageResult key={last.id} entry={last} current={current} />}
        {issue && (
          <p role="alert" className="field-error">
            {issue}
          </p>
        )}
        <p className="muted">
          Run CaseStudioFusionBridge from Scripts and Add-Ins. Choose preflight or confirm a new
          document for the experimental TPU base body, then import the saved report. Import within
          60 minutes while the local API is running.
        </p>
      </div>
    </section>
  );
}
