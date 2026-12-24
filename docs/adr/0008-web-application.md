# 0008: Next.js on the same origin, with a generated API client

Status: accepted, 2026-12-24

## Decision

- The API's OpenAPI document is committed, and the TypeScript client types are
  generated from it. CI fails if either is out of date.
- Next.js renders the shell and checks the session on the server. Interactive data
  uses TanStack Query in the browser. Business rules stay in the API.
- Components follow the shadcn/ui approach: source we own, over accessible
  primitives.
- The language is a preference, not part of the URL, because the application is
  private and is not indexed.
- Fonts are bundled, so pages make no third-party requests.

## Consequences

- A breaking API change fails the web build instead of the user's page.
- Public marketing pages, if added, will want languages in the URL.
