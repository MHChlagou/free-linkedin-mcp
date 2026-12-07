# FreeIn MCP

**FreeIn MCP** is the product name. It is an independent integration client and is not affiliated with or endorsed by any third-party platform.

A local-first Model Context Protocol (MCP) server for working with your own LinkedIn profile and preparing LinkedIn text posts through the official LinkedIn APIs.

FreeIn MCP is built with Python, FastMCP, FastAPI and SQLite. It is designed for a single-user local instance and is not currently intended for public or multi-user deployment.

> **Important:** This is an independent, community project and is not affiliated with, endorsed by, or supported by LinkedIn. API access depends on LinkedIn's approval of your application and permissions.

## Project status

The core implementation, Python package, GitHub Release workflow, PyPI Trusted Publishing workflow, and Docker image publishing workflow are in place. First public package and container-image publication, live validation with a LinkedIn Developer application, and production hardening remain outstanding. See the [roadmap](ROADMAP.md).

| Area | Status |
| --- | --- |
| MCP server and local WSL setup | Implemented |
| Python wheel and source distribution packaging | Implemented |
| CLI installation and local configuration initialization | Implemented |
| Dockerfile and Docker Compose configuration | Implemented |
| Automated GHCR image publishing | Workflow configured; first publish pending |
| Automated tagged GitHub Releases with checksums | Implemented; first release pending |
| PyPI publication through Trusted Publishing | Implemented; publisher setup and first release pending |
| LinkedIn OAuth 2.0 flow | Implemented; live credentials required |
| Encrypted local token storage | Implemented |
| OIDC profile lookup | Implemented |
| Local post drafts and approval workflow | Implemented |
| LinkedIn text-post API integration | Implemented; permission and live test pending |
| Multi-user / public deployment | Not supported |

## Features

- LinkedIn OAuth 2.0 authorization-code flow with state validation bound to an HTTP-only cookie.
- OpenID Connect profile lookup using LinkedIn's userinfo endpoint.
- Encrypted local OAuth token storage.
- MCP tools for reading the authorized profile.
- Persistent local post drafts using SQLite.
- Explicit approval state before a post can be published.
- Text-post publishing through LinkedIn's official Posts API.
- CLI command to initialize a local configuration file and start the server.
- Docker image and Compose setup for local deployment.
- Automated hygiene checks, Ruff linting, pytest, and package build validation in GitHub Actions.

## Requirements

- Python 3.12 or newer and Git for source installation, or Docker Engine with the Docker Compose plugin.
- Ubuntu or another Linux distribution, including WSL, for source installation.
- A LinkedIn Developer application with the products and permissions required for the operations you intend to use.

## Run with Docker Compose

The Docker image is published to GitHub Container Registry (GHCR) by GitHub Actions when changes reach `main` and when a version tag (`v*`) is pushed.

1. Clone the repository and create your local environment file:

   ```bash
   git clone https://github.com/MHChlagou/free-linkedin-mcp.git
   cd free-linkedin-mcp
   cp .env.example .env
   ```

2. Edit `.env` and set your LinkedIn Developer application credentials and API version:

   - `LINKEDIN_CLIENT_ID`
   - `LINKEDIN_CLIENT_SECRET`
   - `LINKEDIN_API_VERSION`
   - `APP_SECRET_KEY`

   Generate a strong encryption key, for example:

   ```bash
   openssl rand -hex 32
   ```

   Keep this key stable: it is required to decrypt the OAuth tokens stored in the persistent volume.

3. Register this exact redirect URI in the LinkedIn Developer Portal:

   `http://localhost:8000/oauth/linkedin/callback`

4. Pull and start the service:

   ```bash
   docker compose pull
   docker compose up -d
   ```

5. Open `http://localhost:8000/oauth/linkedin/start` and authorize your LinkedIn account. The MCP endpoint is `http://localhost:8000/mcp/`.

Check the service health with `curl http://127.0.0.1:8000/health` and view logs with `docker compose logs -f`.

The Compose configuration binds the published port to `127.0.0.1` only and persists encrypted tokens and SQLite drafts in the `freein_data` named volume. Do not expose this service publicly. Each tester should run an isolated local instance and authorize their own LinkedIn account. A shared LinkedIn Developer application can be used only if it has the required products and permissions.

The first GHCR package may need to be made public in the repository owner's GitHub Packages settings before users can pull it without authenticating. Until the first image is published, build locally with `docker compose up -d --build`.

## Install from source (WSL / Linux)

Until the first public Python package release is published, install the project from its source repository:

```bash
git clone https://github.com/MHChlagou/free-linkedin-mcp.git
cd free-linkedin-mcp

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install .
```

Initialize your local configuration:

```bash
freein-mcp init
```

This creates a `.env` file in the current directory and refuses to overwrite an existing one. On POSIX systems, the file is created with owner-only permissions. The template is included in the installed wheel, so this command also works when the package is installed from a built distribution.

Generate a local encryption key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set the generated value as `APP_SECRET_KEY` in `.env`. Configure your LinkedIn application values:

- `LINKEDIN_CLIENT_ID`
- `LINKEDIN_CLIENT_SECRET`
- `LINKEDIN_REDIRECT_URI`
- `LINKEDIN_SCOPES`
- `LINKEDIN_API_VERSION`

Register this exact local redirect URI in the LinkedIn Developer Portal:

`http://localhost:8000/oauth/linkedin/callback`

Start the server:

```bash
freein-mcp
```

The CLI also supports `--host`, `--port`, `--reload`, `--no-reload`, and `--version`. Settings default to values from `.env`; command-line host and port options override them.

Check the health endpoint:

```bash
curl http://127.0.0.1:8000/health
```

Open the following URL to start LinkedIn authorization:

`http://127.0.0.1:8000/oauth/linkedin/start`

After successful authorization, the callback stores the token response encrypted in `data/linkedin_tokens.enc`.

The MCP endpoint is:

`http://localhost:8000/mcp/`

## Available MCP tools

| Tool | Purpose |
| --- | --- |
| `get_my_profile` | Read profile fields exposed by the granted OpenID Connect permissions. |
| `create_post_draft` | Save a local post draft. |
| `get_post_draft` | Retrieve a saved draft and its status. |
| `get_pending_posts` | List drafts waiting for review. |
| `list_post_drafts` | List all saved drafts, optionally filtered by status. |
| `submit_post_for_approval` | Move a draft to pending review. |
| `approve_post` | Approve the exact text after explicit user confirmation. |
| `publish_approved_post` | Publish an approved draft through the official LinkedIn Posts API. |
| `retry_failed_post` | Return a failed draft to approved so it can be published again. |

**Publication safety:** never approve or publish a post unless the user has reviewed and explicitly approved the exact content and requested publication.

A draft whose publish attempt fails, or is interrupted by a server stop, is marked `failed`. A failure can happen after LinkedIn accepted the post, so check LinkedIn before using `retry_failed_post`.

## LinkedIn API permissions and limitations

LinkedIn API access depends on the products and permissions approved for your application.

The initial profile integration uses OpenID Connect scopes: `openid`, `profile`, and optionally `email`. These scopes do not provide unrestricted access to edit profile sections such as the headline, About, experience, or skills. Profile editing is therefore not implemented.

The `w_member_social` permission is required for member post creation. LinkedIn must grant this permission to your application. The Posts API also requires a currently supported API version configured through `LINKEDIN_API_VERSION`.

This project does not scrape LinkedIn pages, automate browser sessions, or bypass LinkedIn API restrictions.

## Development and quality checks

For development, install the optional dependencies:

```bash
pip install -e ".[dev]"
python scripts/check_hygiene.py --all --messages
ruff check .
pytest
python -m build
python -m twine check dist/*
```

See [DEVELOPMENT.md](docs/DEVELOPMENT.md), [RELEASING.md](docs/RELEASING.md), [CONTRIBUTING.md](CONTRIBUTING.md), and the [pull request template](.github/pull_request_template.md).

## Security

- Never commit `.env`, LinkedIn client secrets, access tokens, refresh tokens, private keys, or local database files.
- OAuth tokens are encrypted at rest using a key derived from `APP_SECRET_KEY`. Keep that key private and back it up securely. Losing it makes the locally stored token file unreadable.
- OAuth state is bound to an HTTP-only cookie and expires after ten minutes.
- The local token store is intended for single-user development on loopback.
- The Docker Compose configuration publishes the service only on the local loopback interface by default.
- **Do not expose this server to a network or the public internet** until MCP client authentication, TLS, durable OAuth state storage, rate limiting, backups, monitoring, and a security review are complete.

Please read [SECURITY.md](SECURITY.md) before reporting a vulnerability.

## Current limitations

- OAuth refresh is not implemented. Reconnect when the access token expires.
- LinkedIn profile editing is not implemented because the available API permissions do not grant those capabilities.
- Post publishing requires LinkedIn approval for `w_member_social` and a valid `LINKEDIN_API_VERSION`.
- Draft storage uses local SQLite and is intended for one local development instance.
- Live OAuth and real publication have not been validated without the user's LinkedIn application credentials.
- PyPI publication requires the one-time Trusted Publisher configuration described in [RELEASING.md](docs/RELEASING.md). Until the first successful PyPI release, install from source or download and install a wheel from a GitHub Release.

## Documentation

- [Roadmap](ROADMAP.md)
- [Development guide](docs/DEVELOPMENT.md)
- [Release guide](docs/RELEASING.md)
- [Contributing guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)

## License

This project is licensed under the [MIT License](LICENSE). You may use, copy, modify, distribute, sublicense, and sell copies of the software, subject to the license conditions.
