// The catalog of steps Sprievodca leads a person through (nex-app-kit, KONTRAKT.md → Sprievodca): every important
// action of the app, each screen of the left panel with at least one step. A step says what the person does, on which
// screen (path), with which button — the button carries {...guideTarget("<id>")} — what has to be done first
// (requires), and asks the app's own interface whether it can be done now (isAvailable) and whether it is done
// (isDone). Sprievodca composes a path only from these steps; until there is one, the frame keeps „Ako začať“.
//
//   {
//     id: "area.create",
//     title: "guide.area.create.title",          // keys of the app's texts (src/locales)
//     hint: "guide.area.create.hint",
//     screen: "guide.area.create.screen",
//     path: () => "/areas",
//     isDone: async () => (await areas()).length > 0,
//   },
import type { GuideCatalog } from "nex-app-kit";

export const guide: GuideCatalog = { steps: [] };
