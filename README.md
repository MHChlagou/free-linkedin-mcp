# FreeIn MCP

**FreeIn MCP** is the product name. It is an independent integration client and is not affiliated with or endorsed by any third-party platform.

A local-first Model Context Protocol (MCP) server for working with your own LinkedIn profile and preparing LinkedIn text posts through the official LinkedIn APIs.

FreeIn MCP is built with Python, FastMCP, FastAPI and SQLite. It is designed for a single-user local instance and is not currently intended for public or multi-user deployment.

> **Important:** This is an independent, community project and is not affiliated with, endorsed by, or supported by LinkedIn. API access depends on LinkedIn's approval of your application and permissions.

## Project status

The core implementation is in place and released: the package is on [PyPI](https://pypi.org/project/freein-mcp/), tagged GitHub Releases carry the distributions and checksums, and the Docker image is on GitHub Container Registry. Text, link, image and document posts, scheduling and post deletion have been run against the live LinkedIn API. Comments and reactions, which need an additional LinkedIn permission, and production hardening remain outstanding. See the [roadmap](ROADMAP.md).

| Area | Status |
| --- | --- |
| MCP server and local WSL setup | Implemented |
| Python wheel and source distribution packaging | Implemented |
| CLI installation and local configuration initialization | Implemented |
| Dockerfile and Docker Compose configuration | Implemented |
| Automated GHCR image publishing | Implemented; public image published |
| Automated tagged GitHub Releases with checksums | Implemented |
| PyPI publication through Trusted Publishing | Implemented; published as `freein-mcp` |
| LinkedIn OAuth 2.0 flow | Implemented; live credentials required |
| Encrypted local token storage | Implemented |
| OIDC profile lookup | Implemented |
| Local post drafts and approval workflow | Implemented |
| Draft editing, scheduling and failure tracking | Implemented |
| LinkedIn text-post API integration | Implemented; validated against the live API |
| Link, image and document posts | Implemented; validated against the live API |
| Multi-image posts and link thumbnails | Implemented; live test pending |
| Post deletion | Implemented; validated against the live API |
| Comments and reactions | Implemented; needs `w_member_social_feed`, live test pending |
| Multi-user / public deployment | Not supported |

## Features

- LinkedIn OAuth 2.0 authorization-code flow with state validation bound to an HTTP-only cookie.
- OpenID Connect profile lookup using LinkedIn's userinfo endpoint.
- Encrypted local OAuth token storage.
- MCP tools for reading the authorized profile.
- Persistent local post drafts using SQLite.
- Explicit approval state before a post can be published. Editing a draft, its visibility or its attachment clears the approval.
- Text-post publishing through LinkedIn's official Posts API, with the text escaped for LinkedIn's little text format.
- Optional attachment (a link with an optional thumbnail, one image, 2 to 20 images or a document), and a choice between public and connections-only visibility.
- Scheduled publishing of an approved draft while the server is running.
- A stored failure reason on drafts that could not be published, and a retry path.
- Deletion of a published post, comments and reactions through the official APIs.
- A connection status tool that shows token expiry and granted scopes.
- MCP resources for reading drafts and an MCP prompt for writing a post.
- CLI command to initialize a local configuration file and start the server.
- Docker image and Compose setup for local deployment.
- Automated hygiene checks, Ruff linting, pytest, and package build validation in GitHub Actions.

## Requirements

- Python 3.12 or newer for installation with pip (and Git to install from source), or Docker Engine with the Docker Compose plugin.
- Ubuntu or another Linux distribution, including WSL, for installation with pip.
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

The image is public, so `docker compose pull` needs no authentication. Tags follow the releases (for example `0.3.0`), and `latest` tracks `main`. To build the image locally instead, run `docker compose up -d --build`.

## Install with pip (WSL / Linux)

Install the released package from [PyPI](https://pypi.org/project/freein-mcp/) into a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install freein-mcp
```

To run unreleased changes instead, install from the source repository in the same way:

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

It answers with `"database": "ok"` and the state of the LinkedIn connection (`connected`, `expired`, `not_connected` or `unreadable_credentials`). If the draft database cannot be read, it answers with HTTP 503. The LinkedIn state does not change the HTTP status, because the server runs before an account is connected.

The server writes its logs to standard error as one JSON object per line. Set `LOG_LEVEL` in `.env` to change the level. Post text, tokens and profile data are not logged; values that look like credentials, and the `code` and `state` of the OAuth callback, are replaced with `[redacted]`.

Open the following URL to start LinkedIn authorization:

`http://127.0.0.1:8000/oauth/linkedin/start`

After successful authorization, the callback stores the token response encrypted in `data/linkedin_tokens.enc`.

The MCP endpoint is:

`http://localhost:8000/mcp/`

### Reconnect when the token expires or is revoked

A LinkedIn access token lasts 60 days. LinkedIn issues refresh tokens only to approved partner applications, so the server cannot renew it and you authorize again instead:

1. Call `get_connection_status` at any time to see how many days are left.
2. Once the token has expired, or you removed the application's access in your LinkedIn settings, the tools answer with a message that asks you to reconnect.
3. Open `http://127.0.0.1:8000/oauth/linkedin/start` again. The new token replaces the stored one.

Drafts are kept across a reconnect. A draft whose publish failed because of the token is marked `failed` with the reason; after reconnecting, check that the post is not on LinkedIn, then use `retry_failed_post`.

## Available MCP tools

| Tool | Purpose |
| --- | --- |
| `get_my_profile` | Read profile fields exposed by the granted OpenID Connect permissions. |
| `get_connection_status` | Show whether LinkedIn is connected, when the token expires and the granted scopes. |
| `disconnect_linkedin` | Delete the credentials stored on this machine. |
| `create_post_draft` | Save a local post draft with a visibility of `PUBLIC` or `CONNECTIONS`. |
| `update_post_draft` | Change a draft's text or visibility. |
| `attach_link_to_draft` | Attach a link with a title, a description and an optional thumbnail. |
| `attach_image_to_draft` | Attach a JPG, PNG or GIF from the media directory. |
| `attach_images_to_draft` | Attach 2 to 20 images from the media directory, shown in the given order. |
| `attach_document_to_draft` | Attach a PDF, PPT, PPTX, DOC or DOCX from the media directory. |
| `remove_draft_attachment` | Remove a draft's attachment. |
| `discard_post_draft` | Permanently delete a draft that is not published. |
| `get_post_draft` | Retrieve a saved draft and its status. |
| `get_pending_posts` | List drafts waiting for review. |
| `list_post_drafts` | List all saved drafts, optionally filtered by status. |
| `submit_post_for_approval` | Move a draft to pending review. |
| `reject_post` | Return a draft waiting for review to draft. |
| `approve_post` | Approve the exact text after explicit user confirmation. |
| `publish_approved_post` | Publish an approved draft through the official LinkedIn Posts API. |
| `schedule_approved_post` | Publish an approved draft at a given time. |
| `cancel_scheduled_post` | Cancel a scheduled publish and keep the approval. |
| `retry_failed_post` | Return a failed draft to approved so it can be published again. |
| `delete_published_post` | Delete from LinkedIn a post published from a draft. |
| `comment_on_post` | Comment on a post by its URN. |
| `react_to_post` | React to a post by its URN. |

The server also exposes the drafts as MCP resources (`freein://drafts` and `freein://drafts/{draft_id}`) and a `write_linkedin_post` prompt that walks a client through drafting and review.

**Publication safety:** never approve or publish a post unless the user has reviewed and explicitly approved the exact content and requested publication. The visibility and any attachment are published with the text, so show them during review. Comments and reactions are sent immediately and do not go through the draft workflow, so confirm the exact comment text with the user first.

A draft goes through `draft`, `pending_approval`, `approved`, optionally `scheduled`, then `publishing` and `published`. Any edit returns it to `draft` and clears the approval. A draft whose publish attempt fails, or is interrupted by a server stop, is marked `failed` with a `failure_reason`. A failure can happen after LinkedIn accepted the post, so check LinkedIn before using `retry_failed_post`.

### Attachments

Image and document attachments are read only from the directory set by `MEDIA_DIR` (default `data/media`). Copy the file there first and pass its name. With Docker Compose the directory is inside the `freein_data` volume, for example `docker compose cp photo.png freein-mcp:/app/data/media/`. The file is hashed when it is attached, and publishing is refused if it changed afterwards.

LinkedIn does not read link previews through the API, so a link post shows the title and description you provide. It has a thumbnail only if you pass `thumbnail_file_name`, an image in the media directory.

A multi-image post takes 2 to 20 images, each with optional alt text. Every attached file is checked again when the post is published: if one changed after it was attached, the post is not created.

### Scheduling

`schedule_approved_post` takes an ISO 8601 time with a UTC offset, such as `2027-01-15T09:30:00+01:00`. The server checks for due drafts every 30 seconds and must be running at that time with a valid token. A draft that is more than 15 minutes overdue is marked `failed` instead of being published late.

## LinkedIn API permissions and limitations

LinkedIn API access depends on the products and permissions approved for your application.

The initial profile integration uses OpenID Connect scopes: `openid`, `profile`, and optionally `email`. These scopes do not provide unrestricted access to edit profile sections such as the headline, About, experience, or skills. Profile editing is therefore not implemented.

The `w_member_social` permission is required for member post creation, media upload and post deletion. LinkedIn must grant this permission to your application. The Posts API also requires a currently supported API version configured through `LINKEDIN_API_VERSION`.

LinkedIn's current documentation lists `w_member_social_feed` for comments and reactions. It is not in the default `LINKEDIN_SCOPES`, because requesting a scope your application does not have makes authorization fail. Add it to `LINKEDIN_SCOPES` and reconnect if your application has been granted it.

Reading your feed or post analytics is not implemented: the `r_member_social` permission is restricted by LinkedIn.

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

- The access token is not refreshed, because LinkedIn issues refresh tokens only to approved partner applications. Reconnect every 60 days.
- LinkedIn profile editing is not implemented because the available API permissions do not grant those capabilities.
- Post publishing requires LinkedIn approval for `w_member_social` and a valid `LINKEDIN_API_VERSION`.
- Draft storage uses local SQLite and is intended for one local development instance.
- Live validation so far used connections-only posts: text, link, image and document posts, scheduling and post deletion were accepted by LinkedIn. Comments and reactions follow LinkedIn's documentation but have not been run successfully, because they need `w_member_social_feed`. How escaped text is displayed has not been checked, since the application cannot read posts back.
- Post text is limited to 3,000 characters, the limit of LinkedIn's own editor. The API documentation does not state a limit.
- Post text is treated as plain text. Mentions are not supported; hashtags written as `#topic` are kept.
- Scheduled posts are published only while the server is running.
- `disconnect_linkedin` removes the local credentials but does not revoke the token at LinkedIn.

## Documentation

- [Roadmap](ROADMAP.md)
- [Development guide](docs/DEVELOPMENT.md)
- [Release guide](docs/RELEASING.md)
- [Contributing guide](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)

## License

This project is licensed under the [MIT License](LICENSE). You may use, copy, modify, distribute, sublicense, and sell copies of the software, subject to the license conditions.
