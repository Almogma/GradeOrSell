/**
 * Puts the choices of a list in the address. `useSearchParams` follows.
 *
 * The router would ask the server for the same page again, and leave it without a title
 * until the answer comes.
 */
export function replaceAddress(address: string, { toTop }: { toTop: boolean }): void {
  window.history.replaceState(null, "", address);
  if (toTop) window.scrollTo(0, 0);
}

/** The choices as they are now. `useSearchParams` follows a moment later, and a second quick
 * choice would undo the first. */
export function currentChoices(): URLSearchParams {
  return new URLSearchParams(window.location.search);
}
