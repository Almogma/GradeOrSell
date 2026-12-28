# 0010: An import only adds what is missing

Status: accepted, 2026-12-25. Extended by [0034](0034-changing-cards-from-an-export.md)

## Decision

- An upload is stored row by row, unchanged. How to read it is a separate **plan**: which
  column means what, corrections by row, and a few settings. The preview is always worked
  out again from the rows, the plan and the present collection.
- Saving adds copies and never changes or removes one. For each exact printing and
  grade, it adds the file's count minus the count already there.
- Each imported copy remembers what the file called it. It is recognized in the next
  file even after it was corrected, graded or moved here.
- Rows that are unclear are left out and reported. Nothing is guessed silently.
- Undo removes the import's copies, except those edited since.
- The user confirms a number. If saving would add a different number, it is refused.

## Settings that came from a real file

- **A list can repeat the others.** Some apps have a main list that contains everything
  and extra lists with a selection of it. If one list contains all items of all others,
  it is proposed as the overview, and each item counts once, in its specific list.
- **A cost of 0 is unknown** by default, because apps write 0 when nobody typed a cost.
- **The same condition on every row** is ignored by default. It is an app's default and
  not an assessment.
- **Estimated market prices** stay in the original row. They are not sales.

## Alternatives

- **Row fingerprints** to skip rows seen before. They break when a file is sorted
  differently or a quantity goes from 2 to 3.
- **Synchronizing**, which also removes what the file no longer lists. One wrong export
  would then delete a collection.

## Consequences

- Saving 2,300 rows takes about a second within one request, so no background job is
  needed up to the limit of 10,000 rows.
- Changes to one workspace's cards wait for each other, by an advisory lock.
- A card removed here returns if an old file that lists it is imported again.
