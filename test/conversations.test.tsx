/**
 * DEV-698 — a conversation with an agent, the same in every app on the template: the person's conversations, each
 * renamed and deleted (asked once more) by its owner. DEV-700 — a message in the colours of a conversation, never a
 * button's. 09.12.2026 the Director: „…nedá sa premenovať alebo zrušiť rozhovor. Chcel by som, aby sme to urobili tak,
 * že všade kde bude rozhovor tieto funkcie budú automaticky pridané.“ — „Prompt ktorý som zadal má takú istú farbu ako
 * tlačidlo, je to mätúce.“
 */
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { ChatMessage, ConversationList } from "../src/screens/Conversations";

const ITEMS = [
  { id: 1, title: "Nový rozhovor", when: "9. 12. 2026 13:45" },
  { id: 2, title: "Pohľadávky po splatnosti" },
];

function list(over: Partial<Parameters<typeof ConversationList>[0]> = {}) {
  const props = {
    items: ITEMS,
    activeId: 1,
    onOpen: vi.fn(),
    onNew: vi.fn(),
    onRename: vi.fn(() => Promise.resolve()),
    onDelete: vi.fn(() => Promise.resolve()),
    ...over,
  };
  render(<ConversationList {...props} />);
  return props;
}

describe("the person's conversations (DEV-698)", () => {
  it("lists them, the open one marked, and starts a new one", () => {
    const props = list();

    const mine = screen.getByRole("region", { name: "Moje rozhovory" });
    expect(within(mine).getByRole("button", { name: /Nový rozhovor 9\. 12\. 2026/ })).toHaveAttribute("aria-current", "true");
    fireEvent.click(within(mine).getByRole("button", { name: "Nový rozhovor" }));
    expect(props.onNew).toHaveBeenCalled();
    fireEvent.click(within(mine).getByRole("button", { name: /Pohľadávky po splatnosti/ }));
    expect(props.onOpen).toHaveBeenCalledWith(2);
  });

  it("the pencil renames a conversation — the name trimmed, an empty one never sent", async () => {
    const props = list();

    fireEvent.click(screen.getAllByRole("button", { name: "Premenovať rozhovor" })[1]!);
    const field = screen.getByRole("textbox", { name: "Nový názov rozhovoru" });
    expect(field).toHaveValue("Pohľadávky po splatnosti");
    fireEvent.change(field, { target: { value: "   " } });
    expect(screen.getByRole("button", { name: "Uložiť" })).toBeDisabled();
    fireEvent.change(field, { target: { value: "  Výkaz nad 1000 €  " } });
    fireEvent.click(screen.getByRole("button", { name: "Uložiť" }));

    await waitFor(() => expect(props.onRename).toHaveBeenCalledWith(2, "Výkaz nad 1000 €"));
    await waitFor(() => expect(screen.queryByRole("textbox", { name: "Nový názov rozhovoru" })).toBeNull());
  });

  it("the bin asks once more and deletes only on yes", async () => {
    const props = list();

    fireEvent.click(screen.getAllByRole("button", { name: "Zmazať rozhovor" })[0]!);
    const asked = screen.getByRole("alertdialog", { name: "Zmazať rozhovor" });
    expect(asked).toHaveTextContent("Zmazať rozhovor „Nový rozhovor“? Zmazaný rozhovor sa nedá vrátiť.");
    fireEvent.click(within(asked).getByRole("button", { name: "Zrušiť" }));
    expect(props.onDelete).not.toHaveBeenCalled();

    fireEvent.click(screen.getAllByRole("button", { name: "Zmazať rozhovor" })[0]!);
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "Zmazať" }));
    await waitFor(() => expect(props.onDelete).toHaveBeenCalledWith(1));
  });

  it("says when there is none", () => {
    list({ items: [] });

    expect(screen.getByText("Zatiaľ tu nie je žiadny rozhovor.")).toBeInTheDocument();
  });
});

describe("a message of a conversation (DEV-700)", () => {
  it("the person's and the agent's in the colours of a conversation, never the accent of a button", () => {
    render(
      <>
        <ChatMessage author="person">Doklady nad 1000 €</ChatMessage>
        <ChatMessage author="agent">Výkaz je hotový.</ChatMessage>
      </>,
    );

    const person = screen.getByText("Doklady nad 1000 €");
    const agent = screen.getByText("Výkaz je hotový.");
    expect(person.className).toContain("bg-[var(--color-chat-own-bg)]");
    expect(agent.className).toContain("bg-[var(--color-chat-agent-bg)]");
    for (const message of [person, agent]) {
      expect(message.className).not.toMatch(/accent-primary\)\]|bg-primary-|text-white/);
    }
  });

  it("every colour it draws with is one the pinned nex-shared defines", () => {
    render(<ChatMessage author="person">a</ChatMessage>);
    render(<ChatMessage author="agent">b</ChatMessage>);
    const used = [screen.getByText("a"), screen.getByText("b")].flatMap((m) =>
      [...m.className.matchAll(/var\((--color-chat-[a-z-]+)\)/g)].map((found) => found[1]!),
    );
    const tokens = readFileSync(resolve(process.cwd(), "node_modules/nex-shared/dist/tokens.css"), "utf8");

    expect(new Set(used).size).toBe(6);
    for (const token of used) expect(tokens).toContain(`${token}:`);
  });
});
