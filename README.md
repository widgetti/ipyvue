[![Version](https://img.shields.io/npm/v/jupyter-vue.svg)](https://www.npmjs.com/package/jupyter-vue)
[![Version](https://img.shields.io/pypi/v/ipyvue.svg)](https://pypi.python.org/project/ipyvue)
[![Conda Version](https://img.shields.io/conda/vn/conda-forge/ipyvue.svg)](https://anaconda.org/conda-forge/ipyvue)
[![black badge](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

ipyvue
======

Jupyter widgets base for [Vue](https://vuejs.org/) libraries

Installation
------------

To install use pip:

    $ pip install ipyvue
    $ jupyter nbextension enable --py --sys-prefix ipyvue


For a development installation (requires npm),

    $ git clone https://github.com/mariobuikhuizen/ipyvue.git
    $ cd ipyvue
    $ pip install -e ".[dev]"
    $ jupyter nbextension install --py --symlink --sys-prefix ipyvue
    $ jupyter nbextension enable --py --sys-prefix ipyvue
    $ jupyter labextension develop . --overwrite

Scoped CSS Support
------------------

`<style scoped>` in `VueTemplate` templates is supported but disabled by default for backwards
compatibility. When enabled, CSS rules only apply to the component's own elements.

Enable globally via environment variable:

    $ IPYVUE_SCOPED_CSS_SUPPORT=1 jupyter lab

Or in Python:

```python
import ipyvue
ipyvue.scoped_css_support = True
```

Or per widget:

```python
from ipyvue import VueTemplate

class MyComponent(VueTemplate):
    template = """
    <template>
        <span class="styled">Hello</span>
    </template>
    <style scoped>
        .styled { color: red; }
    </style>
    """

widget = MyComponent(scoped_css_support=True)
```

Note: The `css` trait with `scoped=True` always works, regardless of this setting:

```python
widget = VueTemplate(
    template="<template><span class='x'>Hi</span></template>",
    css=".x { color: blue; }",
    scoped=True
)
```

Class Components
----------------

Widget classes as Vue components (passing a widget class as a value in `VueTemplate.components`, plus `objectRef` and `functionRef` props) are disabled by default.
With this setting off, `VueTemplate` only accepts `vue_*` events from the frontend and drops other custom messages.
In the browser, a class component stays a placeholder and shows no error.
On the server, the `ipyvue` logger writes an error line that names `ipyvue.unsafe_class_components`.

Only enable this feature when every user of the frontend may run code on the server, as in a local notebook.
Do not enable it in any served app whose users may not run code on the server (such as a Solara or Voila app, even a public app with one user at a time).

Enable via environment variable (`1`, `true`, `yes`, or `on`, case-insensitive):

    $ IPYVUE_UNSAFE_CLASS_COMPONENTS=1 jupyter lab

Or in Python (the setting is read for each message, so you can change it after widgets already exist):

```python
import ipyvue
ipyvue.unsafe_class_components = True
```

Sponsors
--------

Project ipyvue receives direct funding from the following sources:

[![MSD](resources/msd-logo.svg)](https://msd.com)
