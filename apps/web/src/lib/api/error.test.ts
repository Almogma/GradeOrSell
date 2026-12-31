import { describe, expect, it } from "vitest";
import { errorKey, shouldRetry, toApiError } from "./error";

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
    expect(errorKey(toApiError(500, undefined))).toBe("unknown");
    expect(errorKey(toApiError(500, "<html>Error</html>"))).toBe("unknown");
  });

  it("say that the server is not ready while it restarts", () => {
    expect(errorKey(toApiError(502, ""))).toBe("service_unavailable");
    expect(errorKey(toApiError(502, "<html>Bad gateway</html>"))).toBe("service_unavailable");
    expect(errorKey(toApiError(503, undefined))).toBe("service_unavailable");
  });

  it("are asked again for longer while the server restarts, and never when it refused", () => {
    const retries = (error: unknown) =>
      [0, 1, 2, 3, 4, 5, 6, 7].filter((failures) => shouldRetry(failures, error)).length;
    expect(retries(toApiError(502, ""))).toBe(6);
    expect(retries(toApiError(500, undefined))).toBe(2);
    expect(retries(new TypeError("Failed to fetch"))).toBe(2);
    expect(retries(toApiError(429, undefined))).toBe(2);
    expect(retries(toApiError(404, undefined))).toBe(0);
  });

  it("are explained when the interface has words for them", () => {
    const answer = (code: string) => ({ error: { code, message: "", fields: [] } });
    expect(errorKey(toApiError(409, answer("sale_exists")))).toBe("sale_exists");
    expect(errorKey(toApiError(400, answer("toString")))).toBe("unknown");
  });

  it("report a request that got no answer as a network problem", () => {
    expect(errorKey(new TypeError("Failed to fetch"))).toBe("network");
  });
});
