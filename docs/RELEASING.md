# Releasing

The release workflow creates GitHub Releases containing the installable Python distributions.

## Release prerequisites

- The change to be released is merged into `main`.
- `pyproject.toml` contains the intended package version.
- CI is green on the commit to be tagged.
- The GitHub Actions workflow has permission to create repository releases.

The workflow does not publish to PyPI. PyPI publishing will be configured separately after the GitHub Release process has been validated.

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
   - `free_linkedin_mcp-<version>-py3-none-any.whl`
   - `free-linkedin-mcp-<version>.tar.gz`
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
python -m pip install ./free_linkedin_mcp-<version>-py3-none-any.whl
free-linkedin-mcp init
```

Set your LinkedIn Developer application credentials and a generated `APP_SECRET_KEY` in the resulting local `.env` file before starting the server.

## Verify checksums

Download the release assets into the same directory and run:

```bash
sha256sum --check SHA256SUMS
```

The checksum file covers the wheel and source distribution. It does not provide a cryptographic signature; artifact signing and PyPI Trusted Publishing are future enhancements.
