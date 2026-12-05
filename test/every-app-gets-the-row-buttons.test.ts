// @vitest-environment node
// DEV-641 — every app on the template gets the row buttons of nex-shared: RowEditButton (the pencil) and RowDeleteButton
// (the bin) of Používatelia. The Director, 05.12.2026, at NEX Manager 1.9.0 whose Moduly screen drew edit and delete as
// text links: „úpravy a mazanie vždy dávame ako malé ikony. Chcem mať jednotný dizajn, preto všade chcem mať rovnako“.
// The scaffold's pin is what an app founded or upgraded by the cockpit gets; the kit is tested with the same one.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import * as shared from "nex-shared";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");
const pin = (pkg: { dependencies?: Record<string, string>; devDependencies?: Record<string, string> }) =>
  ({ ...pkg.devDependencies, ...pkg.dependencies })["nex-shared"] ?? "";
const version = (spec: string) => /#v(\d+)\.(\d+)\.(\d+)$/.exec(spec)?.slice(1).map(Number) ?? [];

describe("the row buttons reach every app", () => {
  it("the scaffold pins nex-shared from v0.46.0 on, the same pin the kit is tested with", () => {
    const scaffold = pin(JSON.parse(read("../scaffold/nsv-standard/frontend/package.json")));
    const kit = pin(JSON.parse(read("../package.json")));

    expect(scaffold).toBe(kit);
    const [major = 0, minor = 0] = version(scaffold);
    expect(major > 0 || minor >= 46).toBe(true);
  });

  it("that nex-shared offers the pencil and the bin", () => {
    expect(typeof shared.RowEditButton).toBe("function");
    expect(typeof shared.RowDeleteButton).toBe("function");
  });
});
