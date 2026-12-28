import { useId, type ComponentProps, type ReactNode } from "react";
import { cn } from "@/lib/cn";

// "plaintext" gives each text its own direction, so "500 Years" stays in order in Hebrew.
const control =
  "[unicode-bidi:plaintext] min-h-11 w-full min-w-0 rounded-md border border-control bg-surface px-3 text-base text-ink aria-invalid:border-danger aria-invalid:outline-danger";

type FieldProps = { label: ReactNode; hint?: string; error?: string };

function Field({
  id,
  label,
  hint,
  error,
  children,
}: FieldProps & { id: string; children: ReactNode }) {
  return (
    <div className="grid min-w-0 content-start gap-1.5">
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      {children}
      {error ? (
        <p id={`${id}-note`} className="text-sm text-danger">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-note`} className="text-sm text-muted">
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
      <select {...describe(id, { hint, error })} className={cn(control, className)} {...props} />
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
      <label className="flex min-h-11 items-center gap-3 text-sm font-semibold">
        <input
          type="checkbox"
          aria-describedby={hint ? `${id}-note` : undefined}
          className={cn("size-5 shrink-0 accent-action", className)}
          {...props}
        />
        {label}
      </label>
      {hint && (
        <p id={`${id}-note`} className="ps-8 text-sm text-muted">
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
