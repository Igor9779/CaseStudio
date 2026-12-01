import { Braces, LockKeyhole, X } from "lucide-react";
import { useEffect, useRef } from "react";
import type { ReactNode } from "react";
import type { Condition, GeometryPlan } from "@case-studio/config-schema";
import {
  classificationLabels,
  componentTypes,
  domainLabels,
  kindLabels,
  measurementCategory,
  measurementKind,
  selectionKey,
} from "../../domain/engineering";
import type { EngineeringIndex, ParameterEntry, Selection } from "../../domain/engineering";
import { findingStatus, nameOf, unitLabels } from "../../domain/display";
import { IconButton } from "../ui/controls";
import { Badge } from "../ui/presentation";
import { ExactValue, InspectLink } from "./elements";
import { applies, parameterSupport } from "./ParameterBrowser";

function Facts({ rows }: { rows: [label: string, value: ReactNode][] }) {
  return (
    <dl className="entity-facts">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="entity-section">
      <h4>{title}</h4>
      {children}
    </section>
  );
}

function Links({
  title,
  links,
  index,
  empty,
  compact = false,
}: {
  title: string;
  links: Selection[];
  index: EngineeringIndex;
  empty?: string;
  compact?: boolean;
}) {
  if (!links.length && !empty) return null;
  return (
    <details className="entity-accordion" {...(!compact ? { open: true } : {})}>
      <summary>
        {title}
        <span>{links.length}</span>
      </summary>
      {links.length ? (
        <ul className="entity-links">
          {links.map((link) => (
            <li key={selectionKey(link)}>
              <InspectLink index={index} selection={link} />
              <small>{link.id}</small>
            </li>
          ))}
        </ul>
      ) : (
        <p className="entity-empty">{empty}</p>
      )}
    </details>
  );
}

function Evidence({ ids, index }: { ids: string[]; index: EngineeringIndex }) {
  if (!ids.length) return <p className="entity-empty">No source reference published.</p>;
  return (
    <ul className="source-list">
      {[...new Set(ids)].map((id) => {
        const evidence = index.evidence.get(id);
        const source = index.sources.get(evidence?.sourceId ?? id);
        return (
          <li key={id}>
            <code>{id}</code>
            {evidence?.locator && <p>{evidence.locator}</p>}
            {source && (
              <p>
                {nameOf(source.kind)}
                {source.path && (
                  <>
                    {" "}
                    · <code>{source.path}</code>
                  </>
                )}
              </p>
            )}
            {source && (
              <p className="source-hash" title={source.sha256}>
                SHA-256 {source.sha256}
              </p>
            )}
            {!evidence && !source && <p className="muted">Source details unavailable</p>}
          </li>
        );
      })}
    </ul>
  );
}

function conditionText(condition: Condition): string {
  if ("conditions" in condition) {
    return (
      "(" +
      condition.conditions.map(conditionText).join(condition.op === "all" ? " and " : " or ") +
      ")"
    );
  }
  if ("condition" in condition) return `not ${conditionText(condition.condition)}`;
  if ("parameterId" in condition) {
    if ("values" in condition)
      return `${condition.parameterId} in ${JSON.stringify(condition.values)}`;
    if ("value" in condition)
      return `${condition.parameterId} ${condition.op} ${JSON.stringify(condition.value)}`;
    return `${condition.parameterId} exists`;
  }
  return "Condition unavailable";
}

function sourceLocation(source: ParameterEntry["definition"]) {
  const location = source?.source.location;
  const data = source?.source.dataLocation;
  if (location)
    return `${location.file}:${location.line}${location.symbol ? " · " + location.symbol : ""}`;
  if (data) return `${data.file} ${data.jsonPointer}`;
  return "Unavailable";
}

function ParameterDetails({
  index,
  selection,
  item,
}: {
  index: EngineeringIndex;
  selection: Selection;
  item: ParameterEntry;
}) {
  const { definition, resolved } = item;
  const support = parameterSupport(item);
  const unit = resolved?.unit ?? definition?.unit ?? null;
  const sources = resolved?.sourceRef ? [resolved.sourceRef] : [];
  const directly = index.related(selection, "outgoing", "valueSource");
  const checks = index.related(selection, "incoming", "checkParameter");
  const dependentMeasurements = [
    ...new Map(
      checks
        .flatMap((finding) => index.related(finding, "outgoing", "checkMeasurement"))
        .map((m) => [m.id, m]),
    ).values(),
  ].filter((m) => !directly.some(({ id }) => id === m.id));
  const rules = [
    ["Visibility", definition?.visibleWhen],
    ["Availability", definition?.availableWhen],
    ["Requires", definition?.requires],
  ] as const;
  const limits = definition?.range;
  const resolvedLimits = resolved?.limits;
  const notes = definition?.changeNotes ?? [];
  return (
    <>
      <Section title="Value and access">
        <Facts
          rows={[
            ["Resolved value", <ExactValue value={resolved?.value} unit={unit} />],
            ["Catalog default", <ExactValue value={definition?.defaultValue} unit={unit} />],
            ["Unit", unit ? unitLabels[unit] || nameOf(unit) : "Unknown"],
            ["Data type", definition ? nameOf(definition.dataType) : "Unknown"],
            ["Detail level", definition ? nameOf(definition.level) : "Plan only"],
            [
              "Class",
              definition
                ? classificationLabels[definition.classification]
                : nameOf(resolved?.source ?? "unknown"),
            ],
            ["Value source", resolved ? nameOf(resolved.source) : "Unknown"],
            ["Applicability", applies(item)],
            [
              "Availability",
              resolved?.available === true
                ? "Available"
                : resolved?.available === false
                  ? "Unavailable"
                  : "Unknown",
            ],
            [
              "Math support",
              <Badge tone={support.startsWith("supported") ? "info" : "neutral"}>
                {nameOf(support)}
              </Badge>,
            ],
            [
              "Edit permission",
              <span className="read-only-label">
                <LockKeyhole size={13} aria-hidden="true" />
                Read only
              </span>,
            ],
          ]}
        />
        <p className="inspector-note">
          {definition?.editPolicy === "readOnly"
            ? "The published catalog marks this parameter read only."
            : "Values from the archived plan are read only in this workspace."}
        </p>
        <p
          className="inspector-note"
          lang={!definition?.description.en && definition?.description.ru ? "ru" : "en"}
        >
          {definition?.description.en ??
            definition?.description.ru ??
            "Parameter description unavailable."}
        </p>
      </Section>
      <Links
        title="Dependencies"
        links={index.related(selection, "outgoing", "dependency")}
        index={index}
        empty="No explicit dependency recorded."
      />
      <Links
        title="Dependent parameters"
        links={index.related(selection, "incoming", "dependency")}
        index={index}
      />
      <Links
        title="Affected components"
        links={index.related(selection, "outgoing", "impact")}
        index={index}
      />
      <Links
        title="Source measurements"
        links={directly}
        index={index}
        empty="No direct measurement link published."
      />
      <Section title="Source and provenance">
        <Facts
          rows={[
            [
              "Source reference",
              resolved?.sourceRef ? <code>{resolved.sourceRef}</code> : "Unavailable",
            ],
            ["Definition origin", definition ? nameOf(definition.source.kind) : "Plan only"],
            ["Origin location", <code>{sourceLocation(definition)}</code>],
            [
              "Catalog verification scope",
              definition ? nameOf(definition.verification.scope) : "Unknown",
            ],
            [
              "Catalog evidence (offline / native / physical)",
              definition
                ? `${nameOf(definition.verification.offline)} / ${nameOf(definition.verification.native)} / ${nameOf(definition.verification.physical)}`
                : "Unknown",
            ],
          ]}
        />
        {!!sources.filter((id) => index.sources.has(id) || index.evidence.has(id)).length && (
          <Evidence ids={sources} index={index} />
        )}
      </Section>
      <Section title="Allowed values and limits">
        <Facts
          rows={[
            ["Allowed values", <ExactValue value={definition?.allowedValues} />],
            ["Published minimum", <ExactValue value={limits?.minimum} unit={unit} />],
            ["Published maximum", <ExactValue value={limits?.maximum} unit={unit} />],
            ["Resolved constraints", <ExactValue value={resolvedLimits ?? undefined} />],
          ]}
        />
        {limits && <Evidence ids={[limits.evidenceRef]} index={index} />}
        {rules.map(
          ([name, condition]) =>
            condition && (
              <p className="inspector-note" key={name}>
                <strong>{name}</strong> <code>{conditionText(condition)}</code>
              </p>
            ),
        )}
        {!!notes.length && (
          <ul className="source-list">
            {notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        )}
      </Section>
      <Links title="Measurements from related checks" links={dependentMeasurements} index={index} />
      <Links
        title="Engineering checks"
        links={checks}
        index={index}
        empty="No linked check published."
      />
    </>
  );
}

function MeasurementDetails({
  index,
  selection,
}: {
  index: EngineeringIndex;
  selection: Selection;
}) {
  const row = index.measurements.get(selection.id);
  if (!row) return null;
  const findings = index.measurementFindings(row.id);
  const domain = findings[0]?.domain;
  const kind = measurementKind(
    row,
    findings.some(({ result }) => result.stage === "nativeBRep"),
  );
  return (
    <>
      <Section title="Measurement evidence">
        <Facts
          rows={[
            ["Value", <ExactValue value={row.value} unit={row.unit} />],
            ["Interpretation", kind],
            ["Category", measurementCategory(row, domain && domainLabels[domain])],
            ["Method", nameOf(row.method)],
            ["Source", nameOf(row.source)],
            ["Confidence", nameOf(row.confidence)],
            [
              "Reported error",
              <ExactValue value={row.error ?? undefined} unit={row.unit} absent="Unknown" />,
            ],
          ]}
        />
        {kind === "Lower bound" && (
          <p className="inspector-note">
            Applies to the modeled method and its stated scope. A global spatial minimum remains
            unverified.
          </p>
        )}
        {kind === "Sampled estimate" && (
          <p className="inspector-note">
            Discrete mathematical estimate. Physical measurement remains unavailable.
          </p>
        )}
      </Section>
      <Links
        title="Component"
        links={index.related(selection, "outgoing", "measurementComponent")}
        index={index}
      />
      <Links
        title="Parameters using this value"
        links={index.related(selection, "incoming", "valueSource")}
        index={index}
        empty="No parameter explicitly uses this measurement as its value source."
      />
      <Links
        title="Validation results"
        links={index.related(selection, "incoming", "checkMeasurement")}
        index={index}
      />
      <Links
        title="Geometry references"
        links={index.related(selection, "outgoing", "measurementGeometry")}
        index={index}
      />
      <Section title="Provenance">
        <Evidence ids={row.evidenceRefs} index={index} />
      </Section>
    </>
  );
}

function ComponentDetails({ index, selection }: { index: EngineeringIndex; selection: Selection }) {
  const row = index.components.get(selection.id);
  if (!row) return null;
  const operations = index.operations.get(row.id) ?? [];
  return (
    <>
      <Section title="Component information">
        <Facts
          rows={[
            ["Purpose", nameOf(row.purpose)],
            ["Type", componentTypes[row.kind]],
            ["Material", row.material ?? "Unknown"],
            ["Enabled", row.enabled ? "Yes" : "No"],
            ["Build status", nameOf(row.buildStatus)],
          ]}
        />
        {row.limitations.length > 0 && (
          <ul className="source-list">
            {row.limitations.map((code) => (
              <li key={code}>
                <code>{code}</code>
              </li>
            ))}
          </ul>
        )}
      </Section>
      <Links
        title="Geometry references"
        links={index.related(selection, "outgoing", "componentGeometry")}
        index={index}
      />
      <Links
        title="Measurements"
        links={index.related(selection, "incoming", "measurementComponent")}
        index={index}
        compact
      />
      <Links
        title="Affected by parameters"
        links={index.related(selection, "incoming", "impact")}
        index={index}
        compact
      />
      <Links
        title="Engineering checks"
        links={index.related(selection, "incoming", "checkComponent")}
        index={index}
        compact
      />
      <Links
        title="Component dependencies"
        links={index.related(selection, "outgoing", "componentDependency")}
        index={index}
        compact
      />
      <details className="entity-accordion">
        <summary>
          Declarative CAD operations<span>{operations.length}</span>
        </summary>
        {!operations.length ? (
          <p className="entity-empty">No planned operations for this component.</p>
        ) : (
          <ul className="entity-links">
            {operations.map((op) => (
              <li key={op.id}>
                <span>{nameOf(op.kind)}</span> <Badge>{nameOf(op.status)}</Badge>
                <small>{op.id}</small>
              </li>
            ))}
          </ul>
        )}
      </details>
    </>
  );
}

function FindingDetails({ index, selection }: { index: EngineeringIndex; selection: Selection }) {
  const entry = index.findings.get(selection.id);
  if (!entry) return null;
  const { result, evidence, domain } = entry;
  const status = findingStatus[evidence.status];
  return (
    <>
      <Section title="Validation result">
        <Facts
          rows={[
            ["Result", <Badge tone={status.tone}>{status.label}</Badge>],
            ["Severity", nameOf(result.severity)],
            ["Category", domainLabels[domain]],
            ["Stage", nameOf(result.stage)],
            ["Measured", <ExactValue value={result.measured} unit={result.unit ?? null} />],
            ["Limit", <ExactValue value={result.threshold} unit={result.unit ?? null} />],
            ["Method", nameOf(evidence.method)],
            ["Confidence", nameOf(evidence.confidence)],
            [
              "Critical XYZ",
              evidence.criticalXYZmm ? (
                <span className="digits">{evidence.criticalXYZmm.join(", ")} mm</span>
              ) : (
                "Unavailable"
              ),
            ],
          ]}
        />
        {result.diagnostic?.message && (
          <p className="inspector-note">{result.diagnostic.message}</p>
        )}
        {result.exception && (
          <div className="exception-note">
            <Badge tone="warning">Archived experimental exception</Badge>
            <p>{result.exception.reason}</p>
          </div>
        )}
      </Section>
      <Links
        title="Related parameters"
        links={index.related(selection, "outgoing", "checkParameter")}
        index={index}
      />
      <Links
        title="Components"
        links={index.related(selection, "outgoing", "checkComponent")}
        index={index}
      />
      <Links
        title="Measurements"
        links={index.related(selection, "outgoing", "checkMeasurement")}
        index={index}
      />
      <Links
        title="Geometry references"
        links={index.related(selection, "outgoing", "checkGeometry")}
        index={index}
        compact
      />
      <Section title="Provenance">
        <Evidence ids={evidence.sources} index={index} />
      </Section>
      <Section title="Follow-up tests">
        {evidence.followup.length ? (
          <ul className="source-list">
            {evidence.followup.map((step) => (
              <li key={step}>{step}</li>
            ))}
          </ul>
        ) : (
          <p className="entity-empty">No further test recorded.</p>
        )}
      </Section>
    </>
  );
}

function GeometryDetails({ index, selection }: { index: EngineeringIndex; selection: Selection }) {
  const row: GeometryPlan["geometry"]["objects"][number] | undefined = index.geometry.get(
    selection.id,
  );
  if (!row) return null;
  return (
    <>
      <Section title="Geometry reference">
        <Facts
          rows={[
            ["Shape", nameOf(row.shape.kind)],
            ["Coordinate frame", nameOf(row.frame)],
            ["Quality", nameOf(row.quality)],
            ["Origin", nameOf(row.origin)],
            [
              "Reported error",
              <ExactValue value={row.errorMm ?? undefined} unit="mm" absent="Unknown" />,
            ],
          ]}
        />
        <p className="inspector-note">This entry describes mathematical geometry in the plan.</p>
      </Section>
      <Links
        title="Components"
        links={index.related(selection, "incoming", "componentGeometry")}
        index={index}
      />
      <Links
        title="Measurements"
        links={index.related(selection, "incoming", "measurementGeometry")}
        index={index}
      />
      <Section title="Provenance">
        <Evidence ids={row.evidenceRefs} index={index} />
      </Section>
    </>
  );
}

export function EntityInspector({
  index,
  selection,
  onClose,
}: {
  index: EngineeringIndex;
  selection: Selection;
  onClose: () => void;
}) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    const drawer = ref.current;
    const prior = document.activeElement;
    if (drawer) {
      drawer.scrollTop = 0;
      drawer.focus({ preventScroll: true });
    }
    return () => {
      if (
        drawer?.contains(document.activeElement) &&
        prior instanceof HTMLElement &&
        prior.isConnected
      )
        prior.focus({ preventScroll: true });
    };
  }, [selection.kind, selection.id]);
  const parameter = selection.kind === "parameter" ? index.parameters.get(selection.id) : undefined;
  const unavailable = index.unavailable.get(selectionKey(selection)) ?? [];
  return (
    <aside
      className="inspector entity-inspector"
      ref={ref}
      tabIndex={-1}
      id="workspace-inspector"
      aria-label={`${kindLabels[selection.kind]} Inspector`}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.stopPropagation();
          onClose();
        }
        if (event.key !== "Tab" || !window.matchMedia("(max-width: 860px)").matches) return;
        const controls = [
          ...event.currentTarget.querySelectorAll<HTMLElement>("button, a[href], summary"),
        ].filter((node) => !node.closest("details:not([open])") || node.tagName === "SUMMARY");
        const first = controls[0];
        const last = controls.at(-1);
        if (!first || !last) return;
        if (event.shiftKey && (event.target === first || event.target === event.currentTarget)) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && event.target === last) {
          event.preventDefault();
          first.focus();
        }
      }}
    >
      <div className="inspector-title entity-bar">
        <Braces size={16} aria-hidden="true" />
        <h2>{kindLabels[selection.kind]} Inspector</h2>
        <IconButton label="Close inspector" onClick={onClose}>
          <X size={16} />
        </IconButton>
      </div>
      <div className="entity-heading">
        <h3>{index.label(selection)}</h3>
        <code>{selection.id}</code>
      </div>
      {parameter && <ParameterDetails index={index} item={parameter} selection={selection} />}
      {selection.kind === "measurement" && (
        <MeasurementDetails index={index} selection={selection} />
      )}
      {selection.kind === "component" && <ComponentDetails index={index} selection={selection} />}
      {selection.kind === "finding" && <FindingDetails index={index} selection={selection} />}
      {selection.kind === "geometry" && <GeometryDetails index={index} selection={selection} />}
      {unavailable.length > 0 && (
        <Section title="Unavailable references">
          <ul className="source-list">
            {unavailable.map((row) => {
              const target = index.has(row.to) ? row.from : row.to;
              return (
                <li key={selectionKey(target) + row.kind}>
                  <code>{target.id}</code>
                </li>
              );
            })}
          </ul>
        </Section>
      )}
    </aside>
  );
}
