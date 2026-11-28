// DEV-525 — the places that start a walk of screens (KitPage's back link): the entries of the left panel. The
// administration's frame knows them from its manifest and the template's places; the web's frame (WebApp) says its own.
// orthodox-register 0.1.0, 27.11.2026: the web's screens could not use KitPage, it read the administration's frame only.
import { createContext, useContext, useMemo } from "react";

import { FrameContext } from "../frame/FrameContext";
import { TEMPLATE_PATHS } from "../manifest";

export const WalkStartsContext = createContext<readonly string[] | null>(null);

export function useWalkStarts(): ReadonlySet<string> {
  const said = useContext(WalkStartsContext);
  const frame = useContext(FrameContext);
  const nav = frame?.manifest.nav;
  return useMemo(() => new Set<string>(said ?? [...TEMPLATE_PATHS, ...(nav ?? []).map((entry) => entry.path)]), [said, nav]);
}
