// DEV-341 — every app on the template that NEX Manager launches comes back where the person left its window: the frame
// turns window memory on (nex-shared rememberLaunchWindow), no app has to. Director 28.11.2026: „Chcel by som aby sme to
// dali do kokpitu aby každá novvá aplikácia by už fungovala tak.“
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { screen } from "@testing-library/react";
import { LAUNCH_WINDOW_STORAGE_KEY } from "nex-shared";

import { frame, renderApp } from "./helpers";

const LEFT = { left: 40, top: 30, width: 1200, height: 800 };

describe("window memory in the frame", () => {
  let resize: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    Object.defineProperty(window.screen, "availWidth", { value: 1920, configurable: true });
    Object.defineProperty(window.screen, "availHeight", { value: 1040, configurable: true });
    vi.spyOn(window, "moveTo").mockImplementation(() => undefined);
    resize = vi.spyOn(window, "resizeTo").mockImplementation(() => undefined);
    window.localStorage.setItem(LAUNCH_WINDOW_STORAGE_KEY, JSON.stringify(LEFT));
  });

  afterEach(() => {
    window.name = "";
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it("a window NEX Manager launched comes back as it was left — once, signed in", async () => {
    window.name = "nexlaunch_nex-helpdesk";
    renderApp();
    await frame();

    expect(resize).toHaveBeenCalledTimes(1);
    expect(resize).toHaveBeenCalledWith(LEFT.width, LEFT.height);
  });

  it("also on the sign-in screen — the window is the app's before anyone signs in", async () => {
    window.name = "nexlaunch_nex-helpdesk";
    renderApp({ user: null });
    await screen.findByRole("button", { name: /Prihlásiť/ });

    expect(resize).toHaveBeenCalledTimes(1);
  });

  it("a tab or the Vizuál preview is never moved", async () => {
    window.name = "";
    renderApp();
    await frame();

    expect(resize).not.toHaveBeenCalled();
  });
});
