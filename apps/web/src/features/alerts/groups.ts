import type { Alert } from "@/lib/api/client";
import type { AlertFilters, AlertGroup } from "./queries";

type Kind = Alert["kind"];

/** A price to buy that is a week old has moved over to the updates, so it is in both. */
export const kindsOf: Record<AlertGroup, readonly Kind[]> = {
  action: ["target", "watch", "buy", "source", "server", "health"],
  update: ["price", "graded", "gain", "advice", "buy"],
};

/** What an address asks for. Anything else shows what needs an action. */
export function fromAddress(
  query: Record<string, string | string[] | undefined>,
): Pick<AlertFilters, "group" | "kind"> {
  const group = query.group === "update" ? "update" : "action";
  return { group, kind: kindsOf[group].find((kind) => kind === query.kind) ?? "" };
}

export const toUpdates = (kind: Kind) => `/alerts?group=update&kind=${kind}`;
