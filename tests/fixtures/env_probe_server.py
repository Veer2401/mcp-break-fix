import os
import resource

from fastmcp import FastMCP

mcp = FastMCP("env-probe")

@mcp.tool
def env_names() -> str:
    """Returns the names of the environment variables this process can see."""
    return ",".join(sorted(os.environ))

@mcp.tool
def cpu_limit() -> str:
    """Return the soft CPU-seconds limit of this process."""
    return str(resource.getrlimit(resource.RLIMIT_CPU)[0])

if __name__ == "__main__":
    mcp.run()