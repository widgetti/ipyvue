import os

from ._version import __version__
from .Html import Html
from .Template import Template, watch
from .esm import Module, define_module
from .VueWidget import VueWidget
from .VueTemplateWidget import VueTemplate
from .VueComponentRegistry import (
    VueComponent,
    register_component_from_string,
    register_component_from_file,
)


def _parse_bool_env(key: str, default: bool = False) -> bool:
    """Parse boolean from environment variable."""
    val = os.environ.get(key, "").lower()
    if val in ("1", "true", "yes", "on"):
        return True
    if val in ("0", "false", "no", "off"):
        return False
    return default


# Global default for scoped CSS support in VueTemplate.
# Can be set via environment variable IPYVUE_SCOPED_CSS_SUPPORT=1
# or changed at runtime: ipyvue.scoped_css_support = True
scoped_css_support = _parse_bool_env("IPYVUE_SCOPED_CSS_SUPPORT", False)

# Accept the frontend messages behind widget classes as components (a class as a
# value in `components`, plus objectRef/functionRef props). Those messages let the
# frontend pick which Python code runs, so only enable this when every user of the
# frontend may run code, as in a local notebook. When off, template widgets only
# accept vue_* events.
# Can be set via environment variable IPYVUE_UNSAFE_CLASS_COMPONENTS=1
# or changed at runtime: ipyvue.unsafe_class_components = True
unsafe_class_components = _parse_bool_env("IPYVUE_UNSAFE_CLASS_COMPONENTS", False)


def _jupyter_labextension_paths():
    return [
        {
            "src": "labextension",
            "dest": "jupyter-vue",
        }
    ]


def _jupyter_nbextension_paths():
    return [
        {
            "section": "notebook",
            "src": "nbextension",
            "dest": "jupyter-vue",
            "require": "jupyter-vue/extension",
        }
    ]
