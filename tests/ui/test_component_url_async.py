import sys

import pytest
from IPython.display import display
from playwright.sync_api import Page

if sys.version_info < (3, 7):
    pytest.skip("requires python3.7 or higher", allow_module_level=True)

import ipyvue as vue
from ipyvue.Template import Template
from ipyvue.VueComponentRegistry import VueComponent


def _component(text):
    return f'<template><span class="url-comp">{text}</span></template>'


# A component_url mounts in place once fetched, without rebuilding the host.
def test_component_url_mounts_in_place(
    solara_test, page_session: Page, held, console_errors
):
    page_session.evaluate("window.__hostMounts = 0")
    url = held.url("component")
    VueComponent(name="UrlPendingComp", component=None, component_url=url)
    source = (
        '<template><div class="pending-host">'
        "before <url-pending-comp/></div></template>"
        "<script>module.exports = { created() { window.__hostMounts += 1; } };</script>"
    )
    display(vue.VueTemplate(template=Template(template=source)))

    route = held.wait(url)
    page_session.locator(".pending-host >> text=before").wait_for()
    assert page_session.locator(".pending-host .url-comp").count() == 0
    route.fulfill(body=_component("fetched"), content_type="text/plain")
    page_session.locator(".pending-host .url-comp >> text=fetched").wait_for()
    assert page_session.evaluate("window.__hostMounts") == 1
    assert not console_errors, console_errors


# A component_url registered after an existing nested component already
# rendered its tag still mounts once fetched, across all widget managers.
def test_late_registered_nested_component_url_renders(
    ipywidgets_runner, page_session: Page, held
):
    def kernel_code():
        import uuid
        from IPython.display import display
        import ipywidgets as widgets
        import ipyvue as vue
        from ipyvue.Template import Template
        from ipyvue.VueComponentRegistry import VueComponent

        suffix = uuid.uuid4().hex[:8]
        parent_tag = f"late-parent-{suffix}"
        child_tag = f"late-child-{suffix}"
        comp_url = f"/ipyvue-test-url/late-nested-{suffix}.vue"

        parent = VueComponent(
            name=parent_tag,
            component=(
                f'<template><div class="late-parent">'
                f"wrap <{child_tag}/></div></template>"
            ),
        )
        host = vue.VueTemplate(
            template=Template(
                template=f'<template><div class="late-host" '
                f'data-id="{suffix}" data-url="{comp_url}">'
                f"<{parent_tag}/></div></template>"
            )
        )
        btn = widgets.Button(description=f"register-{suffix}")
        keep = [parent]

        def on_click(_):
            keep.append(
                VueComponent(
                    name=child_tag,
                    component=None,
                    component_url=comp_url,
                )
            )

        btn.on_click(on_click)
        display(widgets.VBox([btn, host]))

    ipywidgets_runner(kernel_code)
    host = page_session.locator(".late-host").last
    host.locator(".late-parent >> text=wrap").wait_for()
    suffix = host.get_attribute("data-id")
    url = host.get_attribute("data-url")
    page_session.locator(f"button:has-text('register-{suffix}')").click()
    held.wait(url).fulfill(
        body=_component("late-ok"),
        content_type="text/plain",
        headers={"Cache-Control": "no-store"},
    )
    host.locator(".url-comp >> text=late-ok").wait_for()


# If the initial component_url fetch fails with 404, the component stays empty
# and still mounts in place once a valid component_url is set later.
def test_component_url_recovers_after_initial_404(
    solara_test, page_session: Page, held
):
    page_session.evaluate("window.__hostMounts = 0")
    bad_url = held.url("missing")
    comp = VueComponent(name="UrlRecoverComp", component=None, component_url=bad_url)
    source = (
        '<template><div class="recover-host">'
        "before <url-recover-comp/></div></template>"
        "<script>module.exports = { created() { window.__hostMounts += 1; } };</script>"
    )
    display(vue.VueTemplate(template=Template(template=source)))

    held.wait(bad_url).fulfill(status=404, body="not found")
    page_session.locator(".recover-host >> text=before").wait_for()
    assert page_session.locator(".recover-host .url-comp").count() == 0

    good_url = held.url("recovered")
    comp.component_url = good_url
    held.wait(good_url).fulfill(body=_component("recovered"), content_type="text/plain")
    page_session.locator(".recover-host .url-comp >> text=recovered").wait_for()
    assert page_session.evaluate("window.__hostMounts") == 1
