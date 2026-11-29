/**
 * DEV-555 — every colour the kit draws with is a colour of the nex-shared theme, with no fallback of its own.
 *
 * 30.11.2026 Orthodox Hermenia 2.0.0 in UAT, dark mode: the conversation of „Ako urobiť“ read white on white. Its
 * bubbles took `--color-accent-subtle` and `--color-surface-muted`, which the theme does not have, so their light
 * fallbacks (#e0e7ff, #f3f4f6) stood in dark mode too while the text turned light. The Director: „znovu máme na
 * obrazovke bielé písmená na bielom pozadí.“ A rule, not a list: every source of the kit and of its scaffold is read.
 */
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = join(__dirname, "..");
const SOURCES = ["src", "scaffold"];
const THEME = readFileSync(join(ROOT, "node_modules/nex-shared/dist/tokens.css"), "utf-8");
const COLOUR = /var\(\s*(--color-[a-z0-9-]+)\s*(,[^)]*)?\)/g;

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "node_modules" || name === "dist" ? [] : files(path);
    return /\.(tsx?|css)$/.test(name) ? [path] : [];
  });
}

/** Each use of a colour variable: where it stands, its name, and the fallback it carries, if any. */
function uses(): { where: string; name: string; fallback: string | undefined }[] {
  return SOURCES.flatMap((dir) => files(join(ROOT, dir))).flatMap((path) =>
    [...readFileSync(path, "utf-8").matchAll(COLOUR)].map((m) => ({
      where: relative(ROOT, path),
      name: m[1]!,
      fallback: m[2],
    })),
  );
}

/** The colours the theme defines — in its light theme (`@theme`), the one every mode starts from. */
function themeColours(): Set<string> {
  const light = THEME.slice(THEME.indexOf("@theme {"), THEME.indexOf("html.dark {"));
  return new Set([...light.matchAll(/(--color-[a-z0-9-]+)\s*:/g)].map((m) => m[1]!));
}

describe("the kit's colours are the theme's", () => {
  it("reads the theme and finds the kit's colours", () => {
    expect(themeColours().has("--color-text-primary")).toBe(true);
    expect(uses().length).toBeGreaterThan(20);
  });

  it("uses no colour the nex-shared theme does not define", () => {
    const theme = themeColours();
    expect(uses().filter((u) => !theme.has(u.name)).map((u) => `${u.where}: ${u.name}`)).toEqual([]);
  });

  it("carries no fallback of its own — a fallback is what stood light in dark mode", () => {
    expect(uses().filter((u) => u.fallback).map((u) => `${u.where}: ${u.name}${u.fallback}`)).toEqual([]);
  });

  it("the conversation of Sprievodca takes a background that turns dark in dark mode", () => {
    const dark = THEME.slice(THEME.indexOf("html.dark {"));
    const chat = readFileSync(join(ROOT, "src/guide/GuideChat.tsx"), "utf-8");
    const backgrounds = [...chat.matchAll(/bg-\[var\((--color-[a-z0-9-]+)\)\]/g)].map((m) => m[1]!);

    expect(backgrounds.length).toBeGreaterThan(1);
    for (const name of backgrounds) expect(dark, name).toMatch(new RegExp(`${name}\\s*:`));
  });
});
