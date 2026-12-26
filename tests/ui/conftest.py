import itertools
import re
import shutil

import pytest
import solara.server.settings
from playwright.sync_api import Page

# The default loader catches clicks while it fades out, 0.9 s in every Solara test.
solara.server.settings.theme.loader = "plain"

URL_PREFIX = "/ipyvue-test-url/"

# Not in --output (test-results): pytest-playwright empties that folder when each xdist
# worker starts, which can delete what another worker already saved.
FAILURES_DIR = "ui-test-failures"


def pytest_sessionstart(session):
    # only once, in the xdist controller or a run without xdist
    if not hasattr(session.config, "workerinput"):
        shutil.rmtree(session.config.rootpath / FAILURES_DIR, ignore_errors=True)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """When a test fails, save a screenshot and the HTML of the page in
    ui-test-failures/. This runs before the fixtures are torn down, so the page still
    shows what the test saw."""
    outcome = yield
    report = outcome.get_result()
    page = item.funcargs.get("page_session")
    if report.when not in ("setup", "call") or not report.failed or page is None:
        return
    name = re.sub(r"[^\w.-]+", "-", f"{item.path.stem}-{item.name}").strip("-")
    folder = item.config.rootpath / FAILURES_DIR / name
    folder.mkdir(parents=True, exist_ok=True)
    errors = []
    # the test failure matters more than these files: report errors, don't raise them
    try:
        page.screenshot(path=folder / "page.png", full_page=True, timeout=5000)
    except Exception as e:
        errors.append(f"screenshot: {e}")
    try:
        (folder / "page.html").write_text(page.content(), encoding="utf-8")
    except Exception as e:
        errors.append(f"html: {e}")
    if errors:
        report.sections.append(("ipyvue page capture", "\n".join(errors)))


class HeldRequests:
    """Hold each request under URL_PREFIX until the test answers it."""

    _ids = itertools.count()

    def __init__(self, page: Page):
        self.page = page
        self.routes = {}
        page.route(f"**{URL_PREFIX}**", self._on_route)

    def url(self, name):
        # a fresh url for every fetch, so the browser cache never answers
        return f"{URL_PREFIX}{name}-{next(self._ids)}.vue"

    def _on_route(self, route):
        path = route.request.url.split("//", 1)[1]
        self.routes[path[path.index("/") :]] = route

    def wait(self, url):
        for _ in range(300):
            if url in self.routes:
                return self.routes.pop(url)
            self.page.wait_for_timeout(50)
        raise AssertionError(f"the frontend never requested {url}")

    def close(self):
        self.page.unroute(f"**{URL_PREFIX}**", self._on_route)


@pytest.fixture
def held(page_session: Page):
    held = HeldRequests(page_session)
    yield held
    held.close()


@pytest.fixture
def console_errors(page_session: Page):
    messages = []

    def on_console(msg):
        # skip the network log of the browser itself, keep console.error calls
        if msg.type == "error" and "Failed to load resource" not in msg.text:
            messages.append(msg.text)

    page_session.on("console", on_console)
    yield messages
    page_session.remove_listener("console", on_console)
