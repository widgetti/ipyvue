# Release a new version of ipyvue on PyPI and NPM:

The version is only in js/package.json; the Python package gets it from there.

- assert you have a remote called "upstream" pointing to git@github.com:widgetti/ipyvue.git
- assert you have an up-to-date and clean working directory on the branch master
- run `./release.sh [patch | minor | major]`

## Making an alpha release

Give the version in npm's notation, with `-alpha.N`, `-beta.N` or `-rc.N`. The Python
package gets it in Python's notation, 3.3.0a1 here:

    $ ./release.sh 3.3.0-alpha.1

`./release.sh prerelease` then makes 3.3.0-alpha.2. A pre-release goes to the `next` tag
on npm, so that `npm install jupyter-vue` keeps getting the latest stable version.

## Recover from a failed release

If a release fails on CI, and you want to keep the history clean
```
# do fix
$ git rebase -i HEAD~3
$ git tag v1.19.0 -f &&  git push upstream master v1.19.0 -f
```
