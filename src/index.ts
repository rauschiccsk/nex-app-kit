// nex-app-kit — the frame of an ICC app, chosen by template in the app's manifest (DEV-250, DEV-251).
export { defineApp, ManifestError, NAV_LABEL_MAX, TEMPLATE_PATHS } from "./manifest";
export type { AgentRole, AiConfig, AppAuthMode, AppManifest, AppManifestInput, NavEntry } from "./manifest";
export { MODULES } from "./modules";
export type { ModuleDefinition } from "./modules";
export { TEMPLATE_IDS } from "./templates/ids";
export type { TemplateId } from "./templates/ids";
export {
  ADMIN_ROLE,
  ADMIN_USERNAME,
  PASSWORD_MIN_LENGTH,
  STANDARD_ENDPOINTS,
  STANDARD_ROLES,
  createStandardApi,
} from "./standard-api";
export type {
  AgentModelOption,
  AgentSettingRead,
  CurrentUser,
  EndpointId,
  EndpointScope,
  GettingStartedRead,
  HealthRead,
  LayoutLimit,
  NewUser,
  ProfileChanges,
  StandardApi,
  UserChanges,
  UserLayout,
  UserLayoutChanges,
  WebAccountAction,
  WebAccountRead,
  WebAccountStatus,
  WebRegistration,
} from "./standard-api";
export { TemplateApp } from "./TemplateApp";
// DEV-523: the frame of an app's web (web/) — own accounts signed in by e-mail, a registration the admin decides.
export { WebApp, useWebAccount } from "./web/WebApp";
// DEV-535 — Sprievodca: the catalog of steps an app gives in defineApp, and the mark of a step's button.
export { guideTarget } from "./guide/catalog";
export type { GuideCatalog, GuideStep, GuideSubjectKind } from "./guide/catalog";
export type { WebAppProps } from "./web/WebApp";
export { KitBackLink, KitPage } from "./screens/KitPage";
export { ChatMessage, ConversationList } from "./screens/Conversations";
export type { ChatMessageProps, ConversationItem, ConversationListProps } from "./screens/Conversations";
export type { KitPageProps } from "./screens/KitPage";
export { KitFields, KitTable, TIGHT_ROWS } from "./screens/KitTable";
// DEV-630 — a work in the background, shown the same clear way in every app (KONTRAKT.md, „Práca na pozadí“).
export {
  BACKGROUND_WORK_FIELDS,
  BACKGROUND_WORK_STATES,
  BackgroundWork,
  REFRESH_WHILE_WORKING_MS,
  useRefreshWhileWorking,
} from "./screens/BackgroundWork";
export type { BackgroundWorkProps, BackgroundWorkRead, BackgroundWorkState } from "./screens/BackgroundWork";
export type { KitFieldsProps } from "./screens/KitTable";
export type { TemplateAppProps } from "./TemplateApp";
export { useFrame } from "./frame/FrameContext";
export type { Frame } from "./frame/FrameContext";
export { personName, roleLabel } from "./frame/people";
export { TEMPLATES } from "./templates/registry";
export type { TemplateProps } from "./templates/types";

// DEV-394 — the template's texts in the person's language.
export { chooseLanguage, KIT_MESSAGES, mergeMessages, useKitT } from "./i18n";
export type { KitMessageKey } from "./i18n";
