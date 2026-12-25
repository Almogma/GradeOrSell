import { expect, test } from "vitest";
import { parseAnswer } from "./parse";

const id = "01a2aaf2-89d0-7b3d-b84a-df0c8c276c1e";

test("paragraphs, lists and links to cards", () => {
  expect(parseAnswer(`Two cards:\n\n- [Nami](/cards/${id}) rose\n\n- Zoro\nThat is all.`)).toEqual([
    { kind: "paragraph", lines: [["Two cards:"]] },
    { kind: "list", lines: [[{ text: "Nami", card: id }, " rose"], ["Zoro"]] },
    { kind: "paragraph", lines: [["That is all."]] },
  ]);
});

test("other links and markup stay text", () => {
  const text = "<b>x</b> [a](https://example.com) [b](/cards/../admin) -5";
  expect(parseAnswer(text)).toEqual([{ kind: "paragraph", lines: [[text]] }]);
});
