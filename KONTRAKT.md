# Štandardné rozhranie servera — nex-app-kit

Každá aplikácia na šablóne nex-app-kit odpovedá na tieto cesty. Rám šablóny (ľavý panel, horná lišta, Ako začať,
Aktualizácie, Nastavenia) volá len ich; serverový balík nex-app-kit (`server/`, Python) ich dodá hotové. Cesty sú pod
predponou `/api/v1`.

Tabuľku nižšie strážia dve skúšky: `test/standard-api.test.ts` ju porovná s tabuľkou `STANDARD_ENDPOINTS`
frontendu a `server/tests/test_contract.py` so skutočnými cestami servera pre každý spôsob prihlásenia, s AI aj bez
nej — cesta, ktorá chýba alebo pribudla len na jednej strane, je červená.

**Kedy cesta existuje:**
- **vždy** — každá aplikácia;
- **heslo** — len aplikácia s vlastným prihlásením (`auth: "password"`); pri spustení z NEX Managera
  (`auth: "manager"`) sú používatelia a ich heslá v NEX Manageri a záložka Používatelia v Nastaveniach nie je;
- **NEX Manager** — len aplikácia spúšťaná z NEX Managera (`auth: "manager"`);
- **AI** — len aplikácia s agentmi (`ai` v manifeste); záložka Agenti v Nastaveniach je len pri nej.

## Cesty

| cesta | kedy | čo robí |
|---|---|---|
| `POST /auth/login` | heslo | Prihlásenie: `username`, `password`; nastaví cookie relácie a vráti prihláseného. |
| `POST /auth/logout` | vždy | Odhlásenie: ukončí reláciu tohto prehliadača. |
| `GET /launch` | NEX Manager | Spustenie z NEX Managera: lístok `lt` v adrese; po overení presmeruje do aplikácie. |
| `POST /launch` | NEX Manager | To isté s lístkom `lt` vo formulári alebo v JSON. |
| `GET /health` | vždy | Stav aplikácie: `status`, `version`, `checks` (napr. `database`). |
| `GET /auth/me` | vždy | Prihlásený používateľ (rovnaké polia ako riadok používateľa, navyše `must_change_password`). |
| `PATCH /auth/me` | heslo | Moje konto: zmena e-mailu, mena a priezviska vlastného účtu. |
| `POST /auth/change-password` | heslo | Zmena vlastného hesla: `new_password` (od v0.17.0 bez súčasného hesla; `current_password` staršieho rámu sa ignoruje). Heslo, ktoré človek má, znovu nevyberie (`KIT-PASSWORD-SAME`). |
| `PUT /auth/language` | heslo | Jazyk prihláseného: `language` (jeden z jazykov aplikácie); vráti prihláseného s jeho jazykom. Spustenej aplikácii jazyk povie NEX Manager. |
| `GET /users` | heslo | Zoznam používateľov (len admin). |
| `POST /users` | heslo | Nový používateľ: `username`, `email`, `password`, `role`, `first_name`, `last_name`, `is_active`, voliteľne `language` (od v0.16.0). |
| `PATCH /users/{id}` | heslo | Úprava používateľa: `email`, `role`, `first_name`, `last_name`, `is_active`, voliteľne `language` (od v0.16.0; bez neho sa jazyk nemení). |
| `DELETE /users/{id}` | heslo | Zmazanie používateľa — aj iného správcu. Nemaže sa len účet `admin` (`KIT-ADMIN`) a vlastný účet (`KIT-SELF`), od v0.28.0 (DEV-638; dovtedy žiadny správca). Na koho ukazujú záznamy aplikácie, ten sa nevymaže (`KIT-USER-IN-USE`). |
| `POST /users/{id}/password` | heslo | Nové heslo človeku (admin): `new_password`. Inému je to inicializačné heslo (pri prihlásení si ho zmení); od v0.17.0 aj sebe — vtedy je to riadne heslo, ostatné prehliadače sa prihlásia znovu, tento ostane. |
| `GET /sessions` | vždy | Relácie — kto je prihlásený, odkedy, naposledy aktívny, prehliadač; `current` = táto. Len relácie, ktoré ešte platia (DEV-753). |
| `DELETE /sessions/{id}` | vždy | Zrušenie relácie — prestane platiť hneď. |
| `GET /system-settings` | vždy | Systémové nastavenia aplikácie: kľúč, hodnota, typ, popis, predvolená hodnota, ponuka (`choices`). |
| `PATCH /system-settings/{key}` | vždy | Zmena jedného nastavenia: `value`; pri nastavení s ponukou len hodnota z nej. |
| `GET /agent-settings` | AI | Model a úsilie pre každú rolu agenta z manifestu. |
| `GET /agent-settings/models` | AI | Modely na výber (rodina — fable, opus, sonnet, haiku —, nikdy verzia; fable od v0.18.0). |
| `PUT /agent-settings/{role}` | AI | Uloženie modelu a úsilia pre rolu: `model`, `effort`. |
| `GET /user-layout` | vždy | Rozloženie obrazovky prihláseného používateľa: `sidebar_width`, `sidebar_collapsed` a hranice šírky `limits.sidebar_width` (`min`, `max`, `default`). |
| `PUT /user-layout` | vždy | Uloženie rozloženia; posielajú sa len zmenené polia, šírka `null` = predvolená, šírka mimo hraníc = 422. |
| `GET /release-notes` | vždy | Aktualizácie: zoznam verzií s textom poznámok k vydaniu (`version`, `released_at`, `markdown`). |
| `GET /getting-started` | vždy | Ako začať: návod k aplikácii v tvare Markdown (`markdown`). |
| `GET /installation` | vždy | Komu inštalácia slúži: `customer` (meno zákazníka) a `environment` (`uat` / `prod`), obe môžu byť `null`; nastavuje ich kokpit pri nasadení (`NEX_CUSTOMER_NAME`, `NEX_ENVIRONMENT`). DEV-394: aj `languages` (jazyky aplikácie z manifestu) a `language` — jazyk inštalácie pre toho, kto si nevybral (`NEX_LANGUAGE`, ak ho aplikácia má, inak jej hlavný). Aj bez prihlásenia. |
| `GET /installation/manifest.webmanifest` | vždy | Popis nainštalovanej aplikácie pre túto inštaláciu — meno so zákazníkom a pri UAT so značkou UAT. Aj bez prihlásenia. |
| `POST /web/auth/register` | web | Žiadosť o konto webu: `email`, `password`, `first_name`, `last_name`; vznikne konto v stave `pending`, ktoré schváli správca; e-mail už použitý vo webe = 409 `KIT-WEB-EMAIL-TAKEN`. |
| `POST /web/auth/login` | web | Prihlásenie do webu: `email`, `password`; nastaví cookie relácie webu `nex_web_session`; čakajúca, zamietnutá či vypnutá žiadosť = 403 (`KIT-WEB-PENDING`, `KIT-WEB-REJECTED`, `KIT-WEB-DISABLED`). |
| `GET /web/auth/me` | web | Konto prihlásené do webu: `id`, `email`, `first_name`, `last_name`, `status`. |
| `POST /web/auth/logout` | web | Odhlásenie z webu v tomto prehliadači. |
| `GET /web-accounts` | web | Správca: kontá webu so stavom (`pending`, `active`, `rejected`, `disabled`). |
| `POST /web-accounts/{id}/approve` | web | Správca schváli čakajúcu žiadosť — konto je aktívne. |
| `POST /web-accounts/{id}/reject` | web | Správca zamietne čakajúcu žiadosť. |
| `POST /web-accounts/{id}/disable` | web | Správca vypne aktívne konto — odhlási ho vo všetkých prehliadačoch. |
| `POST /web-accounts/{id}/enable` | web | Správca znova zapne vypnuté konto. |
| `POST /guide/plan` | Sprievodca | Cesta k cieľu: `message` (cieľ alebo odpoveď na otázku Sprievodcu), `session_id` pri odpovedi, `language`, `catalog` (kroky katalógu so stavom, ktorý obrazovka zmerala) a `subjects` (objekty, na ktoré sa kroky vzťahujú). Odpoveď `kind`: `plan` s krokmi len z katalógu, `question` alebo `missing` (cieľ, na ktorý katalóg krok nemá — zapíše sa do spätnej väzby). |
| `POST /guide/sessions/{id}/progress` | Sprievodca | Priebeh vedenia: `status` `guiding` / `done` / `stopped`, `current_step`, pri ukončení `reason` (`unclear`, `did_otherwise`, `not_needed`). |
| `POST /guide/sessions/{id}/rating` | Sprievodca | Hodnotenie na konci: `rating` `up` / `down`, voliteľne `comment`. |
| `POST /guide/events` | Sprievodca | Čo hlási obrazovka počas vedenia: `kind` `stuck` (človek dlho stojí na kroku), `not_detected` (aplikácia nespoznala hotový krok), `no_target` (tlačidlo kroku na obrazovke nie je), `skipped`, `idea` (nápad na zlepšenie, aj bez rozhovoru). |
| `GET /guide/feedback` | Sprievodca | Správca: ako Sprievodca funguje — súčty rozhovorov (dokončené, ukončené, chýba krok, hodnotenia), posledné rozhovory a udalosti spätnej väzby s cieľom. |


## Web (DEV-523)

Aplikácia s webom (manifest `"web": true`, len s vlastným heslom) má okrem administrácie (`frontend/`, prihlásenie
menom) aj web (`web/`). Web má **vlastné kontá**: prihlasujú sa e-mailom, ktorý je medzi kontami webu jedinečný
(veľké a malé písmená sa nerozlišujú), a nezávisia od kont administrácie — tam môže byť jeden e-mail na viacerých
kontách (DEV-310). Registrácia je **žiadosť**: konto vznikne v stave `pending` a prihlásiť sa dá, až keď ho správca
v administrácii schváli. Relácia webu má vlastné cookie (`nex_web_session`), rovnaký čas nečinnosti a najdlhší čas ako
administrácia a do administrácie neprihlási — ani naopak. Vlastné cesty webu aplikácie sa pýtajú `kit.web_account`.

**Rám webu** (`WebApp`, DEV-525) je ten istý ako rám administrácie: ľavý panel s ponukou — „Úvod“ (prvá stránka webu)
a položky z manifestu webu (`web/app.manifest.json` → `nav`, s počtom aj s položkou len pre niektorých ako
v administrácii; položka len pre správcu na web nepatrí) —, na telefóne za tlačidlom ponuky; hore miesto, meno konta
a „Odhlásiť sa“; obrazovka webu s `KitPage` má cestu späť na predchádzajúcu. Ponuku si web nestavia sám: každá
obrazovka webu bez parametra v ceste má položku v `nav` — stráži to skúška kostry `web/src/test/menu.test.ts`.

## Okno spustené z NEX Managera (DEV-341)

Rám pri štarte zapne pamäť okna (`rememberLaunchWindow` z nex-shared): okno, ktoré otvoril NEX Manager (meno
`nexlaunch_…`), sa pri ďalšom spustení vráti tam, kde ho človek nechal — poloha a veľkosť; nechané na celú obrazovku
sa roztiahne na celú dostupnú plochu (stav „maximalizované“ webová stránka nastaviť nevie). Karta prehliadača ani
náhľad Vizuálu sa nehýbu. Aplikácia nič nedorába; vlastné volanie (NEX Inbox) nič nezdvojí (nex-shared v0.44.1).

## Sprievodca (DEV-535)

Aplikácia má Sprievodcu, kým manifest nepovie `"guide": false` (kokpit ho tak vypne pri špeciálnej aplikácii)
a jej katalóg má aspoň jeden krok — dovtedy ostáva „Ako začať“ s písanou príručkou ako pred Sprievodcom. Človek
v „Ako urobiť“ (namiesto „Ako začať“) alebo v paneli z hornej lišty napíše, čo chce urobiť; Sprievodca pozrie stav
aplikácie, opýta sa, keď cieľ nie je jasný, krátko povie kroky a ponúkne vedenie krok za krokom — otvorí obrazovku
kroku, zvýrazní jeho tlačidlo, povie vetu, čo urobiť, a sám pokračuje, keď je krok hotový. **Kliká vždy človek.**
Cieľ, ktorý je už dosiahnutý (cesta bez kroku), Sprievodca len povie a vedenie neponúkne; vedenie bez kroku nezačne
a prehliadač, ktorý si také vedenie uložil, sa pri načítaní vráti do pokoja — pole na otázku a „Nový cieľ“ sú vždy po
ruke (DEV-754).

Cestu skladá Claude **výhradne z katalógu krokov**, ktorý dáva aplikácia v `defineApp(manifest, { guide: katalóg })`
— v kostre je katalóg vo `frontend/src/guide.ts` (`export const guide: GuideCatalog`), kde ho hľadá aj kontrola kokpitu
(typy `GuideCatalog`, `GuideStep` z `nex-app-kit`); server krok mimo katalógu, neexistujúci objekt aj poradie, ktoré
preskočí potrebný krok, odmietne. Každý krok:

- `id` (malé písmená, číslice, bodky — `etalon.upload`), `title`, `hint` (jedna veta, čo človek urobí), `screen`
  (kde, slovami) — kľúče textov aplikácie alebo text;
- `path(subject)` — adresa obrazovky kroku; tlačidlo kroku nesie `data-guide` s jeho `id` (`{...guideTarget(id)}`),
  inak ho krok menuje v `target`;
- `subject` — druh objektu, na ktorý sa krok vzťahuje (kľúč `subjects` katalógu s `list()` objektov), `requires` —
  kroky, ktoré musia byť hotové predtým;
- `isAvailable(subject)` (nepovinné) a `isDone(subject)` — kontroly nad rozhraním aplikácie; vedenie pokračuje, keď
  `isDone` povie áno.

Chybný katalóg (dvakrát to isté `id`, `requires` na krok, ktorý nie je, `subject`, ktorý katalóg nemá) zastaví
aplikáciu pri štarte, každý problém jednou vetou. Každá dôležitá akcia aplikácie má mať v katalógu krok — inak ju
Sprievodca nevie ukázať a cieľ zapíše ako chýbajúci krok.

**Spätná väzba** (`/guide/feedback`, Nastavenia → Sprievodca pre správcu): cieľ, na ktorý katalóg krok nemá, cesta,
ktorú sa nepodarilo poskladať, človek dlho stojaci na kroku, tlačidlo, ktoré na obrazovke nie je, krok, ktorý aplikácia
nespoznala ako hotový, preskočený krok, prerušené vedenie (a prečo), dosiahnutý cieľ, hodnotenie, nápad na zlepšenie
a poznámka Sprievodcu, čo by pomohlo. Sprievodca volá Clauda cez predplatné inštalácie (`claude.ask`).

## Skúšky servera (DEV-613)
Server kitu nesie doplnok pytest (`nex_app_kit.pytest_plugin`, vstupný bod `pytest11`), ktorý sa načíta v každej
aplikácii s nainštalovaným kitom. Pri súbežnom behu (`pytest-xdist`) dá každej časti vlastnú databázu skúšok: premenná
končiaca na `TEST_DATABASE_URL` menuje `<databáza>_gw<n>` skôr, než ju prečíta `conftest.py`. Zelený beh, ktorý
nespustil každú zozbieranú skúšku, zmení na červený. Adresu databázy nevypíše nikdy — nesie heslo.
Kostra `nsv-standard` púšťa skúšky v 8 častiach s rozdelením `worksteal` (DEV-764): voľná časť si vezme
skúšky, ktoré ešte čakajú v zaneprázdnenej časti. `server/tests/test_parallel_tests_and_every_test_ran.py`
beží presne s voľbami kostry.

## Prihlásenie a relácia

- Relácia je v databáze, jedna na prehliadač. Prehliadač má len cookie `nex_session`, ku ktorej sa JavaScript
  nedostane (HttpOnly, SameSite=Lax, Secure); v databáze je len jej odtlačok (SHA-256).
- Relácia skončí po nečinnosti (`auth_session_idle_minutes`, predvolene 480) a najneskôr po
  `auth_session_max_hours` (predvolene 24) — obe sú systémové nastavenia v kategórii Prihlásenie; ďalej odhlásením,
  zrušením v Reláciách, zmenou hesla (ostatné prehliadače) a novým heslom od správcu (všetky).
- Keď relácia skončí úkonom človeka, aplikácia sa to dozvie (`AppKit(on_account_change=…)`, udalosť `AccountEvent`)
  v tej istej transakcii ako úkon: `signed_out` (odhlásenie), `password_changed` (zmena vlastného hesla),
  `password_set` (nové heslo od správcu), `deactivated` (vypnutie účtu), `session_ended` (zrušenie v Reláciách),
  `deleted` (zmazanie používateľa). Uplynutie času ani to, že NEX Manager človeka už nepotvrdí, úkon nie je;
  zmena roly reláciu neukončí. NEX Manager na šablóne podľa toho odhlási človeka aj v aplikáciách spustených z neho.
- **Vlastné heslo:** prvý správca `admin` vznikne z `ADMIN_INITIAL_PASSWORD` a pri prvom prihlásení si heslo musí
  zmeniť. Kým má zmenu hesla pred sebou, otvorí len `GET /auth/me`, `POST /auth/change-password` a odhlásenie; ostatné
  vráti 403 s kódom `KIT-PASSWORD-CHANGE`. Po 5 zlých heslách za sebou čaká účet 15 minút (429).
- **NEX Manager:** lístok podpísaný kľúčom `MANAGER_LAUNCH_SIGNING_KEY` (`iss=nex-manager`, `aud` = modul,
  `deploy`, `purpose=module-launch`, najviac 60 s) platí raz. Kto človek je a či má k modulu prístup, povie NEX
  Manager (`NEX_MANAGER_BASE_URL`, `NEX_MANAGER_API_KEY`) pri spustení a znova každých 5 minút; keď ho už nepotvrdí,
  relácia skončí. Ľudia sú v aplikácii len ako zrkadlo z NEX Managera.
- Bez relácie vráti každá cesta okrem verejných 401 s kódom `KIT-AUTH-REQUIRED`; veta pri spustení z NEX Managera
  povie, že aplikáciu treba otvoriť znova z neho.
- Požiadavku, ktorá niečo mení a prišla zo stránky inej adresy, server odmietne (403 `KIT-ORIGIN`).
- Verejné sú len `GET /health`, `GET /release-notes` a prihlásenie či spustenie. Stav servera odpovedá aj na `/health`
  mimo predpony `/api/v1` — pýtajú sa tam sondy kokpitu a Docker.

## Roly a oprávnenia

Aplikácia má dve roly: `admin` (Správca) a `user` (Používateľ). Dĺžku hesla šablóna neobmedzuje — odmietne len prázdne heslo (`KIT-PASSWORD-EMPTY`, `PASSWORD_MIN_LENGTH` = 1); heslo dlhšie ako 72 bajtov sa pred bcryptom zhustí cez SHA-256.

- **Používatelia** a nové heslo inému — len `admin`.
- **Systémové nastavenia** vidí každý, mení len `admin`; zmena platí najneskôr do 30 sekúnd (tak to hovorí aj panel Systém).
- **Agenti** platia pre celú aplikáciu — vidí a mení ich len `admin`. O každej zmene modelu či úsilia sa aplikácia
  dozvie (`AppKit(on_agent_change=…)`, starú a novú `AgentChoice`) v tej istej transakcii ako uloženie (od v0.41.0).
- **Relácie** — `admin` vidí a ruší všetky, `user` vidí len svoje. Zoznam ukazuje len relácie, ktoré ešte platia; relácia,
  ktorej uplynula nečinnosť alebo najdlhší čas, sa v ňom neukáže a pri ďalšom prihlásení kohokoľvek sa zmaže (DEV-753).
- **Ako začať** vidí každý prihlásený.
- **Moje konto** a **rozloženie** patria vždy prihlásenému — v ceste nie je id, nikto nečíta ani nemení cudzie.

## Tvar odpovedí

Polia používateľa, relácie a systémového nastavenia sú tie, ktoré zobrazujú panely Nastavení v nex-shared
(`UserRead`, `UserSessionRead`, `SystemSettingRead`); ostatné tvary opisujú typy v `src/standard-api.ts`.
Chyba prichádza v tvare `{"detail": "…", "code": "KIT-…"}`: `detail` je veta pre človeka po slovensky, `code` pre
záznamy a skúšky. Neúspešné spustenie z NEX Managera skončí v prehliadači stránkou s tou istou vetou.

Systémové nastavenie nesie `choices`: `null` bez ponuky, inak zoznam `{value, label}` z ponuky aplikácie (napríklad
skupiny z NEX Managera); prázdny zoznam znamená, že aplikácia ponuku teraz nevie načítať. Zmena na hodnotu mimo ponuky
je `422 KIT-INVALID`, zmena, keď sa ponuka nedá načítať, `503 KIT-UNAVAILABLE`.

## Údaje na viacerých obrazovkách

Údaj zo servera, ktorý ukazuje viac obrazoviek naraz (prihlásený človek, vybraná vec, zoznam, ktorý načíta jedna
obrazovka a mení iná), drží aplikácia na jednom mieste — v spoločnom úložisku (zustand) alebo v ráme. Toto miesto sa
prihlási k zmenám servera (`onServerChange` z nex-shared: klient oznámi každú úspešnú zmenu, jej metódu a cestu) a po
zmene, ktorej sa týka, sa samo obnoví — obrazovka, ktorá údaj mení, nemusí vedieť, kto ho ešte ukazuje. Rám to robí pre
prihláseného človeka (Moje konto, ľavý panel, „Prihlásený ako“). 05.11.2026 NEX Manager: e-mail zmenený
v Používateľoch, Moje konto ukazovalo starý, kým sa stránka neobnovila (DEV-311).

Každé spoločné úložisko sa k zmenám prihlási, alebo v svojom súbore jedným riadkom povie, prečo nemusí — po anglicky,
ako celý kód aplikácie:

- `Copy of server data: none — <čo drží namiesto toho>` (napríklad svetlý či tmavý režim, ktorý žije len v prehliadači);
- `Copy of server data: changed only by this store — <prečo ho žiadna iná obrazovka nemení>`.

Kostra má stráž `src/test/shared-copies.test.ts`: úložisko bez prihlásenia aj bez tohto riadku je chyba skúšok. Stráž
nehádá, ktoré úložisko číta zo servera — jej prvá podoba to hádala a prehliadla úložisko, ktoré načíta údaje cez vlastnú
pomocnú funkciu (DEV-316).

## Práca na pozadí (DEV-630)

Práca, ktorá beží na pozadí dlhšie ako pár sekúnd (import, prevod, rozpoznanie, spracovanie AI, párovanie, výpočet,
export), sa ukazuje prvkom `BackgroundWork` z nex-app-kit — na obrazovke, kde ju človek spustil, aj na Prehľade
aplikácie, kým beží a keď skončí. Človek bez otázky vidí, **že sa pracuje** (pohyblivý znak), **koľko je hotové
z koľkých, ako dlho to beží a koľko asi zostáva**, čo práca minula (`spent`, pri AI) a ako skončila — pri chybe
dôvod a ďalší krok. 05.12.2026 Orthodox Hermenia: párovanie bežalo 19 minút a 181-krát volalo Clauda, obrazovka
ukazovala len „Párovanie“ a „100 / 100“ (DEV-630).

- Server dá prácu v tvare nižšie (`nex_app_kit.BackgroundWork`); úloha priebežne zapisuje `done` a `total`, len čo
  vie, koľko jej toho čaká — bez nich prvok ukáže len pohyb a čas.
- Obrazovka povie svojimi slovami, čo beží (`label`), prečo práca zlyhala (`reason` podľa `error_code`) a čo má
  človek urobiť ďalej (`next`); tlačidlá práce (prerušiť, pokračovať, skúsiť znova) dá do `actions`.
- Kým práca beží alebo čaká, obrazovka sa pýta servera sama — `useRefreshWhileWorking([práca], obnov)` každé
  3 sekundy; keď skončí, prestane.
- Tlačidlo, ktoré prácu spúšťa, sa počas behu neponúka.

| pole | hodnota | čo znamená |
|---|---|---|
| `kind` | text | Druh práce — kód aplikácie (`pair_collection`); obrazovka podľa neho povie, čo beží. |
| `state` | `queued` / `running` / `paused` / `failed` / `done` | Čaká na spustenie, beží, prerušená, zlyhala, hotová. |
| `done` | celé číslo alebo `null` | Koľko je hotové; `null`, kým práca nevie počítať. |
| `total` | celé číslo alebo `null` | Z koľkých; `null`, kým to práca nevie. |
| `started_at` | čas ISO 8601 alebo `null` | Kedy začala — z neho prvok počíta, ako dlho beží a koľko asi zostáva. |
| `error_code` | text alebo `null` | Pri `failed` kód chyby aplikácie; vetu k nemu povie obrazovka. |

Tabuľku strážia `test/background-work.test.tsx` (polia a stavy prvku) a `server/tests/test_background_work.py`
(polia a stavy tvaru servera).

## Otázka do AI chráni údaje (DEV-707)

Aplikácia sa pýta Clauda **len cez `kit.ask(...)`** — rovnaké parametre ako `claude.ask` (rodina, `system`, `schema`,
obrázky, čas) a navyše ochrana údajov. Pred odoslaním sa každý chránený údaj otázky aj pokynu nahradí značkou
(`[OSOBA-0012]`, `[FIRMA-0007]`, `[EMAIL-0003]`, `[IBAN-0001]`, `[TELEFON-…]`, `[RC-…]`, `[ICO-…]`, `[DIC-…]`,
`[ICDPH-…]`, `[ADRESA-…]`, `[HESLO-…]`); tabuľka značiek (`kit_pseudonyms`) je v databáze aplikácie a nikdy neodchádza.
Odpoveď — text aj štruktúrované údaje — sa vráti s hodnotami; `answer.protected` povie, koľko údajov akého druhu sa
nahradilo. GDPR chráni údaje fyzických osôb, názov firmy a IČO sú obchodné tajomstvo — chránia sa oboje.

- **Čo sa nahradí:** hodnoty stĺpcov, ktoré manifest menuje v `protected`
  (`[{"table": "suppliers", "column": "name", "kind": "company"}]`; druhy `person`, `company`, `address`, `email`,
  `phone`, `iban`, `birth_number`, `ico`, `dic`, `ic_dph`), hodnoty, ktoré dá kód (`known={"person": [...]}`), a všetko,
  čo sa pozná podľa tvaru: rodné číslo s platným dátumom a kontrolou, IBAN s kontrolnými číslicami, e-mail, telefón,
  IČO, DIČ a IČ DPH s pomenovaním, heslo, kľúč či token. Meno, ktoré aplikácia nepozná, sa nájsť nedá — ľudí a firmy
  dá aplikácia zo svojich tabuliek. Údaj sa nájde v každom zápise (DEV-759): tak, ako je, v JSON (aj s `\u00e1`), v JSON
  v JSON, v repr Pythonu, a hodnota zo zoznamu aj s inými medzerami, tabulátormi či novými riadkami. Text preto môže
  kód skladať akokoľvek — značka nahradí celý zápis a JSON ostane platný.
- **Strážca:** keď po nahradení v otázke chránený údaj ostal, neodíde — `ClaudeFailure` s kódom `protected_data_left`
  a vetou pre človeka.
- **Výnimka len s dôvodom v kóde:** `kit.ask(..., unprotected="obraz faktúry sa zameniť nedá")` — otázka ide tak, ako
  je; záznam povie dôvod, nikdy text. Obrázok bez výnimky sa odmietne, zameniť sa nedá.
- **Na vlastné potreby** (kontrola pred uložením, prehľad pre správcu): `nex_app_kit.protected.find(text, known)`
  a `protected.kinds(text, known)` — druhy a počty, nikdy hodnoty.
- **Uzamknutie (DEV-746):** proces Claude Code dostane z prostredia servera len premenné z `claude.PASSED_ENVIRONMENT`
  (`PATH`, `LANG`) a k nim vlastnú prázdnu konfiguráciu (`HOME`, `CLAUDE_CONFIG_DIR`) a kód predplatného — adresa
  databázy ani kľúče aplikácie sa doň nedostanú. Ďalej bez nástrojov, bez MCP, bez uloženého sedenia, v prázdnom
  dočasnom priečinku, s časovým stropom. Kontrola uzamknutia v aplikácii číta `claude.PASSED_ENVIRONMENT`, nie kópiu.
- **Úsilie (DEV-746):** `kit.ask(..., effort="high")` — hodnota z Nastavenia → Agenti (`kit.agent_choice(rola).effort`,
  hodnoty `claude.EFFORTS`); bez nej úsilie Claude Code.
- **Otázka, ktorá zabudne svoje značky (DEV-746):** `kit.ask(..., forget_marks=True)` — po spätnom preklade, aj po
  zlyhaní otázky, sa jej značky zmažú, ak ich práve nepoužíva iná bežiaca otázka a nedala ani nepoužila ich otázka, ktorá
  si značky drží (bez voľby — značky ostávajú natrvalo ako doteraz). Po páde procesu ich zmaže najbližšia otázka, keď
  uplynie časový strop otázky a minúta navyše (`kit_pseudonym_uses`, migrácia `kit_0008`). Na výsledok sa dá spoľahnúť
  aj pri súbežných otázkach: zápis a mazanie značiek sa striedajú pod zámkom databázy.
- **Sprievodca (DEV-746)** sa pýta cez `kit.ask` so zabúdaním značiek a najviac jedna jeho otázka beží naraz
  v procese; ďalšia počká `guide.TURN_WAIT_SECONDS`, potom človek dostane vetu „Sprievodca práve odpovedá inému —
  skúste to o chvíľu.“ (`KIT-GUIDE-BUSY`).

Strážia to `server/tests/test_protected_data_never_reaches_claude.py`,
`server/tests/test_protected_data_is_found_in_any_spelling.py`
a `server/tests/test_a_question_to_ai_is_locked_down_and_forgets_its_marks.py`.

## Dokumenty aplikácie

- Verzia aplikácie: server hlási `APP_VERSION`, ktorú dodá kokpit pri nasadení; bez nej najnovšiu verziu z poznámok
  k vydaniu (`nex_app_kit.docs.newest_version`). Číslo verzie do kódu nezapisuj — prvé PROD premenuje poznámky na 1.0.0
  a zapísané číslo by ostalo staré.
- Aktualizácie: `docs/specs/versions/v<verzia>/RELEASE_NOTES.md`, dátumy v
  `docs/specs/versions/release-dates.json` (`{"v1.4.2": "2026-10-28"}`); úvodný nadpis s verziou sa vynechá.
- Ako začať: `docs/AKO_ZACAT.md` — návod pre človeka, ktorý aplikáciu ešte nevidel.
- Iné jazyky (od v0.16.0, DEV-415): oba dokumenty sú v hlavnom jazyku aplikácie; vedľa nich súbor jazyka —
  `RELEASE_NOTES.hu.md`, `AKO_ZACAT.en.md` — dostane človek, ktorý číta v tom jazyku. Kde chýba, ukáže sa hlavný súbor.

## Jazyk (DEV-394)

- Aplikácia hovorí jazykmi z manifestu (`languages`, hlavný prvý; bez neho len slovenčina) — šablóna pozná `sk`, `hu`
  a od v0.15.0 `en` (DEV-398). Rám šablóny, nex-shared aj server šablóny majú katalógy týchto jazykov; aplikácia pridá svoje texty (`defineApp(data, { messages })`).
- Jazyk človeka: jeho voľba (`kit_users.language`, `PUT /auth/language`; pri spustení z NEX Managera ho povie Manager
  v identite — pole `language`), inak jazyk inštalácie (`NEX_LANGUAGE`), inak hlavný jazyk aplikácie.
- Klient (nex-shared ≥ 0.37.0) pošle jazyk pri každej požiadavke v hlavičke `Accept-Language`; server podľa nej píše
  hlášky (`{"detail": …}`) — ak ten jazyk aplikácia nemá, jazykom inštalácie.
- Vlastné hlášky servera aplikácie (od v0.16.0, DEV-415): katalóg pre každý jazyk aplikácie v `backend/app/locales/<jazyk>.json`
  (kľúče `app.…`, hlavný jazyk je zdroj kľúčov, hodnoty v `{…}` rovnaké vo všetkých jazykoch), načítané
  `load_server_messages` a odovzdané `AppKit(server_messages=…)`. Odmietnutie `KitError(409, "APP-…", "app.server.…",
  params={…})` server povie v jazyku človeka; záznam ostane po slovensky (bez slovenčiny v hlavnom jazyku). Katalóg, ktorý
  nesedí s hlavným, aplikáciu nespustí. Vlastnú výnimku aplikácia preloží `tr(request_language(request), kľúč, hodnoty)`.
- Správca mení jazyk človeka v Nastavenia → Používatelia (od v0.16.0, DEV-415): stĺpec Jazyk a voľba v úprave človeka;
  človek, ktorý si jazyk nevybral, ostáva bez neho a nasleduje jazyk inštalácie.
- Rám nastaví jazyk stránky (`lang` na `<html>`) podľa jazyka, ktorým obrazovky práve hovoria (od v0.16.0).
