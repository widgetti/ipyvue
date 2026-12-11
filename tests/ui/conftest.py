import itertools

import pytest
from playwright.sync_api import Page

URL_PREFIX = "/ipyvue-test-url/"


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
