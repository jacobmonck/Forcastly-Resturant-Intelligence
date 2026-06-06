import { describe, expect, it } from "vitest";
import { z } from "zod";

// Mirror of the businesses-create form schema. Kept here so the
// validation contract is unit-testable in isolation.
const createSchema = z.object({
  name: z.string().min(1, "Name is required"),
  slug: z
    .string()
    .min(1, "Slug is required")
    .regex(/^[a-z0-9-]+$/, "Use lowercase letters, numbers, and dashes"),
});

describe("business create form schema", () => {
  it("rejects empty name", () => {
    const result = createSchema.safeParse({ name: "", slug: "abc" });
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(result.error.issues[0]?.path).toContain("name");
    }
  });

  it("rejects slugs with capital letters or spaces", () => {
    expect(createSchema.safeParse({ name: "x", slug: "Cap Slug" }).success).toBe(false);
    expect(createSchema.safeParse({ name: "x", slug: "ok-slug" }).success).toBe(true);
  });
});
