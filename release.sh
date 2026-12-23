#!/bin/bash
set -e -o pipefail
# usage: ./release.sh <patch | minor | major | 3.3.0-alpha.1 | prerelease>, see RELEASE.md
# npm sets the version in js/package.json and js/package-lock.json, and prints it as v3.3.0
version=$(cd js && npm version "$@" --no-git-tag-version)
echo Version tag $version
# with a backup suffix, -i works with both GNU and macOS sed
sed -i.bak "s/^__version__ = .*/__version__ = \"${version#v}\"/" ipyvue/_version.py
rm ipyvue/_version.py.bak
git commit -m "chore: release $version" js/package.json js/package-lock.json ipyvue/_version.py
git tag $version
git push upstream master $version
