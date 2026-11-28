// DEV-525 — every screen of the web is in its menu: the template's frame draws the web's left panel from the web's
// manifest (web/app.manifest.json → nav), so a route of App.tsx without a parameter needs an entry there — a page the
// menu does not lead to is a page nobody finds. A detail (a path with a parameter, „/zaznamy/:id“) is reached from its
// list and has the way back (KitPage). Read from the files as they are, so a new page without an entry turns this red.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");

/** The paths of the web's routes in App.tsx — comments left out (the file shows how a route is added). */
function routes(source: string): string[] {
  const code = source
    .split("\n")
    .filter((line) => !line.trim().startsWith("//"))
    .join("\n");
  return [...code.matchAll(/<Route\s[^>]*?path="([^"]+)"/g)].map((match) => match[1] as string);
}

describe("the web's menu", () => {
  it("has an entry for every screen of the web — a detail with a parameter is reached from its list", () => {
    const manifest = JSON.parse(read("../../app.manifest.json")) as { nav?: { path: string }[] };
    const menu = new Set(["/", ...(manifest.nav ?? []).map((entry) => entry.path)]);

    const screens = routes(read("../App.tsx")).filter((path) => !path.includes(":") && path !== "*");

    expect(screens.filter((path) => !menu.has(path))).toEqual([]);
  });

  it("reads the routes as App.tsx writes them", () => {
    expect(routes('// <Route path="/priklad" element={<X />} />\n<Route path="/zaznamy" element={<Y />} />')).toEqual([
      "/zaznamy",
    ]);
  });
});
