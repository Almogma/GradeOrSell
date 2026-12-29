import Link from "next/link";
import type { ComponentProps } from "react";
import { cn } from "@/lib/cn";

const variants = {
  primary: "bg-fill text-white hover:bg-fill-hover",
  secondary: "border border-control/70 bg-surface text-ink hover:border-control hover:bg-raised",
  quiet: "text-muted hover:bg-raised hover:text-ink",
  danger: "border border-danger/70 bg-surface text-danger hover:bg-danger-soft",
};

const sizes = {
  medium: "min-h-control px-3.5",
  /** Only an icon. It needs an `aria-label`. */
  icon: "size-control px-0",
};

const base =
  "inline-flex shrink-0 items-center justify-center gap-1.5 rounded-md text-sm font-medium whitespace-nowrap transition-colors";

type Look = { variant?: keyof typeof variants; size?: keyof typeof sizes };

/** A link that looks like a button. It stays a link, because it leads somewhere. */
export function ButtonLink({
  variant = "primary",
  size = "medium",
  className,
  ...props
}: ComponentProps<typeof Link> & Look) {
  return <Link className={cn(base, sizes[size], variants[variant], className)} {...props} />;
}

type ButtonProps = ComponentProps<"button"> &
  Look & {
    /** Shows as busy and ignores clicks, but keeps keyboard focus. */
    busy?: boolean;
  };

export function Button({
  variant = "primary",
  size = "medium",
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
        sizes[size],
        variants[variant],
        className,
      )}
      {...props}
    />
  );
}
