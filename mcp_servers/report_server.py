
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

mcp = FastMCP("Lifelink Report Server")


@mcp.tool()
def generate_health_report(session_id: str) -> str:
    """Generate a Lifelink health report for an existing session."""
    from backend.tools import generate_health_report_card

    return generate_health_report_card.invoke(
        {"session_id": session_id}
    )


if __name__ == "__main__":
    mcp.run()
