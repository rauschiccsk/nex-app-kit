// DEV-698 — a conversation with an agent, the same in every app on the template: the person's conversations with
// „Nový rozhovor“, each renamed (the pencil) and deleted (the bin, asked once more) by its owner; and a message drawn
// in the colours of a conversation (DEV-700), never a button's. The server's side is `conversation_routes` (PATCH and
// DELETE over the app's own model). 09.12.2026 the Director: „…nedá sa premenovať alebo zrušiť rozhovor. Chcel by som,
// aby sme to urobili tak, že všade kde bude rozhovor tieto funkcie budú automaticky pridané.“ — „Prompt ktorý som zadal
// má takú istú farbu ako tlačidlo, je to mätúce.“
import { useState, type FormEvent, type ReactNode } from "react";
import { Button, RowDeleteButton, RowEditButton } from "nex-shared";
import { useKitT } from "../i18n";

export interface ConversationItem {
  id: string | number;
  title: string;
  /** When it was opened or last spoken in — shown under the title as the app writes it. */
  when?: string;
}

export interface ConversationListProps {
  items: ConversationItem[];
  activeId?: string | number | null;
  onOpen: (id: ConversationItem["id"]) => void;
  onNew: () => void;
  onRename: (id: ConversationItem["id"], title: string) => Promise<void>;
  onDelete: (id: ConversationItem["id"]) => Promise<void>;
}

/** The person's conversations: open one, start a new one, rename or delete one. */
export function ConversationList({ items, activeId, onOpen, onNew, onRename, onDelete }: ConversationListProps) {
  const t = useKitT();
  const [renaming, setRenaming] = useState<ConversationItem["id"] | null>(null);
  const [name, setName] = useState("");
  const [deleting, setDeleting] = useState<ConversationItem | null>(null);
  const [busy, setBusy] = useState(false);

  const rename = async (event: FormEvent) => {
    event.preventDefault();
    if (renaming === null || !name.trim()) return;
    setBusy(true);
    try {
      await onRename(renaming, name.trim());
      setRenaming(null);
    } finally {
      setBusy(false);
    }
  };
  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try {
      await onDelete(deleting.id);
      setDeleting(null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section
      aria-label={t("kit.chat.mine")}
      className="flex flex-col gap-2 rounded-lg border border-[var(--color-border-default)] bg-[var(--color-surface)] p-2"
    >
      <div className="flex items-center justify-between gap-2 px-1">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-secondary)]">
          {t("kit.chat.mine")}
        </h2>
        <Button size="sm" onClick={onNew}>
          {t("kit.chat.new")}
        </Button>
      </div>
      {items.length === 0 && <p className="px-1 text-sm text-[var(--color-text-muted)]">{t("kit.chat.empty")}</p>}
      <ul className="flex flex-col gap-1">
        {items.map((item) => {
          const active = item.id === activeId;
          if (renaming === item.id) {
            return (
              <li key={item.id}>
                <form onSubmit={(e) => void rename(e)} className="flex flex-col gap-1 rounded-md p-1">
                  <input
                    aria-label={t("kit.chat.renameLabel")}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    maxLength={120}
                    autoFocus
                    className="rounded-md border border-[var(--color-border-default)] bg-[var(--color-canvas)] px-2 py-1 text-sm text-[var(--color-text-primary)]"
                  />
                  <div className="flex gap-2">
                    <Button size="sm" type="submit" disabled={busy || !name.trim()}>
                      {t("kit.chat.save")}
                    </Button>
                    <Button size="sm" variant="ghost" type="button" onClick={() => setRenaming(null)}>
                      {t("kit.chat.cancel")}
                    </Button>
                  </div>
                </form>
              </li>
            );
          }
          return (
            <li
              key={item.id}
              className={`flex items-start gap-2 rounded-md px-2 py-1.5 ${
                active
                  ? "bg-[var(--color-surface-active)] ring-1 ring-[var(--color-accent-primary)]"
                  : "hover:bg-[var(--color-surface-hover)]"
              }`}
            >
              <button
                type="button"
                aria-current={active ? "true" : undefined}
                onClick={() => onOpen(item.id)}
                className="flex min-w-0 flex-1 flex-col text-left"
              >
                <span className="truncate text-sm font-medium text-[var(--color-text-primary)]">{item.title}</span>
                {item.when && <span className="text-xs text-[var(--color-text-muted)]">{item.when}</span>}
              </button>
              <RowEditButton
                label={t("kit.chat.rename")}
                disabled={busy}
                onClick={() => {
                  setDeleting(null);
                  setName(item.title);
                  setRenaming(item.id);
                }}
              />
              <RowDeleteButton label={t("kit.chat.delete")} disabled={busy} onClick={() => setDeleting(item)} />
            </li>
          );
        })}
      </ul>
      {deleting && (
        <div
          role="alertdialog"
          aria-label={t("kit.chat.delete")}
          className="flex flex-col gap-2 rounded-md border border-[var(--color-state-error-fg)]/40 bg-[var(--color-state-error-bg)] p-2"
        >
          <p className="text-sm text-[var(--color-state-error-fg)]">
            {t("kit.chat.deleteConfirm", { title: deleting.title })}
          </p>
          <div className="flex gap-2">
            <Button size="sm" variant="danger" disabled={busy} onClick={() => void remove()}>
              {t("kit.chat.deleteYes")}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setDeleting(null)}>
              {t("kit.chat.cancel")}
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}

export interface ChatMessageProps {
  /** Who speaks: the person, or the agent of the app. */
  author: "person" | "agent";
  children: ReactNode;
}

/** One message of a conversation — the person's on the right, the agent's on the left, in the colours of a
 *  conversation (DEV-700), never in a button's. */
export function ChatMessage({ author, children }: ChatMessageProps) {
  const own = author === "person";
  return (
    <div
      data-author={author}
      className={`max-w-3xl whitespace-pre-wrap rounded-lg border px-3 py-2 text-sm ${
        own
          ? "ml-auto border-[var(--color-chat-own-border)] bg-[var(--color-chat-own-bg)] text-[var(--color-chat-own-fg)]"
          : "border-[var(--color-chat-agent-border)] bg-[var(--color-chat-agent-bg)] text-[var(--color-chat-agent-fg)]"
      }`}
    >
      {children}
    </div>
  );
}
