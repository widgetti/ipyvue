import logging
import sys
import uuid

import ipywidgets as widgets
import pytest
from traitlets import Dict, Unicode

import ipyvue as vue


class Parent(vue.VueTemplate):
    template = Unicode("<template><w-button /></template>").tag(sync=True)
    components = Dict({"w-button": widgets.Button}).tag(
        sync=True, **vue.VueTemplate.class_component_serialization
    )

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.calls = []
        self.buffer_calls = []
        self.fn_calls = 0
        self.secret = "hidden"
        self.nested = {"item": "from-path"}

    def vue_ping(self, data):
        self.calls.append(data)

    def vue_ping_buffers(self, data, buffers):
        self.buffer_calls.append((data, buffers))

    def helper_fn(self, *args, **kwargs):
        self.fn_calls += 1
        if args:
            return f"computed:{args[0]}"
        return "computed"


def _send(widget, content, buffers=None):
    widget._handle_msg(
        {
            "content": {"data": {"method": "custom", "content": content}},
            "buffers": buffers or [],
        }
    )


def _create_button_msg():
    # what the frontend sends for <w-button /> (see VueTemplateRenderer.js)
    return {
        "create_widget": [widgets.Button.__module__, "Button"],
        "id": uuid.uuid4().hex,
        "props": {"description": "hi"},
    }


def test_vue_event_reaches_method():
    parent = Parent()
    _send(parent, {"event": "ping", "data": {"a": 1}})
    assert parent.calls == [{"a": 1}]


def test_off_by_default():
    assert vue.unsafe_class_components is False


def test_class_component_messages_are_dropped_by_default(caplog):
    parent = Parent()
    with caplog.at_level(logging.ERROR, logger="ipyvue"):
        _send(parent, _create_button_msg())
    assert parent._component_instances == []
    assert "unsafe_class_components" in caplog.text


def test_non_string_event_is_dropped(caplog):
    parent = Parent()
    with caplog.at_level(logging.ERROR, logger="ipyvue"):
        _send(parent, {"event": ["ping"], "data": 1})
    assert parent.calls == []
    assert "unsafe_class_components" in caplog.text


def test_non_dict_content_is_dropped(caplog):
    parent = Parent()
    with caplog.at_level(logging.ERROR, logger="ipyvue"):
        _send(parent, ["not", "a", "dict"])
        _send(parent, None)
    assert parent.calls == []
    assert caplog.text.count("unsafe_class_components") == 2


def test_update_ref_and_destroy_widget_are_dropped_by_default(caplog):
    parent = Parent()
    button = widgets.Button(description="hi")
    parent._component_instances = [button]

    with caplog.at_level(logging.ERROR, logger="ipyvue"):
        _send(
            parent,
            {
                "update_ref": {"objectRef": "secret"},
                "prop": "description",
                "id": button.model_id,
            },
        )
        _send(
            parent,
            {
                "update_ref": {"functionRef": "helper_fn"},
                "prop": "description",
                "id": button.model_id,
            },
        )
        _send(parent, {"destroy_widget": button.model_id})

    assert button.description == "hi"
    assert parent.fn_calls == 0
    assert parent._component_instances == [button]
    assert caplog.text.count("unsafe_class_components") == 3


def test_mixed_event_and_create_widget_only_runs_event():
    parent = Parent()
    msg = _create_button_msg()
    msg["event"] = "ping"
    msg["data"] = {"objectRef": "secret", "functionRef": "helper_fn"}
    _send(parent, msg)
    assert parent.calls == [{"objectRef": "secret", "functionRef": "helper_fn"}]
    assert parent.fn_calls == 0
    assert parent._component_instances == []


def test_event_with_buffers_reaches_method():
    parent = Parent()
    _send(parent, {"event": "ping_buffers", "data": {"a": 1}}, buffers=[b"hello"])
    assert parent.buffer_calls == [({"a": 1}, [b"hello"])]


def test_env_var_parsing(monkeypatch):
    monkeypatch.delenv("IPYVUE_UNSAFE_CLASS_COMPONENTS", raising=False)
    assert vue._parse_bool_env("IPYVUE_UNSAFE_CLASS_COMPONENTS", False) is False
    monkeypatch.setenv("IPYVUE_UNSAFE_CLASS_COMPONENTS", "1")
    assert vue._parse_bool_env("IPYVUE_UNSAFE_CLASS_COMPONENTS", False) is True
    monkeypatch.setenv("IPYVUE_UNSAFE_CLASS_COMPONENTS", "true")
    assert vue._parse_bool_env("IPYVUE_UNSAFE_CLASS_COMPONENTS", False) is True
    monkeypatch.setenv("IPYVUE_UNSAFE_CLASS_COMPONENTS", "0")
    assert vue._parse_bool_env("IPYVUE_UNSAFE_CLASS_COMPONENTS", False) is False
    monkeypatch.setenv("IPYVUE_UNSAFE_CLASS_COMPONENTS", "invalid")
    assert vue._parse_bool_env("IPYVUE_UNSAFE_CLASS_COMPONENTS", False) is False


def test_unsafe_class_components_keeps_old_behavior(monkeypatch):
    monkeypatch.setattr(vue, "unsafe_class_components", True)
    parent = Parent()
    _send(parent, _create_button_msg())
    (button,) = parent._component_instances
    assert isinstance(button, widgets.Button)
    assert button.description == "hi"
    _send(parent, {"event": "ping", "data": 2})
    assert parent.calls == [2]


def test_flag_is_read_per_message(monkeypatch):
    # widgets created before the flag is enabled follow it too
    parent = Parent()
    monkeypatch.setattr(vue, "unsafe_class_components", True)
    _send(parent, _create_button_msg())
    assert len(parent._component_instances) == 1


def test_large_and_deeply_nested_payloads_log_short_message(caplog):
    parent = Parent()
    large_dict = {123: "non-string-key"}
    for i in range(25):
        large_dict[f"key_{i}_" + ("k" * 120)] = "v" * 100_000

    depth = sys.getrecursionlimit() + 200
    nested_dict = {}
    cur = nested_dict
    for _ in range(depth):
        nxt = {}
        cur["child"] = nxt
        cur = nxt

    nested_list = []
    cur_list = nested_list
    for _ in range(depth):
        nxt_list = []
        cur_list.append(nxt_list)
        cur_list = nxt_list

    with caplog.at_level(logging.ERROR, logger="ipyvue"):
        parent._handle_event(parent, large_dict, [])
        parent._handle_event(parent, nested_dict, [])
        parent._handle_event(parent, nested_list, [])

    assert parent._component_instances == []
    assert len(caplog.records) == 3

    large_msg = caplog.records[0].getMessage()
    assert "Parent" in large_msg
    assert "unsafe_class_components" in large_msg
    assert "type=dict" in large_msg
    assert "123" not in large_msg
    assert "key_9_" not in large_msg
    assert "v" * 50 not in large_msg
    assert len(large_msg) < 1000

    nested_dict_msg = caplog.records[1].getMessage()
    assert "unsafe_class_components" in nested_dict_msg
    assert "type=dict, keys=['child']" in nested_dict_msg
    assert len(nested_dict_msg) < 300

    nested_list_msg = caplog.records[2].getMessage()
    assert "unsafe_class_components" in nested_list_msg
    assert "type=list" in nested_list_msg
    assert len(nested_list_msg) < 300


def test_unknown_event_does_not_reach_old_branches():
    parent = Parent()
    msg = _create_button_msg()
    msg["event"] = "does_not_exist"
    with pytest.raises(AttributeError, match="vue_does_not_exist"):
        parent._handle_event(parent, msg, [])
    _send(parent, msg)
    assert parent.calls == []
    assert parent.fn_calls == 0
    assert parent._component_instances == []


def test_unsafe_class_components_resolves_object_and_function_refs(monkeypatch):
    monkeypatch.setattr(vue, "unsafe_class_components", True)
    parent = Parent()
    _send(
        parent,
        {
            "create_widget": [widgets.Button.__module__, "Button"],
            "id": uuid.uuid4().hex,
            "props": {
                "description": {"objectRef": "nested", "path": ["item"]},
                "tooltip": {"functionRef": "helper_fn", "args": ["ok"]},
            },
        },
    )
    (button,) = parent._component_instances
    assert button.description == "from-path"
    assert button.tooltip == "computed:ok"
    assert parent.fn_calls == 1
