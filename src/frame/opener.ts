// DEV-702 — an app drops its link back to the window that opened it. NEX Studio Visual opens an app in one tab per app
// address and reuses it (a named window it keeps); an opened page could reach back through `window.opener` and move
// the cockpit's tab elsewhere. The app lets the link go as it starts, so the cockpit's tab stays out of its reach.
// Measured in Chromium 09.12.2026: the cockpit still loads the next address into the kept tab after the app dropped it.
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
