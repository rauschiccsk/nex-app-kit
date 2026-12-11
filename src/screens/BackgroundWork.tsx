// DEV-630 — a work that runs in the background, shown the same clear way in every app on the template: that it runs
// (a moving mark), how much is done of how much, how long it runs and still takes, what it spent, and how it ended —
// with the reason and the next step. The server gives the work in one shape (KONTRAKT.md, „Práca na pozadí“); the app
// says in its own words what runs (`label`), why it failed (`reason`) and what comes next (`next`).
//
// 05.12.2026, Orthodox Hermenia 2.0.0 (SKIT): the pairing of an etalon collection ran 19 minutes with 181 calls of
// Claude while the screen said only „Párovanie“ and „100 / 100“. The Director: „…všetko musí byť jasné a intuitívne …
// ja tam nevidím, že prebieha niečo v pozadí.“
//
// DEV-730 — 11.12.2026, NEX Inbox's sample check (14 reads, about two minutes each): „…krúžok … stojí a vyzará akoby
// sa nič nerobili … indikátor by som chcel zelenou farbou a s percentami ako už máme vo viacerých miestach“. The bar is
// nex-shared's ProgressBar (the cockpit's own), the running mark is green and bold, the clock moves every second and
// says which step runs now — a long step no longer looks frozen.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { ProgressBar, type Translate } from "nex-shared";

import { useKitT } from "../i18n";

/** The states of a background work, in the order the contract names them. */
export const BACKGROUND_WORK_STATES = ["queued", "running", "paused", "failed", "done"] as const;
export type BackgroundWorkState = (typeof BACKGROUND_WORK_STATES)[number];

/** A background work as the app's server gives it (KONTRAKT.md, „Práca na pozadí“). */
export interface BackgroundWorkRead {
  /** What kind of work — the app's code (`pair_collection`); the screen names it in its own words. */
  kind: string;
  state: BackgroundWorkState;
  /** How much is done — `null` while the work cannot count. */
  done: number | null;
  /** Of how much — `null` while the work does not know yet. */
  total: number | null;
  /** When it started (ISO 8601) — the elapsed and the remaining time are counted from it. */
  started_at: string | null;
  /** Why it failed — the app's error code; the screen says the sentence. */
  error_code: string | null;
}

/** The fields of the shape, in the contract's order — a field the type has and this list lacks does not compile. */
export const BACKGROUND_WORK_FIELDS = [
  "kind",
  "state",
  "done",
  "total",
  "started_at",
  "error_code",
] as const satisfies readonly (keyof BackgroundWorkRead)[];
type Unlisted = Exclude<keyof BackgroundWorkRead, (typeof BACKGROUND_WORK_FIELDS)[number]>;
const ALL_LISTED: Unlisted extends never ? true : false = true;
void ALL_LISTED;

/** How often a screen asks again while a work runs, and how often the clock of a running work moves. */
export const REFRESH_WHILE_WORKING_MS = 3_000;
const CLOCK_MS = 1_000;

const ACTIVE: readonly BackgroundWorkState[] = ["queued", "running"];

export interface BackgroundWorkProps {
  /** What runs, in the app's words: „Párovanie“, „Prevod súborov“. */
  label: string;
  work: BackgroundWorkRead;
  /** What the work spent so far (AI), formatted by the app: „1,24 €“. */
  spent?: string | null;
  /** Why it failed — the app's sentence for `work.error_code`. */
  reason?: ReactNode;
  /** What the person does next — after it is done, or after it failed. */
  next?: ReactNode;
  /** The work's own buttons (pause, go on, try again). */
  actions?: ReactNode;
}

/** Seconds the work still needs at the pace it has had — `null` while that cannot be told (nothing done yet, no
 * total, no start). */
export function remainingSeconds(work: BackgroundWorkRead, now: number): number | null {
  const { done, total, started_at } = work;
  if (done === null || total === null || started_at === null || done <= 0) return null;
  if (done >= total) return 0;
  const elapsed = (now - Date.parse(started_at)) / 1000;
  if (!(elapsed > 0)) return null;
  return Math.round(((total - done) * elapsed) / done);
}

/** A time as a person says it: under a minute, minutes, or hours and minutes. */
function duration(seconds: number, t: Translate, round: (minutes: number) => number): string {
  const minutes = round(seconds / 60);
  if (minutes < 60) return t("kit.work.minutes", { minutes });
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest === 0 ? t("kit.work.hours", { hours }) : t("kit.work.hoursMinutes", { hours, minutes: rest });
}

/** How long the work runs, to the second under an hour: „42 s“, „9 min 12 s“, „2 h 10 min“. */
function elapsedWords(seconds: number, t: Translate): string {
  const whole = Math.floor(seconds);
  if (whole < 60) return t("kit.work.seconds", { seconds: whole });
  if (whole < 3600) {
    const minutes = Math.floor(whole / 60);
    return whole % 60 === 0
      ? t("kit.work.minutes", { minutes })
      : t("kit.work.minutesSeconds", { minutes, seconds: whole % 60 });
  }
  return duration(whole, t, Math.floor);
}

/** The current time, moving on its own while ``moving``. */
function useNow(moving: boolean): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!moving) return;
    setNow(Date.now());
    const timer = setInterval(() => setNow(Date.now()), CLOCK_MS);
    return () => clearInterval(timer);
  }, [moving]);
  return now;
}

const TONE: Record<BackgroundWorkState, string> = {
  queued: "bg-[var(--color-state-info-bg)] text-[var(--color-state-info-fg)]",
  running: "bg-[var(--color-state-info-bg)] text-[var(--color-state-info-fg)]",
  paused: "bg-[var(--color-state-warning-bg)] text-[var(--color-state-warning-fg)]",
  failed: "bg-[var(--color-state-error-bg)] text-[var(--color-state-error-fg)]",
  done: "bg-[var(--color-state-success-bg)] text-[var(--color-state-success-fg)]",
};

export function BackgroundWork({ label, work, spent, reason, next, actions }: BackgroundWorkProps) {
  const t = useKitT();
  const active = ACTIVE.includes(work.state);
  const now = useNow(work.state === "running");
  const { done, total } = work;

  const share = total !== null && total > 0 && done !== null ? Math.min(100, (done / total) * 100) : null;
  const facts: string[] = [];
  // With a known share the bar says „Hotové 4 z 14“ above itself; the line below says the rest.
  if (done !== null && total !== null && share === null) facts.push(t("kit.work.doneOf", { done, total }));
  else if (done !== null && total === null) facts.push(t("kit.work.doneCount", { done }));
  if (work.state === "running" && done !== null && total !== null && done < total) {
    facts.push(t("kit.work.current", { current: done + 1, total }));
  }
  if (work.state === "running" && work.started_at !== null) {
    const elapsed = Math.max(0, (now - Date.parse(work.started_at)) / 1000);
    facts.push(t("kit.work.elapsed", { time: elapsedWords(elapsed, t) }));
    const remaining = remainingSeconds(work, now);
    if (remaining !== null && done !== null && total !== null && done < total) {
      facts.push(
        remaining < 60
          ? t("kit.work.remainingShort")
          : t("kit.work.remaining", { time: duration(remaining, t, Math.ceil) }),
      );
    }
  }
  if (spent) facts.push(`${t("kit.work.spent")} ${spent}`);

  return (
    <section
      role="status"
      aria-live="polite"
      aria-label={label}
      className="rounded-md border border-[var(--color-border-default)] bg-[var(--color-surface-elevated)] p-3"
    >
      <div className="flex flex-wrap items-center gap-2">
        {active ? (
          <span
            data-testid="background-work-running"
            aria-hidden="true"
            className="inline-block h-5 w-5 shrink-0 animate-spin rounded-full border-[3px] border-[var(--color-state-success-bg)] border-t-[var(--color-status-success)]"
          />
        ) : null}
        <span className="font-medium text-[var(--color-text-primary)]">{label}</span>
        <span className={`rounded px-2 py-0.5 text-xs font-medium ${TONE[work.state]}`}>
          {t(`kit.work.state.${work.state}`)}
        </span>
        {actions ? <span className="ml-auto flex items-center gap-2">{actions}</span> : null}
      </div>
      {work.state !== "queued" && share !== null ? (
        <div className="mt-2">
          <ProgressBar
            // 249 of 250 is not „100 %“ — a running work rounds down; only the finished one is whole.
            percent={done !== null && total !== null && done < total ? Math.floor(share) : share}
            label={t("kit.work.doneOf", { done: done ?? 0, total: total ?? 0 })}
            name={label}
            failed={work.state === "failed"}
          />
        </div>
      ) : work.state === "running" ? (
        // Without a known total the bar cannot count — it moves, in green.
        <div role="progressbar" aria-label={label} className="mt-2 h-2 w-full overflow-hidden rounded-full bg-[var(--color-surface-hover)]">
          <div className="h-full w-1/3 animate-pulse rounded-full bg-[var(--color-status-success)]" />
        </div>
      ) : null}
      {facts.length > 0 ? (
        <p className="mt-2 text-sm text-[var(--color-text-secondary)]">{facts.join(" · ")}</p>
      ) : null}
      {work.state === "failed" && reason ? (
        <p className="mt-2 text-sm text-[var(--color-text-error)]">{reason}</p>
      ) : null}
      {(work.state === "done" || work.state === "failed") && next ? (
        <p className="mt-2 text-sm text-[var(--color-text-primary)]">{next}</p>
      ) : null}
    </section>
  );
}

/** While any of ``works`` runs or waits to start, ``reload`` is called every few seconds — the screen shows the
 * work's progress without the person reloading it; once all ended, it stops. */
export function useRefreshWhileWorking(
  works: readonly (BackgroundWorkRead | null | undefined)[],
  reload: () => void,
  everyMs: number = REFRESH_WHILE_WORKING_MS,
): void {
  const latest = useRef(reload);
  latest.current = reload;
  const working = works.some((w) => w != null && ACTIVE.includes(w.state));
  useEffect(() => {
    if (!working) return;
    const timer = setInterval(() => latest.current(), everyMs);
    return () => clearInterval(timer);
  }, [working, everyMs]);
}
