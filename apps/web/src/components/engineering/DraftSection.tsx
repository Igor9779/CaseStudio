import { useId, useState } from "react";
import type { EditLevel, JsonValue } from "@case-studio/config-schema";
import { canEdit, draftImpact, draftIssues, partValue } from "../../domain/configuration-draft";
import { getDraftParts } from "@case-studio/shared/draft-fields";
import type { DraftField, DraftPart } from "@case-studio/shared/draft-fields";
import type { EngineeringIndex, EntityKind } from "../../domain/engineering";
import { matchesSearch } from "../../domain/engineering";
import { nameOf } from "../../domain/display";
import type { SectionId } from "../../domain/sections";
import { draftInputKey, useEngineeringDraft } from "../../stores/engineering-draft";
import { Button, Checkbox, Dialog, Select } from "../ui/controls";
import { Badge } from "../ui/presentation";
import { draftDisplay } from "./DraftToolbar";
import { InspectLink, PanelHeader } from "./elements";

const ranks: Record<EditLevel, number> = { basic: 0, advanced: 1, expert: 2 };

function DraftControl({
  field,
  value,
  disabled,
  part,
}: {
  field: DraftField;
  value: JsonValue;
  disabled: boolean;
  part?: DraftPart;
}) {
  const { id } = field;
  const title = part?.title ?? field.title;
  const unit = part ? part.unit : field.unit;
  const rule = part?.rule ?? field.rule;
  const key = draftInputKey(id, part);
  const inputId = useId();
  const pending = useEngineeringDraft((state) => state.pending[key]);

  if (rule.dataType === "boolean") {
    return (
      <Checkbox
        label={title}
        disabled={disabled}
        checked={value === true}
        onChange={(event) => useEngineeringDraft.getState().edit(id, event.currentTarget.checked)}
      />
    );
  }

  return (
    <div className="draft-control">
      <label htmlFor={inputId}>{title}</label>
      {rule.dataType === "enum" ? (
        <Select
          id={inputId}
          disabled={disabled}
          value={String(value)}
          onChange={(event) => useEngineeringDraft.getState().edit(id, event.currentTarget.value)}
        >
          {rule.allowedValues?.map((option) => (
            <option key={String(option)} value={String(option)}>
              {nameOf(String(option))}
            </option>
          ))}
        </Select>
      ) : (
        <span className="draft-input">
          <input
            id={inputId}
            className="field"
            type="text"
            inputMode={
              rule.dataType === "integer"
                ? "numeric"
                : rule.dataType === "number"
                  ? "decimal"
                  : "text"
            }
            autoComplete="off"
            spellCheck={false}
            disabled={disabled}
            placeholder={value === null ? "Automatic" : undefined}
            title={typeof value === "number" ? String(value) : undefined}
            aria-invalid={Boolean(pending?.issue)}
            aria-describedby={pending?.issue ? `${inputId}-error` : undefined}
            value={pending?.text ?? (value === null ? "" : String(value))}
            onChange={(event) =>
              useEngineeringDraft.getState().setInput(id, part, event.currentTarget.value)
            }
            onBlur={() => {
              const state = useEngineeringDraft.getState();
              const latest = state.pending[key];
              if (latest) state.finishInput(id, part, latest.text);
            }}
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                event.preventDefault();
                useEngineeringDraft.getState().cancelInput(key);
              } else if (event.key === "Enter") {
                event.preventDefault();
                event.currentTarget.blur();
              }
            }}
          />
          {unit && unit !== "unitless" && <span>{unit === "deg" ? "°" : unit}</span>}
        </span>
      )}
      {part && (
        <small>
          Original / seed {draftDisplay(part.original)}
          {unit && unit !== "unitless" ? ` ${unit}` : ""}
        </small>
      )}
      {pending?.issue && (
        <span className="field-error" id={`${inputId}-error`} role="alert">
          {nameOf(pending.issue.layer)} · {pending.issue.message}
        </span>
      )}
    </div>
  );
}

function DraftFieldRow({
  field,
  index,
  disabled,
  appliedIssue,
  modified,
}: {
  field: DraftField;
  index: EngineeringIndex;
  disabled: string | null;
  appliedIssue: string | undefined;
  modified: boolean;
}) {
  const values = useEngineeringDraft((state) => state.values);
  const hasPending = useEngineeringDraft((state) =>
    Object.values(state.pending).some((item) => item.id === field.id),
  );
  const value = values[field.id] ?? field.original;
  const defaultValue = field.definition?.defaultValue;

  return (
    <section
      className="draft-field"
      aria-label={`${field.title} draft input`}
      data-field={field.id}
    >
      <header>
        <div>
          <InspectLink index={index} selection={{ kind: "parameter", id: field.id }}>
            {field.title}
          </InspectLink>
          <code>{field.id}</code>
        </div>
        <div className="draft-field-badges">
          {modified && <Badge tone="info">Modified</Badge>}
          {disabled && <Badge>Inactive</Badge>}
          <Badge tone={field.limits ? "warning" : "neutral"}>
            {field.limits ? "Supported with limits" : "Engineering input"}
          </Badge>
        </div>
      </header>
      <div className="draft-field-data">
        {field.mode && (
          <Select
            aria-label={
              field.mode === "manualOpening" ? "Opening sizing mode" : "Groove width mode"
            }
            disabled={Boolean(disabled)}
            value={modified ? "manual" : "automatic"}
            onChange={(event) =>
              useEngineeringDraft
                .getState()
                .setManual(field.id, event.currentTarget.value === "manual")
            }
          >
            <option value="automatic">Automatic</option>
            <option value="manual">Manual</option>
          </Select>
        )}
        {field.shape
          ? (field.mode === undefined || modified) && (
              <div className="draft-parts">
                {getDraftParts(field.shape).map((part) => (
                  <DraftControl
                    key={part.path.join(".")}
                    field={field}
                    part={part}
                    value={partValue(value, part)}
                    disabled={Boolean(disabled)}
                  />
                ))}
              </div>
            )
          : (field.mode === undefined || modified) && (
              <DraftControl field={field} value={value} disabled={Boolean(disabled)} />
            )}
      </div>
      <div className="draft-field-foot">
        {field.shape !== "manualOpening" && (
          <small>
            Original {field.mode ? "Automatic · " : ""}
            {draftDisplay(field.original)}
            {typeof field.original === "number" && field.unit ? ` ${field.unit}` : ""}
          </small>
        )}
        {defaultValue !== undefined && <small>Catalog default {draftDisplay(defaultValue)}</small>}
        {field.limits && <small>{field.limits}</small>}
        {disabled && <small>{disabled}</small>}
        {appliedIssue && (
          <span className="field-error" role="alert">
            Applicability · {appliedIssue}
          </span>
        )}
      </div>
      <div className="draft-field-actions">
        {(modified || hasPending) && (
          <Button
            variant="quiet"
            aria-label={`Reset ${field.title}`}
            onClick={() => useEngineeringDraft.getState().reset([field.id])}
          >
            Reset parameter
          </Button>
        )}
        <DraftImpact field={field} index={index} />
      </div>
    </section>
  );
}

function DraftImpact({ field, index }: { field: DraftField; index: EngineeringIndex }) {
  const [open, setOpen] = useState(false);
  return (
    <details className="draft-impact" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary>Linked impact</summary>
      {open && <DraftImpactLinks field={field} index={index} />}
    </details>
  );
}

function DraftImpactLinks({ field, index }: { field: DraftField; index: EngineeringIndex }) {
  const impact = draftImpact(index, field);
  const groups: { title: string; kind: EntityKind; ids: string[] }[] = [
    { title: "Parameters", kind: "parameter", ids: impact.parameters },
    { title: "Components", kind: "component", ids: impact.components },
    { title: "Measurements", kind: "measurement", ids: impact.measurements },
    { title: "Engineering checks", kind: "finding", ids: impact.findings },
  ];
  return (
    <div className="draft-impact-panel">
      <p>Reference links. Updated values require calculation.</p>
      {groups.map(({ title, kind, ids }) => (
        <div key={kind}>
          <strong>
            {title} ({ids.length})
          </strong>
          {ids.length > 0 && (
            <ul>
              {ids.map((id) => (
                <li key={id}>
                  <InspectLink index={index} selection={{ kind, id }} />
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}

export function DraftSection({
  index,
  level,
  section,
  query,
}: {
  index: EngineeringIndex;
  level: EditLevel;
  section: SectionId;
  query: string;
}) {
  const enabled = useEngineeringDraft((state) => state.enabled);
  const policy = useEngineeringDraft((state) => state.policy);
  const values = useEngineeringDraft((state) => state.values);
  const pending = useEngineeringDraft((state) => state.pending);
  const [modifiedOnly, setModifiedOnly] = useState(false);
  const [confirm, setConfirm] = useState(false);
  if (!enabled || !policy) return null;

  const fields = [...policy.fields.values()].filter((field) => field.section === section);
  const sectionIds = new Set(fields.map((field) => field.id));
  const modified = Object.keys(values).filter((id) => sectionIds.has(id));
  const dirty = [
    ...modified,
    ...Object.values(pending)
      .filter((input) => sectionIds.has(input.id))
      .map((input) => input.id),
  ];
  const visible = fields.filter(
    (field) =>
      ranks[field.level] <= ranks[level] &&
      (!modifiedOnly || Object.hasOwn(values, field.id) || dirty.includes(field.id)) &&
      matchesSearch(
        query,
        field.id,
        field.title,
        ...(field.shape ? getDraftParts(field.shape).map((part) => part.title) : []),
      ),
  );
  const issues = draftIssues(policy, values);
  const reset = () => useEngineeringDraft.getState().reset(dirty);
  return (
    <section className="panel draft-editor" aria-label="Engineering draft editor">
      <PanelHeader
        title="Engineering draft inputs"
        meta={`${modified.length} modified in this section`}
      />
      <p className="draft-editor-note">
        Experimental inputs · Geometry and engineering validation require the Python calculation.
      </p>
      <div className="draft-editor-tools">
        <Checkbox
          label="Only modified"
          checked={modifiedOnly}
          onChange={(event) => setModifiedOnly(event.currentTarget.checked)}
        />
        <Button
          disabled={!dirty.length}
          onClick={() => (modified.length > 1 ? setConfirm(true) : reset())}
        >
          Reset section
        </Button>
      </div>
      {visible.length === 0 ? (
        <p className="draft-editor-note muted">
          {fields.length === 0
            ? "This section contains reference values only."
            : "No draft inputs match the current detail level and filters."}
        </p>
      ) : (
        <div className="draft-fields">
          {visible.map((field) => (
            <DraftFieldRow
              key={field.id}
              field={field}
              index={index}
              disabled={canEdit(field, policy, values)}
              appliedIssue={issues.find((issue) => issue.id === field.id)?.message}
              modified={Object.hasOwn(values, field.id)}
            />
          ))}
        </div>
      )}
      <Dialog open={confirm} title="Reset section changes?" onClose={() => setConfirm(false)}>
        <p>Restore the reference values for {modified.length} modified inputs in this section.</p>
        <div className="draft-actions">
          <Button data-initial-focus onClick={() => setConfirm(false)}>
            Cancel
          </Button>
          <Button
            variant="primary"
            onClick={() => {
              reset();
              setConfirm(false);
            }}
          >
            Reset section changes
          </Button>
        </div>
      </Dialog>
    </section>
  );
}
