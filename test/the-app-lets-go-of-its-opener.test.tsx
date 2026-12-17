/**
 * DEV-702 — an app on the template drops its link back to the window that opened it, so the cockpit can reuse its tab
 * for the app without the app reaching back into the cockpit. 09.12.2026 the Director had over 25 tabs of NEX Finance
 * and NEX DualBook open — every „Otvoriť v UAT“ opened a new one. „Súhlasím, pridaj tiket do balíka.“
 */
import { describe, expect, it, vi } from "vitest";

import { REOPEN, REOPENED, answerReopen, dropOpener, followReopen } from "../src/frame/opener";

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

  it("both roots of the template drop it as the app starts, and listen for the cockpit's next opening", async () => {
    const fs = await import("node:fs");
    for (const root of ["src/TemplateApp.tsx", "src/web/WebApp.tsx"]) {
      const source = fs.readFileSync(root, "utf-8");
      expect(source).toContain("useEffect(() => dropOpener(), []);");
      expect(source).toContain("useEffect(() => followReopen(), []);");
    }
  });
});

/**
 * DEV-780 — once the app dropped its opener, Chromium no longer lets the cockpit load a new address into the app's tab
 * („SecurityError: … does not have permission to navigate the target frame“), so every second opening from the cockpit
 * made a new tab (UAT NEX DualBook 17.12.2026, 3 runs of 3). The cockpit asks the tab by a message instead; the app
 * loads the address itself — only one of its own — and says so, and the cockpit opens no new tab.
 */
describe("the app loads the cockpit's next opening in its own tab (DEV-780)", () => {
  const APP = "https://uat-mager-dualbook.icc.sk";
  const app = () => ({ location: { origin: APP, href: `${APP}/documents`, assign: vi.fn() } });
  const cockpit = () => ({ postMessage: vi.fn() });

  it("loads an address of its own and answers the window that asked", () => {
    const win = app();
    const source = cockpit();
    const url = `${APP}/api/v1/launch?ticket=abc`;

    answerReopen(win, { data: { kind: REOPEN, url }, origin: "https://studio.icc.sk", source });

    expect(win.location.assign).toHaveBeenCalledWith(url);
    expect(source.postMessage).toHaveBeenCalledWith({ kind: REOPENED, url }, "https://studio.icc.sk");
  });

  it("an address elsewhere, another message or a broken one changes nothing and gets no answer", () => {
    const win = app();
    const source = cockpit();
    for (const data of [
      { kind: REOPEN, url: "https://elsewhere.example/api/v1/launch?ticket=abc" },
      { kind: REOPEN, url: "javascript:alert(1)" },
      { kind: REOPEN, url: 7 },
      { kind: "something-else", url: `${APP}/` },
      "nex-app-reopen",
      null,
    ]) {
      answerReopen(win, { data, origin: "https://studio.icc.sk", source });
    }

    expect(win.location.assign).not.toHaveBeenCalled();
    expect(source.postMessage).not.toHaveBeenCalled();
  });

  it("the messages are the cockpit's words (nex-studio-visual frontend/src/lib/appTab.ts pins the same)", () => {
    expect([REOPEN, REOPENED]).toEqual(["nex-app-reopen", "nex-app-reopened"]);
  });

  it("listens while the app runs and stops when it ends", () => {
    const target = Object.assign(new EventTarget(), app());
    const stop = followReopen(target);
    target.dispatchEvent(Object.assign(new Event("message"), { data: { kind: REOPEN, url: `${APP}/` }, origin: "x" }));
    expect(target.location.assign).toHaveBeenCalledTimes(1);

    stop();
    target.dispatchEvent(Object.assign(new Event("message"), { data: { kind: REOPEN, url: `${APP}/` }, origin: "x" }));
    expect(target.location.assign).toHaveBeenCalledTimes(1);
  });
});
