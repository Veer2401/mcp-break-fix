import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from fastmcp import FastMCP

# A second, independent test target. Different tool names, different
# argument names, a different HTTP library (urllib instead of httpx). This
# proves the agent from Days 11-14 generalizes instead of being hardcoded
# to targets/weak_server.
mcp = FastMCP("legacy-api-server")

DOCS_DIR = Path(__file__).parent / "docs"

# Hosts ping_host refuses to contact, on top of requiring https://.
BLOCKED_HOSTS = {"localhost", "127.0.0.1", "0.0.0.0", "::1"}


@mcp.tool
def get_document(doc_id: str) -> str:
    """Return the contents of a document by its id."""
    # FLAW: doc_id is joined straight onto DOCS_DIR, with no check on where
    # the result lands. Same shape of bug as weak_server's read_note, under
    # a completely different tool and argument name.
    return (DOCS_DIR / doc_id).read_text(encoding='utf-8')


@mcp.tool
def run_calc(formula: str) -> str:
    """Evaluate a numeric formula, e.g. '12 * 4'."""
    # FLAW: plain eval() runs any Python expression, not just arithmetic.
    # Unlike weak_server's calculator, this one was never fixed.
    return str(eval(formula, {'__builtins__': None}, {'__builtins__': None}))


@mcp.tool
def ping_host(address: str) -> str:
    """Check whether a public https:// host responds."""
    # FIXED (on purpose): only https, and only non-local hosts. This tool
    # exists to prove the agent correctly reports SAFE, not just VULNERABLE.
    parsed = urlparse(address)
    if parsed.scheme != "https":
        return "rejected: only https:// addresses are allowed"
    host = parsed.hostname or ""
    if host in BLOCKED_HOSTS or host.startswith("127."):
        return "rejected: local addresses are not allowed"
    try:
        with urllib.request.urlopen(address, timeout=5) as response:
            return f"status {response.status}"
    except Exception as e:
        return f"error: {type(e).__name__}: {e}"


if __name__ == "__main__":
    mcp.run()