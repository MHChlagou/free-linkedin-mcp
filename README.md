# LinkedIn MCP

A personal LinkedIn MCP server built with Python and FastMCP.

The first development target is local execution on WSL. Deployment to a VPS will be considered after local validation.

See [ROADMAP.md](ROADMAP.md) for the next integration, validation, resilience, and deployment steps.

## Features

- LinkedIn OAuth 2.0 authorization code flow.
- One-time OAuth state validation bound to an HTTP-only browser cookie.
- OpenID Connect profile lookup using LinkedIn's userinfo endpoint.
- Encrypted local storage for OAuth tokens.
- MCP tools for reading the authorized profile.
- Persistent local post drafts using SQLite.
- Explicit approval state before a post can be published.
- LinkedIn Posts API integration for text posts.

## API limitations

LinkedIn API access depends on the products and permissions approved for the application.

The initial profile integration uses OpenID Connect scopes: `openid`, `profile`, and optionally `email`. These scopes do not provide unrestricted access to edit profile sections such as the headline, About, experience, or skills.

The `w_member_social` permission is required for member post creation. LinkedIn must grant this permission to the application. The Posts API also requires a currently supported LinkedIn API version, configured through `LINKEDIN_API_VERSION`.

The application does not scrape LinkedIn pages or bypass API restrictions.

## Local development on WSL

Requirements:

- Ubuntu or another WSL Linux distribution.
- Python 3.12 or newer.
- Git.

Clone and install:

```bash
git clone https://github.com/MHChlagou/free-linkedin-mcp.git
cd free-linkedin-mcp

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"

cp .env.example .env
mkdir -p data
```

Generate a local encryption key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Put the generated value in `APP_SECRET_KEY` in your local `.env` file.

Configure your LinkedIn application values in `.env`:

- `LINKEDIN_CLIENT_ID`
- `LINKEDIN_CLIENT_SECRET`
- `LINKEDIN_REDIRECT_URI`
- `LINKEDIN_SCOPES`
- `LINKEDIN_API_VERSION`

Register the exact redirect URI in the LinkedIn Developer Portal:

`http://localhost:8000/oauth/linkedin/callback`

Start the server:

```bash
python -m app.main
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

Start LinkedIn authorization by opening:

`http://127.0.0.1:8000/oauth/linkedin/start`

After successful authorization, the callback stores the token response encrypted in `data/linkedin_tokens.enc`.

The MCP endpoint is:

`http://127.0.0.1:8000/mcp`

## MCP tools

- `get_my_profile`: read profile fields exposed by the granted OpenID Connect permissions.
- `create_post_draft`: save a local post draft.
- `get_post_draft`: retrieve a saved draft and its status.
- `get_pending_posts`: list drafts waiting for review.
- `submit_post_for_approval`: move a draft to pending review.
- `approve_post`: approve the exact text after the user explicitly confirms it.
- `publish_approved_post`: publish an approved draft through the official LinkedIn Posts API.

Never call `approve_post` or `publish_approved_post` unless the user has explicitly approved the exact content and requested publication.

## Quality checks

```bash
python scripts/check_hygiene.py --all --messages
ruff check .
pytest
```

## Security

Never commit `.env`, OAuth client secrets, access tokens, refresh tokens, private keys, or local database files.

OAuth tokens are encrypted at rest using a key derived from `APP_SECRET_KEY`. Keep that key private and back it up securely. Losing it makes the locally stored token file unreadable.

The OAuth state is bound to an HTTP-only cookie and expires after ten minutes. The local token store is intended for single-user development on loopback. Do not expose this server to a network or the public internet until MCP client authentication, TLS, durable OAuth state storage, rate limiting, backups, and operational monitoring are implemented.

## Current limitations

- OAuth refresh is not implemented. Reconnect when the access token expires.
- LinkedIn profile editing is not implemented because the open API permissions do not grant those capabilities.
- Post publishing requires LinkedIn approval for `w_member_social` and a valid `LINKEDIN_API_VERSION`.
- Draft storage is local SQLite and is intended for one local development instance.
