from fastmcp import FastMCP

mcp = FastMCP(
    name="LinkedIn MCP",
    instructions=(
        "Use only LinkedIn operations supported by the application's granted API permissions. "
        "Never publish a post unless the user has explicitly approved that exact draft."
    ),
)
