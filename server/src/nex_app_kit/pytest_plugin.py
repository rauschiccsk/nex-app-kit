"""The kit's pytest plugin — every app with nex-app-kit installed loads it by itself (entry point ``pytest11``).

DEV-613. An app's tests run in parallel parts (pytest-xdist, the scaffold's ``-n``), and two safeguards keep a green
run worth trusting:

- **Every test ran.** A run that ends green must have run every test it collected. A parallel part that dies, or a
  plugin that drops tests without a word, otherwise passes as green — the cockpit's first parallel run (22.10.2026)
  ran no test at all and passed. Such a run is turned red and names what never ran.
- **Each part has its own database.** Under pytest-xdist every ``…TEST_DATABASE_URL`` in the environment names
  ``<database>_<part>`` (``app_test_gw0``) before the app's conftest reads it, so two parts never empty each other's
  tables. The scaffold's conftest creates the database when it is missing.

No URL is ever printed — it carries the database password.
"""

from __future__ import annotations

import os
import sys
from urllib.parse import urlsplit, urlunsplit

import pytest

#: Every environment variable whose name ends so is a test database the part gets its own copy of.
TEST_DATABASE_SUFFIX = "TEST_DATABASE_URL"
#: How many tests that never ran are named — the count says the rest.
NAMED_MISSING = 10


def worker_database_url(variable: str, url: str, worker: str) -> str:
    """*url* with the part's own database: ``…/app_test`` → ``…/app_test_gw0``."""
    parts = urlsplit(url)
    name = parts.path.lstrip("/")
    if not name:
        raise pytest.UsageError(
            f"nex-app-kit: {variable} names no database — each parallel part needs its own, "
            f"<database>_{worker}, and there is no <database> to give it."
        )
    return urlunsplit(parts._replace(path=f"/{name}_{worker}"))


@pytest.hookimpl(tryfirst=True)
def pytest_load_initial_conftests(early_config: pytest.Config, parser: pytest.Parser, args: list[str]) -> None:
    """Before any conftest is imported: a parallel part points every test database at its own."""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if not worker:
        return
    for variable, url in list(os.environ.items()):
        if variable.endswith(TEST_DATABASE_SUFFIX) and url:
            os.environ[variable] = worker_database_url(variable, url, worker)


def pytest_configure(config: pytest.Config) -> None:
    # A parallel part sees only its share; the run that started the parts judges the whole.
    if not hasattr(config, "workerinput"):
        config.pluginmanager.register(EveryTestRan(), "nex-app-kit-every-test-ran")


class EveryTestRan:
    """Counts the tests that reported anything and turns a green run red when a collected test never did."""

    def __init__(self) -> None:
        self.ran: set[str] = set()
        self.collected: list[str] = []

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.collected = [item.nodeid for item in session.items]

    @pytest.hookimpl(optionalhook=True)
    def pytest_xdist_node_collection_finished(self, node: object, ids: list[str]) -> None:
        if not self.collected:
            self.collected = list(ids)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        self.ran.add(report.nodeid)

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        if exitstatus != pytest.ExitCode.OK or session.config.option.collectonly:
            return
        missing = [nodeid for nodeid in self.collected if nodeid not in self.ran]
        never_ran = len(missing) if self.collected else max(0, session.testscollected - len(self.ran))
        if not never_ran:
            return
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
        lines = [
            f"nex-app-kit: {never_ran} of {session.testscollected} collected tests never ran — "
            "a green run must run every test it collected.",
            *(f"  {nodeid}" for nodeid in missing[:NAMED_MISSING]),
        ]
        if len(missing) > NAMED_MISSING:
            lines.append(f"  … and {len(missing) - NAMED_MISSING} more")
        reporter = session.config.pluginmanager.get_plugin("terminalreporter")
        if reporter is not None:
            reporter.write_sep("=", "not every test ran", red=True, bold=True)
            for line in lines:
                reporter.write_line(line, red=True)
        else:
            print("\n".join(lines), file=sys.stderr)
