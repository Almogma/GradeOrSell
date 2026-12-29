# 0045: One design system

Status: accepted, 2026-12-29. Replaces the look of [0041](0041-raw-beside-its-grades.md),
[0042](0042-tiles-in-a-gold-frame.md) and [0044](0044-market-of-a-card.md); what they show stays

## Context

The interface had grown page by page. Gold frames with serif type stood beside plain blue boxes,
three charts had three scales, and controls were as large with a mouse as with a finger. The
owner asked for a complete redesign: the calm, dense look of financial tools, without artificial
luxury, light and dark.

## Decision

- Tokens in `globals.css` name every colour, size and radius. The palette of Tailwind is switched
  off, so another colour cannot slip in.
- `light-dark()` pairs the two themes in one place. A theme only sets `color-scheme`.
- Indigo means "can be pressed or is chosen". Green and red belong to money. RAW, 9 and 10 have
  one colour each, everywhere, checked for contrast and for colour blindness.
- One chart component draws all prices over time. It shows its real scale, because a scale that is
  stretched to the data without ticks makes a small move look large.
- Controls are 36 px with a mouse and 44 px with a finger, by `pointer: coarse` and not by width.
- The card page is one table for RAW, 9 and 10 with one decision beside it. The advice of the
  rules leads, and where they know too little, the comparison with PSA's counts answers.
- No library was added. Dialogs, menus and hints stay on Radix, charts stay our own SVG.
- Hebrew stays a choice in the settings. English is the default.

## Consequences

The API, the calculations and the database did not change. The rules of 0041 and 0044 about what
may be shown stay in force: a gain at a doubtful price is not a gain, an unknown count is not
zero, and sales are marks without a line. A new page is built from `components/ui`, and what is
missing there is added there. [DESIGN_SYSTEM.md](../DESIGN_SYSTEM.md) is the guide.
