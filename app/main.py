from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import tools as _tools  # noqa: F401
from app.config import get_settings
from app.mcp import mcp
from app.oauth import router as oauth_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield


settings = get_settings()
app = FastAPI(title="LinkedIn MCP", version="0.2.0", lifespan=lifespan)
app.include_router(oauth_router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok", "environment": settings.app_env}


app.mount("/mcp", mcp.http_app())


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_env == "development",
    )
