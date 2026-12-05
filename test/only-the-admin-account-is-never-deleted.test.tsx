// DEV-638 — the Director, 05.12.2026, after a mistyped account „yoltan“ in NEX Manager could not be deleted: „Opravíme
// pravidlo: jediný účet, ktorý sa nebude dať mazať je "admin" ostatné áno“. It replaces DEV-439's „the admin is never
// offered for deletion“: another admin is deleted like anyone; the account admin and one's own account are not.
import { screen, within, fireEvent } from "@testing-library/react";

import { ADMIN, PLAIN_USER, renderApp } from "./helpers";

const OTHER_ADMIN = { ...ADMIN, id: "u3", username: "peter", email: "peter@firma.sk", first_name: "Peter", last_name: "Veľký" };
const ACCOUNT_ADMIN = { ...ADMIN, id: "u4", username: "admin", email: "admin@firma.sk", first_name: "Admin", last_name: "" };
const EVA = { ...PLAIN_USER, email: "eva@firma.sk" };

async function openUsers() {
  renderApp({ path: "/settings", user: ADMIN, answers: { "GET /users": [ADMIN, EVA, OTHER_ADMIN, ACCOUNT_ADMIN] } });
  fireEvent.click(await screen.findByRole("tab", { name: "Používatelia" }));
  await screen.findByText("admin@firma.sk");
}

function offersDelete(email: string): boolean {
  const row = screen.getByText(email).closest("tr") as HTMLElement;
  return within(row).queryByTitle("Vymazať") !== null;
}

describe("Používatelia — who can be deleted (DEV-638)", () => {
  it("everyone but the account admin and oneself — another admin too", async () => {
    await openUsers();

    expect(
      Object.fromEntries(
        ["jan@firma.sk", "eva@firma.sk", "peter@firma.sk", "admin@firma.sk"].map((e) => [e, offersDelete(e)]),
      ),
    ).toEqual({ "jan@firma.sk": false, "eva@firma.sk": true, "peter@firma.sk": true, "admin@firma.sk": false });
  });
});
