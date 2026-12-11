# Contributing

Contributions are welcome, and they are greatly appreciated! Every little bit
helps, and credit will always be given.

You can contribute in many ways:

## Types of Contributions

### Report Bugs

Report bugs at <https://github.com/javipalanca/spade_bdi/issues>.

If you are reporting a bug, please include:

- Your operating system name and version.
- Any details about your local setup that might be helpful in troubleshooting.
- Detailed steps to reproduce the bug.

### Fix Bugs

Look through the GitHub issues for bugs. Anything tagged with "bug" and "help
wanted" is open to whoever wants to implement it.

### Implement Features

Look through the GitHub issues for features. Anything tagged with "enhancement"
and "help wanted" is open to whoever wants to implement it.

### Write Documentation

Spade-BDI could always use more documentation, whether as part of the
official Spade-BDI docs, in docstrings, or even on the web in blog posts,
articles, and such.

### Submit Feedback

The best way to send feedback is to file an issue at <https://github.com/javipalanca/spade_bdi/issues>.

If you are proposing a feature:

- Explain in detail how it would work.
- Keep the scope as narrow as possible, to make it easier to implement.
- Remember that this is a volunteer-driven project, and that contributions
  are welcome :)

## Get started

Ready to contribute? Here's how to set up SPADE-BDI for local development.

1. Fork the `spade_bdi` repo on GitHub.
2. Clone your fork locally:

    ```bash
    git clone git@github.com:your_name_here/spade_bdi.git
    cd spade_bdi
    ```

3. Install your local copy with its development dependencies. With [uv](https://docs.astral.sh/uv/) (recommended):

    ```bash
    uv sync --extra dev
    ```

    Or in a virtual environment with pip:

    ```bash
    pip install -e ".[dev]"
    ```

4. Create a branch for local development from `develop` (`master` only receives releases):

    ```bash
    git checkout -b feature/name-of-your-feature develop
    ```

5. When you're done making changes, check that they pass the linter and the tests, on every supported Python version
   with tox:

    ```bash
    make lint
    make test
    make test-all
    ```

6. Commit your changes and push your branch to GitHub:

    ```bash
    git add .
    git commit -m "Your detailed description of your changes."
    git push origin feature/name-of-your-feature
    ```

7. Submit a pull request to the `develop` branch through the GitHub website.

## Pull request guidelines

Before you submit a pull request, check that it meets these guidelines:

1. The pull request should include tests.
2. If the pull request adds functionality, the docs should be updated: put your new functionality into a function with
   a docstring, explain it in the documentation (`docs/`) and add a line to `HISTORY.md`.
3. The pull request should work for Python 3.11, 3.12, 3.13 and 3.14. Check
   <https://github.com/javipalanca/spade_bdi/actions> and make sure that the tests pass for all supported Python
   versions.

## Documentation

The documentation is written in Markdown and built with [MkDocs](https://www.mkdocs.org/) and
[Material for MkDocs](https://squidfunk.github.io/mkdocs-material/). Serve it at <http://127.0.0.1:8000>, reloading
it on changes, or build it (failing on warnings, as the CI does):

```bash
make servedocs
make docs
```

## Tips

To run a subset of tests:

```bash
uv run pytest tests/test_spade_bdi.py
uv run pytest tests/test_spade_bdi.py -k "test_name"
```

## Deploying

Prepare a release on a release branch with a clean worktree, then bump the
version:

``` shell
$ uv run --extra dev bump-my-version bump patch --no-commit --no-tag
```

Update `README.md` and `HISTORY.md`, replace the release's `unreleased`
label with its publication date when known, then validate the package:

``` shell
$ uv lock
$ uv run --extra dev pytest
$ make dist
```

Review and commit the changes before merging the release. Once the release is
merged into `master`, tag it and push the tag:

``` shell
$ git checkout master && git pull
$ git tag -a X.Y.Z -m "SPADE-BDI X.Y.Z"
$ git push origin X.Y.Z
```

The tag runs the `publish.yml` workflow, which checks that the tag is the version
of the package, builds it with `uv build`, publishes it on PyPI with `uv publish`
(PyPI Trusted Publishing, no token) and creates the GitHub release of the tag,
with the notes of the version in `HISTORY.md` and the distributions.

`make release` publishes from a local copy instead (configure the credentials
with uv's publication settings, e.g. `UV_PUBLISH_TOKEN`); `make release
UV_PUBLISH_FLAGS=--dry-run` builds without uploading. Both `make dist` and `make
release` replace any existing files in `dist/` before building.

The `docs.yml` workflow publishes each push to
`develop` at <https://spadeagents.eu/docs/spade_bdi/develop/> and each push to
`master` at <https://spadeagents.eu/docs/spade_bdi/>.
