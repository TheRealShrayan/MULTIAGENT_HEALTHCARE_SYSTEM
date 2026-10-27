
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

mcp = FastMCP("Lifelink Medical Knowledge Server")


@mcp.tool()
def search_heart_knowledge(query: str) -> str:
    """Search Lifelink's existing heart-health knowledge base."""
    from backend.tools import search_heart_docs

    return search_heart_docs.invoke({"query": query})


@mcp.tool()
def search_medication_knowledge(query: str) -> str:
    """Search Lifelink's existing medication knowledge base."""
    from backend.tools import search_medication_docs

    return search_medication_docs.invoke({"query": query})


@mcp.tool()
def search_medical_web(query: str) -> str:
    """Search the web for medical information using Lifelink's existing tool."""
    from backend.tools import web_search_medical

    return web_search_medical.invoke({"query": query})


if __name__ == "__main__":
    mcp.run()
