// DEV-702 — an app drops its link back to the window that opened it. NEX Studio Visual opens an app in one tab per app
// address and reuses it (a named window it keeps); an opened page could reach back through `window.opener` and move
// the cockpit's tab elsewhere. The app lets the link go as it starts, so the cockpit's tab stays out of its reach.
// DEV-780 — measured in Chromium 145 on 17.12.2026: after the app dropped it, the cockpit can no longer load an address
// into the kept tab (the note of 09.12.2026 said it could; it was measured on a page that kept its opener), so the
// next opening comes as a message — below.
// NEX Manager drops its own link to the windows it launches too (nex-shared launchWindow).

/** What of the window this needs — a plain object in tests. */
export interface OpenedWindow {
  opener: unknown;
}

export function dropOpener(win: OpenedWindow = window): void {
  if (!win.opener) return;
  try {
    win.opener = null;
  } catch {
    // a browser that keeps the link — nothing more an app can do
  }
}

// DEV-780 — once the app dropped its opener, Chromium no longer lets the cockpit load a new address into the app's tab
// („SecurityError: … does not have permission to navigate the target frame“; UAT NEX DualBook 17.12.2026, Chromium
// 145): every second opening from the cockpit made a new tab. The cockpit still holds the tab and may post to it, so it
// asks by a message; the app loads the address itself — only an address of its own — and answers, and the cockpit
// opens no new tab. Without the answer (an app on an older template) the cockpit opens a new tab as before.

/** What the cockpit posts to the tab it keeps for an app: ``{ kind: REOPEN, url }``. */
export const REOPEN = "nex-app-reopen";
/** The app's answer to the window that asked: ``{ kind: REOPENED, url }`` — the address is loading. */
export const REOPENED = "nex-app-reopened";

/** What of the app's window this needs — a plain object in tests. */
export interface ReopenedWindow {
  location: { origin: string; href: string; assign: (url: string) => void };
}

/** What of a message this reads. */
export interface ReopenMessage {
  data: unknown;
  origin: string;
  source: { postMessage: (message: unknown, targetOrigin: string) => void } | null | unknown;
}

/** Load the cockpit's next opening when it is one of the app's own addresses, and say so to who asked. */
export function answerReopen(win: ReopenedWindow, event: ReopenMessage): void {
  const data = event.data as { kind?: unknown; url?: unknown } | null;
  if (!data || typeof data !== "object" || data.kind !== REOPEN || typeof data.url !== "string") return;
  let url: URL;
  try {
    url = new URL(data.url, win.location.href);
  } catch {
    return;
  }
  if (url.origin !== win.location.origin) return;
  const source = event.source as { postMessage?: (message: unknown, targetOrigin: string) => void } | null;
  try {
    source?.postMessage?.({ kind: REOPENED, url: data.url }, event.origin);
  } catch {
    // the asking window is gone or its origin is opaque — the address still loads
  }
  win.location.assign(data.url);
}

/** Listen for the cockpit's next opening while the app runs; the returned function stops it. */
export function followReopen(win: ReopenedWindow & Pick<EventTarget, "addEventListener" | "removeEventListener"> = window): () => void {
  const onMessage = (event: Event) => answerReopen(win, event as unknown as ReopenMessage);
  win.addEventListener("message", onMessage);
  return () => win.removeEventListener("message", onMessage);
}
