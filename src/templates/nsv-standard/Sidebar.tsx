// The left panel of „NSV štandard“, as the cockpit has it (Sidebar.tsx of nex-studio-visual): Prehľad, Ako začať,
// the optional modules and the app's own entries, Aktualizácie, a line, Nastavenia; the person in the footer; the
// width and the collapsed state kept on the server for each person.
import type { ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useStore } from "zustand";
import { Brand, NavIcon, NavItem, SectionDivider, Sidebar, UserCard, useShell } from "nex-shared";

import { useFrame } from "../../frame/FrameContext";
import { InstallationCustomer } from "../../frame/installation";
import { personName, roleLabel } from "../../frame/people";
import { useBackendVersion, versionLine } from "../../frame/version";
import type { NavEntry } from "../../manifest";
import { MODULES } from "../../modules";
import { guided } from "../../guide/catalog";
import { gettingStartedPlace, TEMPLATE_PLACES } from "./places";
import { useKitT } from "../../i18n";

export function useIsActive() {
  const { pathname } = useLocation();
  return (path: string) => (path === "/" ? pathname === "/" : pathname === path || pathname.startsWith(`${path}/`));
}

export function CountedEntry({ entry, active, onClick }: { entry: NavEntry; active: boolean; onClick: () => void }) {
  const t = useKitT();
  const count = entry.useCount?.() ?? undefined;
  return <NavItem icon={<NavIcon glyph={entry.icon} />} label={t(entry.label)} active={active} onClick={onClick} count={count ?? undefined} />;
}

/** DEV-257: an entry only some people have — its hook decides; not shown until it says yes. */
export function VisibleEntry({ entry, children }: { entry: NavEntry & { useVisible: () => boolean | null | undefined }; children: ReactNode }) {
  return entry.useVisible() === true ? <>{children}</> : null;
}

export function NsvSidebar() {
  const t = useKitT();
  const { manifest, api, user, isAdmin, onLogout, frontendVersion, layout: store } = useFrame();
  const layout = useStore(store, (s) => s.layout);
  const saveLayout = useStore(store, (s) => s.save);
  const navigate = useNavigate();
  const isActive = useIsActive();
  const backendVersion = useBackendVersion(api);
  // On a narrow screen the panel is the shell's drawer and is never collapsed to icons.
  const { narrow } = useShell();
  const railCollapsed = layout?.sidebar_collapsed ?? false;
  const limit = layout?.limits.sidebar_width;

  const name = personName(user) || user?.email || "";
  const footer = (
    <UserCard
      initials={name ? name.slice(0, 1).toUpperCase() : "?"}
      name={name || "—"}
      subtitle={roleLabel(user?.role, t)}
      onLogout={onLogout}
    />
  );

  const entry = (place: { path: string; label: string; icon: string }) => (
    <NavItem
      key={place.path}
      icon={<NavIcon glyph={place.icon} />}
      label={t(place.label)}
      active={isActive(place.path)}
      onClick={() => navigate(place.path)}
    />
  );
  const modules = manifest.modules.flatMap((id) => (MODULES[id] ? [MODULES[id]] : []));
  const ownEntries = manifest.nav.filter((e) => !e.adminOnly || isAdmin);

  return (
    <Sidebar
      collapsed={railCollapsed && !narrow}
      onToggleCollapse={() => void saveLayout({ sidebar_collapsed: !railCollapsed })}
      logo={<Brand initials={manifest.initials} name={manifest.name} version={versionLine(backendVersion, frontendVersion)} />}
      footer={footer}
      dense
      width={layout?.sidebar_width ?? undefined}
      // The default width is kept as „none chosen“ — it then follows the default if that ever changes.
      onWidthChange={limit ? (w) => void saveLayout({ sidebar_width: w === limit.default ? null : w }) : undefined}
      minWidth={limit?.min}
      maxWidth={limit?.max}
      defaultWidth={limit?.default}
    >
      {/* DEV-377: whom this installation serves — named at the top of the panel; folded to icons it has no room. */}
      {(!railCollapsed || narrow) && <InstallationCustomer className="px-3 pb-1.5 pt-0.5" />}
      {manifest.overviewVisible ? (
        // DEV-368: Prehľad only for those the app says see it — like its own entries.
        <VisibleEntry key={TEMPLATE_PLACES.overview.path} entry={{ ...TEMPLATE_PLACES.overview, useVisible: manifest.overviewVisible }}>
          {entry(TEMPLATE_PLACES.overview)}
        </VisibleEntry>
      ) : (
        entry(TEMPLATE_PLACES.overview)
      )}
      {entry(gettingStartedPlace(guided(manifest)))}
      {modules.map((m) => entry(m))}
      {ownEntries.map((e) => {
        const shown = e.useCount ? (
          <CountedEntry key={e.path} entry={e} active={isActive(e.path)} onClick={() => navigate(e.path)} />
        ) : (
          entry(e)
        );
        const { useVisible } = e;
        return useVisible ? (
          <VisibleEntry key={e.path} entry={{ ...e, useVisible }}>
            {shown}
          </VisibleEntry>
        ) : (
          shown
        );
      })}
      {entry(TEMPLATE_PLACES.updates)}
      <SectionDivider />
      {entry(TEMPLATE_PLACES.settings)}
    </Sidebar>
  );
}
