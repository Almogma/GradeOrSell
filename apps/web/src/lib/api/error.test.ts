import { describe, expect, it } from "vitest";
import { errorKey, toApiError } from "./error";

describe("API errors", () => {
  it("keep the code and the rejected fields", () => {
    const error = toApiError(422, {
      error: {
        code: "invalid_input",
        message: "",
        fields: [{ field: "email", problem: "value_error" }],
      },
    });
    expect(errorKey(error)).toBe("invalid_input");
    expect(error.fields).toEqual(["email"]);
  });

  it("have a message even when the answer is not ours", () => {
    expect(errorKey(toApiError(502, "<html>Bad gateway</html>"))).toBe("unknown");
    expect(errorKey(toApiError(500, undefined))).toBe("unknown");
  });

  it("report a request that got no answer as a network problem", () => {
    expect(errorKey(new TypeError("Failed to fetch"))).toBe("network");
  });
});
