# release.sh sets the version here and in js/package.json, in npm's notation:
# 3.3.0-alpha.1. The build normalizes it for the Python package: 3.3.0a1.
__version__ = "3.2.2"
# The versions of jupyter-vue that work with this package: this one and newer, up to the
# next major version.
semver = "^" + __version__
