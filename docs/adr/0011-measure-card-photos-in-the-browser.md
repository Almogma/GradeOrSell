# 0011: Measure card photos in the browser, without a model

Status: accepted, 2026-12-25

## Context

Collectors want to check a raw card with a phone before paying for grading. A photo
can support some of that: centering is geometry, and whitening on a dark border is
visible. It cannot support a grade. Dents, light creases, fine scratches and print
lines often do not show, and there is no validated data linking photos to grades.

## Decision

- **Measure, do not predict.** The scanner reports border widths with an error
  margin, compares centering with limits the grading companies publish, and points at
  light spots to check by eye. It gives no grade, no score and no probability.
- **On the device.** The work runs in a web worker. Feedback is immediate while
  aiming, no server capacity is needed, and photos stay private until the owner
  chooses to save them.
- **Our own geometry code instead of OpenCV.js.** The steps needed (find a rectangle,
  flatten it, find straight edges) are a few hundred lines of pure TypeScript.
  OpenCV.js is a download of several megabytes and needs a looser content security
  policy.
- **Every step can be corrected.** The person can move the outline and the border
  lines. Uncertain results say so: a limit is "too close to call" when the error
  margin crosses it.
- **Replaceable parts.** `CardInspector` receives its locator, quality checks and
  meters. Results carry a method version, so later methods are never mixed with this one.

## Consequences

- The live camera needs HTTPS. Over plain HTTP the phone's own camera still works
  through the photo picker.
- Accuracy is proven on generated cards with known borders: within 0.12 mm in tests.
  It is not yet confirmed on real cards measured by hand.
- The outline was checked on photos of real cards from public sets (2026-12-26). Of 101
  phone photos that were not used for tuning, 60 got an outline without a warning, and all
  60 looked right by eye. Of 120 listing photos not used for tuning, 97 got an outline, and
  10 without a warning were off from the set's own approximate outlines. Two of those ten
  were clear mistakes. The photos are licensed for non-commercial use and are not in this
  repository.
- Two methods propose outlines: what differs from the surface, and straight lines. The
  second is what finds cards in sleeves and on dark or uneven surfaces. The live preview
  uses it only when the first is unsure, because it takes longer.
- A light card on a light surface, or a card in a hard case, can still be outlined along
  its printed frame. Proportions and missing rounded corners reveal most of these, and the
  scanner then asks the person to check.
- The printed number was read correctly on 129 of 234 listing photos, most of them small.
  These photos were also used to improve the reading, so expect somewhat less on others.
- Cards with patterned borders or full art have no straight inner line, so their
  centering is measured by hand or not at all.
- If a server must repeat a measurement, the code runs in Node unchanged.
