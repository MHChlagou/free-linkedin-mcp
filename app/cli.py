"""Command-line entry point for the LinkedIn MCP server."""

import argparse
import os
from importlib.metadata import PackageNotFoundError, version
from importlib.resources import files
from collections.abc import Sequence
from pathlib import Path


def _installed_version() -> str:
    try:
        return version("free-linkedin-mcp")
    except PackageNotFoundError:
        return "0.2.0"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="free-linkedin-mcp",
        description="Run the local LinkedIn MCP server or initialize its configuration.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {_installed_version()}")
    parser.add_argument("--host", help="Bind address (defaults to APP_HOST or 127.0.0.1).")
    parser.add_argument("--port", type=int, help="Port (defaults to APP_PORT or 8000).")
    parser.add_argument(
        "--reload",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Enable or disable the development auto-reloader.",
    )
    parser.add_argument(
        "command",
        nargs="?",
        choices=("init",),
        help="Run 'init' to create a local .env configuration file.",
    )
    return parser


def _initialize_config() -> None:
    destination = Path.cwd() / ".env"
    if destination.exists():
        raise SystemExit("Refusing to overwrite existing .env file.")

    template = files("app").joinpath("templates", ".env.example").read_text(
        encoding="utf-8"
    )
    try:
        with destination.open("x", encoding="utf-8") as config_file:
            config_file.write(template)
    except FileExistsError as exc:
        raise SystemExit("Refusing to overwrite existing .env file.") from exc

    if os.name == "posix":
        destination.chmod(0o600)
    print(f"Created {destination}. Set APP_SECRET_KEY and your LinkedIn app credentials.")


def main(argv: Sequence[str] | None = None) -> None:
    args = _build_parser().parse_args(argv)
    if args.command == "init":
        _initialize_config()
        return

    from app.config import get_settings

    settings = get_settings()
    host = args.host or settings.app_host
    port = args.port if args.port is not None else settings.app_port
    reload = args.reload if args.reload is not None else settings.app_env == "development"

    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=host,
        port=port,
        reload=reload,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
