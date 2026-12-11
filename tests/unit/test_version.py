import json
from pathlib import Path

import pytest

import ipyvue
from ipyvue._version import _npm_version, semver


@pytest.mark.parametrize(
    "python_version, npm_version",
    [
        ("3.2.1", "3.2.1"),
        # hatch-nodejs-version keeps the name of the pre-release
        ("3.3.0alpha1", "3.3.0-alpha.1"),
        ("3.3.0beta2", "3.3.0-beta.2"),
        ("3.3.0rc10", "3.3.0-rc.10"),
        # the normalized notation
        ("3.3.0a1", "3.3.0-alpha.1"),
        ("3.3.0b2", "3.3.0-beta.2"),
    ],
)
def test_npm_version(python_version, npm_version):
    assert _npm_version(python_version) == npm_version


def test_semver_is_the_version_of_jupyter_vue():
    # the package.json of the built labextension, with the version of js/package.json
    src = ipyvue._jupyter_labextension_paths()[0]["src"]
    package_json = Path(ipyvue.__file__).parent / src / "package.json"
    assert semver == json.loads(package_json.read_text())["version"]
