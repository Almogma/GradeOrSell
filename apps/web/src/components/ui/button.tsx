import Link from "next/link";
import type { ComponentProps } from "react";
import { cn } from "@/lib/cn";

const variants = {
  primary: "bg-action text-on-action hover:bg-action-hover",
  secondary: "border border-control bg-surface text-ink hover:bg-raised",
  quiet: "text-muted hover:bg-raised hover:text-ink",
  danger: "border border-danger bg-surface text-danger hover:bg-raised",
};

const base =
  "inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-4 text-sm font-semibold transition-colors";

/** A link that looks like a button. It stays a link, because it leads somewhere. */
export function ButtonLink({
  variant = "primary",
  className,
  ...props
}: ComponentProps<typeof Link> & { variant?: keyof typeof variants }) {
  return <Link className={cn(base, variants[variant], className)} {...props} />;
}

type ButtonProps = ComponentProps<"button"> & {
  variant?: keyof typeof variants;
  /** Shows as busy and ignores clicks, but keeps keyboard focus. */
  busy?: boolean;
};

export function Button({
  variant = "primary",
  busy = false,
  type = "button",
  className,
  onClick,
  ...props
}: ButtonProps) {
  return (
    <button
      type={busy ? "button" : type}
      aria-disabled={busy || undefined}
      onClick={busy ? (event) => event.preventDefault() : onClick}
      className={cn(
        base,
        "disabled:opacity-50 aria-disabled:cursor-progress aria-disabled:opacity-60",
        variants[variant],
        className,
      )}
      {...props}
    />
  );
}
