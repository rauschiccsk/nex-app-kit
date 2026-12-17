// DEV-523 — the frame of an app's web (web/): its own accounts signed in by e-mail, a registration that is a request
// the admin decides in the administration, a top bar with the person and „Odhlásiť sa“, and the app's own web pages
// for whoever is signed in. 26.11.2026 orthodox-register: the priests use the web, the administrator the
// administration. The Director on the proposal (own web accounts, sign-in by e-mail, a request the admin approves):
// „Súhlasím“. The server side is the kit's too (KONTRAKT.md → Web).
import { createContext, useContext, useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { Link, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import {
  AppShell,
  Brand,
  Button,
  Card,
  createApiClient,
  FormField,
  Header,
  I18nProvider,
  Input,
  NavIcon,
  NavItem,
  PasswordInput,
  Sidebar,
  useShell,
  type ApiClient,
} from "nex-shared";

import { dropOpener, followReopen } from "../frame/opener";
import { errorText } from "../frame/people";
import { mergeMessages, useKitT } from "../i18n";
import type { AppManifest, NavEntry } from "../manifest";
import { WalkStartsContext } from "../screens/walkStarts";
import { createStandardApi, type StandardApi, type WebAccountRead } from "../standard-api";
import { CountedEntry, useIsActive, VisibleEntry } from "../templates/nsv-standard/Sidebar";
import { labelAmong } from "../templates/nsv-standard/Topbar";

export interface WebAppProps {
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

const WebFrameContext = createContext<WebFrame | null>(null);

/** The account signed in to the web and the standard interface — for the app's own web pages. */
export function useWebAccount(): WebFrame {
  const frame = useContext(WebFrameContext);
  if (!frame) throw new Error("useWebAccount works inside <WebApp> only");
  return frame;
}

/** DEV-525 — the web's first entry: its first page (the ``home`` of WebApp). */
export const WEB_HOME: NavEntry = { path: "/", label: "kit.web.home", icon: "🏠" };

/** The web's places in its left panel: Úvod, then the web's own entries (its manifest's ``nav``) — no web account is an
 *  administrator, so an entry for administrators only is not the web's. */
export function webPlaces(manifest: AppManifest): NavEntry[] {
  return [WEB_HOME, ...manifest.nav.filter((entry) => !entry.adminOnly)];
}

function defaultClient(): ApiClient {
  return createApiClient({ baseUrl: "", apiPrefix: "/api/v1", getToken: () => null });
}

export function WebApp({ manifest, client, home, children }: WebAppProps) {
  const api = useMemo(() => createStandardApi(client ?? defaultClient()), [client]);
  const messages = useMemo(() => mergeMessages(manifest.messages), [manifest]);
  // DEV-702: the window that opened the web (the cockpit's tab) is let go of as it starts.
  useEffect(() => dropOpener(), []);
  // DEV-780: … and the cockpit's next opening of the web loads in this tab, by its message.
  useEffect(() => followReopen(), []);
  // DEV-525 — where a walk of screens starts (KitPage's way back): the same list on every render, or the back link
  // would note the visit again and again.
  const walkStarts = useMemo(() => webPlaces(manifest).map((place) => place.path), [manifest]);
  // undefined — still asking the server who is signed in; null — nobody.
  const [account, setAccount] = useState<WebAccountRead | null | undefined>(undefined);

  useEffect(() => {
    let alive = true;
    api
      .webMe()
      .then((found) => alive && setAccount(found))
      .catch(() => alive && setAccount(null));
    return () => {
      alive = false;
    };
  }, [api]);

  return (
    <I18nProvider language={manifest.languages[0] ?? "sk"} messages={messages}>
      <div className="min-h-full bg-[var(--color-canvas)] text-[var(--color-text-primary)]">
        {account === undefined ? null : account === null ? (
          <Routes>
            <Route path="/register" element={<RegisterPage manifest={manifest} api={api} />} />
            <Route path="*" element={<SignInPage manifest={manifest} api={api} onSignedIn={setAccount} />} />
          </Routes>
        ) : (
          <WebFrameContext.Provider value={{ account, api }}>
            {/* DEV-525 — the same frame as the administration: the left panel with the web's entries (on a phone behind
                the menu button), the place and the person on top; a screen of the web has KitPage's way back too. */}
            <WalkStartsContext.Provider value={walkStarts}>
              <AppShell
                sidebar={<WebSidebar manifest={manifest} />}
                header={<TopBar manifest={manifest} account={account} onSignedOut={() => setAccount(null)} />}
              >
                <div className="mx-auto w-full max-w-5xl px-4 py-6">
                  <Routes>
                    <Route path="/" element={home} />
                    {children}
                  </Routes>
                </div>
              </AppShell>
            </WalkStartsContext.Provider>
          </WebFrameContext.Provider>
        )}
      </div>
    </I18nProvider>
  );
}

/** DEV-525 — the web's left panel: the app's name, Úvod and the web's own entries, as the administration draws its own
 *  (a count beside an entry, an entry only some see). Folded to icons by the person's click; on a phone a drawer. */
function WebSidebar({ manifest }: { manifest: AppManifest }) {
  const t = useKitT();
  const navigate = useNavigate();
  const isActive = useIsActive();
  const { narrow } = useShell();
  const [collapsed, setCollapsed] = useState(false);
  return (
    <Sidebar
      collapsed={collapsed && !narrow}
      onToggleCollapse={() => setCollapsed((was) => !was)}
      logo={<Brand initials={manifest.initials} name={manifest.name} />}
      dense
    >
      {webPlaces(manifest).map((entry) => {
        const shown = entry.useCount ? (
          <CountedEntry key={entry.path} entry={entry} active={isActive(entry.path)} onClick={() => navigate(entry.path)} />
        ) : (
          <NavItem
            key={entry.path}
            icon={<NavIcon glyph={entry.icon} />}
            label={t(entry.label)}
            active={isActive(entry.path)}
            onClick={() => navigate(entry.path)}
          />
        );
        const { useVisible } = entry;
        return useVisible ? (
          <VisibleEntry key={entry.path} entry={{ ...entry, useVisible }}>
            {shown}
          </VisibleEntry>
        ) : (
          shown
        );
      })}
    </Sidebar>
  );
}

function TopBar({ manifest, account, onSignedOut }: { manifest: AppManifest; account: WebAccountRead; onSignedOut: () => void }) {
  const t = useKitT();
  const { api } = useWebAccount();
  const { pathname } = useLocation();
  const name = [account.first_name, account.last_name].filter(Boolean).join(" ") || account.email;
  return (
    <Header
      left={
        <div className="flex min-w-0 flex-1 items-center gap-1.5 overflow-hidden text-xs text-[var(--color-text-muted)]">
          <span>/</span>
          <span className="truncate text-[var(--color-text-secondary)]">
            {t(labelAmong(pathname, webPlaces(manifest), manifest.name))}
          </span>
        </div>
      }
      right={
        <span className="flex items-center gap-3 text-sm">
          <span className="text-[var(--color-text-secondary)]">{name}</span>
          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              void api.webLogout().finally(onSignedOut);
            }}
          >
            {t("kit.web.signOut")}
          </Button>
        </span>
      }
    />
  );
}

function Centered({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex min-h-full items-start justify-center px-4 py-12">
      <Card className="w-full max-w-sm p-6">
        <h1 className="mb-4 text-lg font-semibold">{title}</h1>
        {children}
      </Card>
    </div>
  );
}

function SignInPage({ manifest, api, onSignedIn }: { manifest: AppManifest; api: StandardApi; onSignedIn: (a: WebAccountRead) => void }) {
  const t = useKitT();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      onSignedIn(await api.webLogin(email.trim(), password));
    } catch (e: unknown) {
      setError(errorText(e, t("kit.web.signIn.failed")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Centered title={`${manifest.name} — ${t("kit.web.signIn.title")}`}>
      <form onSubmit={(e) => void submit(e)} className="space-y-3">
        <FormField label={t("kit.web.signIn.email")} htmlFor="web-email">
          <Input id="web-email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        </FormField>
        <FormField label={t("kit.web.signIn.password")} htmlFor="web-password">
          <PasswordInput id="web-password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </FormField>
        {error && <p role="alert" className="text-sm text-[var(--color-state-error-fg)]">{error}</p>}
        <Button type="submit" disabled={busy || !email.trim() || !password}>
          {t("kit.web.signIn.submit")}
        </Button>
      </form>
      <p className="mt-4 text-sm text-[var(--color-text-secondary)]">
        {t("kit.web.signIn.noAccount")} <Link to="/register" className="underline">{t("kit.web.signIn.toRegister")}</Link>
      </p>
    </Centered>
  );
}

function RegisterPage({ manifest, api }: { manifest: AppManifest; api: StandardApi }) {
  const t = useKitT();
  const [form, setForm] = useState({ first_name: "", last_name: "", email: "", password: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [sent, setSent] = useState(false);
  const set = (field: keyof typeof form) => (value: string) => setForm((prev) => ({ ...prev, [field]: value }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.webRegister({ ...form, email: form.email.trim() });
      setSent(true);
    } catch (e: unknown) {
      setError(errorText(e, t("kit.web.register.failed")));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Centered title={`${manifest.name} — ${t("kit.web.register.title")}`}>
      {sent ? (
        <p role="status" className="text-sm">{t("kit.web.register.sent")}</p>
      ) : (
        <form onSubmit={(e) => void submit(e)} className="space-y-3">
          <FormField label={t("kit.web.register.firstName")} htmlFor="web-first">
            <Input id="web-first" autoComplete="given-name" value={form.first_name} onChange={(e) => set("first_name")(e.target.value)} />
          </FormField>
          <FormField label={t("kit.web.register.lastName")} htmlFor="web-last">
            <Input id="web-last" autoComplete="family-name" value={form.last_name} onChange={(e) => set("last_name")(e.target.value)} />
          </FormField>
          <FormField label={t("kit.web.signIn.email")} htmlFor="web-reg-email">
            <Input id="web-reg-email" type="email" autoComplete="email" value={form.email} onChange={(e) => set("email")(e.target.value)} />
          </FormField>
          <FormField label={t("kit.web.signIn.password")} htmlFor="web-reg-password">
            <PasswordInput id="web-reg-password" autoComplete="new-password" reveal value={form.password} onChange={(e) => set("password")(e.target.value)} />
          </FormField>
          {error && <p role="alert" className="text-sm text-[var(--color-state-error-fg)]">{error}</p>}
          <Button type="submit" disabled={busy || !form.email.trim() || !form.password}>
            {t("kit.web.register.submit")}
          </Button>
        </form>
      )}
      <p className="mt-4 text-sm">
        <Link to="/" className="underline">{t("kit.web.register.toSignIn")}</Link>
      </p>
    </Centered>
  );
}
