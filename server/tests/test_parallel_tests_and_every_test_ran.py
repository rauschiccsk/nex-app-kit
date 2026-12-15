"""DEV-613 — an app's tests run in parallel parts, each part on its own test database, and a green run proves it ran
every test it collected.

02.12.2026 NEX Inbox 2.0.0: the Staviteľ waited almost 6 of 8 h 20 min for its 3 340 tests, run one after another on
one core of 80; no app on the template ran its tests in parallel, while the cockpit has run its own in 8 parts since
22.10.2026. The Director: „prečo robíme všetko na jednom jadre keď ich máme 80?“ — on the risks: „nepojde na úkor
kvality?“ — on the plan with three safeguards: „Súhlasím“.

The safeguards are the kit's pytest plugin, which every app with the kit installed loads by itself:
- a green run that did not run every collected test is red (the cockpit's first parallel run, 22.10.2026, ran no test
  and passed);
- under pytest-xdist each part gets its own database — every ``…TEST_DATABASE_URL`` names ``<database>_<part>`` before
  the app's conftest reads it — so two parts never empty each other's tables.
The third, a fixed number of parts, is the scaffold's (``scaffold/nsv-standard/backend/pyproject.toml``).

DEV-764 — the scaffold also says how the parts share the tests: a free part takes tests still waiting in a busy part
(``--dist worksteal``). 15.12.2026 NEX Knowledge ran its 1 415 tests in 906 s in 8 parts under pytest-xdist's default
split (``load``), which hands each part a run of neighbouring tests and never takes one back, so its slow access-matrix
tests (40-110 s each) piled up on a few parts while the rest stood idle; ``worksteal`` ran the same tests in 269 s.
The Director: „Súhlasím, založ tiket a implementuj“. The tests below run with exactly the scaffold's options.
"""

from __future__ import annotations

import shlex
import tomllib
from pathlib import Path

import pytest

#: What the cockpit writes into a new app on the template — the app's ``pytest`` runs with its ``addopts``.
SCAFFOLD_PYPROJECT = Path(__file__).resolve().parents[2] / "scaffold" / "nsv-standard" / "backend" / "pyproject.toml"


def _scaffold_options() -> list[str]:
    pyproject = tomllib.loads(SCAFFOLD_PYPROJECT.read_text(encoding="utf-8"))
    return shlex.split(pyproject["tool"]["pytest"]["ini_options"]["addopts"])


THREE_TESTS = """
def test_one():
    pass

def test_two():
    pass

def test_three():
    pass
"""

#: A test lost on the way — no report at all, as when a parallel part dies or a plugin drops it without a word.
LOSE_TEST_TWO = """
def pytest_runtest_protocol(item, nextitem):
    if item.name == "test_two":
        return True
"""


def _run(pytester: pytest.Pytester, *args: str) -> pytest.RunResult:
    return pytester.runpytest_subprocess("-p", "no:cacheprovider", *args)


def test_a_run_that_ran_every_test_stays_green(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(THREE_TESTS)

    result = _run(pytester)

    assert result.ret == pytest.ExitCode.OK
    result.assert_outcomes(passed=3)
    assert "never ran" not in result.stdout.str()


@pytest.mark.parametrize("split", ["one-by-one", "in-parallel", "as-the-scaffold"])
def test_a_green_run_that_lost_a_test_is_red(pytester: pytest.Pytester, split: str) -> None:
    parts = _scaffold_options() if split == "as-the-scaffold" else {"one-by-one": [], "in-parallel": ["-n", "2"]}[split]
    pytester.makeconftest(LOSE_TEST_TWO)
    pytester.makepyfile(THREE_TESTS)

    result = _run(pytester, *parts)

    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.stdout.fnmatch_lines(
        [
            "*nex-app-kit: 1 of 3 collected tests never ran — a green run must run every test it collected*",
            "*test_a_green_run_that_lost_a_test_is_red.py::test_two*",
        ]
    )


def test_every_test_of_parallel_parts_counts(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(**{f"test_part_{n}": THREE_TESTS for n in range(4)})

    result = _run(pytester, "-n", "3")

    assert result.ret == pytest.ExitCode.OK
    result.assert_outcomes(passed=12)


def test_skipped_deselected_and_failing_tests_keep_their_own_outcome(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest

        def test_runs():
            pass

        @pytest.mark.skip(reason="not here")
        def test_skipped():
            pass

        @pytest.mark.xfail(reason="known")
        def test_expected_to_fail():
            assert False

        def test_left_out_by_k():
            pass
        """
    )

    green = _run(pytester, "-k", "not left_out")
    assert green.ret == pytest.ExitCode.OK
    green.assert_outcomes(passed=1, skipped=1, xfailed=1, deselected=1)

    pytester.makepyfile(test_red="def test_red():\n    assert False\n")
    red = _run(pytester, "test_red.py")
    assert red.ret == pytest.ExitCode.TESTS_FAILED
    assert "never ran" not in red.stdout.str()


#: The first test waits for the third. Each part starts with a run of neighbouring tests, so the third stands in the
#: first test's part, behind it: only a free part that takes it from there lets the first test finish.
WAITS_FOR_THE_THIRD = """
import pathlib
import time

RELEASED = pathlib.Path(__file__).with_name("released")


def test_000_waits_for_the_third():
    deadline = time.monotonic() + 60
    while not RELEASED.exists():
        assert time.monotonic() < deadline, "the third test never ran: it waited behind this one in the same part"
        time.sleep(0.05)


def test_001_next_in_line():
    pass


def test_002_releases_the_first():
    RELEASED.touch()
"""

#: Tests per part — enough that the default split hands the first part the first three tests in one run.
TESTS_PER_PART = 12


def test_a_free_part_takes_a_test_waiting_behind_a_long_one(pytester: pytest.Pytester) -> None:
    options = _scaffold_options()
    parts = int(options[options.index("-n") + 1])
    total = parts * TESTS_PER_PART
    quick = "".join(f"\n\ndef test_{n:03d}():\n    pass\n" for n in range(3, total))
    pytester.makepyfile(test_queue=WAITS_FOR_THE_THIRD + quick)

    result = _run(pytester, *options)

    assert result.ret == pytest.ExitCode.OK, result.stdout.str()[-2000:]
    result.assert_outcomes(passed=total)


WORKER_DATABASE = """
import os

#: Read at import, as an app's conftest reads it — the part's own database must already be in the variable.
AT_IMPORT = {name: os.environ.get(name) for name in ("TEST_DATABASE_URL", "KIT_TEST_DATABASE_URL")}
"""

ASKS_FOR_ITS_DATABASE = """
import os

from conftest import AT_IMPORT

def test_{n}():
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    for name, url in AT_IMPORT.items():
        print(name, worker, url.rsplit("/", 1)[-1])
"""


def test_each_parallel_part_has_its_own_database(pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+pg8000://app:pw@db:5432/app_test")
    monkeypatch.setenv("KIT_TEST_DATABASE_URL", "postgresql+psycopg://kit:pw@db:5432/kit?sslmode=disable")
    pytester.makeconftest(WORKER_DATABASE)
    pytester.makepyfile(**{f"test_db_{n}": ASKS_FOR_ITS_DATABASE.format(n=n) for n in range(4)})

    parallel = _run(pytester, "-n", "2", "-rP")
    one_by_one = _run(pytester, "-p", "no:xdist", "-rP")

    assert parallel.ret == one_by_one.ret == pytest.ExitCode.OK
    seen = {line.strip() for line in parallel.stdout.lines if line.strip().startswith(("TEST_", "KIT_"))}
    assert seen == {
        "TEST_DATABASE_URL gw0 app_test_gw0",
        "TEST_DATABASE_URL gw1 app_test_gw1",
        "KIT_TEST_DATABASE_URL gw0 kit_gw0?sslmode=disable",
        "KIT_TEST_DATABASE_URL gw1 kit_gw1?sslmode=disable",
    }
    alone = {line.strip() for line in one_by_one.stdout.lines if line.strip().startswith(("TEST_", "KIT_"))}
    assert alone == {"TEST_DATABASE_URL None app_test", "KIT_TEST_DATABASE_URL None kit?sslmode=disable"}
    assert "pw@" not in parallel.stdout.str() + parallel.stderr.str()


def test_a_test_database_without_a_name_stops_a_parallel_run(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+pg8000://app:pw@db:5432")
    pytester.makepyfile(THREE_TESTS)

    result = _run(pytester, "-n", "2")

    assert result.ret != pytest.ExitCode.OK
    assert "TEST_DATABASE_URL names no database" in result.stdout.str() + result.stderr.str()
    assert "pw@" not in result.stdout.str() + result.stderr.str()
