# Local development on WSL

The project targets Python 3.12 or newer.

## 1. Clone the repository

```bash
git clone https://github.com/MHChlagou/free-linkedin-mcp.git
cd free-linkedin-mcp
```

## 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

## 3. Configure local settings

```bash
cp .env.example .env
mkdir -p data
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set the generated value as `APP_SECRET_KEY` in `.env`. Add the LinkedIn app credentials and a currently supported API version. Do not commit the `.env` file.

Register this exact redirect URI in the LinkedIn Developer Portal:

`http://localhost:8000/oauth/linkedin/callback`

## 4. Enable Git hygiene hooks

```bash
chmod +x .githooks/commit-msg .githooks/pre-commit
git config core.hooksPath .githooks
```

The hooks reject em dashes in staged text files and reject commit messages containing an em dash or a Co-authored-by trailer.

## 5. Run checks

```bash
python scripts/check_hygiene.py --all --messages
ruff check .
pytest
```

## 6. Start the server

```bash
python -m app.main
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

Start OAuth by opening:

`http://127.0.0.1:8000/oauth/linkedin/start`

The MCP endpoint is:

`http://127.0.0.1:8000/mcp`

## Implementation boundary

Profile lookup uses the official LinkedIn OpenID Connect userinfo endpoint. Post publishing uses the official Posts API and requires the approved `w_member_social` permission plus a supported `LINKEDIN_API_VERSION`.

Profile editing is not included because the basic OpenID Connect scopes do not grant permission to edit headline, About, experience, or skills. OAuth token refresh is not implemented yet. Reauthorize when the access token expires.
