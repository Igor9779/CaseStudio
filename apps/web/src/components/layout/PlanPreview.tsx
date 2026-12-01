import type {
  GeometryPlan,
  PlanArc,
  PlanBezier,
  PlanContour,
  PlanLine,
  Point2,
} from "@case-studio/config-schema";
import { Grid2X2, Ruler } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useAppSettings } from "../../stores/settings";
import { nameOf, numeric } from "../../domain/display";
import { Checkbox, Select } from "../ui/controls";

type Piece = PlanArc | PlanBezier | PlanLine;

function start(piece: Piece): Point2 {
  if (piece.kind === "arc") {
    return {
      x: piece.center.x + piece.radiusMm * Math.cos(piece.startRad),
      y: piece.center.y + piece.radiusMm * Math.sin(piece.startRad),
    };
  }
  return piece.kind === "line" ? piece.start : piece.controlPoints[0];
}

function path(ctx: CanvasRenderingContext2D, contour: PlanContour) {
  const first = start(contour.segments[0]);
  ctx.beginPath();
  ctx.moveTo(first.x, first.y);
  for (const piece of contour.segments) {
    if (piece.kind === "line") ctx.lineTo(piece.end.x, piece.end.y);
    if (piece.kind === "arc") {
      ctx.arc(
        piece.center.x,
        piece.center.y,
        piece.radiusMm,
        piece.startRad,
        piece.startRad + piece.sweepRad,
        piece.sweepRad < 0,
      );
    }
    if (piece.kind === "cubicBezier") {
      const [, a, b, c] = piece.controlPoints;
      ctx.bezierCurveTo(a.x, a.y, b.x, b.y, c.x, c.y);
    }
  }
  if (contour.closed) ctx.closePath();
}

function paint(
  canvas: HTMLCanvasElement,
  plan: GeometryPlan,
  showMagSafe: boolean,
  showCamera: boolean,
  cameraContourRef: string | undefined,
) {
  const { width, height } = canvas.getBoundingClientRect();
  const density = Math.min(window.devicePixelRatio || 1, 3);
  if (!width || !height) return;
  canvas.width = Math.round(width * density);
  canvas.height = Math.round(height * density);
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const css = getComputedStyle(canvas);
  const color = (name: string) => css.getPropertyValue(`--drawing-${name}`).trim();
  const lookup = new Map(plan.geometry.objects.map(({ id, shape }) => [id, shape]));
  const body = plan.geometry.body;
  if (!body) return;
  const bounds = lookup.get(body.boundsRef);
  const outline = lookup.get(body.phoneOutlineRef);
  const outward = lookup.get(body.outerRef);
  if (bounds?.kind !== "bounds" || outline?.kind !== "contour" || outward?.kind !== "normalOffset")
    return;
  const { minimum, maximum } = bounds;
  const bodyWidth = maximum.x - minimum.x;
  const bodyHeight = maximum.y - minimum.y;
  const scale = Math.min((height - 80) / bodyHeight, (width - 76) / bodyWidth);
  if (scale <= 0) return;
  const ox = (width - bodyWidth * scale) / 2 - minimum.x * scale;
  const oy = (height - bodyHeight * scale) / 2 - minimum.y * scale + 7;
  ctx.setTransform(density, 0, 0, density, 0, 0);

  ctx.strokeStyle = color("grid");
  ctx.lineWidth = 1;
  ctx.beginPath();
  const period = 20;
  for (let x = Math.round(width / 2) % period; x < width; x += period) {
    ctx.moveTo(x + 0.5, 0);
    ctx.lineTo(x + 0.5, height);
  }
  for (let y = Math.round(height / 2) % period; y < height; y += period) {
    ctx.moveTo(0, y + 0.5);
    ctx.lineTo(width, y + 0.5);
  }
  ctx.stroke();

  ctx.save();
  ctx.translate(ox, oy);
  ctx.scale(scale, scale);
  path(ctx, outline);
  ctx.strokeStyle = color("outline");
  ctx.lineWidth = 2 * outward.distanceMm + 1.6 / scale;
  ctx.stroke();
  ctx.fillStyle = color("body");
  ctx.fill();
  ctx.strokeStyle = color("body");
  ctx.lineWidth = 2 * outward.distanceMm;
  ctx.stroke();
  ctx.strokeStyle = color("profile");
  ctx.setLineDash([4 / scale, 3 / scale]);
  ctx.lineWidth = 1 / scale;
  ctx.stroke();
  ctx.setLineDash([]);

  const camera = cameraContourRef && lookup.get(cameraContourRef);
  if (showCamera && camera && camera.kind === "contour") {
    path(ctx, camera);
    ctx.fillStyle = color("aperture");
    ctx.fill();
    ctx.strokeStyle = color("outline");
    ctx.lineWidth = 1.25 / scale;
    ctx.stroke();
  }

  if (showMagSafe && plan.geometry.magSafe) {
    for (const id of [...plan.geometry.magSafe.ringRefs, ...plan.geometry.magSafe.alignmentRefs]) {
      const ring = lookup.get(id);
      if (ring?.kind !== "contour") continue;
      path(ctx, ring);
      ctx.strokeStyle = color("magnet");
      ctx.lineWidth = 1 / scale;
      ctx.setLineDash([3 / scale, 2 / scale]);
      ctx.stroke();
    }
  }
  ctx.restore();

  const left = ox + minimum.x * scale;
  const right = ox + maximum.x * scale;
  const top = oy + minimum.y * scale;
  const bottom = oy + maximum.y * scale;
  const x = right + 19;
  const y = top - 19;
  ctx.strokeStyle = color("dimension");
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(left, y - 5);
  ctx.lineTo(left, top - 4);
  ctx.moveTo(right, y - 5);
  ctx.lineTo(right, top - 4);
  ctx.moveTo(left, y);
  ctx.lineTo(right, y);
  ctx.moveTo(x + 6, top);
  ctx.lineTo(right + 4, top);
  ctx.moveTo(x + 6, bottom);
  ctx.lineTo(right + 4, bottom);
  ctx.moveTo(x, top);
  ctx.lineTo(x, bottom);
  ctx.stroke();
  ctx.fillStyle = color("label");
  ctx.textAlign = "center";
  ctx.font = "11px ui-monospace, SFMono-Regular, monospace";
  ctx.fillText(`${numeric(bodyWidth)} mm`, (left + right) / 2, y - 6);
  ctx.save();
  ctx.translate(x + 13, (top + bottom) / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText(`${numeric(bodyHeight)} mm`, 0, 0);
  ctx.restore();

  const leader = (
    label: string,
    fromX: number,
    fromY: number,
    toX: number,
    align: CanvasTextAlign,
  ) => {
    ctx.strokeStyle = color("dimension");
    ctx.beginPath();
    ctx.moveTo(fromX, fromY);
    ctx.lineTo(toX, fromY);
    ctx.stroke();
    ctx.textAlign = align;
    ctx.fillText(label, toX + (align === "right" ? -7 : 7), fromY + 4);
  };
  if (width >= 495) {
    const cameraPiece = camera && camera.kind === "contour" ? camera.segments[0] : undefined;
    if (showCamera && cameraPiece) {
      const anchor = start(cameraPiece);
      leader("Camera contour", ox + anchor.x * scale, oy + anchor.y * scale, left - 31, "right");
    }
    if (showMagSafe && plan.geometry.magSafe) {
      const center = plan.geometry.magSafe.center;
      const ring = lookup.get(plan.geometry.magSafe.ringRefs[0] ?? "");
      const firstArc = ring?.kind === "contour" ? ring.segments[0] : undefined;
      if (firstArc?.kind === "arc") {
        leader(
          "MagSafe ring",
          ox + (center.x - firstArc.radiusMm) * scale,
          oy + center.y * scale,
          left - 31,
          "right",
        );
      }
    }
  }
}

export function PlanPreview({
  plan,
  variant = "case",
}: {
  plan: GeometryPlan;
  variant?: "case" | "camera" | "magsafe";
}) {
  const [sectionId, selectSection] = useState("");
  const camera = plan.geometry.camera;
  const cameraSections =
    variant === "camera"
      ? (camera?.sectionRefs ?? []).flatMap((id) => {
          const section = plan.geometry.objects.find((item) => item.id === id)?.shape;
          return section?.kind === "section" ? [{ id, ref: section.contourRef }] : [];
        })
      : [];
  const selected = cameraSections.find((entry) => entry.id === sectionId);
  const contourRef = selected?.ref ?? camera?.apertureRef;

  const canvas = useRef<HTMLCanvasElement>(null);
  const [showMagSafe, setShowMagSafe] = useState(true);
  const theme = useAppSettings((state) => state.theme);
  useEffect(() => {
    const node = canvas.current;
    if (!node) return;
    // Paint after the document theme effect has updated the CSS variables.
    const redraw = () => {
      frame = requestAnimationFrame(() =>
        paint(
          node,
          plan,
          variant === "magsafe" || (variant === "case" && showMagSafe),
          variant !== "magsafe",
          contourRef,
        ),
      );
    };
    let frame = 0;
    const observer = new ResizeObserver(() => {
      cancelAnimationFrame(frame);
      redraw();
    });
    const appearance = window.matchMedia("(prefers-color-scheme: dark)");
    appearance.addEventListener("change", redraw);
    observer.observe(node);
    redraw();
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
      appearance.removeEventListener("change", redraw);
    };
  }, [contourRef, plan, showMagSafe, theme, variant]);

  return (
    <section className="panel preview-panel" aria-labelledby="rear-plan-title">
      <div className="panel-toolbar">
        <div className="panel-title">
          <Grid2X2 size={16} aria-hidden="true" />
          <h2 id="rear-plan-title">
            {variant === "camera"
              ? "Camera aperture"
              : variant === "magsafe"
                ? "MagSafe pockets"
                : "Rear plan"}
          </h2>
        </div>
        <span className="toolbar-meta">
          <Ruler size={15} aria-hidden="true" /> XY view <span className="toolbar-divider" /> mm
        </span>
      </div>
      <div className="plan-stage">
        <canvas
          ref={canvas}
          role="img"
          data-plan-sha={plan.identity.resultSha256}
          aria-label={
            variant === "magsafe"
              ? "Rear XY outline and MagSafe pocket locations."
              : variant === "camera"
                ? "Rear XY outline and camera aperture."
                : "Rear XY outline of the iPhone 16 case, camera opening and magnetic pocket locations."
          }
        />
        <div className="axis-marker" aria-hidden="true">
          <span className="axis-x">X</span>
          <span className="axis-y">Y</span>
        </div>
      </div>
      <div className="preview-footer">
        <span className="legend">
          <i aria-hidden="true" /> Case outline <i className="legend-profile" aria-hidden="true" />{" "}
          Device profile
        </span>
        {cameraSections.length > 0 && (
          <Select
            aria-label="Camera section"
            value={selected?.id ?? ""}
            onChange={(event) => selectSection(event.currentTarget.value)}
          >
            <option value="">Free aperture</option>
            {cameraSections.map((section) => (
              <option key={section.id} value={section.id}>
                {nameOf(section.id.split(".").at(-1) ?? section.id)}
              </option>
            ))}
          </Select>
        )}
        {variant === "case" && plan.geometry.magSafe && (
          <Checkbox
            label="Show MagSafe"
            checked={showMagSafe}
            onChange={(event) => setShowMagSafe(event.currentTarget.checked)}
          />
        )}
      </div>
    </section>
  );
}
