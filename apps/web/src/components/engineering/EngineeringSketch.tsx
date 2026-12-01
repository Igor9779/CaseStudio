import type { GeometryPlan } from "@case-studio/config-schema";
import { useId } from "react";
import { nameOf, numeric } from "../../domain/display";
import { PanelHeader } from "./elements";

type Sketch = "screen" | "openings" | "materials";

function chart(min: number, max: number) {
  return (value: number) => 132 + ((value - min) / Math.max(max - min, 0.01)) * 220;
}

export function EngineeringSketch({ plan, kind }: { plan: GeometryPlan; kind: Sketch }) {
  const id = useId();
  if (kind === "screen") {
    const front = plan.measurements.find((row) => row.id === "body.wallTopZ");
    const rim = plan.measurements.find((row) => row.id === "body.rimTopZ");
    const phone = plan.measurements.find((row) => row.id === "phone.thickness");
    if (!front || !rim || !phone) return null;
    const marks = [
      { label: "Phone thickness", value: phone.value },
      { label: "Wall top", value: front.value },
      { label: "Rim top", value: rim.value },
    ];
    const scale = chart(
      Math.min(...marks.map((row) => row.value)),
      Math.max(...marks.map((row) => row.value)),
    );
    return (
      <section className="panel engineering-sketch">
        <PanelHeader title="Front protection levels" meta="Z in mm" />
        <svg viewBox="0 0 410 112" role="img" aria-labelledby={id}>
          <title id={id}>
            Contract measurements for front protection, shown as a Z-level diagram.
          </title>
          {marks.map(({ label, value }, i) => (
            <g key={label}>
              <text x={8} y={26 + i * 35}>
                {label}
              </text>
              <line x1={128} x2={365} y1={22 + i * 35} y2={22 + i * 35} className="sketch-guide" />
              <circle cx={scale(value)} cy={22 + i * 35} r={4} className="sketch-marker" />
              <text x={402} y={26 + i * 35} textAnchor="end" className="sketch-numeric">
                {numeric(value)}
              </text>
            </g>
          ))}
        </svg>
      </section>
    );
  }
  if (kind === "openings") {
    const zones = plan.geometry.body?.openings ?? [];
    const width = plan.measurements.find((row) => row.id === "body.width");
    const height = plan.measurements.find((row) => row.id === "body.height");
    if (!zones.length || !width || !height) return null;
    const limit = Math.max(width.value, height.value, ...zones.map((row) => row.endMm));
    const scale = chart(Math.min(0, ...zones.map((row) => row.startMm)), limit);
    return (
      <section className="panel engineering-sketch">
        <PanelHeader title="Access windows" meta="Common linear scale · mm" />
        <svg viewBox={`0 0 410 ${zones.length * 41 + 8}`} role="img" aria-labelledby={id}>
          <title id={id}>Linear projection of access windows along their respective sides.</title>
          {zones.map((row, i) => (
            <g key={row.id}>
              <text x={8} y={25 + 41 * i}>
                {nameOf(row.side)} · {row.side === "bottom" ? "X" : "Y"}
              </text>
              <line
                x1={scale(0)}
                x2={scale(row.side === "bottom" ? width.value : height.value)}
                y1={21 + 41 * i}
                y2={21 + 41 * i}
                className="sketch-guide"
              />
              <line
                x1={scale(row.startMm)}
                x2={scale(row.endMm)}
                y1={21 + 41 * i}
                y2={21 + 41 * i}
                className="sketch-window"
              />
              <line
                x1={scale(row.lowMm)}
                x2={scale(row.highMm)}
                y1={21 + 41 * i}
                y2={21 + 41 * i}
                className="sketch-window-core"
              />
              <text x={405} y={25 + 41 * i} textAnchor="end" className="sketch-numeric">
                {numeric(row.startMm, 1)}–{numeric(row.endMm, 1)}
              </text>
            </g>
          ))}
        </svg>
      </section>
    );
  }
  const layers = plan.geometry.materials.flatMap((row) =>
    row.enabled && row.innerZMm !== null && row.outerZMm !== null
      ? [{ component: row.componentRef, inner: row.innerZMm, outer: row.outerZMm }]
      : [],
  );
  if (!layers.length) return null;
  const boundaries = layers.flatMap((row) => [row.inner, row.outer]);
  const scale = chart(Math.min(...boundaries), Math.max(...boundaries));
  return (
    <section className="panel engineering-sketch">
      <PanelHeader title="Rear material stack" meta="Thickness intervals · Z in mm" />
      <svg viewBox={`0 0 410 ${layers.length * 33 + 8}`} role="img" aria-labelledby={id}>
        <title id={id}>
          Layer intervals using the inner and outer Z positions from GeometryPlan.
        </title>
        {layers.map((row, i) => (
          <g key={row.component}>
            <text x={8} y={23 + 33 * i}>
              {nameOf(row.component)}
            </text>
            <line x1={132} x2={352} y1={19 + 33 * i} y2={19 + 33 * i} className="sketch-guide" />
            <line
              x1={scale(row.outer)}
              x2={scale(row.inner)}
              y1={19 + 33 * i}
              y2={19 + 33 * i}
              className="sketch-window"
            />
            <text x={407} y={23 + 33 * i} textAnchor="end" className="sketch-numeric">
              {numeric(row.outer)}…{numeric(row.inner)}
            </text>
          </g>
        ))}
      </svg>
    </section>
  );
}
