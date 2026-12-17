// DEV-517 — the screens the person walked through from a left-panel entry, in this browser tab: KitPage's back link
// names the previous one. NEX DualBook 0.1.0 had it first (the Manager's request in the Vizuál phase, 26.11.2026).
// Copy of server data: none — only addresses and names of the screens visited.
import { create } from "zustand";

export interface VisitedScreen {
  /** The screen's place, without the query — one place is one step of the walk. */
  pathname: string;
  /** The place with its query: the way back keeps the filters and the tab the screen had. */
  path: string;
  label: string;
}

interface NavHistory {
  stack: VisitedScreen[];
  /** A screen shown; a left-panel entry (``startsWalk``) begins a new walk, and a screen already on the walk (the way
   *  back) forgets what came after it. DEV-783 — a screen that ``replaces`` the one before it (the app navigated with
   *  ``{ replace: true }``: a saved form going on to the saved item) takes that screen's step, so the way back leads
   *  where the person came from, not to a screen the browser no longer has. */
  visit: (screen: VisitedScreen, startsWalk: boolean, replaces?: boolean) => void;
}

export const useNavHistory = create<NavHistory>((set) => ({
  stack: [],
  visit: (screen, startsWalk, replaces = false) =>
    set(({ stack }) => {
      if (startsWalk) return { stack: [screen] };
      const walk = replaces && stack.length > 0 ? stack.slice(0, -1) : stack;
      const at = walk.findIndex((s) => s.pathname === screen.pathname);
      if (at >= 0) return { stack: [...walk.slice(0, at), screen] };
      return { stack: [...walk, screen] };
    }),
}));
