import re
import shutil

import pytest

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
