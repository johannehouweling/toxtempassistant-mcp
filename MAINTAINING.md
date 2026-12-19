# Maintaining the desktop packages

## Commit and version policy

Use a Conventional Commit subject on every commit reaching `main`. For squash
merges, use the PR title as that subject. The largest change since the last
`vX.Y.Z` tag wins across both packages. Examples starting from `v0.1.0`:

| Subject or footer | Next release |
| --- | --- |
| `fix(core): preserve line endings` or `perf: speed up export` | `0.1.1` |
| `feat(cli): add a command` | `0.2.0` |
| `feat!: change the draft schema` or a `BREAKING CHANGE:` footer | `1.0.0` |
| `docs:`, `ci:`, `test:`, `build:`, `chore:`, `style:`, `refactor:` alone | No release |

The initial feature commit yields `v0.1.0`. Preview the next tag with a full
checkout on `main` (a no-op prints the previous tag):

```sh
uvx --from python-semantic-release==10.7.0 semantic-release version --print-tag
```

## Checks and automated releases

CI checks the lockfile, package alignment, Ruff, mypy and pytest. Installed
wheels are tested outside the repository on Linux, macOS and Windows with
Python 3.12 and 3.14. To reproduce locally, start with an empty `dist/`:

```sh
uv sync --locked --all-packages
uv run --all-packages python scripts/versions.py
uv run --all-packages pytest -q
uv build --all-packages
uv run --all-packages python scripts/test_wheels.py
```

After CI passes on `main`, Python Semantic Release generates a conventional
release commit, changelog and tag. The workflow rebuilds and tests the bumped
wheels before pushing commit and tag atomically. Allow Actions to write contents
and the repository bot to update `main` and `v*`. The built-in GitHub token
does not trigger another push workflow. No personal access token is needed.
Pull after a release with `git pull --ff-only` before starting more work.

If the push fails, resolve permissions and run **CI and release** on current
`main`. If the push succeeded but draft creation failed, check out the exact
tag in a clean directory, rebuild and test as above, and recover the draft with
`gh release create vX.Y.Z --verify-tag --draft --generate-notes dist/*.whl dist/*.tar.gz`.
Never move a published tag.

## Publication is opt-in

Confirm rights to redistribute the questionnaire before publishing anything,
including to TestPyPI. Draft GitHub Releases require human review; the Git tag
and source are public immediately. Do not publish the draft until it is ready.

1. Configure GitHub environments `testpypi` and `pypi`, with required reviewers
   for production. Register both `toxtempassistant-core` and `toxtempassistant-mcp`
   as trusted publishers on each index. Use owner `johannehouweling`, repository
   `toxtempassistant-mcp`, workflow `publish.yml` and the matching environment.
2. Run **Publish Python distributions** manually on `main` with the draft tag
   to upload its four tested assets to TestPyPI. Manual runs never target PyPI.
3. Set the GitHub Actions repository variable `PUBLISH_PYPI` to `true` only
   when ready. Publishing a non-prerelease GitHub Release then uploads the same
   wheels and source distributions to PyPI, core first. No index tokens are stored.
   Leaving the variable unset allows GitHub-only releases. For a failed upload,
   rerun the failed job rather than changing any released files.