# ruff: noqa: I001

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

import app.resources as _resources  # noqa: F401
import app.tools as _tools  # noqa: F401
from app.cli import _installed_version
from app.config import get_settings
from app.draft_store import fail_interrupted_publishes
from app.mcp import mcp
from app.oauth import router as oauth_router
from app.publishing import run_scheduler


logger = logging.getLogger(__name__)
settings = get_settings()

# Create the MCP ASGI application with a root path.
mcp_app = mcp.http_app(path="/")


@asynccontextmanager
async def lifespan(fastapi_app: FastAPI) -> AsyncIterator[None]:
    # No publish can be in flight at startup, so a draft still in publishing was interrupted.
    interrupted_count = fail_interrupted_publishes()
    if interrupted_count:
        logger.warning(
            "Marked interrupted publishes as failed", extra={"draft_count": interrupted_count}
        )
    scheduler = asyncio.create_task(run_scheduler())
    try:
        # FastMCP's lifespan initializes the Streamable HTTP session manager.
        async with mcp_app.lifespan(fastapi_app):
            yield
    finally:
        scheduler.cancel()
        with suppress(asyncio.CancelledError):
            await scheduler


app = FastAPI(
    title="FreeIn MCP",
    version=_installed_version(),
    lifespan=lifespan,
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
