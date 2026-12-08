// @vitest-environment node
// DEV-642 — every app on the template offers the colour themes of nex-shared on top of light and dark: „Základná“ (the
// colours as they were) and „Živá“. The Director, 06.12.2026: „chcel by som mať aj v kokpite ale aj v našich aplikáciach
// toršku živšie farby … nechcem zahodiť túto farebnú kombináciu čo máme, len by som chcel pridať ako ďaľšie nastavenie“.
// The scaffold's pin is what an app founded or upgraded by the cockpit gets; the kit is tested with the same one.
// DEV-656, DEV-657 (07.12.2026) — „Základná“ is „Šedé“, „Živá“ is „Tlmené“ and „Ostré“ joins them (nex-shared v0.48.0);
// the Director: „názvy budú: "Šedé", "Tlmené", "Ostré"“. DEV-686 (08.12.2026, nex-shared v0.51.0) — „Tlmené“ is gone:
// „Nastavenie Tlmené je zle čitateľné, prosím vyhodiť nevidím v tom zmysel. Zostane Šedé a Ostré“.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import * as shared from "nex-shared";

const read = (path: string) => readFileSync(new URL(path, import.meta.url), "utf8");
const pin = (pkg: { dependencies?: Record<string, string>; devDependencies?: Record<string, string> }) =>
  ({ ...pkg.devDependencies, ...pkg.dependencies })["nex-shared"] ?? "";
const version = (spec: string) => /#v(\d+)\.(\d+)\.(\d+)$/.exec(spec)?.slice(1).map(Number) ?? [];

describe("the colour themes reach every app", () => {
  it("the scaffold pins nex-shared from v0.51.0 on, the same pin the kit is tested with", () => {
    const scaffold = pin(JSON.parse(read("../scaffold/nsv-standard/frontend/package.json")));

    expect(scaffold).toBe(pin(JSON.parse(read("../package.json"))));
    const [major = 0, minor = 0] = version(scaffold);
    expect(major > 0 || minor >= 51).toBe(true);
  });

  it("that nex-shared offers the themes, their choice and the colours of the text's roles", () => {
    expect(shared.THEMES.map((t) => t.id)).toEqual(["sede", "ostre"]);
    expect(typeof shared.ThemePicker).toBe("function");
    expect(read("../node_modules/nex-shared/dist/tokens.css")).toContain("@utility text-role-time");
  });
});
