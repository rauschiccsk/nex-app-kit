import { A as AppManifest, W as WebAccountRead, S as StandardApi, U as UserLayout, a as UserLayoutChanges, C as CurrentUser, T as TemplateId } from './standard-api-BbWHEqFt.js';
export { b as ADMIN_ROLE, c as ADMIN_USERNAME, d as AgentModelOption, e as AgentRole, f as AgentSettingRead, g as AiConfig, h as AppAuthMode, i as AppManifestInput, E as EndpointId, j as EndpointScope, G as GettingStartedRead, k as GuideCatalog, l as GuideStep, m as GuideSubjectKind, H as HealthRead, L as LayoutLimit, M as ManifestError, N as NAV_LABEL_MAX, n as NavEntry, o as NewUser, P as PASSWORD_MIN_LENGTH, p as ProfileChanges, q as STANDARD_ENDPOINTS, r as STANDARD_ROLES, s as TEMPLATE_IDS, t as TEMPLATE_PATHS, u as UserChanges, v as WebAccountAction, w as WebAccountStatus, x as WebRegistration, y as createStandardApi, z as defineApp, B as guideTarget } from './standard-api-BbWHEqFt.js';
import * as react from 'react';
import { ReactNode, ComponentType } from 'react';
import { ApiClient, PageWidth, DataTableProps, Translate, AppMessages, Language } from 'nex-shared';
import { StoreApi } from 'zustand';

interface ModuleDefinition {
    id: string;
    label: string;
    icon: string;
    /** Where the module's page lives — never one of the template's own paths. */
    path: string;
    page: () => ReactNode;
}
declare const MODULES: Readonly<Record<string, ModuleDefinition>>;

interface TemplateAppProps {
    manifest: AppManifest;
    /** The app's API client; by default one for the same address, prefix /api/v1, with the session cookie. */
    client?: ApiClient;
    /** The frontend's build version (e.g. import.meta.env.VITE_APP_VERSION). */
    frontendVersion?: string;
    /** Prehľad — the app's own overview. */
    overview: ReactNode;
    /** The app's own pages as <Route> elements. */
    children?: ReactNode;
}
declare function TemplateApp({ manifest, client, frontendVersion, overview, children }: TemplateAppProps): react.JSX.Element;

interface WebAppProps {
    manifest: AppManifest;
    /** The web's API client; by default one for the same address, prefix /api/v1, with the session cookie. */
    client?: ApiClient;
    /** The first page of the signed-in person. */
    home: ReactNode;
    /** The web's own pages as <Route> elements — for the signed-in person. */
    children?: ReactNode;
}
interface WebFrame {
    account: WebAccountRead;
    api: StandardApi;
}
/** The account signed in to the web and the standard interface — for the app's own web pages. */
declare function useWebAccount(): WebFrame;
declare function WebApp({ manifest, client, home, children }: WebAppProps): react.JSX.Element;

interface KitPageProps {
    title: ReactNode;
    /** The screen's name for the back link of the next screen, when the title is not plain text. */
    crumb?: string;
    subtitle?: ReactNode;
    actions?: ReactNode;
    width?: PageWidth;
    children?: ReactNode;
}
/** „← <previous screen>“ — nothing on a screen that starts a walk. */
declare function KitBackLink({ label }: {
    label: string;
}): react.JSX.Element | null;
declare function KitPage({ title, crumb, subtitle, actions, width, children }: KitPageProps): react.JSX.Element;

interface ConversationItem {
    id: string | number;
    title: string;
    /** When it was opened or last spoken in — shown under the title as the app writes it. */
    when?: string;
}
interface ConversationListProps {
    items: ConversationItem[];
    activeId?: string | number | null;
    onOpen: (id: ConversationItem["id"]) => void;
    onNew: () => void;
    onRename: (id: ConversationItem["id"], title: string) => Promise<void>;
    onDelete: (id: ConversationItem["id"]) => Promise<void>;
}
/** The person's conversations: open one, start a new one, rename or delete one. */
declare function ConversationList({ items, activeId, onOpen, onNew, onRename, onDelete }: ConversationListProps): react.JSX.Element;
interface ChatMessageProps {
    /** Who speaks: the person, or the agent of the app. */
    author: "person" | "agent";
    children: ReactNode;
}
/** One message of a conversation — the person's on the right, the agent's on the left, in the colours of a
 *  conversation (DEV-700), never in a button's. */
declare function ChatMessage({ author, children }: ChatMessageProps): react.JSX.Element;

declare const TIGHT_ROWS = "[&_th]:px-2 [&_th]:py-1 [&_td]:px-2 [&_td]:py-0.5 [&_td]:leading-tight [&_td_button]:py-0.5 [&_td_input]:py-0.5 [&_td_select]:py-0.5";
declare function KitTable<Row>({ className, ...props }: DataTableProps<Row>): react.JSX.Element;
interface KitFieldsProps {
    rows: {
        label: ReactNode;
        value: ReactNode;
    }[];
}
/** A label–value list of a document header or a summary, as tight as the table. */
declare function KitFields({ rows }: KitFieldsProps): react.JSX.Element;

/** The states of a background work, in the order the contract names them. */
declare const BACKGROUND_WORK_STATES: readonly ["queued", "running", "paused", "failed", "done"];
type BackgroundWorkState = (typeof BACKGROUND_WORK_STATES)[number];
/** A background work as the app's server gives it (KONTRAKT.md, „Práca na pozadí“). */
interface BackgroundWorkRead {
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
declare const BACKGROUND_WORK_FIELDS: readonly ["kind", "state", "done", "total", "started_at", "error_code"];
/** How often a screen asks again while a work runs, and how often the clock of a running work moves. */
declare const REFRESH_WHILE_WORKING_MS = 3000;
interface BackgroundWorkProps {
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
declare function BackgroundWork({ label, work, spent, reason, next, actions }: BackgroundWorkProps): react.JSX.Element;
/** While any of ``works`` runs or waits to start, ``reload`` is called every few seconds — the screen shows the
 * work's progress without the person reloading it; once all ended, it stops. */
declare function useRefreshWhileWorking(works: readonly (BackgroundWorkRead | null | undefined)[], reload: () => void, everyMs?: number): void;

interface LayoutState {
    /** `null` until read from the server; the screen keeps its defaults meanwhile. */
    layout: UserLayout | null;
    load: () => Promise<void>;
    save: (changes: UserLayoutChanges) => Promise<void>;
    /** Another person signs in — nothing of the previous one's layout stays. */
    reset: () => void;
}

interface Frame {
    manifest: AppManifest;
    api: StandardApi;
    /** The signed-in person as the frame knows them now — a change in Moje konto shows at once. */
    user: CurrentUser | null;
    setUser: (user: CurrentUser) => void;
    isAdmin: boolean;
    /** Nothing for an app that has no logout (launched from NEX Manager): the footer then has no logout button. */
    onLogout?: () => void;
    /** The frontend's own version, when the app passes it — the brand then says when it differs from the server's. */
    frontendVersion?: string;
    layout: StoreApi<LayoutState>;
}
declare function useFrame(): Frame;

/** First and last name, else the login; empty when nobody is signed in (the caller chooses the placeholder). */
declare function personName(person: {
    first_name?: string | null;
    last_name?: string | null;
    username: string;
} | null | undefined): string;
/** The role's name in the person's language (DEV-394: `t` from `useKitT`; without one, in Slovak). */
declare function roleLabel(role: string | null | undefined, t?: Translate): string;

/** What a template receives from the app beyond the manifest: its overview page and its own routes. */
interface TemplateProps {
    /** Prehľad — the app's own overview. */
    overview: ReactNode;
    /** The app's pages as `<Route>` elements (paths as in the manifest's entries, e.g. `/areas`, `/areas/:id`). */
    children?: ReactNode;
}

declare const TEMPLATES: Readonly<Record<TemplateId, ComponentType<TemplateProps>>>;

declare const kitSk: {
    "kit.back.to": string;
    "kit.chat.mine": string;
    "kit.chat.new": string;
    "kit.chat.empty": string;
    "kit.chat.rename": string;
    "kit.chat.renameLabel": string;
    "kit.chat.save": string;
    "kit.chat.cancel": string;
    "kit.chat.delete": string;
    "kit.chat.deleteConfirm": string;
    "kit.chat.deleteYes": string;
    "kit.error.reload": string;
    "kit.error.text": string;
    "kit.error.title": string;
    "kit.guide.failed": string;
    "kit.guide.none": string;
    "kit.guide.noServer": string;
    "kit.login.failed": string;
    "kit.login.identity": string;
    "kit.login.loading": string;
    "kit.notFound.back": string;
    "kit.notFound.text": string;
    "kit.notFound.title": string;
    "kit.password.failed": string;
    "kit.password.mismatch": string;
    "kit.password.submit": string;
    "kit.password.title": string;
    "kit.password.why": string;
    "kit.place.gettingStarted": string;
    "kit.place.overview": string;
    "kit.place.settings": string;
    "kit.place.updates": string;
    "kit.retry": string;
    "kit.role.admin": string;
    "kit.role.user": string;
    "kit.settings.agentsLoadFailed": string;
    "kit.settings.email": string;
    "kit.settings.fullName": string;
    "kit.settings.loadFailed": string;
    "kit.settings.loginCategory": string;
    "kit.settings.loginCategoryHint": string;
    "kit.settings.managedByManager": string;
    "kit.settings.saveFailed": string;
    "kit.settings.sessionsHint": string;
    "kit.settings.sessionsLoadFailed": string;
    "kit.settings.signedInAs": string;
    "kit.signedOut.managerExpired": string;
    "kit.signedOut.managerLogout": string;
    "kit.signedOut.passwordExpired": string;
    "kit.uat": string;
    "kit.unavailable": string;
    "kit.updates.failed": string;
    "kit.web.accounts.hint": string;
    "kit.web.accounts.loadFailed": string;
    "kit.web.accounts.empty": string;
    "kit.web.accounts.waiting": string;
    "kit.web.accounts.name": string;
    "kit.web.accounts.email": string;
    "kit.web.accounts.status": string;
    "kit.web.accounts.requested": string;
    "kit.web.accounts.actionFailed": string;
    "kit.web.status.pending": string;
    "kit.web.status.active": string;
    "kit.web.status.rejected": string;
    "kit.web.status.disabled": string;
    "kit.web.action.approve": string;
    "kit.web.action.reject": string;
    "kit.web.action.disable": string;
    "kit.web.action.enable": string;
    "kit.web.signIn.title": string;
    "kit.web.signIn.email": string;
    "kit.web.signIn.password": string;
    "kit.web.signIn.submit": string;
    "kit.web.signIn.failed": string;
    "kit.web.signIn.noAccount": string;
    "kit.web.signIn.toRegister": string;
    "kit.web.register.title": string;
    "kit.web.register.firstName": string;
    "kit.web.register.lastName": string;
    "kit.web.register.submit": string;
    "kit.web.register.failed": string;
    "kit.web.register.sent": string;
    "kit.web.register.toSignIn": string;
    "kit.web.signOut": string;
    "kit.web.home": string;
    "kit.place.howTo": string;
    "kit.guiding.name": string;
    "kit.guiding.intro": string;
    "kit.guiding.placeholder": string;
    "kit.guiding.send": string;
    "kit.guiding.thinking": string;
    "kit.guiding.lead": string;
    "kit.guiding.alone": string;
    "kit.guiding.missingNote": string;
    "kit.guiding.invalid": string;
    "kit.guiding.noCatalog": string;
    "kit.guiding.failed": string;
    "kit.guiding.step": string;
    "kit.guiding.show": string;
    "kit.guiding.done": string;
    "kit.guiding.skip": string;
    "kit.guiding.stop": string;
    "kit.guiding.why": string;
    "kit.guiding.reason.unclear": string;
    "kit.guiding.reason.did_otherwise": string;
    "kit.guiding.reason.not_needed": string;
    "kit.guiding.noTarget": string;
    "kit.guiding.finished": string;
    "kit.guiding.helped": string;
    "kit.guiding.yes": string;
    "kit.guiding.no": string;
    "kit.guiding.comment": string;
    "kit.guiding.thanks": string;
    "kit.guiding.idea": string;
    "kit.guiding.ideaPlaceholder": string;
    "kit.guiding.ideaSent": string;
    "kit.guiding.close": string;
    "kit.guiding.newGoal": string;
    "kit.guiding.fb.loadFailed": string;
    "kit.guiding.fb.hint": string;
    "kit.guiding.fb.empty": string;
    "kit.guiding.fb.sessions": string;
    "kit.guiding.fb.done": string;
    "kit.guiding.fb.stopped": string;
    "kit.guiding.fb.missing": string;
    "kit.guiding.fb.guiding": string;
    "kit.guiding.fb.ratings": string;
    "kit.guiding.fb.what": string;
    "kit.guiding.fb.goal": string;
    "kit.guiding.fb.step": string;
    "kit.guiding.fb.detail": string;
    "kit.guiding.fb.when": string;
    "kit.guiding.kind.missing_step": string;
    "kit.guiding.kind.invalid_plan": string;
    "kit.guiding.kind.stuck": string;
    "kit.guiding.kind.not_detected": string;
    "kit.guiding.kind.no_target": string;
    "kit.guiding.kind.skipped": string;
    "kit.guiding.kind.stopped": string;
    "kit.guiding.kind.finished": string;
    "kit.guiding.kind.idea": string;
    "kit.guiding.kind.note": string;
    "kit.work.state.queued": string;
    "kit.work.state.running": string;
    "kit.work.state.paused": string;
    "kit.work.state.failed": string;
    "kit.work.state.done": string;
    "kit.work.doneOf": string;
    "kit.work.doneCount": string;
    "kit.work.elapsed": string;
    "kit.work.remaining": string;
    "kit.work.remainingShort": string;
    "kit.work.minutes": string;
    "kit.work.hours": string;
    "kit.work.hoursMinutes": string;
    "kit.work.spent": string;
    "kit.work.current": string;
    "kit.work.seconds": string;
    "kit.work.minutesSeconds": string;
};
type KitMessageKey = keyof typeof kitSk;

/** The template's own catalogs. */
declare const KIT_MESSAGES: AppMessages;
/** The template's catalogs with the app's over them — the app may say a template's text its own way. */
declare function mergeMessages(app: AppMessages | undefined): AppMessages;
/** The translator of the current language that knows the template's texts too. */
declare function useKitT(): Translate;
/** The person's language: their own choice, else the installation's, else the app's first — one it speaks. */
declare function chooseLanguage(offered: readonly Language[], personal: string | null | undefined, installation: string | null | undefined): Language;

export { AppManifest, BACKGROUND_WORK_FIELDS, BACKGROUND_WORK_STATES, BackgroundWork, type BackgroundWorkProps, type BackgroundWorkRead, type BackgroundWorkState, ChatMessage, type ChatMessageProps, type ConversationItem, ConversationList, type ConversationListProps, CurrentUser, type Frame, KIT_MESSAGES, KitBackLink, KitFields, type KitFieldsProps, type KitMessageKey, KitPage, type KitPageProps, KitTable, MODULES, type ModuleDefinition, REFRESH_WHILE_WORKING_MS, StandardApi, TEMPLATES, TIGHT_ROWS, TemplateApp, type TemplateAppProps, TemplateId, type TemplateProps, UserLayout, UserLayoutChanges, WebAccountRead, WebApp, type WebAppProps, chooseLanguage, mergeMessages, personName, roleLabel, useFrame, useKitT, useRefreshWhileWorking, useWebAccount };
