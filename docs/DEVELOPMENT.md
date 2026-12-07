# Local development on WSL

The project targets Python 3.12 or newer.

## 1. Clone the repository

~~~bash
git clone https://github.com/MHChlagou/free-linkedin-mcp.git
cd free-linkedin-mcp
~~~

## 2. Create a virtual environment

~~~bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
~~~

## 3. Configure local settings

~~~bash
freein-mcp init
python -c "import secrets; print(secrets.token_urlsafe(48))"
~~~

Set the generated value as APP_SECRET_KEY in .env. Add the LinkedIn app credentials and a currently supported API version. Do not commit the .env file.

Register this exact redirect URI in the LinkedIn Developer Portal:

http://localhost:8000/oauth/linkedin/callback

## 4. Enable Git hygiene hooks

~~~bash
chmod +x .githooks/commit-msg .githooks/pre-commit
git config core.hooksPath .githooks
~~~

The hooks reject em dashes in staged text files and reject commit messages containing an em dash or a Co-authored-by trailer.

## 5. Run checks

~~~bash
python scripts/check_hygiene.py --all --messages
ruff check .
pytest
python -m build
python -m twine check dist/*
~~~

## 6. Start the server

~~~bash
freein-mcp
~~~

For source-level debugging, python -m app.main remains available. The installed console command supports --host, --port, --reload, --no-reload, and --version.

Health check:

~~~bash
curl http://127.0.0.1:8000/health
~~~

Start OAuth by opening:

http://127.0.0.1:8000/oauth/linkedin/start

The MCP endpoint is:

http://127.0.0.1:8000/mcp

## Package artifacts

Build a wheel and source distribution with python -m build. The wheel includes the configuration template used by freein-mcp init. Validate the distributions with python -m twine check dist/*.

## Implementation boundary

Profile lookup uses the official LinkedIn OpenID Connect userinfo endpoint. Post publishing, media upload and post deletion use the official Posts, Images and Documents APIs and require the approved w_member_social permission plus a supported LINKEDIN_API_VERSION. Comments and reactions use the Comments and Reactions APIs, for which LinkedIn lists the w_member_social_feed permission.

Tests never call LinkedIn. The client tests replace the HTTP transport with httpx.MockTransport, and the draft and media fixtures in tests/conftest.py point the store and the media directory at a temporary path.

Profile editing is not included because the basic OpenID Connect scopes do not grant permission to edit headline, About, experience, or skills. OAuth token refresh is not implemented yet. Reauthorize when the access token expires.
