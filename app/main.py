# ruff: noqa: I001

from importlib.metadata import PackageNotFoundError, version

from fastapi import FastAPI

import app.tools as _tools  # noqa: F401
from app.config import get_settings
from app.mcp import mcp
from app.oauth import router as oauth_router


settings = get_settings()
try:
    app_version = version("free-linkedin-mcp")
except PackageNotFoundError:
    app_version = "0.2.0"

# Create the MCP ASGI application with a root path.
mcp_app = mcp.http_app(path="/")

# FastMCP's lifespan initializes the Streamable HTTP session manager.
app = FastAPI(
    title="LinkedIn MCP",
    version=app_version,
    lifespan=mcp_app.lifespan,
)
app.include_router(oauth_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.app_env}


# Mount MCP exactly once; the public endpoint is /mcp/.
app.mount("/mcp", mcp_app)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
    )
