import { ChevronDown, X } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import type {
  ButtonHTMLAttributes,
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
} from "react";

export function Button({
  className = "",
  variant = "secondary",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "secondary" | "primary" | "quiet" }) {
  return <button type="button" className={`button button-${variant} ${className}`} {...props} />;
}

export function IconButton({
  label,
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { label: string; children: ReactNode }) {
  return (
    <Button variant="quiet" className="icon-button" aria-label={label} title={label} {...props}>
      {children}
    </Button>
  );
}

export function Select({
  children,
  className = "",
  ...props
}: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <span className={`select-shell ${className}`}>
      <select className="field" {...props}>
        {children}
      </select>
      <ChevronDown size={14} aria-hidden="true" />
    </span>
  );
}

export function Checkbox({
  label,
  ...props
}: Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & { label: string }) {
  return (
    <label className="checkbox">
      <input type="checkbox" {...props} />
      <span>{label}</span>
    </label>
  );
}

export function SegmentedControl<Value extends string>({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: readonly { value: Value; label: string }[];
  value: Value;
  onChange: (next: Value) => void;
}) {
  const name = useId();
  return (
    <fieldset className="segmented" aria-label={label}>
      {options.map((option) => (
        <label key={option.value}>
          <input
            type="radio"
            name={name}
            value={option.value}
            checked={option.value === value}
            onChange={() => onChange(option.value)}
          />
          <span>{option.label}</span>
        </label>
      ))}
    </fieldset>
  );
}

export function NumberInput({
  label,
  value,
  unit,
  precision = 2,
  readOnly = false,
  disabled = false,
  error,
  onChange,
}: {
  label: string;
  value: number | null;
  unit?: string;
  precision?: number;
  readOnly?: boolean;
  disabled?: boolean;
  error?: string;
  onChange?: (value: number | null) => void;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const id = useId();
  const displayed = value === null ? "" : value.toFixed(precision);
  return (
    <span className="numeric-wrap">
      <span className="numeric-field">
        <input
          aria-label={label}
          className="field"
          type="number"
          step="any"
          readOnly={readOnly}
          disabled={disabled}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? id : undefined}
          value={draft ?? displayed}
          onFocus={() => {
            if (!readOnly) setDraft(value === null ? "" : String(value));
          }}
          onChange={(event) => {
            setDraft(event.currentTarget.value);
          }}
          onBlur={(event) => {
            if (!readOnly && draft !== null) {
              const input = event.currentTarget;
              if (!input.validity.badInput) {
                const next = input.value === "" ? null : input.valueAsNumber;
                if (next === null || Number.isFinite(next)) onChange?.(next);
              }
            }
            setDraft(null);
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter") event.currentTarget.blur();
          }}
        />
        {unit && <span className="numeric-unit">{unit}</span>}
      </span>
      {error && (
        <span id={id} className="field-error">
          {error}
        </span>
      )}
    </span>
  );
}

export function Tabs<Value extends string>({
  label,
  options,
  value,
  onChange,
  children,
}: {
  label: string;
  options: readonly { value: Value; label: string }[];
  value: Value;
  onChange: (value: Value) => void;
  children: ReactNode;
}) {
  const base = useId();
  const tabs = useRef(new Map<Value, HTMLButtonElement>());
  return (
    <>
      <div className="tab-list" role="tablist" aria-label={label}>
        {options.map((option, index) => (
          <button
            key={option.value}
            type="button"
            role="tab"
            id={`${base}-${option.value}`}
            aria-controls={`${base}-panel`}
            aria-selected={option.value === value}
            tabIndex={option.value === value ? 0 : -1}
            ref={(node) => {
              if (node) tabs.current.set(option.value, node);
              else tabs.current.delete(option.value);
            }}
            onClick={() => onChange(option.value)}
            onKeyDown={(event) => {
              const last = options.length - 1;
              const destinations: Record<string, number> = {
                ArrowLeft: index === 0 ? last : index - 1,
                ArrowRight: index === last ? 0 : index + 1,
                Home: 0,
                End: last,
              };
              const destination = destinations[event.key];
              const target = destination === undefined ? undefined : options[destination];
              if (target) {
                event.preventDefault();
                onChange(target.value);
                tabs.current.get(target.value)?.focus();
              }
            }}
          >
            {option.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`${base}-panel`} aria-labelledby={`${base}-${value}`}>
        {children}
      </div>
    </>
  );
}

export function Dialog({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const node = dialog.current;
    if (!open || !node) return;
    const previous = document.activeElement;
    node.showModal();
    (
      node.querySelector<HTMLElement>("[data-initial-focus]") ?? node.querySelector("button")
    )?.focus();
    return () => {
      if (node.open) node.close();
      if (previous instanceof HTMLElement && previous.isConnected) previous.focus();
    };
  }, [open]);
  return (
    <dialog
      className="dialog"
      ref={dialog}
      aria-labelledby={id}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
    >
      <div className="dialog-title">
        <h2 id={id}>{title}</h2>
        <IconButton label="Close dialog" onClick={onClose}>
          <X size={17} />
        </IconButton>
      </div>
      <div className="dialog-content">{children}</div>
    </dialog>
  );
}
