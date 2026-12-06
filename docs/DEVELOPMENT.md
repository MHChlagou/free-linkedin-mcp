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
```

Do not put real credentials in source files or commit the .env file.

## 4. Run checks

```bash
ruff check .
pytest
```

## 5. Start the server

```bash
python -m app.main
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

The MCP endpoint is mounted at `/mcp`.

## Current implementation boundary

The initial scaffold includes a local draft approval workflow. It does not yet connect to LinkedIn and does not publish posts. LinkedIn OAuth and API features will be added only after the required LinkedIn application products and permissions are confirmed.
