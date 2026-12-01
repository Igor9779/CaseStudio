import { useEffect, useRef, useState } from "react";
import type { JsonValue } from "@case-studio/config-schema";
import { useMatch, useNavigate } from "react-router";
import { draftRequestIdentity, exportDraft, draftImpact } from "../../domain/configuration-draft";
import type { EngineeringIndex } from "../../domain/engineering";
import { defaultSection, isSectionId } from "../../domain/sections";
import {
  selectDraftCount,
  selectDraftPlanStatus,
  selectDraftStatus,
  useEngineeringDraft,
} from "../../stores/engineering-draft";
import { Button, Checkbox, Dialog } from "../ui/controls";
import { Badge } from "../ui/presentation";
import { InspectLink } from "./elements";
import { LiveCalculationActions, LiveCalculationMessage } from "./LiveCalculationActions";
import type { LiveService } from "../../services/http-calculation";
import { downloadJson } from "../../services/download";
import { useLiveCalculation, useWorkspacePlan } from "../../stores/live-calculation";

export function draftDisplay(value: JsonValue): string {
  if (value === null) return "Automatic / unspecified";
  if (typeof value === "boolean") return value ? "On" : "Off";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

export function DraftToolbar({
  index,
  service,
}: {
  index: EngineeringIndex;
  service: LiveService | null;
}) {
  const created = useEngineeringDraft((state) => state.created);
  const enabled = useEngineeringDraft((state) => state.enabled);
  const policy = useEngineeringDraft((state) => state.policy);
  const count = useEngineeringDraft(selectDraftCount);
  const status = useEngineeringDraft(selectDraftStatus);
  const draftPlanStatus = useEngineeringDraft(selectDraftPlanStatus);
  const { source } = useWorkspacePlan();
  const planStatus =
    source === "current"
      ? "current"
      : source === "previous" || draftPlanStatus === "stale"
        ? "stale"
        : "reference";
  const canExport = status !== "Invalid draft" && status !== "Editing draft";
  const canUndo = useEngineeringDraft((state) => state.past.length > 0);
  const canRedo = useEngineeringDraft((state) => state.future.length > 0);
  const recovery = useEngineeringDraft((state) => state.recovery);
  const values = useEngineeringDraft((state) => state.values);
  const [dialog, setDialog] = useState<"changes" | "reset" | "discard" | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const upload = useRef<HTMLInputElement>(null);
  const section = useMatch("/workspace/:section")?.params.section;
  const navigate = useNavigate();
  const close = () => setDialog(null);
  const openParameters = () =>
    navigate(`/workspace/${isSectionId(section) ? section : defaultSection}?view=parameters`);

  useEffect(() => {
    if (!created) return;
    const shortcut = (event: KeyboardEvent) => {
      if (
        event.defaultPrevented ||
        !(event.metaKey || event.ctrlKey) ||
        event.altKey ||
        event.key.toLowerCase() !== "z" ||
        (event.target instanceof HTMLElement &&
          event.target.closest(
            "input, textarea, select, [contenteditable]:not([contenteditable=false])",
          ))
      )
        return;
      const current = useEngineeringDraft.getState();
      if ((event.shiftKey ? current.future : current.past).length === 0) return;
      event.preventDefault();
      if (event.shiftKey) current.redo();
      else current.undo();
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [created]);

  async function download(calculate: boolean) {
    const latest = useEngineeringDraft.getState();
    if (!policy || Object.keys(latest.pending).length > 0) return;
    setError("");
    const result = exportDraft(policy, latest.values, calculate);
    if (!result.ok) {
      setError(result.issue.message);
      return;
    }
    try {
      const identity = await draftRequestIdentity(result.value);
      downloadJson(
        `case-studio-${calculate ? "calculation-request" : "configuration"}-${identity.slice(0, 12)}.json`,
        JSON.stringify(result.value, null, 2) + "\n",
      );
      setNotice(
        `Exported ${calculate ? "calculation request" : "configuration"}. SHA-256 ${identity}`,
      );
    } catch {
      setError("Export failed. Open Case Studio on its local or HTTPS origin.");
    }
  }

  async function importFile(file: File) {
    setNotice("");
    setError("");
    try {
      if (file.size > 64 * 1024) {
        setError("Configuration JSON must be at most 64 KB.");
        return;
      }
      const data: unknown = JSON.parse(await file.text());
      const issue = useEngineeringDraft.getState().replace(data);
      if (issue) {
        setError(`${issue.layer} · ${issue.message}`);
        return;
      }
      setNotice("Configuration imported into the local draft.");
      openParameters();
    } catch {
      setError("Select a valid configuration JSON file.");
    }
  }

  if (!policy?.fields.size) return null;
  const clearedIds = () => {
    const state = useEngineeringDraft.getState();
    return [...Object.keys(state.values), ...Object.values(state.pending).map((input) => input.id)];
  };
  const reset = () => useEngineeringDraft.getState().reset(clearedIds());

  return (
    <section
      className="draft-toolbar"
      aria-label="Configuration draft"
      data-plan-status={planStatus}
    >
      <div className="draft-actions">
        {created ? (
          <>
            <Checkbox
              label="Engineering Draft Mode"
              checked={enabled}
              onChange={(event) => {
                useEngineeringDraft.getState().setEnabled(event.currentTarget.checked);
                if (event.currentTarget.checked) openParameters();
              }}
            />
            <Badge tone={status === "Reference" ? "neutral" : "warning"}>
              {status === "Reference" ? "Matches reference" : status}
            </Badge>
            <Button aria-label={`Changes (${count})`} onClick={() => setDialog("changes")}>
              Changes ({count})
            </Button>
            <Button disabled={!canUndo} onClick={() => useEngineeringDraft.getState().undo()}>
              Undo
            </Button>
            <Button disabled={!canRedo} onClick={() => useEngineeringDraft.getState().redo()}>
              Redo
            </Button>
          </>
        ) : (
          <Button
            variant="primary"
            onClick={() => {
              setNotice("");
              useEngineeringDraft.getState().createDraft();
              openParameters();
            }}
          >
            Create draft
          </Button>
        )}
        <details className="draft-file-menu">
          <summary className="button button-secondary">Configuration JSON</summary>
          <div className="draft-file-actions">
            <Button onClick={() => upload.current?.click()}>Import configuration</Button>
            {created && (
              <>
                <Button
                  disabled={!canExport}
                  onClick={() => {
                    void download(false);
                  }}
                >
                  Export configuration
                </Button>
                <Button
                  disabled={!canExport}
                  onClick={() => {
                    void download(true);
                  }}
                >
                  Export calculation request
                </Button>
                <Button onClick={() => (count > 1 ? setDialog("reset") : reset())}>
                  Reset all
                </Button>
                <Button onClick={() => setDialog("discard")}>Clear saved draft</Button>
              </>
            )}
          </div>
        </details>
        <input
          hidden
          ref={upload}
          type="file"
          accept=".json,application/json"
          aria-label="Configuration file"
          onChange={(event) => {
            const file = event.currentTarget.files?.[0];
            event.currentTarget.value = "";
            if (file) void importFile(file);
          }}
        />
        {created &&
          (service ? (
            <LiveCalculationActions service={service} />
          ) : (
            <Button
              disabled
              title="Live calculation service is unavailable. Export a request for the Python CLI."
            >
              Calculate
            </Button>
          ))}
      </div>
      {service && <LiveCalculationMessage />}
      {created && (planStatus === "stale" || status === "Invalid draft") && (
        <p className="draft-stale" role="status">
          <strong>Calculation required.</strong>{" "}
          {planStatus === "stale"
            ? "Reference / previous calculation is stale for this draft."
            : "Reference / previous calculation is shown while you correct the draft."}{" "}
          {source === "previous"
            ? "Drawings, measurements and engineering findings below belong to the earlier draft."
            : "Drawings, measurements and engineering findings below are V6.4 reference data."}
        </p>
      )}
      {recovery && (
        <p role="alert" className="draft-message">
          {recovery}{" "}
          <Button onClick={() => useEngineeringDraft.getState().discard()}>
            Clear saved draft
          </Button>
        </p>
      )}
      {error && (
        <p role="alert" className="field-error draft-message">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="draft-message">
          {notice}
        </p>
      )}
      <Dialog open={dialog === "changes"} title="Configuration changes" onClose={close}>
        {count === 0 ? (
          <p>The draft matches the reference inputs.</p>
        ) : (
          <ul className="draft-diff">
            {Object.entries(values).map(([id, value]) => {
              const field = policy.fields.get(id);
              if (!field) return null;
              const impact = draftImpact(index, field);
              const baseline = field.mode ? "Automatic" : draftDisplay(field.original);
              return (
                <li key={id}>
                  <InspectLink index={index} selection={{ kind: "parameter", id }} onClick={close}>
                    {field.title}
                  </InspectLink>
                  <code>{id}</code>
                  <div>
                    <span>{baseline}</span> → <strong>{draftDisplay(value)}</strong> {field.unit}
                  </div>
                  <small>
                    {impact.components
                      .map((component) => index.label({ kind: "component", id: component }))
                      .join(", ") || "No linked components"}{" "}
                    · Calculation required
                  </small>
                </li>
              );
            })}
          </ul>
        )}
      </Dialog>
      <Dialog
        open={dialog === "reset" || dialog === "discard"}
        title={dialog === "discard" ? "Clear saved draft?" : "Reset all changes?"}
        onClose={close}
      >
        <p>
          {dialog === "discard"
            ? "Delete the local draft and its editing history."
            : `Return ${count} modified inputs to their reference values.`}
        </p>
        <div className="draft-actions">
          <Button data-initial-focus onClick={close}>
            Cancel
          </Button>
          <Button
            variant="primary"
            onClick={() => {
              if (dialog === "discard") {
                if (service) void useLiveCalculation.getState().cancel(service);
                useEngineeringDraft.getState().discard();
              } else reset();
              setError("");
              setNotice("");
              close();
            }}
          >
            {dialog === "discard" ? "Clear draft" : "Reset draft"}
          </Button>
        </div>
      </Dialog>
    </section>
  );
}
