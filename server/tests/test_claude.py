"""DEV-460 — an app calls Claude through the subscription (Claude Code, the yearly code), never with an API key.

21.11.2026 Orthodox Hermenia had written its own access with the ``anthropic`` library and an Anthropic API key; the
subscription code on the customer's card was refused (401) and nothing that needs AI worked in PROD. The template now
carries the one access every app uses. The tests run a stand-in ``claude`` that answers as Claude Code does (its
``stream-json`` result line, measured on Claude Code 2.1.325) and records what it was given.
"""

from __future__ import annotations

import json
import os

import pytest

from nex_app_kit import claude

OK = {
    "type": "result",
    "subtype": "success",
    "is_error": False,
    "api_error_status": None,
    "result": '{"city":"Bratislava"}',
    "structured_output": {"city": "Bratislava"},
    "total_cost_usd": 0.0008,
    "duration_ms": 1500,
    "usage": {"input_tokens": 2, "output_tokens": 55, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 0},
    "modelUsage": {"claude-haiku-5-5": {}, "claude-sonnet-5-5": {}},
}
REJECTED = {
    "type": "result",
    "subtype": "success",
    "is_error": True,
    "api_error_status": 401,
    "result": "Failed to authenticate. API Error: 401 OAuth access token is invalid.",
}


@pytest.fixture
def fake(monkeypatch):
    """A stand-in for Claude Code: records what it was given and prints the result line Claude Code prints. (The test
    database's ``/tmp`` forbids running files, so the process itself is stood in for, not the binary.)"""
    given: dict = {}
    monkeypatch.setattr(claude.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    monkeypatch.setenv(claude.TOKEN_VARIABLE, "the-yearly-code")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-key-that-must-not-be-used")

    def answer(result: dict, exit_code: int = 0) -> dict:
        def run(argv, *, cwd, env, input, capture_output, text, timeout):
            given.update(argv=argv[1:], stdin=input, env=env, cwd=os.listdir(cwd))
            lines = json.dumps({"type": "system", "subtype": "init"}) + "\n" + json.dumps(result) + "\n"
            return claude.subprocess.CompletedProcess(argv, exit_code, lines, "")

        monkeypatch.setattr(claude.subprocess, "run", run)
        return given

    return answer


def test_a_turn_goes_through_the_subscription_with_the_family_the_schema_and_no_tools(fake):
    record = fake(OK)

    answer = claude.ask("Capital?", family="haiku", system="Be brief.", schema={"type": "object"})

    assert (answer.data, answer.model, answer.cost_usd) == ({"city": "Bratislava"}, "claude-haiku-5-5", 0.0008)
    assert answer.usage == {
        "input_tokens": 2,
        "output_tokens": 55,
        "cache_creation_input_tokens": 10,
        "cache_read_input_tokens": 0,
    }
    given = record
    argv = given["argv"]
    assert argv[argv.index("--model") + 1] == "haiku"
    assert argv[argv.index("--tools") + 1] == ""
    assert argv[argv.index("--json-schema") + 1] == '{"type": "object"}'
    assert argv[argv.index("--system-prompt") + 1] == "Be brief."
    assert "--no-session-persistence" in argv and "--strict-mcp-config" in argv
    assert given["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "the-yearly-code"
    assert "ANTHROPIC_API_KEY" not in given["env"], "never an API key — it would take precedence over the code"
    assert given["env"]["HOME"] == given["env"]["CLAUDE_CONFIG_DIR"]
    assert given["cwd"] == [], "an empty working directory: no project instructions are read"


def test_images_go_on_the_turns_input_beside_the_prompt(fake):
    record = fake(OK)

    claude.ask("What colour?", family="sonnet", images=[claude.Image(b"\x89PNG", "image/png")])

    content = json.loads(record["stdin"])["message"]["content"]
    assert content[0] == {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "iVBORw=="}}
    assert content[1] == {"type": "text", "text": "What colour?"}


def test_without_the_code_nothing_runs_and_the_sentence_says_where_it_goes(fake, monkeypatch):
    record = fake(OK)
    monkeypatch.setenv(claude.TOKEN_VARIABLE, " ")

    with pytest.raises(claude.ClaudeFailure) as failure:
        claude.ask("x")

    assert failure.value.code == claude.TOKEN_MISSING
    # DEV-768 — the person reads what it means for them and what to do; what ICC does is in the log (below).
    assert failure.value.sentence() == (
        "Funkcie s AI sú teraz nedostupné — ostatné časti aplikácie fungujú ďalej. Nahláste to správcovi aplikácie."
    )
    assert record == {}, "nothing ran"


def test_a_refused_code_is_said_as_refused_in_the_persons_language(fake):
    fake(REJECTED, exit_code=1)

    with pytest.raises(claude.ClaudeFailure) as failure:
        claude.ask("x")

    assert failure.value.code == claude.TOKEN_REJECTED
    assert failure.value.sentence("en") == (
        "AI features are unavailable right now — the rest of the app works on. Report it to the app's administrator."
    )
    assert failure.value.sentence("hu") == (
        "Az MI-funkciók most nem érhetők el — az alkalmazás többi része tovább működik. Jelezze az alkalmazás "
        "rendszergazdájának."
    )


@pytest.mark.parametrize(
    ("result", "variable_value", "said"),
    [
        (OK, " ", "the yearly Claude subscription code is not set"),
        (REJECTED, None, "Claude refused the yearly subscription code"),
    ],
)
def test_what_icc_does_about_the_code_is_in_the_log_not_in_the_persons_sentence(
    fake, monkeypatch, caplog, result, variable_value, said
):
    """DEV-768 — Orthodox Typikon 1.3.0: a priest read „Správca zadá nový pri zákazníkovi v kokpite…“."""
    fake(result, exit_code=0 if result is OK else 1)
    if variable_value is not None:
        monkeypatch.setenv(claude.TOKEN_VARIABLE, variable_value)

    with caplog.at_level("WARNING", logger="nex_app_kit.claude"), pytest.raises(claude.ClaudeFailure):
        claude.ask("x")

    [record] = [r for r in caplog.records if r.name == "nex_app_kit.claude"]
    assert f"{said} — ICC enters a new one at the customer in NEX Studio Visual and deploys the app again" in (
        record.getMessage()
    )
    assert "the-yearly-code" not in record.getMessage()


def test_no_sentence_a_person_reads_sends_them_to_the_cockpit():
    """DEV-768 — the cockpit, deploying and the subscription code are ICC's; the customer's people have none of them."""
    import json
    from importlib import resources

    locales = resources.files("nex_app_kit") / "locales"
    found = [
        f"{name}: {key}"
        for name in ("sk.json", "hu.json", "en.json")
        for key, sentence in json.loads((locales / name).read_text(encoding="utf-8")).items()
        if any(word in sentence.lower() for word in ("kokpit", "cockpit", "vezérlőpult", "nasad", "telepít", "deploy"))
    ]
    assert found == []


@pytest.mark.parametrize(
    ("status", "text", "code"),
    [
        (429, "API Error: 429", claude.LIMIT),
        (None, "Claude AI usage limit reached", claude.LIMIT),
        (None, "Not logged in · Please run /login", claude.TOKEN_REJECTED),
        (500, "API Error: 500 Overloaded", claude.UNAVAILABLE),
    ],
)
def test_each_failure_has_its_code(fake, status, text, code):
    fake({**REJECTED, "api_error_status": status, "result": text}, exit_code=1)

    with pytest.raises(claude.ClaudeFailure) as failure:
        claude.ask("x")

    assert failure.value.code == code


def test_an_answer_without_the_asked_structure_is_a_bad_answer(fake):
    fake({**OK, "structured_output": None})

    with pytest.raises(claude.ClaudeFailure) as failure:
        claude.ask("x", schema={"type": "object"})

    assert failure.value.code == claude.BAD_ANSWER


def test_a_turn_over_its_time_is_stopped_and_said(fake, monkeypatch):
    fake(OK)
    monkeypatch.setattr(claude.subprocess, "run", _too_long)

    with pytest.raises(claude.ClaudeFailure) as failure:
        claude.ask("x", timeout=3)

    assert failure.value.code == claude.TIMEOUT
    assert failure.value.sentence() == "Claude neodpovedal do 3 s. Skúste to znova."


def _too_long(*args, **kwargs):
    raise claude.subprocess.TimeoutExpired(args[0], kwargs["timeout"])


def test_a_family_is_never_a_pinned_version():
    with pytest.raises(ValueError):
        claude.ask("x", family="claude-opus-4-1")


def test_check_says_ok_with_the_model_or_the_sentence(fake):
    fake(OK)
    assert claude.check() == claude.Status("ok", "claude-haiku-5-5", None)

    fake(REJECTED, exit_code=1)
    status = claude.check("hu")
    assert (status.state, status.model) == (claude.TOKEN_REJECTED, None)
    assert status.sentence.startswith("Az MI-funkciók most nem érhetők el")  # DEV-768: the person's sentence


# ── DEV-490: the model of the asked family — never the helper listed first, never a quiet substitute ───────────────

#: As Claude Code 2.1.197 answered in Orthodox Hermenia's image (measured 22.11.2026): its helper Haiku listed first.
SONNET_WITH_HELPER = {**OK, "modelUsage": {"claude-haiku-4-5-20251001": {}, "claude-sonnet-5": {}}}
#: „fable“ on the same Claude Code: it does not know the family and ran its default Opus 4.8.
FABLE_ON_AN_OLD_CLAUDE_CODE = {**OK, "modelUsage": {"claude-haiku-4-5-20251001": {}, "claude-opus-4-8": {}}}


def test_the_model_is_the_one_of_the_asked_family_not_the_helper_listed_first(fake):
    """22.11.2026 Orthodox Hermenia's protocol said Haiku for every task on Sonnet — the first model listed."""
    fake(SONNET_WITH_HELPER)

    assert claude.ask("x", family="sonnet").model == "claude-sonnet-5"


def test_a_family_claude_code_does_not_know_fails_aloud_never_a_quiet_substitute(fake):
    """22.11.2026 „fable“ ran on Opus 4.8 and the app said nothing — it runs the model it is set to, or says so."""
    fake(FABLE_ON_AN_OLD_CLAUDE_CODE)

    with pytest.raises(claude.ClaudeFailure) as failure:
        claude.ask("x", family="fable")

    assert failure.value.code == claude.MODEL_UNAVAILABLE
    assert failure.value.sentence("sk") == (
        "Nástroj Claude Code v aplikácii nepozná model Claude Fable. "
        "Zvoľte v Nastaveniach iný model alebo aplikáciu aktualizujte."
    )


# ── DEV-697: a schema Claude's API refuses, a refused request, and why it failed ──────────────────────────────────────
# 09.12.2026 NEX Finance 0.2.0 sent its answer schema with „oneOf“ at the top; Claude's API refused it („400
# tools.1.custom.input_schema: input_schema does not support oneOf, allOf, or anyOf at the top level“), the person read
# „Claude teraz nie je dostupný. Skúste to znova o chvíľu.“ and the reason was written nowhere.


@pytest.mark.parametrize(
    "schema",
    [
        {"oneOf": [{"type": "object"}, {"type": "object"}]},
        {"type": "object", "anyOf": [{"required": ["a"]}, {"required": ["b"]}]},
        {"type": "object", "allOf": [{"required": ["a"]}]},
        {"$defs": {}, "properties": {"a": {"type": "string"}}},
        {"type": "array", "items": {"type": "string"}},
    ],
)
def test_a_schema_claude_s_api_refuses_is_a_programming_error_before_any_call(fake, schema):
    given = fake(OK)

    with pytest.raises(ValueError, match="schéma|schema"):
        claude.ask("x", schema=schema)

    assert given == {}, "nothing ran"


def test_a_schema_with_an_object_at_the_top_goes_through(fake):
    fake(OK)

    claude.ask("x", schema={"type": "object", "properties": {"kind": {"enum": ["a", "b"]}}, "required": ["kind"]})


@pytest.mark.parametrize(
    ("status", "text"),
    [
        (400, "API Error: 400 tools.1.custom.input_schema.type: Field required"),
        (None, "API Error: 400 tools.1.custom.input_schema: input_schema does not support oneOf at the top level"),
    ],
)
def test_a_request_claude_refuses_is_the_app_s_error_not_unavailable(fake, status, text):
    fake({**REJECTED, "api_error_status": status, "result": text}, exit_code=1)

    with pytest.raises(claude.ClaudeFailure) as failure:
        claude.ask("x")

    assert failure.value.code == claude.REQUEST_REFUSED
    assert failure.value.key == "kit.server.claudeRequestRefused"


def test_why_a_turn_failed_is_written_to_the_log(fake, caplog):
    fake({**REJECTED, "api_error_status": 500, "result": "API Error: 500 Overloaded"}, exit_code=1)

    with caplog.at_level("WARNING", logger="nex_app_kit.claude"), pytest.raises(claude.ClaudeFailure):
        claude.ask("x", family="sonnet")

    [record] = [r for r in caplog.records if r.name == "nex_app_kit.claude"]
    assert "unavailable" in record.getMessage() and "API Error: 500 Overloaded" in record.getMessage()
    assert "the-yearly-code" not in record.getMessage()
