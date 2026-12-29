import { useId, type ComponentProps, type ReactNode } from "react";
import { cn } from "@/lib/cn";

// "plaintext" gives each text its own direction, so "500 Years" stays in order in Hebrew.
const control =
  "[unicode-bidi:plaintext] min-h-control w-full min-w-0 rounded-md border border-control bg-surface px-2.5 text-sm text-ink transition-colors placeholder:text-muted hover:border-ink/50 aria-invalid:border-danger aria-invalid:outline-danger";

type FieldProps = { label: ReactNode; hint?: string; error?: string };

function Field({
  id,
  label,
  hint,
  error,
  children,
}: FieldProps & { id: string; children: ReactNode }) {
  return (
    <div className="grid min-w-0 content-start gap-1">
      <label htmlFor={id} className="text-xs font-medium">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${id}-note`} className="text-xs text-danger">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-note`} className="text-xs text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  );
}

function describe(id: string, { hint, error }: Omit<FieldProps, "label">) {
  return {
    id,
    "aria-invalid": error ? true : undefined,
    "aria-describedby": hint || error ? `${id}-note` : undefined,
  };
}

export function TextField({
  label,
  hint,
  error,
  className,
  ...props
}: FieldProps & ComponentProps<"input">) {
  const id = useId();
  return (
    <Field id={id} label={label} hint={hint} error={error}>
      <input {...describe(id, { hint, error })} className={cn(control, className)} {...props} />
    </Field>
  );
}

export function TextAreaField({
  label,
  hint,
  error,
  className,
  ...props
}: FieldProps & ComponentProps<"textarea">) {
  const id = useId();
  return (
    <Field id={id} label={label} hint={hint} error={error}>
      <textarea
        {...describe(id, { hint, error })}
        className={cn(control, "min-h-24 py-2", className)}
        {...props}
      />
    </Field>
  );
}

export function SelectField({
  label,
  hint,
  error,
  className,
  ...props
}: FieldProps & ComponentProps<"select">) {
  const id = useId();
  return (
    <Field id={id} label={label} hint={hint} error={error}>
      <select
        {...describe(id, { hint, error })}
        className={cn(control, "select-arrow", className)}
        {...props}
      />
    </Field>
  );
}

export function CheckField({
  label,
  hint,
  className,
  ...props
}: FieldProps & ComponentProps<"input">) {
  const id = useId();
  return (
    <div className="grid gap-0.5">
      <label className="flex min-h-control items-center gap-2.5 text-sm font-medium">
        <input
          type="checkbox"
          aria-describedby={hint ? `${id}-note` : undefined}
          className={cn("size-4 shrink-0 accent-action", className)}
          {...props}
        />
        {label}
      </label>
      {hint && (
        <p id={`${id}-note`} className="ps-6.5 text-xs text-muted">
          {hint}
        </p>
      )}
    </div>
  );
}

type Suggestion = string | { value: string; label: string };

/** A text field that suggests values but accepts any. */
export function SuggestField({
  suggestions,
  ...props
}: ComponentProps<typeof TextField> & { suggestions: readonly Suggestion[] }) {
  const listId = useId();
  return (
    <>
      <TextField list={listId} {...props} />
      <datalist id={listId}>
        {suggestions.map((suggestion) => {
          const { value, label } =
            typeof suggestion === "string" ? { value: suggestion, label: undefined } : suggestion;
          return <option key={value} value={value} label={label} />;
        })}
      </datalist>
    </>
  );
}
