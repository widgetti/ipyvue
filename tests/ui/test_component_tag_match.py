import sys

import pytest
from IPython.display import display
from playwright.sync_api import Page

if sys.version_info < (3, 7):
    pytest.skip("requires python3.7 or higher", allow_module_level=True)

import ipyvue as vue
from ipyvue.Template import Template
from ipyvue.VueComponentRegistry import VueComponent


def test_component_change_rerenders_tab_delimited_tag(solara_test, page_session: Page):
    comp = VueComponent(
        name="FindUsageComp",
        component='<template><span class="tag-comp">v1</span></template>',
    )
    source = '<template><div class="usage-host"><find-usage-comp\t/></div></template>'
    display(vue.VueTemplate(template=Template(template=source)))

    page_session.locator(".usage-host .tag-comp >> text=v1").wait_for()
    comp.component = '<template><span class="tag-comp">v2</span></template>'
    page_session.locator(".usage-host .tag-comp >> text=v2").wait_for()
