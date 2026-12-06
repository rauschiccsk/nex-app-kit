// The top bar of „NSV štandard“: where you are (the name of the place in the left panel) and the light/dark switch,
// as in the cockpit's Topbar.tsx.
import { useLocation } from "react-router-dom";
import { Header, ThemePicker, ThemeToggle } from "nex-shared";
import { useStore } from "zustand";

import { useFrame } from "../../frame/FrameContext";
import { useTheme } from "../../frame/theme";
import type { AppManifest } from "../../manifest";
import { MODULES } from "../../modules";
import { guided } from "../../guide/catalog";
import { GuideButton } from "../../guide/GuidePanel";
import { gettingStartedPlace, TEMPLATE_PLACES } from "./places";
import { useKitT } from "../../i18n";

/** The place's name: exact first, then the entry the address lies under (/areas/12 → Oblasti), else the app's name. */
export function placeLabel(pathname: string, manifest: AppManifest): string {
  const places = [
    ...Object.values({ ...TEMPLATE_PLACES, gettingStarted: gettingStartedPlace(guided(manifest)) }),
    ...manifest.modules.flatMap((id) => (MODULES[id] ? [MODULES[id]] : [])),
    ...manifest.nav,
  ];
  return labelAmong(pathname, places, manifest.name);
}

/** DEV-525 — the same rule over any places: the web's frame has its own (Úvod and the web's entries). */
export function labelAmong(pathname: string, places: readonly { path: string; label: string }[], fallback: string): string {
  const exact = places.find((p) => p.path === pathname);
  if (exact) return exact.label;
  const under = places
    .filter((p) => p.path !== "/" && pathname.startsWith(`${p.path}/`))
    .sort((a, b) => b.path.length - a.path.length)[0];
  return under?.label ?? fallback;
}

export function NsvTopbar() {
  const t = useKitT();
  const { manifest, layout: store } = useFrame();
  const { pathname } = useLocation();
  const { isDark, toggleDark } = useTheme();
  const theme = useStore(store, (s) => s.layout?.theme ?? null);
  const saveLayout = useStore(store, (s) => s.save);

  return (
    <Header
      left={
        <div className="flex items-center gap-1.5 flex-1 min-w-0 overflow-hidden text-xs text-[var(--color-text-muted)]">
          <span className="text-[var(--color-text-muted)]">/</span>
          <span className="text-[var(--color-text-secondary)] truncate">{t(placeLabel(pathname, manifest))}</span>
        </div>
      }
      right={
        <div className="flex items-center gap-2">
          {guided(manifest) && <GuideButton />}
          {/* DEV-642 — the colour theme beside the light/dark switch (the Director: „aby okrem v Nastaveniach bolo
              možné vybrať theme aj vedľa režimu hore - miesto tam je“); the same choice as in Moje konto. */}
          {/* On a phone the top bar keeps its room for the name of the place; Moje konto has the choice too. */}
          <span className="hidden sm:inline-flex">
            <ThemePicker compact theme={theme} onChange={(next) => void saveLayout({ theme: next })} />
          </span>
          <ThemeToggle theme={isDark ? "dark" : "light"} onToggle={toggleDark} />
        </div>
      }
    />
  );
}
