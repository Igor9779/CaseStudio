import {
  CircleAlert,
  CircleCheck,
  CircleDashed,
  Info,
  LoaderCircle,
  TriangleAlert,
} from "lucide-react";
import type { ReactNode } from "react";

export type Tone = "success" | "warning" | "danger" | "info" | "neutral";

const toneIcons = {
  success: CircleCheck,
  warning: TriangleAlert,
  danger: CircleAlert,
  info: Info,
  neutral: CircleDashed,
};

export function Badge({ tone = "neutral", children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`badge tone-${tone}`}>{children}</span>;
}
export function StatusIndicator({ tone, children }: { tone: Tone; children: ReactNode }) {
  const Icon = toneIcons[tone];
  return (
    <span className={`status-label tone-${tone}`}>
      <Icon aria-hidden="true" size={15} />
      {children}
    </span>
  );
}
export function SectionHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="section-header">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {actions && <div className="section-actions">{actions}</div>}
    </div>
  );
}
export function Separator() {
  return <hr className="separator" />;
}
export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="content-state panel">
      <CircleDashed size={23} aria-hidden="true" />
      <h2>{title}</h2>
      {children && <div>{children}</div>}
    </div>
  );
}
export function LoadingState({ title }: { title: string }) {
  return (
    <div className="content-state panel" role="status">
      <LoaderCircle className="spinner" size={23} aria-hidden="true" />
      <span>{title}</span>
    </div>
  );
}
export function ErrorState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="content-state panel error-state" role="alert">
      <CircleAlert size={23} aria-hidden="true" />
      <h2>{title}</h2>
      {children && <div>{children}</div>}
    </div>
  );
}
