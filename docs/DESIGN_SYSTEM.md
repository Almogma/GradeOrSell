# Design system

How the web application looks and behaves, and where each rule lives in the code. The reasons
for it are in [ADR 0045](adr/0045-one-design-system.md).

## Principles

1. **The answer first.** What it is worth, what grading would bring, how sure that is.
2. **Truth over looks.** An estimate is never shown as a sale, an unknown is never a zero, and a
   gain that rests on a doubtful price is not coloured as a gain.
3. **One of each.** One button, one table style, one chart. A new need becomes a variant of an
   existing component.
4. **Quiet surfaces.** Colour is for what can be pressed and for money. Hierarchy comes from
   size, weight and lines, not from shadows, gradients or frames.

## Tokens

All are in `apps/web/src/app/globals.css`. The palette of Tailwind is switched off, so a colour
that is not named there does not exist.

| Token                                  | Use                                                                  |
| -------------------------------------- | -------------------------------------------------------------------- |
| `page`, `surface`, `raised`            | Background, panel, and what lies on a panel                          |
| `line`, `control`                      | Lines that divide, and borders of controls (3:1 against the surface) |
| `ink`, `muted`                         | Text, and labels or notes (at least 4.5:1)                           |
| `action`, `action-soft`, `fill`        | What can be pressed or is chosen, and the primary button             |
| `good`, `danger`, `warn` with `-soft`  | Gain, loss and doubt, always with a sign, an icon or a word          |
| `grade-raw`, `grade-nine`, `grade-ten` | RAW, 9 and 10: the same colour in every chart, tile and table        |
| `game`, `game-soft`                    | The colour of a franchise, on its own pages and on a missing picture |

Each colour pairs a light and a dark value through `light-dark()`. The theme sets only
`color-scheme`, so a page cannot mix the two.

| Scale          | Values                                                                                             |
| -------------- | -------------------------------------------------------------------------------------------------- |
| Type           | Inter, with Heebo for Hebrew. 11, 12, 13, **14**, 15, 17, 20, 22, 28 px. Figures have equal widths |
| Space          | Steps of 4 px. 16 px inside a panel and between panels                                             |
| Radius         | 4, 6, 8, 10 px. A panel has 10, a control 6                                                        |
| Control height | 36 px with a mouse, 44 px with a finger (`min-h-control`)                                          |
| Breakpoints    | 640, 768, 1024, 1280, 1536, and 1792 px for wide screens                                           |

## Components

In `apps/web/src/components/ui`, without knowledge of cards:

| Component                                                | For                                                                                                                            |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ |
| `Button`, `ButtonLink`                                   | `primary` once per view, `secondary`, `quiet`, `danger`; as text or as an icon alone                                           |
| `Field`, `Select`, `Segmented`, `FilterBar`              | Forms, choices, and the filters of every list. On a small screen the filters wait behind one button that says how many are set |
| `PageHeader`, `Crumbs`, `Panel`                          | The head of a page and every box on it                                                                                         |
| `Stat`, `StatStrip`, `Delta`, `Meter`                    | A figure with its note, a change with sign and arrow, a share                                                                  |
| `Badge`, `Status`, `ConfidenceBadge`                     | A short label, the state of a service, how far a price can be trusted                                                          |
| `Dialog`, `Confirm`, `Menu`, `Hint`, `Toast`             | Overlays, with the focus kept inside and given back                                                                            |
| `Empty`, `LoadError`, `ErrorNotice`, `Skeleton`, `Pager` | The states that a list can be in. `LoadError` is for data that could not be read and always offers to ask again                |

`components/chart/time-chart.tsx` draws every price over time: steps for prices and counts, marks
without a line for sales, a real axis with ticks, and a crosshair for mouse, finger
and arrow keys whose reading is also said by a screen reader.

Parts that know the product and are shared between pages: `PriceTrio` (RAW, 9 and 10 with what
each leaves), `CardPicture` and `DecisionPanel` in `features/`.

## The frame of every page

`features/shell`. The sidebar has three groups, Portfolio, Market intelligence and Workflow;
settings and the System page of administrators stand apart at the bottom. It can be folded to
icons, and is between 768 and 1024 px. On a phone, five places at the bottom replace it. Search (Ctrl K) finds cards, sets and
pages. A new page is added to `places.ts`, which feeds the sidebar, the bottom bar and the search.

The button beside the notifications changes between light and dark; the menu of the account and the
settings can also follow the device. Pages use the whole screen up to 2400 px of content.

## Rules for new interface work

- Text is in both message files. Say RAW, PSA 9 and PSA 10; franchise, not game.
- `ms-`, `pe-` and `text-start` instead of left and right, `bdi` around names and amounts.
- Any name may be 100 letters long without a space. Text in `bdi` breaks where it must; do not
  put `whitespace-nowrap` on it.
- A table that does not fit moves its less important columns under the name. The page
  itself never scrolls sideways.
- Every control has a name that contains its visible text; an icon alone needs `aria-label`.
- What loads has a skeleton of its size, so that nothing jumps.
- Motion is 120 ms and only confirms. It is off where the system asks for less motion.

## Checked with every pull request

`pnpm e2e` opens the pages on a desktop and a phone, runs axe with its rules for WCAG 2.2 AA, and
checks that they do not scroll sideways.

## What the redesign of December 2026 replaced

| Before                                                                                                | Now                                                                          |
| ----------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- |
| Two looks on one page: gold frames with serif type, and blue boxes                                    | One set of tokens                                                            |
| Card page of 4,206 px at 1440 px, the raw price three times, advice in two places that could disagree | 3,397 px, one valuation table, one decision with the name that the list uses |
| Overview of 2,685 px, the performance below the fold                                                  | 1,710 px, value, performance and what needs attention first                  |
| 50 cards as pictures in 7,701 px, without price movement                                              | 4,176 px, with movement and the state of grading                             |
| Settings of 8,702 px in one narrow column                                                             | 1,888 px in two                                                              |
| Eight equal links, system pages among them, no search                                                 | Three groups, search, menu of the account, breadcrumbs                       |
| Three charts with their own scales and no ticks                                                       | One chart                                                                    |
