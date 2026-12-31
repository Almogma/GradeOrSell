"use client";

import { ExternalLink } from "lucide-react";
import { useFormatter } from "next-intl";
import Link from "next/link";
import type { ReactNode } from "react";
import { useLanguageName } from "@/features/cards/describe";
import { ZoomPicture } from "@/features/cards/zoom";
import type { Printing } from "./queries";

export function usePercent() {
  const format = useFormatter();
  return (fraction: string | number, sign = false) =>
    format.number(Number(fraction), {
      style: "percent",
      maximumFractionDigits: 0,
      ...(sign && { signDisplay: "exceptZero" }),
    });
}

export const evidenceOf = (printing: Printing) => `/market-intelligence/${printing.id}`;

/** The picture and the name, for every list of the page. */
export function PrintingName({
  printing,
  href,
  children,
}: {
  printing: Printing;
  /** Of the page about it. */
  href?: string;
  children?: ReactNode;
}) {
  const language = useLanguageName();
  const { name, number, version, set_name, finish } = printing;
  const details = [
    version,
    set_name,
    language(printing.language),
    finish !== "Normal" && finish,
  ].filter(Boolean);
  return (
    <div className="flex min-w-0 items-center gap-3">
      <ZoomPicture
        size="medium"
        item={{
          card: { ...printing, kind: "card", set_code: "" },
          photo_id: null,
          picture: printing.picture_url
            ? {
                small_url: printing.picture_url,
                large_url: printing.large_picture_url,
                likeness: "same",
                similar_url: "",
              }
            : null,
        }}
      />
      <div className="min-w-0">
        <p className="font-medium wrap-anywhere">
          {href ? (
            <Link href={href} className="hover:text-action hover:underline">
              <bdi>{name}</bdi>
            </Link>
          ) : (
            <bdi>{name}</bdi>
          )}{" "}
          <bdi className="inline-block max-w-full text-sm font-normal text-muted">{number}</bdi>
        </p>
        <p className="text-xs text-muted">
          {details.map((part, index) => (
            <span key={index}>
              {index > 0 && " · "}
              <bdi>{part}</bdi>
            </span>
          ))}
        </p>
        {children}
      </div>
    </div>
  );
}

export function Figure({
  label,
  note,
  children,
}: {
  label: string;
  note?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="min-w-0">
      <dt className="caption">{label}</dt>
      <dd>{children}</dd>
      {note && <dd className="text-xs text-muted">{note}</dd>}
    </div>
  );
}

export function Out({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="inline-flex min-h-control items-center gap-1 text-action hover:underline lg:min-h-7"
    >
      {children}
      <ExternalLink size={12} aria-hidden="true" />
    </a>
  );
}
