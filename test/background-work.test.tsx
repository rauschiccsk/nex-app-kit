// DEV-630 — every app on the template shows a work that runs in the background the same clear way: that it runs, how
// much is done, how long it still takes, what it spent, and how it ended.
//
// 05.12.2026, Orthodox Hermenia 2.0.0 (SKIT): the pairing of an etalon collection ran 19 minutes and asked Claude 181
// times while its screen said only „Párovanie“, both files „100 / 100“ and „Odhad spotreby AI 0,00 €“. The Director:
// „Takto to nebude dobre, všetko musí byť jasné a intuitívne, pozri snímok, ja tam nevidím, že prebieha niečo
// v pozadí.“ On the ticket: „Súhlasím, vytvor tiket.“
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, render, screen, within } from "@testing-library/react";
import { I18nProvider, type Language } from "nex-shared";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as kit from "../src";
import { KIT_MESSAGES } from "../src/i18n";
import {
  BACKGROUND_WORK_FIELDS,
  BACKGROUND_WORK_STATES,
  BackgroundWork,
  remainingSeconds,
  useRefreshWhileWorking,
  type BackgroundWorkRead,
} from "../src/screens/BackgroundWork";

const NOW = new Date("2026-12-05T11:11:00Z");
const STARTED = "2026-12-05T11:01:00Z"; // ten minutes before NOW

function work(changes: Partial<BackgroundWorkRead> = {}): BackgroundWorkRead {
  return { kind: "pair_collection", state: "running", done: 95, total: 250, started_at: STARTED, error_code: null, ...changes };
}

function inLanguage(language: Language, node: ReactNode) {
  return render(
    <I18nProvider language={language} messages={KIT_MESSAGES}>
      {node}
    </I18nProvider>,
  );
}

/** The panel of the work and everything it says, as one line of text — its texts in order, each apart. */
function said(label = "Párovanie"): string {
  const panel = screen.getByRole("status", { name: label });
  const walker = document.createTreeWalker(panel, NodeFilter.SHOW_TEXT);
  const texts: string[] = [];
  for (let node = walker.nextNode(); node; node = walker.nextNode()) texts.push(node.textContent ?? "");
  return texts.join(" ").replace(/\s+/g, " ").trim();
}

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: false });
  vi.setSystemTime(NOW);
});

afterEach(() => {
  vi.useRealTimers();
});

describe("the contract of a background work (KONTRAKT.md, „Práca na pozadí“)", () => {
  const contract = readFileSync(join(__dirname, "..", "KONTRAKT.md"), "utf-8");
  const section = contract.slice(contract.indexOf("## Práca na pozadí"), contract.indexOf("\n## ", contract.indexOf("## Práca na pozadí") + 3));

  it("names exactly the fields the kit reads", () => {
    const fields = [...section.matchAll(/^\| `([a-z_]+)` \|/gm)].map((m) => m[1]);

    expect(fields).toEqual([...BACKGROUND_WORK_FIELDS]);
  });

  it("names exactly the states the kit draws", () => {
    const row = section.split("\n").find((line) => line.startsWith("| `state` |")) ?? "";

    expect([...row.matchAll(/`([a-z]+)`/g)].map((m) => m[1]).slice(1)).toEqual([...BACKGROUND_WORK_STATES]);
  });

  it("is what the kit gives apps", () => {
    expect(kit.BackgroundWork).toBe(BackgroundWork);
    expect(kit.useRefreshWhileWorking).toBe(useRefreshWhileWorking);
    expect(kit.BACKGROUND_WORK_STATES).toBe(BACKGROUND_WORK_STATES);
  });
});

describe("a running work says that it runs, how far it is and how long it still takes", () => {
  it("the pairing of 05.12.2026: 95 of 250 after ten minutes", () => {
    inLanguage("sk", <BackgroundWork label="Párovanie" work={work()} spent="1,24 €" />);

    expect(said()).toBe(
      "Párovanie Beží Hotové 95 z 250 38 % teraz 96. z 250 · beží 10 min · zostáva asi 17 min · Spotreba AI: 1,24 €",
    );
    expect(screen.getByRole("progressbar", { name: "Párovanie" })).toHaveAttribute("aria-valuenow", "38");
    expect(screen.getByRole("progressbar", { name: "Párovanie" })).toHaveAttribute("aria-valuemax", "100");
    expect(screen.getByTestId("background-work-running")).toBeInTheDocument();
  });

  it("before anything is done it does not guess the remaining time", () => {
    inLanguage("sk", <BackgroundWork label="Párovanie" work={work({ done: 0 })} />);

    expect(said()).toBe("Párovanie Beží Hotové 0 z 250 0 % teraz 1. z 250 · beží 10 min");
  });

  it("without a known total it still moves, and says only how long it runs", () => {
    inLanguage("sk", <BackgroundWork label="Párovanie" work={work({ done: null, total: null })} />);

    expect(said()).toBe("Párovanie Beží beží 10 min");
    expect(screen.getByRole("progressbar", { name: "Párovanie" })).not.toHaveAttribute("aria-valuenow");
    expect(screen.getByTestId("background-work-running")).toBeInTheDocument();
  });

  it("the clock moves on its own while the work runs", () => {
    inLanguage("sk", <BackgroundWork label="Párovanie" work={work({ done: null, total: null })} />);

    act(() => {
      vi.advanceTimersByTime(5 * 60_000);
    });

    expect(said()).toBe("Párovanie Beží beží 15 min");

    act(() => {
      vi.advanceTimersByTime(7_000);
    });

    expect(said()).toBe("Párovanie Beží beží 15 min 7 s");
  });

  it("DEV-730: it looks alive — a green running mark, a green bar with the percentage, never 100 % before the end", () => {
    const { container } = inLanguage("sk", <BackgroundWork label="Skúška" work={work({ done: 249 })} />);

    expect(screen.getByTestId("background-work-running").className).toContain("border-t-[var(--color-status-success)]");
    expect(container.querySelector('[data-fill="done"]')?.className).toContain("from-[var(--color-status-success)]");
    expect(screen.getByRole("progressbar", { name: "Skúška" })).toHaveAttribute("aria-valuenow", "99");
  });

  it("short and long times read as a person says them", () => {
    inLanguage("sk", <BackgroundWork label="Párovanie" work={work({ started_at: "2026-12-05T11:10:30Z", done: 249 })} />);
    expect(said()).toBe("Párovanie Beží Hotové 249 z 250 99 % teraz 250. z 250 · beží 30 s · zostáva menej ako minúta");

    act(() => {
      vi.setSystemTime(new Date("2026-12-05T13:11:00Z"));
    });
    inLanguage("sk", <BackgroundWork label="Prevod" work={work({ done: 50, total: 100, started_at: STARTED })} />);
    expect(said("Prevod")).toBe("Prevod Beží Hotové 50 z 100 50 % teraz 51. z 100 · beží 2 h 10 min · zostáva asi 2 h 10 min");
  });
});

describe("a work that does not run says why and what comes next", () => {
  it("waits to start", () => {
    inLanguage("sk", <BackgroundWork label="Párovanie" work={work({ state: "queued", done: null, total: null, started_at: null })} />);

    expect(said()).toBe("Párovanie Čaká na spustenie");
    expect(screen.getByTestId("background-work-running")).toBeInTheDocument();
  });

  it("is paused, with how far it got and the way to go on — its buttons at the top right", () => {
    inLanguage(
      "sk",
      <BackgroundWork label="Párovanie" work={work({ state: "paused" })} actions={<button type="button">Pokračovať</button>} />,
    );

    expect(said()).toBe("Párovanie Prerušené Pokračovať Hotové 95 z 250 38 %");
    expect(screen.queryByTestId("background-work-running")).not.toBeInTheDocument();
  });

  it("failed, with the app's reason and the next step", () => {
    inLanguage(
      "sk",
      <BackgroundWork
        label="Párovanie"
        work={work({ state: "failed", error_code: "OHM-AI-LIMIT" })}
        reason="Claude dosiahol limit predplatného."
        next="Skúste to znova o hodinu."
      />,
    );

    expect(said()).toBe("Párovanie Zlyhalo Hotové 95 z 250 38 % Claude dosiahol limit predplatného. Skúste to znova o hodinu.");
    expect(document.querySelector('[data-fill="failed"]')?.className).toContain("bg-[var(--color-status-error)]");
    expect(screen.queryByTestId("background-work-running")).not.toBeInTheDocument();
  });

  it("is done, with the next step and no clock", () => {
    inLanguage(
      "sk",
      <BackgroundWork label="Párovanie" work={work({ state: "done", done: 250 })} spent="6,08 €" next="Skontrolujte páry." />,
    );

    expect(said()).toBe("Párovanie Hotovo Hotové 250 z 250 100 % Spotreba AI: 6,08 € Skontrolujte páry.");
    expect(screen.queryByTestId("background-work-running")).not.toBeInTheDocument();
  });
});

describe("in the person's language", () => {
  it("Hungarian", () => {
    inLanguage("hu", <BackgroundWork label="Párosítás" work={work()} />);

    expect(said("Párosítás")).toBe(
      "Párosítás Fut Kész: 95 / 250 38 % most: 96. / 250 · eltelt idő: 10 perc · hátralévő idő: kb. 17 perc",
    );
  });

  it("English", () => {
    inLanguage("en", <BackgroundWork label="Pairing" work={work({ state: "queued", done: null, total: null })} />);

    expect(within(screen.getByRole("status", { name: "Pairing" })).getByText("Waiting to start")).toBeInTheDocument();
  });
});

describe("remainingSeconds", () => {
  it.each([
    ["no start", work({ started_at: null }), null],
    ["nothing done", work({ done: 0 }), null],
    ["no total", work({ total: null }), null],
    ["all done", work({ done: 250 }), 0],
    ["a third in ten minutes", work({ done: 100, total: 300 }), 1200],
  ])("%s", (_name, given, expected) => {
    expect(remainingSeconds(given, NOW.getTime())).toBe(expected);
  });
});

describe("useRefreshWhileWorking — the screen asks the server again while a work runs", () => {
  function Screen({ works, reload }: { works: (BackgroundWorkRead | null)[]; reload: () => void }) {
    useRefreshWhileWorking(works, reload);
    return null;
  }

  it("every three seconds while one runs or waits, and no more once all ended", () => {
    const reload = vi.fn();
    const { rerender } = render(<Screen works={[null, work({ state: "queued" })]} reload={reload} />);

    act(() => {
      vi.advanceTimersByTime(9_000);
    });
    expect(reload).toHaveBeenCalledTimes(3);

    rerender(<Screen works={[null, work({ state: "done" })]} reload={reload} />);
    act(() => {
      vi.advanceTimersByTime(30_000);
    });
    expect(reload).toHaveBeenCalledTimes(3);
  });

  it("never for works that ended or are paused", () => {
    const reload = vi.fn();
    render(<Screen works={[work({ state: "paused" }), work({ state: "failed" }), work({ state: "done" })]} reload={reload} />);

    act(() => {
      vi.advanceTimersByTime(30_000);
    });
    expect(reload).not.toHaveBeenCalled();
  });
});
