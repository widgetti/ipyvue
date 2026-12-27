import sys

import pytest
from IPython.display import display
from playwright.sync_api import Page

if sys.version_info < (3, 7):
    pytest.skip("requires python3.7 or higher", allow_module_level=True)

import ipyvue as vue
from ipyvue.Template import Template
from ipyvue.VueComponentRegistry import VueComponent


def _fetch_errors(messages):
    return [m for m in messages if "Failed to fetch" in m]


def _template(body, class_):
    source = f'<template><div class="{class_}">{body}</div></template>'
    return vue.VueTemplate(template=Template(template=source))


# A permanent 4xx error logs immediately without retrying.
def test_component_url_http_error_is_logged(
    solara_test, page_session: Page, held, console_errors
):
    url = held.url("component-404")
    VueComponent(name="url-missing-comp", component=None, component_url=url)
    display(_template("<url-missing-comp/>", "missing-host"))

    held.wait(url).fulfill(status=404, body="not found")
    for _ in range(50):
        if _fetch_errors(console_errors):
            break
        page_session.wait_for_timeout(100)
    errors = _fetch_errors(console_errors)
    assert errors and "404" in errors[0], console_errors
    page_session.wait_for_timeout(400)
    assert url not in held.routes, "404 should not be retried"


def _assert_fetch_error_count(page: Page, console_errors, count):
    page.wait_for_timeout(500)
    errors = _fetch_errors(console_errors)
    assert len(errors) == count, console_errors


# beforeunload means the browser may leave the page and abort its fetches:
# that is no error and does not retry. When the page stays, a real error logs
# once after retries are exhausted.
def test_template_url_abort_after_beforeunload(
    solara_test, page_session: Page, held, console_errors
):
    url = held.url("template-beforeunload")
    template = Template(template_url=url)
    display(vue.VueTemplate(template=template))

    route = held.wait(url)
    page_session.evaluate("window.dispatchEvent(new Event('beforeunload'))")
    route.abort()
    _assert_fetch_error_count(page_session, console_errors, 0)
    assert url not in held.routes, "abort during beforeunload should not retry"

    # nothing left the page within a second: it stays open
    page_session.wait_for_timeout(1500)
    url = held.url("template-after-cancel")
    template.template_url = url
    for _ in range(4):
        held.wait(url).abort()
    _assert_fetch_error_count(page_session, console_errors, 1)


def test_template_url_retries_transient_errors(
    solara_test, page_session: Page, held, console_errors
):
    url = held.url("template-retry")
    display(vue.VueTemplate(template=Template(template_url=url)))

    held.wait(url).fulfill(status=503, body="temporarily unavailable")
    held.wait(url).abort()
    held.wait(url).fulfill(
        status=200,
        body='<template><div class="retried-template">recovered</div></template>',
    )

    page_session.locator(".retried-template").wait_for()
    assert page_session.locator(".retried-template").text_content() == "recovered"
    _assert_fetch_error_count(page_session, console_errors, 0)


def test_component_url_retries_transient_error(
    solara_test, page_session: Page, held, console_errors
):
    url = held.url("component-retry")
    VueComponent(name="url-retried-comp", component=None, component_url=url)
    display(_template("<url-retried-comp/>", "retry-host"))

    held.wait(url).fulfill(status=502, body="bad gateway")
    held.wait(url).fulfill(
        status=200,
        body='<template><span class="retried-comp">ok</span></template>',
    )

    page_session.locator(".retry-host .retried-comp").wait_for()
    assert page_session.locator(".retry-host .retried-comp").text_content() == "ok"
    _assert_fetch_error_count(page_session, console_errors, 0)


def test_template_url_stops_retrying_when_url_changes(
    solara_test, page_session: Page, held, console_errors
):
    url1 = held.url("template-old")
    url2 = held.url("template-new")
    template = Template(template_url=url1)
    display(vue.VueTemplate(template=template))

    route1 = held.wait(url1)
    template.template_url = url2
    route2 = held.wait(url2)
    route1.fulfill(status=503, body="unavailable")
    route2.fulfill(
        status=200,
        body='<template><div class="switched-template">new</div></template>',
    )

    page_session.locator(".switched-template").wait_for()
    assert page_session.locator(".switched-template").text_content() == "new"
    _assert_fetch_error_count(page_session, console_errors, 0)
    assert url1 not in held.routes, "stale url should stop retrying"
