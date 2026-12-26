import pytest
import sys

if sys.version_info < (3, 7):
    pytest.skip("requires python3.7 or higher", allow_module_level=True)

import ipyvue as vue
import playwright.sync_api
from IPython.display import display
from traitlets import Unicode, default

SYNC_ERROR = "Syncing error: no comm channel defined"


class TickingTemplate(vue.VueTemplate):
    value = Unicode("").tag(sync=True)

    @default("template")
    def _default_vue_template(self):
        return """
        <template>
            <div class="ticking-child">tick {{ value }}</div>
        </template>
        <script>
        export default {
            mounted() {
                let n = 0;
                this.timer = setInterval(() => {
                    n += 1;
                    this.value = "tick-" + n;
                }, 50);
            },
            beforeUnmount() {
                clearInterval(this.timer);
            },
        }
        </script>
        """


class ConsoleCollector:
    def __init__(self, page: playwright.sync_api.Page):
        self.page = page
        self.messages = []

    def _on_console(self, msg):
        self.messages.append(msg.text)

    def _on_pageerror(self, error):
        self.messages.append(str(error))

    def __enter__(self):
        self.page.on("console", self._on_console)
        self.page.on("pageerror", self._on_pageerror)
        return self

    def __exit__(self, *args):
        self.page.remove_listener("console", self._on_console)
        self.page.remove_listener("pageerror", self._on_pageerror)

    def sync_errors(self):
        return [m for m in self.messages if SYNC_ERROR in m]


# A child VueTemplate renders inline in its parent's Vue tree. When the kernel
# closes the child, its Vue component stays mounted until the parent
# re-renders. A watcher that fires in that window must not try to sync.
def test_template_watcher_after_close(
    solara_test, page_session: playwright.sync_api.Page
):
    child = TickingTemplate()
    parent = vue.Html(tag="div", children=[child])
    with ConsoleCollector(page_session) as collector:
        display(parent)
        page_session.locator(".ticking-child >> text=tick-2").wait_for()
        child.close()
        page_session.wait_for_timeout(1000)
        # the component is still mounted and still ticking. Not text=tick-30: that shows
        # for 50 ms, and when it is missed the next match is tick-300, after 15 s
        page_session.wait_for_function(
            "document.querySelector('.ticking-child').textContent.split('-')[1] >= 30"
        )
    assert collector.sync_errors() == []


EMITTING_COMPONENT = """
<template>
    <span class="emitting-child">emitting {{ modelValue }}</span>
</template>
<script>
export default {
    props: ["modelValue"],
    emits: ["update:modelValue"],
    mounted() {
        let n = 0;
        this.timer = setInterval(() => {
            n += 1;
            this.$emit("update:modelValue", "tick-" + n);
        }, 50);
    },
    beforeUnmount() {
        clearInterval(this.timer);
    },
}
</script>
"""


# Same race for a VueWidget with v_model: a component that emits
# update:modelValue after the kernel closed the model.
def test_v_model_write_after_close(solara_test, page_session: playwright.sync_api.Page):
    vue.register_component_from_string("closed-model-emitter", EMITTING_COMPONENT)
    child = vue.Html(tag="closed-model-emitter", v_model="initial")
    parent = vue.Html(tag="div", children=[], class_="emitter-parent")
    with ConsoleCollector(page_session) as collector:
        display(parent)
        page_session.locator(".emitter-parent").wait_for(state="attached")
        # VueView registers the app components after it mounts, add the
        # child afterwards so its tag resolves to the registered component
        parent.children = [child]
        page_session.locator(".emitting-child").wait_for()
        # the kernel receives the frontend writes while the model is open
        for _ in range(50):
            if child.v_model != "initial":
                break
            page_session.wait_for_timeout(50)
        assert child.v_model.startswith("tick-")
        child.close()
        page_session.wait_for_timeout(1000)
    assert collector.sync_errors() == []
