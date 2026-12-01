import type { ReactNode } from "react";
import { LockKeyhole } from "lucide-react";
import type { ParameterDefinition, PlanMeasurement, PlanValue } from "@case-studio/config-schema";
import { labelFor, nameOf, numeric, unitLabels } from "../../domain/display";
import { NumberInput } from "./controls";
import { Badge } from "./presentation";

export function MeasurementRow({
  measurement,
  digits = 2,
  name,
}: {
  measurement: PlanMeasurement;
  digits?: number;
  name?: ReactNode;
}) {
  const unit = unitLabels[measurement.unit];
  return (
    <tr>
      <th scope="row">{name ?? labelFor(measurement.id)}</th>
      <td title={String(measurement.value)}>
        <span className="digits">{numeric(measurement.value, digits)}</span>
        {unit && <span className="measure-unit"> {unit}</span>}
      </td>
    </tr>
  );
}

export function ParameterRow({
  definition,
  resolved,
  name,
}: {
  definition: ParameterDefinition;
  resolved?: PlanValue;
  name?: ReactNode;
}) {
  const label = definition.title.en ?? nameOf(definition.id.split(".").slice(1).join("."));
  const value = resolved?.value;
  const unit = resolved?.unit ?? definition.unit;
  return (
    <tr>
      <th scope="row">
        <span>{name ?? label}</span>
        <small className="parameter-id">{definition.id}</small>
      </th>
      <td>
        {typeof value === "number" ? (
          <NumberInput label={label} value={value} unit={unit ? unitLabels[unit] : ""} readOnly />
        ) : (
          <span>
            {typeof value === "boolean"
              ? value
                ? "On"
                : "Off"
              : typeof value === "string"
                ? value
                : "Unavailable"}
          </span>
        )}
      </td>
      <td>
        <span className="read-only-label">
          <LockKeyhole size={13} aria-hidden="true" />
          Read only
        </span>
        {resolved?.support === "planned" && <Badge>Planned</Badge>}
        {resolved?.applicable === false && <Badge>Not applicable</Badge>}
      </td>
    </tr>
  );
}
