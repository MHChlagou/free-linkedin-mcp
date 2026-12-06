# Contributing

Thank you for considering a contribution to LinkedIn MCP. Contributions should keep the project local-first, security-conscious, API-compliant, and safe by default.

## Before you start

1. Read the [README](README.md), [roadmap](ROADMAP.md), and [security policy](SECURITY.md).
2. Search existing issues and pull requests before starting substantial work.
3. For significant changes, open an issue first to discuss the design and scope.
4. Do not start work that depends on LinkedIn permissions or API behavior without checking the current official LinkedIn documentation.

## Development setup

Use Python 3.12 or newer:

```bash
git clone https://github.com/MHChlagou/free-linkedin-mcp.git
cd free-linkedin-mcp
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
cp .env.example .env
```

Use test credentials only in your local environment. Never put secrets in source code, fixtures, logs, screenshots, issue reports, or pull requests.

## Branch and commit conventions

- Create a focused branch from the latest `main`.
- Suggested branch prefixes: `feat/`, `fix/`, `docs/`, `test/`, `refactor/`, and `chore/`.
- Keep changes small and scoped to one purpose.
- Write clear commit messages describing the change.
- Do not add generated files, local databases, token stores, virtual environments, or `.env` files.
- Follow the repository's commit/text hygiene checks. In particular, do not add em-dash characters or `Co-authored-by` trailers to commit messages.

## Required checks

Run these commands before opening a pull request:

```bash
python scripts/check_hygiene.py --all --messages
ruff check .
pytest
```

All checks must pass. If a check cannot run, explain why in the pull request and provide the relevant output. Add or update tests for behavior changes and bug fixes.

## Pull request requirements

Every pull request must:

- Explain the problem and the proposed solution.
- Link the related issue when one exists.
- Describe user-visible behavior and any compatibility impact.
- Include tests for changed behavior and list the exact checks run.
- Update documentation and `.env.example` when configuration or setup changes.
- Identify security, privacy, OAuth, token-handling, and LinkedIn API implications.
- Confirm that no secrets, personal data, real tokens, or private user content are included.
- Call out any manual validation that still requires LinkedIn Developer credentials.

The repository CI must pass before a change is considered ready to merge. Changes to authentication, token storage, publishing, permissions, or deployment security should receive explicit maintainer review. Do not merge a failing or bypassed check merely to make the branch green.

## Security and privacy expectations

- Never log OAuth access tokens, refresh tokens, client secrets, authorization codes, or encryption keys.
- Never weaken OAuth state validation, token encryption, or explicit publication approval to make a test pass.
- Never add scraping, credential harvesting, browser automation, or mechanisms intended to bypass LinkedIn's official API restrictions.
- Never publish real LinkedIn content in tests. Live tests must be opt-in, use an account controlled by the tester, and require explicit approval of the exact post text.
- Keep local development bound to loopback unless the required remote security controls have been implemented and reviewed.

Report vulnerabilities privately as described in [SECURITY.md](SECURITY.md), not in public issues.

## Style

- Follow the existing Python style and Ruff configuration.
- Prefer readable, typed, testable code.
- Keep dependencies minimal and justify new runtime dependencies.
- Document new configuration variables and safe defaults.
- Avoid unrelated formatting changes.

## Review and merge

Maintainers review scope, correctness, tests, documentation, API compliance, and security impact. A pull request should be merged only after required checks pass and requested changes are addressed. Squash merges are preferred to keep the history focused.

## Recommended GitHub repository settings

For a public project, maintainers should configure a ruleset for `main` in GitHub repository Settings:

- Require pull requests before merging; do not allow direct pushes to `main`.
- Require at least one approving review when another maintainer is available.
- Require the `quality` status check from the CI workflow before merging.
- Require conversation resolution and dismiss stale approvals when new commits are pushed.
- Block force pushes and branch deletion.
- Restrict bypass permissions to a small, explicitly trusted maintainer group.

These are recommended repository settings. The documentation and pull request template do not activate GitHub branch protection by themselves.
