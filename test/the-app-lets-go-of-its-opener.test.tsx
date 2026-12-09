/**
 * DEV-702 — an app on the template drops its link back to the window that opened it, so the cockpit can reuse its tab
 * for the app without the app reaching back into the cockpit. 09.12.2026 the Director had over 25 tabs of NEX Finance
 * and NEX DualBook open — every „Otvoriť v UAT“ opened a new one. „Súhlasím, pridaj tiket do balíka.“
 */
import { describe, expect, it } from "vitest";

import { dropOpener } from "../src/frame/opener";

describe("the app lets go of its opener (DEV-702)", () => {
  it("drops a link back to the window that opened it", () => {
    const opened = { opener: { location: "the cockpit" } as unknown };

    dropOpener(opened);

    expect(opened.opener).toBeNull();
  });

  it("a window nobody opened stays as it is, and a browser that keeps the link does not throw", () => {
    const alone = { opener: null };
    dropOpener(alone);
    expect(alone.opener).toBeNull();

    const kept = Object.defineProperty({}, "opener", { get: () => ({}), set: () => { throw new Error("kept"); } });
    expect(() => dropOpener(kept as { opener: unknown })).not.toThrow();
  });

  it("both roots of the template drop it as the app starts", async () => {
    const fs = await import("node:fs");
    for (const root of ["src/TemplateApp.tsx", "src/web/WebApp.tsx"]) {
      expect(fs.readFileSync(root, "utf-8")).toContain("useEffect(() => dropOpener(), []);");
    }
  });
});
