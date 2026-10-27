
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# Make the Lifelink project root discoverable.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

mcp = FastMCP("Lifelink Hospital Server")


@mcp.tool()
def find_nearby_hospitals() -> str:
    """Find nearby hospitals using Lifelink's existing hospital finder."""
    # Import only when the tool is called, not during MCP startup.
    from backend.tools import find_nearest_hospitals

    return find_nearest_hospitals.invoke({})


if __name__ == "__main__":
    mcp.run()
