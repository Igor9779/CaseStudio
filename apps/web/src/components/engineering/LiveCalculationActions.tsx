import { useEffect, useState } from "react";
import { exportDraft } from "../../domain/configuration-draft";
import { downloadJson, planFilename } from "../../services/download";
import type { LiveService } from "../../services/http-calculation";
import {
  connectionLabel,
  useLiveCalculation,
  useWorkspacePlan,
} from "../../stores/live-calculation";
import { selectDraftStatus, useEngineeringDraft } from "../../stores/engineering-draft";
import { Button } from "../ui/controls";

export function LiveCalculationActions({ service }: { service: LiveService }) {
  const connection = useLiveCalculation((state) => state.connection);
  const active = useLiveCalculation((state) => state.active);
  const issue = useLiveCalculation((state) => state.issue);
  const lastStatus = useLiveCalculation((state) => state.lastStatus);
  const draftStatus = useEngineeringDraft(selectDraftStatus);
  const canCalculate =
    connectionLabel(connection) === "Connected" &&
    draftStatus !== "Invalid draft" &&
    draftStatus !== "Editing draft";
  const view = useWorkspacePlan();
  const label =
    issue || lastStatus === "failed" || lastStatus === "cancelled"
      ? "Retry"
      : view.source === "current"
        ? "Recalculate"
        : "Calculate";
  const [now, setNow] = useState(Date.now);

  const running = Boolean(active);
  useEffect(() => {
    if (!running) return;
    const timer = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(timer);
  }, [running]);

  const calculate = () => {
    const current = useEngineeringDraft.getState();
    if (!current.created || !current.policy || Object.keys(current.pending).length) return;
    const checked = exportDraft(current.policy, current.values, true);
    if (checked.ok)
      void useLiveCalculation.getState().calculate(service, checked.value, current.revision);
  };
  return (
    <>
      {active ? (
        <>
          <span className="calculation-progress" role="status">
            <span className="calculation-spinner" aria-hidden="true" />
            {active.cancelling
              ? "Cancelling"
              : active.status === "queued"
                ? "Queued"
                : active.status === "downloading"
                  ? "Verifying GeometryPlan"
                  : "Calculating"}{" "}
            · {Math.max(0, (now - active.started) / 1000).toFixed(1)} s
          </span>
          <Button
            disabled={active.cancelling}
            onClick={() => {
              void useLiveCalculation.getState().cancel(service);
            }}
          >
            Cancel
          </Button>
        </>
      ) : (
        <Button
          variant="primary"
          disabled={!canCalculate}
          onClick={calculate}
          title={!canCalculate ? "Python and valid draft inputs are required." : undefined}
        >
          {label}
        </Button>
      )}
      {view.source === "current" && view.result && (
        <Button
          onClick={() =>
            downloadJson(planFilename(view.result.plan.identity.resultSha256), view.result.json)
          }
        >
          Download GeometryPlan
        </Button>
      )}
    </>
  );
}

export function LiveCalculationMessage() {
  const connection = useLiveCalculation((state) => state.connection);
  const active = useLiveCalculation((state) => state.active);
  const status = useLiveCalculation((state) => state.lastStatus);
  const issue = useLiveCalculation((state) => state.issue);
  const revision = useEngineeringDraft((state) => state.revision);
  const { result, source } = useWorkspacePlan();
  const available = connectionLabel(connection);
  return (
    <>
      {available !== "Connected" && (
        <p className="draft-message" role="status">
          {available}.{" "}
          {connection.state === "unreachable"
            ? connection.issue.detail
            : connection.state === "reachable" && connection.health.engine.status === "unavailable"
              ? connection.health.engine.error.detail
              : ""}
        </p>
      )}
      {active && active.revision !== revision && (
        <p className="draft-message" role="status">
          The running job uses an earlier draft revision. Its result will be marked stale.
        </p>
      )}
      {issue && (
        <p className="draft-message field-error" role="alert">
          <strong>Calculation error.</strong> {issue.detail} {issue.path}
        </p>
      )}
      {!active && status === "cancelled" && (
        <p className="draft-message" role="status">
          Calculation cancelled.
        </p>
      )}
      {result && source === "current" && (
        <p
          className={
            result.job.status === "completed" ? "draft-message calculation-result" : "draft-stale"
          }
          role="status"
        >
          <strong>
            {result.job.status === "completed"
              ? "Calculated"
              : result.job.status === "partial"
                ? "Partial result"
                : "Calculation failed"}
            .{" "}
          </strong>
          Geometry {result.plan.readiness.geometry} · Engineering{" "}
          {result.plan.readiness.engineering} · Production {result.plan.readiness.production}
        </p>
      )}
      {result?.job.timings && source === "current" && (
        <details className="calculation-details">
          <summary>Calculation timings</summary>
          <dl>
            {(
              [
                ["Process launch", result.job.timings.launchMs],
                ["Python process", result.job.timings.pythonMs],
                ["Python pipeline", result.job.timings.pipelineMs],
                ["Python serialization", result.job.timings.serializationMs],
                ["API validation", result.job.timings.validationMs],
                ["Result transfer", result.transferMs],
                ["Browser validation", result.clientValidationMs],
                ["Workspace update", result.frontendMs],
              ] as const
            ).map(([label, time]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{time === null ? "—" : `${time.toFixed(1)} ms`}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
    </>
  );
}
