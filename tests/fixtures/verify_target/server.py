from pathlib import Path

from fastmcp import FastMCP

mcp = FastMCP("verify-target")
ITEMS_DIR = Path(__file__).parent / "items"


@mcp.tool
def read_item(key: str) -> str:
    """Read an item by its key."""
    # Deliberately vulnerable, same shape as weak_server's read_note.
    return (ITEMS_DIR / key).read_text()


if __name__ == "__main__":
    mcp.run()