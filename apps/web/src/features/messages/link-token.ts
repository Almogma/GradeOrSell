import { useSyncExternalStore } from "react";

const never = () => () => {};

/** The secret after the "#" of a link from an email. Null on the server, which never gets it. */
export function useLinkToken(): string | null {
  return useSyncExternalStore(
    never,
    () => window.location.hash.slice(1),
    () => null,
  );
}
