// The frame around every page of „NSV štandard“: the left panel, the top bar, and the page in between.
import { useEffect } from "react";
import { Outlet } from "react-router-dom";
import { useStore } from "zustand";
import { AppShell, applyTheme } from "nex-shared";

import { useFrame } from "../../frame/FrameContext";
import { guided } from "../../guide/catalog";
import { GuideLayer } from "../../guide/GuidePanel";
import { InstallationBand } from "../../frame/installation";
import { PageErrorBoundary } from "./PageErrorBoundary";
import { NsvSidebar } from "./Sidebar";
import { NsvTopbar } from "./Topbar";

export function NsvShell() {
  const { user, layout, manifest } = useFrame();
  const load = useStore(layout, (s) => s.load);
  const reset = useStore(layout, (s) => s.reset);
  const theme = useStore(layout, (s) => s.layout?.theme ?? null);
  const userId = user?.id;

  // The person's own layout — read once per signed-in person; nothing of the previous person's stays.
  useEffect(() => {
    reset();
    if (userId) void load();
  }, [userId, load, reset]);

  // DEV-642 — the person's colour theme on top of light and dark, kept with their layout; „Základná“ until it is read
  // and for whoever chose none.
  useEffect(() => applyTheme(theme), [theme]);

  return (
    <AppShell sidebar={<NsvSidebar />} header={<NsvTopbar />} topBanner={<InstallationBand />}>
      <PageErrorBoundary>
        <Outlet />
      </PageErrorBoundary>
      {/* DEV-535: Sprievodca beside any screen — its panel and the card that leads step by step. */}
      {guided(manifest) && <GuideLayer />}
    </AppShell>
  );
}
