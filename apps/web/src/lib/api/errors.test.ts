import { describe, expect, it } from "vitest";

import { ApiError, parseApiError } from "./errors";

describe("parseApiError", () => {
  it("extracts code, message, details from the backend envelope", () => {
    const err = parseApiError(422, {
      error: {
        code: "missing_required_covariate",
        message: "Missing temp_high_c for location Store 001",
        details: { location: "Store 001" },
      },
    });
    expect(err).toBeInstanceOf(ApiError);
    expect(err.code).toBe("missing_required_covariate");
    expect(err.message).toBe("Missing temp_high_c for location Store 001");
    expect(err.status).toBe(422);
    expect(err.details).toEqual({ location: "Store 001" });
  });

  it("falls back to a generic message for status 0 (network error)", () => {
    const err = parseApiError(0, null);
    expect(err.code).toBe("network_error");
    expect(err.status).toBe(0);
  });

  it("returns unauthorized/forbidden/not_found for specific status codes", () => {
    expect(parseApiError(401, null).code).toBe("unauthorized");
    expect(parseApiError(403, null).code).toBe("forbidden");
    expect(parseApiError(404, null).code).toBe("not_found");
  });

  it("handles missing error envelopes gracefully", () => {
    const err = parseApiError(500, "<html><body>boom</body></html>");
    expect(err.code).toBe("unknown_error");
    expect(err.status).toBe(500);
  });
});
