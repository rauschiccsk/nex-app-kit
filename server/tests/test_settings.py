"""DEV-252 — Systém, Agenti, the person's layout, Aktualizácie, Ako začať and the server's health."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from sqlalchemy import text

from nex_app_kit import SettingDefinition
from nex_app_kit.system_settings import SystemSettings, check_definitions

LIMIT = SettingDefinition(
    key="search_limit",
    default="20",
    value_type="int",
    label="Počet výsledkov",
    description="Koľko výsledkov ukáže hľadanie.",
    min=1,
    max=100,
)
STRICT = SettingDefinition(
    key="search_strict", default="false", value_type="bool", label="Prísne hľadanie", description=""
)
SCORE = SettingDefinition(
    key="search_score", default="0.35", value_type="float", label="Najnižšia zhoda", description=""
)
TITLE = SettingDefinition(
    key="report_title", default="Správa", value_type="string", label="Nadpis správy", description=""
)


def as_admin(make_app, **kwargs):
    app = make_app(**kwargs)
    app.user("spravca", role="admin")
    app.login("spravca")
    return app


# ── Systém ──────────────────────────────────────────────────────────────────────────────────────────
def test_the_list_has_the_app_s_settings_and_the_kit_s_own(make_app):
    app = as_admin(make_app, settings=(LIMIT,))

    rows = app.client.get("/api/v1/system-settings").json()

    assert [r["key"] for r in rows] == ["auth_session_idle_minutes", "auth_session_max_hours", "search_limit"]
    assert rows[2] == {
        "key": "search_limit",
        "value": "20",
        "value_type": "int",
        "label": "Počet výsledkov",
        "description": "Koľko výsledkov ukáže hľadanie.",
        "unit": None,
        "updated_at": None,
        "updated_by": None,
        "updated_by_username": None,
        "is_default": True,
        "choices": None,
    }
    assert rows[0]["unit"] == "minút"


def test_an_admin_changes_a_setting_and_the_app_reads_it_at_once(make_app):
    app = as_admin(make_app, settings=(LIMIT,))
    assert app.kit.settings.get_int("search_limit") == 20

    response = app.client.patch("/api/v1/system-settings/search_limit", json={"value": " 50 "})

    assert response.status_code == 200
    body = response.json()
    assert (body["value"], body["is_default"], body["updated_by_username"]) == ("50", False, "spravca")
    assert app.kit.settings.get_int("search_limit") == 50


def _stored(app, key: str) -> list:
    with app.factory() as db:
        return db.execute(text("SELECT value FROM kit_system_settings WHERE key = :key"), {"key": key}).all()


def test_a_setting_put_back_to_its_default_is_the_default_again(make_app):
    """DEV-779 — UAT NEX DualBook 17.12.2026: the interval put back from 16 to 15 stayed „zmenené — dedo“."""
    told = []
    app = as_admin(
        make_app, settings=(LIMIT,), on_setting_change=lambda db, key, old, new, user: told.append((old, new))
    )
    app.client.patch("/api/v1/system-settings/search_limit", json={"value": "50"})

    body = app.client.patch("/api/v1/system-settings/search_limit", json={"value": " 20 "}).json()

    said = (body["value"], body["is_default"], body["updated_at"], body["updated_by_username"])
    assert said == ("20", True, None, None)
    assert _stored(app, "search_limit") == []
    listed = next(r for r in app.client.get("/api/v1/system-settings").json() if r["key"] == "search_limit")
    assert (listed["value"], listed["is_default"]) == ("20", True)
    assert told == [("20", "50"), ("50", "20")]  # the app still records who put it back
    assert app.kit.settings.get_int("search_limit") == 20


def test_a_setting_saved_with_its_default_before_the_fix_reads_as_the_default(make_app):
    """DEV-779 — a row an older kit kept with the default value reads as the default; the data stays as it is."""
    app = as_admin(make_app, settings=(LIMIT, SCORE))
    with app.factory() as db:
        db.execute(
            text("INSERT INTO kit_system_settings (key, value) VALUES ('search_limit', '20'), ('search_score', '0.5')")
        )
        db.commit()

    rows = {r["key"]: r for r in app.client.get("/api/v1/system-settings").json()}

    assert (rows["search_limit"]["value"], rows["search_limit"]["is_default"]) == ("20", True)
    assert (rows["search_score"]["value"], rows["search_score"]["is_default"]) == ("0.5", False)
    assert _stored(app, "search_limit") == [("20",)]


@pytest.mark.parametrize(
    "definition,value,sentence",
    [
        (LIMIT, "abc", "„Počet výsledkov“ musí byť celé číslo, nie „abc“."),
        (LIMIT, "0", "„Počet výsledkov“ musí byť od 1 do 100."),
        (LIMIT, "101", "„Počet výsledkov“ musí byť od 1 do 100."),
        (LIMIT, "", "„Počet výsledkov“ nesmie byť prázdne."),
        (STRICT, "možno", "„Prísne hľadanie“ je áno alebo nie, nie „možno“."),
        (SCORE, "veľa", "„Najnižšia zhoda“ musí byť číslo, nie „veľa“."),
    ],
)
def test_a_wrong_value_is_said(make_app, definition, value, sentence):
    app = as_admin(make_app, settings=(definition,))

    response = app.client.patch(f"/api/v1/system-settings/{definition.key}", json={"value": value})

    assert response.status_code == 422
    assert response.json()["detail"] == sentence


@pytest.mark.parametrize(
    "definition,value,stored,read",
    [
        (STRICT, "Áno", "true", True),
        (STRICT, "off", "false", False),
        (SCORE, "0,5", "0.5", 0.5),
        (TITLE, "  Mesačná správa ", "Mesačná správa", "Mesačná správa"),
    ],
)
def test_values_are_stored_one_way(make_app, definition, value, stored, read):
    app = as_admin(make_app, settings=(definition,))

    response = app.client.patch(f"/api/v1/system-settings/{definition.key}", json={"value": value})

    assert response.json()["value"] == stored
    getter = {
        "bool": app.kit.settings.get_bool,
        "float": app.kit.settings.get_float,
        "string": app.kit.settings.get_str,
    }
    assert getter[definition.value_type](definition.key) == read


def test_a_user_reads_settings_but_does_not_change_them(make_app):
    app = make_app(settings=(LIMIT,))
    app.user("eva")
    app.login("eva")

    assert app.client.get("/api/v1/system-settings").status_code == 200
    assert app.client.patch("/api/v1/system-settings/search_limit", json={"value": "5"}).status_code == 403


def test_an_unknown_setting_is_said(make_app):
    app = as_admin(make_app)

    response = app.client.patch("/api/v1/system-settings/nieco", json={"value": "1"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Systémové nastavenie „nieco“ aplikácia nemá."


def test_a_change_made_elsewhere_shows_within_30_seconds(factory):
    clock_s = [0.0]
    settings = SystemSettings((LIMIT,), factory, clock=lambda: None, monotonic=lambda: clock_s[0])
    assert settings.get_int("search_limit") == 20
    with factory() as db:
        db.execute(text("INSERT INTO kit_system_settings (key, value) VALUES ('search_limit', '70')"))
        db.commit()

    clock_s[0] = 29.9
    assert settings.get_int("search_limit") == 20
    clock_s[0] = 30.1
    assert settings.get_int("search_limit") == 70


def test_the_app_s_descriptions_are_checked():
    assert check_definitions(
        [
            SettingDefinition(key="auth_vlastne", default="1", value_type="int", label="A", description=""),
            SettingDefinition(key="x", default="1", value_type="int", label="X", description=""),
            SettingDefinition(key="x", default="1", value_type="int", label="X", description=""),
            SettingDefinition(key="y", default="200", value_type="int", label="Y", description="", max=100),
            SettingDefinition(key="z", default="1", value_type="date", label="Z", description=""),  # type: ignore[arg-type]
        ]
    ) == [
        "Kľúč „auth_vlastne“ začína „auth_“ — tie patria šablóne.",
        "Systémové nastavenie „x“ je opísané dvakrát.",
        "Predvolená hodnota „y“ neprejde vlastnou kontrolou: „Y“ musí byť od … do 100.",
        "Systémové nastavenie „z“ má neznámy typ „date“.",
    ]


def test_an_app_with_wrong_descriptions_does_not_start(factory):
    from nex_app_kit import AppKit

    from .conftest import manifest

    bad = SettingDefinition(key="auth_x", default="1", value_type="int", label="X", description="")
    with pytest.raises(ValueError) as caught:
        AppKit(manifest=manifest(), version="1", session_factory=factory, settings=[bad])
    assert "Kľúč „auth_x“ začína „auth_“ — tie patria šablóne." in str(caught.value)


# ── Agenti ──────────────────────────────────────────────────────────────────────────────────────────
def test_each_role_of_the_manifest_has_a_row_empty_until_chosen(make_app):
    app = as_admin(make_app, ai=True)

    rows = app.client.get("/api/v1/agent-settings").json()
    models = app.client.get("/api/v1/agent-settings/models").json()

    assert rows == [
        {"role": "assistant", "model": "", "effort": ""},
        {"role": "reviewer", "model": "", "effort": ""},
    ]
    assert [m["id"] for m in models] == ["fable", "opus", "sonnet", "haiku"]  # DEV-460


def test_an_admin_chooses_model_and_effort_and_the_app_reads_them(make_app):
    app = as_admin(make_app, ai=True)
    assert app.kit.agent_choice("assistant").model is None

    response = app.client.put("/api/v1/agent-settings/assistant", json={"model": "opus", "effort": "high"})

    assert response.json() == {"role": "assistant", "model": "opus", "effort": "high"}
    choice = app.kit.agent_choice("assistant")
    assert (choice.model, choice.effort) == ("opus", "high")
    app.client.put("/api/v1/agent-settings/assistant", json={"model": "", "effort": ""})
    assert app.kit.agent_choice("assistant").model is None


@pytest.mark.parametrize(
    "role,body,status,sentence",
    [
        (
            "assistant",
            {"model": "claude-opus-4"},
            422,
            "Model je jeden z: fable, opus, sonnet, haiku — nie „claude-opus-4“.",
        ),
        (
            "assistant",
            {"effort": "ultracode"},
            422,
            "Úsilie je jedno z: low, medium, high, xhigh, max — nie „ultracode“.",
        ),
        ("tlmocnik", {"model": "opus"}, 404, "Rolu agenta „tlmocnik“ aplikácia nemá."),
    ],
)
def test_a_wrong_agent_choice_is_said(make_app, role, body, status, sentence):
    app = as_admin(make_app, ai=True)

    response = app.client.put(f"/api/v1/agent-settings/{role}", json=body)

    assert response.status_code == status
    assert response.json()["detail"] == sentence


def test_agents_are_the_admin_s(make_app):
    app = make_app(ai=True)
    app.user("eva")
    app.login("eva")

    assert app.client.get("/api/v1/agent-settings").status_code == 403
    assert app.client.put("/api/v1/agent-settings/assistant", json={"model": "opus"}).status_code == 403


def test_an_app_without_ai_has_no_agents(make_app):
    app = as_admin(make_app)

    assert app.client.get("/api/v1/agent-settings").status_code == 404
    with pytest.raises(ValueError):
        app.kit.agent_choice("assistant")


# ── the person's layout ─────────────────────────────────────────────────────────────────────────────
LIMITS = {"sidebar_width": {"min": 180, "max": 360, "default": 224}}


def test_a_new_person_has_the_default_layout_and_its_bounds(make_app):
    app = as_admin(make_app)

    assert app.client.get("/api/v1/user-layout").json() == {
        "sidebar_width": None,
        "sidebar_collapsed": False,
        "theme": None,
        "limits": LIMITS,
    }


def test_only_what_is_sent_changes(make_app):
    app = as_admin(make_app)
    app.client.put("/api/v1/user-layout", json={"sidebar_width": 300})

    response = app.client.put("/api/v1/user-layout", json={"sidebar_collapsed": True})

    assert response.json() == {"sidebar_width": 300, "sidebar_collapsed": True, "theme": None, "limits": LIMITS}
    assert app.client.put("/api/v1/user-layout", json={"sidebar_width": None}).json()["sidebar_width"] is None


@pytest.mark.parametrize("width", [179, 361])
def test_a_width_out_of_bounds_is_refused(make_app, width):
    app = as_admin(make_app)

    response = app.client.put("/api/v1/user-layout", json={"sidebar_width": width})

    assert response.status_code == 422
    assert response.json()["detail"] == "Šírka ľavého panela musí byť od 180 do 360 px."


def test_every_person_has_their_own_layout(make_app):
    app = as_admin(make_app)
    app.client.put("/api/v1/user-layout", json={"sidebar_width": 300, "theme": "ziva"})
    app.user("eva")
    eva = app.other_browser()
    app.login("eva", client=eva)

    assert eva.get("/api/v1/user-layout").json()["sidebar_width"] is None
    assert eva.get("/api/v1/user-layout").json()["theme"] is None


# DEV-642 — the person's colour theme is kept with their layout: the same in the top bar and in Moje konto, on every
# computer. The Director, 06.12.2026: „aby okrem v Nastaveniach bolo možné vybrať theme aj vedľa režimu hore“.
def test_the_theme_is_kept_and_none_returns_to_the_basic_one(make_app):
    app = as_admin(make_app)
    app.client.put("/api/v1/user-layout", json={"sidebar_width": 300})

    chosen = app.client.put("/api/v1/user-layout", json={"theme": "ziva"}).json()

    assert (chosen["theme"], chosen["sidebar_width"]) == ("ziva", 300)
    assert app.client.get("/api/v1/user-layout").json()["theme"] == "ziva"
    assert app.client.put("/api/v1/user-layout", json={"sidebar_collapsed": True}).json()["theme"] == "ziva"
    assert app.client.put("/api/v1/user-layout", json={"theme": None}).json()["theme"] is None


def test_a_theme_nex_shared_adds_later_is_kept_without_a_change_here(make_app):
    app = as_admin(make_app)

    assert app.client.put("/api/v1/user-layout", json={"theme": "morska-2"}).json()["theme"] == "morska-2"


@pytest.mark.parametrize("word", ["", "Ziva", "živá", "ziva theme", "x" * 33])
def test_a_word_that_could_be_no_theme_is_refused(make_app, word):
    app = as_admin(make_app)

    response = app.client.put("/api/v1/user-layout", json={"theme": word})

    assert response.status_code == 422
    assert response.json()["detail"] == "Téma sa nedá uložiť — také slovo témou byť nemôže."
    assert app.client.get("/api/v1/user-layout").json()["theme"] is None


# ── Aktualizácie, Ako začať, health ─────────────────────────────────────────────────────────────────
def write_docs(root: Path) -> Path:
    versions = root / "specs" / "versions"
    for version, body in {
        "v0.9.0": "# v0.9.0 — NEX Skúška\n\nPrvá verzia.",
        "v0.10.0": "<!-- interné: CR-12 -->\n## v0.10.0\n\n## Nové\n\n- Hľadanie.",
        "v0.10.1": "Oprava dátumov.",
    }.items():
        (versions / version).mkdir(parents=True)
        (versions / version / "RELEASE_NOTES.md").write_text(body, encoding="utf-8")
    (versions / "v1.0.0-draft").mkdir()
    (versions / "v1.0.0-draft" / "RELEASE_NOTES.md").write_text("Nie.", encoding="utf-8")
    (versions / "v2.0.0").mkdir()
    (versions / "release-dates.json").write_text(json.dumps({"v0.10.0": "2026-10-20"}), encoding="utf-8")
    (root / "AKO_ZACAT.md").write_text("## Prvé kroky\n\nOtvor Oblasti.\n", encoding="utf-8")
    return root


def test_release_notes_newest_first_with_dates_and_without_their_own_heading(make_app, tmp_path):
    app = make_app(docs_dir=write_docs(tmp_path))

    notes = app.client.get("/api/v1/release-notes").json()

    assert notes == [
        {"version": "v0.10.1", "released_at": None, "markdown": "Oprava dátumov."},
        {"version": "v0.10.0", "released_at": "2026-10-20", "markdown": "## Nové\n\n- Hľadanie."},
        {"version": "v0.9.0", "released_at": None, "markdown": "Prvá verzia."},
    ]


def test_without_documents_there_is_nothing_new(make_app, tmp_path):
    assert make_app(docs_dir=tmp_path).client.get("/api/v1/release-notes").json() == []
    assert make_app().client.get("/api/v1/release-notes").json() == []


def test_getting_started_is_the_app_s_guide_for_the_signed_in(make_app, tmp_path):
    app = make_app(docs_dir=write_docs(tmp_path))
    assert app.client.get("/api/v1/getting-started").status_code == 401
    app.user("eva")
    app.login("eva")

    assert app.client.get("/api/v1/getting-started").json() == {"markdown": "## Prvé kroky\n\nOtvor Oblasti."}


def test_without_a_guide_getting_started_is_empty(make_app, tmp_path):
    app = make_app(docs_dir=tmp_path)
    app.user("eva")
    app.login("eva")

    assert app.client.get("/api/v1/getting-started").json() == {"markdown": ""}


def test_health_says_the_version_and_the_database(make_app):
    response = make_app().client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "1.2.3", "checks": {"database": "ok"}}


def test_health_without_the_database_is_503(make_app):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    from nex_app_kit import AppKit

    from .conftest import build_app, manifest

    dead = sessionmaker(create_engine("postgresql+psycopg://kit:kit@127.0.0.1:1/kit"))
    kit = AppKit(manifest=manifest(), version="1.2.3", session_factory=dead)
    from fastapi.testclient import TestClient

    response = TestClient(build_app(kit), base_url="https://testserver").get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["checks"] == {"database": "error"}


def test_health_answers_at_the_root_too_for_probes(make_app):
    client = make_app().client

    assert client.get("/health").json() == client.get("/api/v1/health").json()
    assert "/health" not in client.app.openapi()["paths"]


# ── DEV-257: a value chosen from the app's own offer, and the app told of every change ───────────────────────────
GROUPS = [("g-1", "Vedenie"), ("g-2", "Konatelia")]


def group_setting(offer):
    return SettingDefinition(
        key="statutory_group_id",
        default="",
        value_type="string",
        label="Skupina konateľov",
        description="Kto schvaľuje uchovávanie.",
        allow_empty=True,
        choices=offer,
    )


def test_a_setting_with_an_offer_lists_it(make_app):
    app = as_admin(make_app, settings=(group_setting(lambda: GROUPS),))

    [row] = [r for r in app.client.get("/api/v1/system-settings").json() if r["key"] == "statutory_group_id"]

    assert row["choices"] == [{"value": "g-1", "label": "Vedenie"}, {"value": "g-2", "label": "Konatelia"}]


def test_a_value_from_the_offer_is_kept_and_one_outside_it_refused(make_app):
    app = as_admin(make_app, settings=(group_setting(lambda: GROUPS),))

    kept = app.client.patch("/api/v1/system-settings/statutory_group_id", json={"value": "g-2"})
    refused = app.client.patch("/api/v1/system-settings/statutory_group_id", json={"value": "g-9"})

    assert kept.status_code == 200 and kept.json()["value"] == "g-2"
    assert refused.status_code == 422
    assert refused.json() == {
        "detail": "„Skupina konateľov“ musí byť z ponuky — „g-9“ v nej nie je.",
        "code": "KIT-INVALID",
    }
    assert app.kit.settings.get_str("statutory_group_id") == "g-2"


def test_an_offer_that_cannot_be_read_lists_empty_and_refuses_a_change(make_app):
    def down():
        raise ConnectionError("NEX Manager neodpovedá")

    app = as_admin(make_app, settings=(group_setting(down),))

    [row] = [r for r in app.client.get("/api/v1/system-settings").json() if r["key"] == "statutory_group_id"]
    refused = app.client.patch("/api/v1/system-settings/statutory_group_id", json={"value": "g-1"})

    assert row["choices"] == []
    assert refused.status_code == 503
    assert refused.json() == {
        "detail": "Ponuka pre „Skupina konateľov“ sa teraz nedá načítať — skús to o chvíľu.",
        "code": "KIT-UNAVAILABLE",
    }


def test_the_app_is_told_of_a_change_in_the_same_transaction(make_app):
    told = []

    def record(db, key, old, new, user):
        told.append((key, old, new, user.username))
        db.execute(text("SELECT 1"))  # the app writes its diary on the same session

    app = as_admin(make_app, settings=(LIMIT,), on_setting_change=record)

    app.client.patch("/api/v1/system-settings/search_limit", json={"value": "50"})
    app.client.patch("/api/v1/system-settings/search_limit", json={"value": "50"})  # unchanged → not told

    assert told == [("search_limit", "20", "50", "spravca")]


def test_a_change_the_app_cannot_record_is_not_kept(make_app):
    def refuse(db, key, old, new, user):
        raise RuntimeError("denník sa nedá zapísať")

    app = as_admin(make_app, settings=(LIMIT,), on_setting_change=refuse)

    with pytest.raises(RuntimeError):
        app.client.patch("/api/v1/system-settings/search_limit", json={"value": "50"})

    app.kit.settings.invalidate()
    assert app.kit.settings.get_int("search_limit") == 20
