# Releasing

The release workflow creates GitHub Releases containing the installable Python distributions.

## Release prerequisites

- The change to be released is merged into `main`.
- `pyproject.toml` contains the intended package version.
- CI is green on the commit to be tagged.
- The GitHub Actions workflow has permission to create repository releases.

The GitHub Release workflow is separate from PyPI publishing. Once the PyPI Trusted Publisher is configured, the Release workflow starts the publishing workflow as its last step.

## Configure PyPI Trusted Publishing (one time)

Before the first tagged release, configure PyPI to trust the dedicated publishing workflow. No PyPI API token or GitHub secret is required.

1. Sign in to [PyPI](https://pypi.org/).
2. If the project does not exist yet, open [PyPI's publishing settings](https://pypi.org/manage/account/publishing/) and add a pending publisher with:
   - **PyPI project name:** `freein-mcp` (confirm that this normalized name is available first)
   - **Owner:** `MHChlagou`
   - **Repository:** `free-linkedin-mcp`
   - **Workflow name:** `publish.yml`
   - **Environment:** `pypi`
3. If the project already exists and you own it, add the same trusted publisher from that project's **Publishing** settings instead.
4. In GitHub, open **Settings → Environments → New environment**, create `pypi`, and require reviewers / prevent self-review where your repository settings support it. This adds a manual approval gate before publishing.

The pending publisher is activated by its first successful publication. The workflow uses PyPI's OIDC Trusted Publishing; do not create or store a long-lived PyPI API token.

Official setup references: [PyPI Trusted Publishers](https://docs.pypi.org/trusted-publishers/using-a-publisher/) and [PyPA GitHub Actions publishing guide](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/).

## Cut a release

1. Update `project.version` in `pyproject.toml` as part of a reviewed pull request.
2. Merge that version change into `main`.
3. Create and push an annotated tag that exactly matches the package version, prefixed with `v`:

   ```bash
   git checkout main
   git pull --ff-only
   git tag -a v0.2.0 -m "Release v0.2.0"
   git push origin v0.2.0
   ```

4. Monitor the **Release** workflow in GitHub Actions.
5. Verify the resulting GitHub Release contains:
   - `freein_mcp-<version>-py3-none-any.whl`
   - `freein-mcp-<version>.tar.gz`
   - `SHA256SUMS`

The example tag above is illustrative. Always use the exact version currently declared in `pyproject.toml`.

## Automated release safeguards

The workflow:

- Runs only for pushed tags matching `v*`.
- Rejects a tag unless it exactly matches `v` plus the package version in `pyproject.toml`.
- Runs repository hygiene, Ruff, and pytest checks.
- Builds both wheel and source distribution.
- Validates distribution metadata with Twine.
- Installs the wheel into a clean virtual environment and exercises the CLI and configuration initializer.
- Generates SHA-256 checksums for the distributions.
- Creates a GitHub Release with generated release notes and attaches the distributions and checksum file.

A failed validation stops the workflow before a GitHub Release is created.

## Install from a GitHub Release

Download the wheel from the GitHub Release assets, then install it in a Python 3.12+ environment:

```bash
python -m pip install ./freein_mcp-<version>-py3-none-any.whl
freein-mcp init
```

Set your LinkedIn Developer application credentials and a generated `APP_SECRET_KEY` in the resulting local `.env` file before starting the server.

## Verify checksums

Download the release assets into the same directory and run:

```bash
sha256sum --check SHA256SUMS
```

The checksum file covers the wheel and source distribution. It does not provide a cryptographic signature; artifact signing and PyPI Trusted Publishing are future enhancements.


## Automatic PyPI publication

After the Release workflow has created the GitHub Release, its last step starts `.github/workflows/publish.yml` for the same tag. That workflow checks out the exact release tag, verifies that the tag matches the package version, rebuilds and validates the wheel and source distribution, and publishes them using `pypa/gh-action-pypi-publish`.

The Release workflow starts it explicitly because a release created with the workflow's own `GITHUB_TOKEN` does not emit an event that starts other workflows. Releases v0.2.0, v0.2.1 and v0.3.0 were created before this was in place and were not published to PyPI.

To publish an existing release, or to retry one, start the workflow by hand:

```bash
gh workflow run publish.yml --ref main -f tag=v0.3.0
```

The publishing job:
- Runs when the Release workflow starts it, when it is started by hand for a tag, or when a person publishes a GitHub Release.
- Uses the dedicated GitHub `pypi` environment.
- Has only the `id-token: write` permission needed for OIDC Trusted Publishing.
- Does not use a stored PyPI API token.
- Stops if the tag/version check or distribution validation fails.

If the Trusted Publisher has not been configured, PyPI publication will fail while the already-created GitHub Release remains available. Configure the publisher and re-run the failed **Publish to PyPI** workflow for that release, or start it by hand as shown above.
