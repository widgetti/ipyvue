import re
from importlib.metadata import version

# The version is in js/package.json (see pyproject.toml); the Python package has it in
# Python's notation: 3.3.0alpha1 (or 3.3.0a1) for 3.3.0-alpha.1.
__version__ = version("ipyvue")


def _npm_version(python_version):
    """3.3.0alpha1 or 3.3.0a1 -> 3.3.0-alpha.1, and likewise for beta and rc"""
    names = {"a": "alpha", "b": "beta", "c": "rc"}
    return re.sub(
        r"([a-z]+)(\d+)$",
        lambda m: f"-{names.get(m[1], m[1])}.{m[2]}",
        python_version,
    )


# The version of jupyter-vue, which registers the models under it.
semver = _npm_version(__version__)
