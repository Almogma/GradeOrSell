# The web application

- Build from `src/components/ui` and the tokens. [DESIGN_SYSTEM.md](../../docs/DESIGN_SYSTEM.md) has the
  rules for new interface work.
- Calculations are in `.ts` files with a test beside them. Components only show the result.
- Text goes into both `src/messages/en.json` and `src/messages/he.json`. Hebrew runs right to left, so look at
  a new page in both languages, at 390 and 1440 px.
- A new page goes into `e2e/pages.ts` and `src/features/shell/places.ts`, a new list into
  `e2e/lists.spec.ts`.
- What failed to load is shown with `LoadError`, below the title of the page.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->

<!-- BEGIN:nextjs-agent-upgrade -->

## Next.js upgrade reminders

Upgrade reminders emitted by this project's installed Next.js CLI during `next dev` or `next build` are part of the `experimental.agentUpgrade` workflow. Follow these reminders' instructions while respecting user instructions declining upgrades.

<!-- END:nextjs-agent-upgrade -->
