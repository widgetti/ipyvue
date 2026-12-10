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


# A failed fetch on an open page still logs an error.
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


def _assert_fetch_error_count(page: Page, console_errors, count):
    page.wait_for_timeout(500)
    errors = _fetch_errors(console_errors)
    assert len(errors) == count, console_errors


# beforeunload means the browser may leave the page and abort its fetches:
# that is no error. When the page stays, a real error logs again.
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

    # nothing left the page within a second: it stays open
    page_session.wait_for_timeout(1500)
    url = held.url("template-after-cancel")
    template.template_url = url
    held.wait(url).abort()
    _assert_fetch_error_count(page_session, console_errors, 1)
